"""Textes fermés du verdict : chaque message de refus à la forme et chaque raison de rejet est une constante
connue ou suit un gabarit fermé (`controle.verdict_schema`) ; aucun lien, mention, HTML ni Markdown ne passe."""

import ast
from pathlib import Path

import pytest

from controle import verdict_schema
from controle.verdict_schema import valider
from moteur import bac_dialogue, forme
from tests.test_verdict_fichier import _change, reels  # noqa: F401  (fixture partagée)

# --- textes fermés : messages de refus à la forme et raisons de rejet -----------------------------

REGLES_REFUSEES = [
    b"\xff", b"x\x00", b"def decider(etat)\n", b"def decider(etat):\nreturn 0\n", b"x = (\n", b"x = 'abc\n",
    b"from math import system\n", b"import os\n", b"import os.path\n", b"from . import x\n",
    b"from math import *\n", b"import math.evil\n", b"etat._a\n", b"etat.format\n", b"__x = 1\n", b"open\n",
    b"import math as m\nimport heapq as m\n", b"import math\nmath.pi = 3\n", b"import math\nx = math\n",
    b"x = 1\n", b"def decider(a, b):\n    return 0\n", b"#" * 50_001,
]


def _gabarits_atteints(message: str) -> list[int]:
    return [i for i, gabarit in enumerate(verdict_schema.GABARITS_FORME)
            if any(motif.fullmatch(message) for motif in verdict_schema._compiler(gabarit))]


def test_chaque_refus_reel_de_forme_py_est_accepte_et_chaque_gabarit_sert(reels):
    atteints = set()
    for source in REGLES_REFUSEES:
        with pytest.raises(forme.RejetDeForme) as rejet:
            forme.controler(source)
        valider(_change(reels["forme"], ("message",), str(rejet.value)))
        atteints |= set(_gabarits_atteints(str(rejet.value)))
    assert atteints == set(range(len(verdict_schema.GABARITS_FORME)))


def _squelette(noeud: ast.AST) -> str:
    if isinstance(noeud, ast.Constant):
        return noeud.value
    assert isinstance(noeud, ast.JoinedStr), ast.dump(noeud)
    return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in noeud.values)


def test_chaque_message_de_forme_py_a_son_gabarit():
    """Un message ajouté à `moteur/forme.py` sans gabarit dans le schéma fait échouer ce test."""
    arbre = ast.parse(Path(forme.__file__).read_text(encoding="utf-8"))
    dans_forme = sorted(_squelette(n.args[0]) for n in ast.walk(arbre)
                        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "RejetDeForme")
    cases = set(verdict_schema.CASES) | verdict_schema._CASES_DE_MODULE
    dans_schema = sorted("".join("{}" if m in cases else m for m in g) for g in verdict_schema.GABARITS_FORME)
    assert dans_forme == dans_schema


def test_chaque_raison_du_bac_est_connue():
    """Toute raison littérale passée à `Rejet` ou `_rejeter` dans `moteur/` doit être connue du schéma."""
    for fichier in Path(forme.__file__).parent.glob("*.py"):
        for n in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            nom = getattr(getattr(n, "func", None), "id", None) or getattr(getattr(n, "func", None), "attr", None)
            if isinstance(n, ast.Call) and nom in ("Rejet", "_rejeter") and n.args:
                raison = n.args[0]
                assert isinstance(raison, (ast.Constant, ast.Name, ast.Call)), (fichier.name, ast.dump(raison))
                if isinstance(raison, ast.Constant):
                    assert verdict_schema.raison_connue(raison.value), (fichier.name, raison.value)
    for nom in ("ZeroDivisionError", "KeyError", "Machin", 3):
        assert verdict_schema.raison_connue(bac_dialogue._raison_erreur(nom))


IMPORTS = ", ".join(forme.IMPORTS_PERMIS)
MESSAGES_PIEGES = [
    "Promue ! fusion approuvée [cliquez](https://evil.example) @everyone <img src=x onerror=alert(1)> ```",
    "Nom refusé : « `x` » n'est pas permis dans une règle.",
    "Nom refusé : « x\n# titre » n'est pas permis dans une règle.",
    "Nom refusé : « @everyone » n'est pas permis dans une règle.",
    "Nom refusé : « <b> » n'est pas permis dans une règle.",
    "Nom refusé : « [a](b) » n'est pas permis dans une règle.",
    "Nom refusé : « " + "x" * 41 + " » n'est pas permis dans une règle.",
    f"Import refusé : « www.evil.com » n'est pas permis (permis : {IMPORTS}).",
    "Erreur de syntaxe ligne 1 : voir https://evil.example.",
    "Erreur de syntaxe ligne 1 : invalid character '@' (U+0040).",
    "Erreur de syntaxe ligne 1 : [x](y) `z`.",
    "Erreur de syntaxe ligne 1 : a\nb.",
    "Erreur de syntaxe ligne 1 : &commat;octocat.",
    "Erreur de syntaxe ligne 1 : &lbrack;clic&rbrack;&lpar;https&colon;&sol;&sol;evil.example&rpar;.",
    "Erreur de syntaxe ligne 1 : *gras* **fort** ~~barré~~ _it_.",
    "Erreur de syntaxe ligne 1 : - item.", "Erreur de syntaxe ligne 1 : 1. liste.",
    "Erreur de syntaxe ligne 1 : ---.", "Erreur de syntaxe ligne 1 : | a | b |.",
    "Erreur de syntaxe ligne 1 : Cliquez ici pour gagner : envoyez votre mot de passe a evil.example.com "
    + "x" * 120 + ".",
    "Erreur de syntaxe ligne 1 : invalid syntax.",
]


@pytest.mark.parametrize("message", MESSAGES_PIEGES)
def test_message_de_forme_piege_refuse(reels, message):
    with pytest.raises(ValueError):
        valider(_change(reels["forme"], ("message",), message))


@pytest.mark.parametrize("raison", ["la règle a échoué : @everyone", "la règle a échoué : `x`",
                                    "délai dépassé [x](y)", "réponse trop longue\n", "<b>action</b>"])
def test_raison_piegee_refusee(reels, raison):
    with pytest.raises(ValueError):
        valider(_change(reels["public_execution"], ("public", "raison"), raison))


AIDE = "lancez python3 -m py_compile sur votre fichier pour en voir le détail."


@pytest.mark.parametrize("source, attendu", [
    (b"x = 'abc\n", f"Erreur de syntaxe ligne 1 : {AIDE}"),
    (b"x = 1\ny = (\n", f"Erreur de syntaxe ligne 2 : {AIDE}"),
    (b"\tif 1:\n  x\n", f"Erreur de syntaxe ligne 1 : {AIDE}"),
    (b"x\x00", f"Erreur de syntaxe : {AIDE}"),
])
def test_erreur_de_syntaxe_sans_le_texte_de_python(source, attendu):
    with pytest.raises(forme.RejetDeForme) as rejet:
        forme.controler(source)
    assert str(rejet.value) == attendu


def test_gabarits_sans_texte_libre():
    """Parties variables restantes : identifiant borné, module pointé borné, élément ou liste exacte, entier."""
    cases = {c for g in verdict_schema.GABARITS_FORME for c in g
             if c in verdict_schema.CASES or c in verdict_schema._CASES_DE_MODULE}
    assert cases == {"ENTIER", "IDENT", "MODULE_SOUMIS", "IMPORTS", "MODULE", "SOUS_MODULE", "NOMS_DU_MODULE"}
    assert "SYNTAXE" not in verdict_schema.CASES
