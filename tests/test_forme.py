import ast
import re
from pathlib import Path

import pytest

from moteur import forme
from moteur.forme import IMPORTS_PERMIS, TAILLE_MAX, RejetDeForme, controler, empreinte

RACINE = Path(__file__).resolve().parent.parent
TEMOIN_ARCHIVE = RACINE / "defis" / "eau-archive" / "temoin.py"
TEMOIN_JOUET = RACINE / "tests" / "defis" / "jouet" / "temoin.py"
REGLE_EAU005 = RACINE / "tests" / "regles" / "eau005_reserve16_urgence6.py"

DECIDER = "def decider(etat):\n    return 0\n"


def avec_decider(code: str) -> bytes:
    return (code + "\n\n" + DECIDER).encode("utf-8")


def test_constantes():
    assert IMPORTS_PERMIS == ("math", "statistics", "collections", "itertools",
                              "functools", "bisect", "heapq")
    assert TAILLE_MAX == 50_000


def test_rejet_de_forme_est_une_value_error():
    assert issubclass(RejetDeForme, ValueError)


def test_fichier_vide():
    with pytest.raises(RejetDeForme, match="decider"):
        controler(b"")


def test_octets_non_utf8():
    with pytest.raises(RejetDeForme, match="UTF-8"):
        controler(b"def decider(etat):\n    return '\xff\xfe'\n")


def test_erreur_de_syntaxe():
    with pytest.raises(RejetDeForme, match="syntaxe"):
        controler(b"def decider(etat)\n    return 0\n")


def test_import_os():
    with pytest.raises(RejetDeForme, match="os"):
        controler(avec_decider("import os"))


def test_from_socket_import_socket():
    with pytest.raises(RejetDeForme, match="socket"):
        controler(avec_decider("from socket import socket"))


def test_import_random():
    with pytest.raises(RejetDeForme, match="random"):
        controler(avec_decider("import random"))


def test_import_relatif():
    with pytest.raises(RejetDeForme, match="relatif"):
        controler(avec_decider("from . import voisin"))


def test_import_dans_une_fonction():
    source = b"def decider(etat):\n    import os\n    return 0\n"
    with pytest.raises(RejetDeForme, match="os"):
        controler(source)


def test_import_math_accepte():
    controler(avec_decider("import math\nfrom collections import deque"))


def test_appel_a_open():
    source = b"def decider(etat):\n    open('x')\n    return 0\n"
    with pytest.raises(RejetDeForme, match="open"):
        controler(source)


def test_dunder_class():
    source = b"def decider(etat):\n    ().__class__\n    return 0\n"
    with pytest.raises(RejetDeForme, match="__"):
        controler(source)


def test_decider_a_deux_parametres():
    with pytest.raises(RejetDeForme, match="un seul"):
        controler(b"def decider(a, b):\n    return 0\n")


def test_fichier_trop_gros():
    source = DECIDER.encode("utf-8")
    source = source + b"#" * (TAILLE_MAX + 1 - len(source))
    assert len(source) == 50_001
    with pytest.raises(RejetDeForme, match="taille"):
        controler(source)


def test_decider_async_refuse():
    with pytest.raises(RejetDeForme, match="decider"):
        controler(b"async def decider(etat):\n    return 0\n")


def test_decider_lambda_refuse():
    with pytest.raises(RejetDeForme, match="decider"):
        controler(b"decider = lambda etat: 0\n")


def test_decider_par_affectation_refuse():
    with pytest.raises(RejetDeForme, match="decider"):
        controler(b"def autre(etat):\n    return 0\n\ndecider = autre\n")


def test_decider_imbrique_refuse():
    with pytest.raises(RejetDeForme, match="decider"):
        controler(b"class C:\n    def decider(etat):\n        return 0\n")


@pytest.mark.parametrize("chemin", [TEMOIN_ARCHIVE, TEMOIN_JOUET, REGLE_EAU005])
def test_regles_existantes_acceptees(chemin):
    controler(chemin.read_bytes())


def test_empreinte_64_hexadecimaux():
    assert re.fullmatch(r"[0-9a-f]{64}", empreinte(TEMOIN_ARCHIVE.read_bytes()))


def test_empreinte_ignore_commentaires_et_espaces():
    base = b"def decider(etat):\n    return 2\n"
    retouchee = b"# un commentaire\ndef decider( etat ):\n\n    return   2  # fixe\n"
    assert empreinte(base) == empreinte(retouchee)


def test_empreinte_change_avec_une_constante():
    assert empreinte(b"def decider(etat):\n    return 2\n") != \
        empreinte(b"def decider(etat):\n    return 3\n")


def test_empreinte_source_invalide():
    with pytest.raises(RejetDeForme, match="syntaxe"):
        empreinte(b"def decider(etat)\n")
    with pytest.raises(RejetDeForme, match="UTF-8"):
        empreinte(b"\xff")


NOMS_NUS_INTERDITS = ["open", "exec", "eval", "compile", "__import__", "input", "breakpoint",
                      "globals", "locals", "vars", "getattr", "setattr", "delattr"]


@pytest.mark.parametrize("nom", NOMS_NUS_INTERDITS)
def test_chaque_nom_interdit_refuse(nom):
    with pytest.raises(RejetDeForme, match=re.escape(nom)):
        controler(avec_decider(f"x = {nom}"))


@pytest.mark.parametrize("appel", ["id(object())", "hash(object())", "id(etat)", "hash('a')"])
def test_id_et_hash_refuses_ils_donnent_du_hasard(appel):
    """id() et le hachage par défaut sont des adresses : ils changent d'un lancement à l'autre."""
    with pytest.raises(RejetDeForme, match=r"« (id|hash) »"):
        controler(f"def decider(etat):\n    return {appel} % 6\n".encode("utf-8"))


@pytest.mark.parametrize("code", [
    "import collections\nm = collections._sys.modules['os']",
    "import statistics\nm = statistics.sys.modules['os']",
])
def test_contournement_modules_charges(code):
    with pytest.raises(RejetDeForme):
        controler(avec_decider(code))


def test_contournement_cadre_de_generateur():
    with pytest.raises(RejetDeForme):
        controler(avec_decider("m = (x for x in [1]).gi_frame.f_builtins['__import__']('os')"))


def test_contournement_chaine_de_format():
    with pytest.raises(RejetDeForme):
        controler(avec_decider("s = '{0.__class__}'.format(1)"))


def test_nom_interdit_comme_attribut():
    with pytest.raises(RejetDeForme, match="open"):
        controler(avec_decider("import math\nf = math.open"))


def test_capture_match_en_dunder():
    code = "match 1:\n    case {**__reste}:\n        pass"
    with pytest.raises(RejetDeForme, match="__"):
        controler(avec_decider(code))


def test_f_string_permise():
    controler(b"def decider(etat):\n    return len(f\"{etat['jour']:>3}\")\n")


def test_decider_defini_deux_fois_derniere_jugee():
    controler(b"def decider(a, b):\n    return 0\n\ndef decider(etat):\n    return 0\n")
    with pytest.raises(RejetDeForme, match="un seul"):
        controler(b"def decider(etat):\n    return 0\n\ndef decider(a, b):\n    return 0\n")


CONTOURNEMENT_MATCH_CLASSE = b"""g = (x for x in [1])
match g:
    case object(gi_frame=object(f_builtins=b)):
        b['__import__']('os')

def decider(etat):
    return 0
"""


def test_contournement_motif_de_classe():
    with pytest.raises(RejetDeForme):
        controler(CONTOURNEMENT_MATCH_CLASSE)


@pytest.mark.parametrize("motif", ["object(__class__=c)", "object(_x=c)"])
def test_attribut_de_motif_de_classe_refuse(motif):
    code = f"match 1:\n    case {motif}:\n        pass"
    with pytest.raises(RejetDeForme):
        controler(avec_decider(code))


def test_except_as_dunder_refuse():
    code = "try:\n    pass\nexcept ValueError as __e:\n    pass"
    with pytest.raises(RejetDeForme, match="__"):
        controler(avec_decider(code))


def test_parametre_de_type_dunder_refuse():
    with pytest.raises(RejetDeForme, match="__"):
        controler(avec_decider("def f[__T](x):\n    return x"))


def test_match_legitime_accepte():
    source = (b"def decider(etat):\n"
              b"    match etat:\n"
              b"        case {\"jour\": j}:\n"
              b"            return j\n"
              b"        case [a, b]:\n"
              b"            return a + b\n"
              b"    return 0\n")
    controler(source)


CHAMPS_IDENTIFIANTS = {"name", "names", "attr", "id", "arg", "asname", "module", "rest", "kwd_attrs"}


def test_garde_tous_les_champs_identifiants_sont_controles_ou_exemptes():
    connus = set(forme.CHAMPS_CONTROLES) | set(forme.CHAMPS_EXEMPTES)
    oublies = [
        (classe.__name__, champ)
        for classe in vars(ast).values()
        if isinstance(classe, type) and issubclass(classe, ast.AST)
        for champ in classe._fields
        if champ in CHAMPS_IDENTIFIANTS and (classe, champ) not in connus
    ]
    assert oublies == []


# --- Tâche 3b : liste blanche des noms de modules ---

SOURCE_SYS_DE_COLLECTIONS = b"""from collections import _sys
def decider(etat):
    return _sys.meta_path[0].load_module('posix').getpid()
"""


def test_contournement_sys_de_collections():
    with pytest.raises(RejetDeForme):
        controler(SOURCE_SYS_DE_COLLECTIONS)


@pytest.mark.parametrize("code, motif", [
    ("from collections import _sys", "_sys"),
    ("import statistics\nx = statistics.random.random()", "random"),
    ("import collections.abc", "collections.abc"),
    ("from math import *", r"\*"),
    ("import math\nm = math", "math"),
    ("import math\ndef f(math):\n    return 0", "math"),
    ("import math as mm\nx = mm.__dict__", "__"),
    ("import collections\nx = collections.abc", "abc"),
    ("import math\nx = [math]", "math"),
    ("from collections import abc", "abc"),
    ("import math as m\nimport heapq as m", "m"),
    ("import math\nfrom heapq import merge as math", "math"),
])
def test_usage_de_module_refuse(code, motif):
    with pytest.raises(RejetDeForme, match=motif):
        controler(avec_decider(code))


@pytest.mark.parametrize("code", [
    "import math\nx = math.sqrt(4)",
    "import math as mm\nx = mm.pi",
    "from collections import deque",
    "from itertools import accumulate as acc\nx = list(acc([1, 2]))",
])
def test_usage_de_module_accepte(code):
    controler(avec_decider(code))


def test_message_liste_les_noms_permis():
    with pytest.raises(RejetDeForme, match=r"collections\.abc.*permis : Counter, OrderedDict"):
        controler(avec_decider("import collections\nx = collections.abc"))


def test_noms_permis_coherents():
    import importlib
    import types
    assert set(forme.NOMS_PERMIS) == set(IMPORTS_PERMIS)
    for module, noms in forme.NOMS_PERMIS.items():
        objet = importlib.import_module(module)
        for nom in noms:
            assert hasattr(objet, nom), f"{module}.{nom}"
            assert not isinstance(getattr(objet, nom), types.ModuleType), f"{module}.{nom}"
            assert not nom.startswith("_"), f"{module}.{nom}"
