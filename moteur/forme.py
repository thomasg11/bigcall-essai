"""Contrôle de forme d'une règle soumise (par son arbre syntaxique, sans l'exécuter) et empreinte.

Ce contrôle est un filtre de forme, pas une barrière de sécurité : la barrière est le bac à sable
(`moteur/bac.py`).
"""

import ast
import hashlib

IMPORTS_PERMIS = ("math", "statistics", "collections", "itertools",
                  "functools", "bisect", "heapq")
TAILLE_MAX = 50_000
# Liste blanche des noms utilisables dans chaque module permis : fonctions, classes et constantes de calcul,
# jamais un sous-module, jamais un nom qui commence par _.
NOMS_PERMIS: dict[str, frozenset[str]] = {
    "math": frozenset({
        "acos", "acosh", "asin", "asinh", "atan", "atan2", "atanh", "cbrt", "ceil", "comb", "copysign",
        "cos", "cosh", "degrees", "dist", "e", "erf", "erfc", "exp", "exp2", "expm1", "fabs", "factorial",
        "floor", "fmod", "frexp", "fsum", "gamma", "gcd", "hypot", "inf", "isclose", "isfinite", "isinf",
        "isnan", "isqrt", "lcm", "ldexp", "lgamma", "log", "log10", "log1p", "log2", "modf", "nan",
        "nextafter", "perm", "pi", "pow", "prod", "radians", "remainder", "sin", "sinh", "sqrt", "sumprod",
        "tan", "tanh", "tau", "trunc", "ulp",
    }),
    "statistics": frozenset({
        "mean", "fmean", "median", "median_low", "median_high", "mode", "multimode", "pstdev",
        "pvariance", "stdev", "variance", "quantiles", "StatisticsError",
    }),
    "collections": frozenset({"deque", "defaultdict", "Counter", "OrderedDict", "namedtuple"}),
    "itertools": frozenset({
        "accumulate", "chain", "combinations", "combinations_with_replacement", "compress", "count",
        "cycle", "dropwhile", "filterfalse", "groupby", "islice", "pairwise", "permutations", "product",
        "repeat", "starmap", "takewhile", "zip_longest",
    }),
    "functools": frozenset({"reduce", "partial", "lru_cache", "cache", "cmp_to_key"}),
    "bisect": frozenset({"bisect", "bisect_left", "bisect_right", "insort", "insort_left", "insort_right"}),
    "heapq": frozenset({
        "heappush", "heappop", "heapify", "heapreplace", "heappushpop", "nlargest", "nsmallest", "merge",
    }),
}
NOMS_INTERDITS = frozenset({
    "open", "exec", "eval", "compile", "__import__", "input", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "id", "hash",  # adresses en mémoire : du hasard d'un lancement à l'autre
})
ATTRIBUTS_INTERDITS = frozenset({
    "gi_frame", "gi_code", "cr_frame", "cr_code", "ag_frame", "ag_code", "tb_frame", "tb_next",
    "f_builtins", "f_globals", "f_locals", "f_back", "f_code", "modules", "sys", "format", "format_map",
})
PREFIXE_INTERDIT = "__"
PREFIXE_ATTRIBUT_INTERDIT = "_"

# Champs de l'AST qui portent un identifiant (str ou liste de str) : tous soumis à la règle « __ ».
CHAMPS_ATTRIBUTS = frozenset({(ast.Attribute, "attr"), (ast.MatchClass, "kwd_attrs")})
CHAMPS_CONTROLES = frozenset({
    (ast.Name, "id"), (ast.FunctionDef, "name"), (ast.AsyncFunctionDef, "name"), (ast.ClassDef, "name"),
    (ast.arg, "arg"), (ast.keyword, "arg"), (ast.alias, "name"), (ast.alias, "asname"),
    (ast.Global, "names"), (ast.Nonlocal, "names"), (ast.ExceptHandler, "name"),
    (ast.MatchAs, "name"), (ast.MatchStar, "name"), (ast.MatchMapping, "rest"),
    (ast.TypeVar, "name"), (ast.ParamSpec, "name"), (ast.TypeVarTuple, "name"),
}) | CHAMPS_ATTRIBUTS
# Champs au nom d'identifiant qui n'en portent pas directement, ou qu'une autre règle contrôle.
CHAMPS_EXEMPTES = frozenset({
    (ast.Import, "names"),  # liste de nœuds alias, contrôlés par (alias, name/asname)
    (ast.ImportFrom, "names"),  # idem
    (ast.ImportFrom, "module"),  # contrôlé par la liste IMPORTS_PERMIS
    (ast.TypeAlias, "name"),  # nœud Name, contrôlé par (Name, id)
})
_CHAMPS_PAR_TYPE = {
    classe: tuple(sorted(c for k, c in CHAMPS_CONTROLES if k is classe))
    for classe, _ in CHAMPS_CONTROLES
}


class RejetDeForme(ValueError):
    """Règle refusée avant exécution ; le message s'adresse au contributeur."""


def _analyser(source: bytes) -> ast.Module:
    try:
        texte = source.decode("utf-8")
    except UnicodeDecodeError as erreur:
        raise RejetDeForme(
            f"Le fichier doit être encodé en UTF-8 (octet invalide en position {erreur.start}).") from None
    try:
        return ast.parse(texte)
    except SyntaxError as erreur:
        ligne = erreur.lineno
    # Le texte de Python n'est jamais recopié : il cite la source, que le contributeur choisit.
    if type(ligne) is int:
        raise RejetDeForme(f"Erreur de syntaxe ligne {ligne} : lancez python3 -m py_compile sur votre "
                           "fichier pour en voir le détail.")
    raise RejetDeForme("Erreur de syntaxe : lancez python3 -m py_compile sur votre fichier pour en voir "
                       "le détail.")


def _verifier_nom_permis(module: str, nom: str) -> None:
    if nom not in NOMS_PERMIS[module]:
        raise RejetDeForme(
            f"{module}.{nom} n'est pas dans la liste des noms permis de {module} "
            f"(permis : {', '.join(sorted(NOMS_PERMIS[module]))}).")


def _refuser_module(module: str) -> None:
    raise RejetDeForme(
        f"Import refusé : « {module} » n'est pas permis (permis : {', '.join(IMPORTS_PERMIS)}).")


def _verifier_import(noeud: ast.AST) -> None:
    if isinstance(noeud, ast.ImportFrom):
        if noeud.level:
            raise RejetDeForme("Import relatif refusé : seuls les modules permis peuvent être importés.")
        if noeud.module not in IMPORTS_PERMIS:
            _refuser_module(noeud.module or "")
        for alias in noeud.names:
            if alias.name == "*":
                raise RejetDeForme(
                    f"« from {noeud.module} import * » est refusé : importez les noms un par un.")
            _verifier_nom_permis(noeud.module, alias.name)
        return
    for alias in noeud.names:
        if alias.name.split(".")[0] not in IMPORTS_PERMIS:
            _refuser_module(alias.name)
        if "." in alias.name:
            raise RejetDeForme(
                f"Import refusé : « {alias.name} » ; seul un module de premier niveau s'importe "
                f"(par exemple « import {alias.name.split('.')[0]} »).")


def _identifiants(noeud: ast.AST) -> list[tuple[str, str]]:
    """Couples (champ, identifiant) portés par un nœud, d'après CHAMPS_CONTROLES."""
    couples = []
    for champ in _CHAMPS_PAR_TYPE.get(type(noeud), ()):
        valeur = getattr(noeud, champ)
        valeurs = valeur if isinstance(valeur, list) else [valeur]
        couples.extend((champ, nom) for nom in valeurs if nom)
    return couples


def _verifier_attribut(nom: str) -> None:
    if nom.startswith(PREFIXE_ATTRIBUT_INTERDIT):
        raise RejetDeForme(f"Attribut refusé : « {nom} » (aucun attribut ne peut commencer par _).")
    if nom in ATTRIBUTS_INTERDITS or nom in NOMS_INTERDITS:
        raise RejetDeForme(f"Attribut refusé : « {nom} » n'est pas permis dans une règle.")


def _verifier_noms(noeud: ast.AST) -> None:
    for champ, nom in _identifiants(noeud):
        if nom.startswith(PREFIXE_INTERDIT):
            raise RejetDeForme(f"Nom ou attribut refusé : « {nom} » (aucun nom ne peut commencer par __).")
        if isinstance(noeud, ast.Name) and nom in NOMS_INTERDITS:
            raise RejetDeForme(f"Nom refusé : « {nom} » n'est pas permis dans une règle.")
        if (type(noeud), champ) in CHAMPS_ATTRIBUTS:
            _verifier_attribut(nom)


def _alias_de_modules(module: ast.Module) -> dict[str, str]:
    """Nom lié par chaque « import m [as a] » → module m ; un même nom ne peut désigner deux modules."""
    alias_vers_module: dict[str, str] = {}
    for noeud in ast.walk(module):
        if not isinstance(noeud, ast.Import):
            continue
        for alias in noeud.names:
            lie = alias.asname or alias.name
            if alias_vers_module.get(lie, alias.name) != alias.name:
                raise RejetDeForme(f"Le nom « {lie} » ne peut pas désigner deux modules.")
            alias_vers_module = {**alias_vers_module, lie: alias.name}
    return alias_vers_module


def _acces_permis(module: ast.Module, alias_vers_module: dict[str, str]) -> set[int]:
    """Vérifie chaque accès « alias.nom » ; rend l'identité des Name ainsi employés à bon droit."""
    permis = set()
    for noeud in ast.walk(module):
        if not (isinstance(noeud, ast.Attribute) and isinstance(noeud.value, ast.Name)
                and noeud.value.id in alias_vers_module):
            continue
        nom_module = alias_vers_module[noeud.value.id]
        if not isinstance(noeud.ctx, ast.Load):
            raise RejetDeForme(f"Le module {nom_module} ne se modifie pas : « {noeud.value.id}.{noeud.attr} ».")
        _verifier_nom_permis(nom_module, noeud.attr)
        permis.add(id(noeud.value))
    return permis


def _verifier_usages_de_modules(module: ast.Module) -> None:
    """Un alias de module n'apparaît que sous la forme « alias.nom », nom pris dans NOMS_PERMIS."""
    alias_vers_module = _alias_de_modules(module)
    if not alias_vers_module:
        return
    exemptes = _acces_permis(module, alias_vers_module) | {
        id(alias) for noeud in ast.walk(module) if isinstance(noeud, ast.Import) for alias in noeud.names}
    for noeud in ast.walk(module):
        if id(noeud) in exemptes:
            continue
        for champ, nom in _identifiants(noeud):
            if nom in alias_vers_module and (type(noeud), champ) not in CHAMPS_ATTRIBUTS:
                raise RejetDeForme(
                    f"« {nom} » désigne le module {alias_vers_module[nom]} : il ne s'emploie que sous la "
                    f"forme {nom}.nom, avec un nom de la liste permise.")


def _verifier_decider(module: ast.Module) -> None:
    fonctions = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "decider"]
    if not fonctions:
        raise RejetDeForme(
            "La règle doit définir, au niveau du module, une fonction « def decider(etat): ».")
    params = fonctions[-1].args
    positionnels = params.posonlyargs + params.args
    if len(positionnels) != 1 or params.vararg or params.kwarg or params.kwonlyargs:
        raise RejetDeForme("La fonction decider doit prendre un seul paramètre : decider(etat).")


def controler(source: bytes) -> None:
    """Lève RejetDeForme si la règle sort du cadre ; ne l'exécute jamais."""
    if len(source) > TAILLE_MAX:
        raise RejetDeForme(
            f"Fichier trop gros : taille {len(source)} octets, au plus {TAILLE_MAX} octets.")
    module = _analyser(source)
    for noeud in ast.walk(module):
        if isinstance(noeud, (ast.Import, ast.ImportFrom)):
            _verifier_import(noeud)
        _verifier_noms(noeud)
    _verifier_usages_de_modules(module)
    _verifier_decider(module)


def empreinte(source: bytes) -> str:
    """SHA-256 du code normalisé : insensible aux espaces et aux commentaires."""
    texte = ast.unparse(_analyser(source))
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()
