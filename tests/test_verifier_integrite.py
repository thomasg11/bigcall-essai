"""Commande `verifier` : panne du moteur en code 2, double rejeu avant promotion, copie de la référence.

Une panne du moteur (bac indisponible, exception inattendue, copie de référence altérée) sort en code 2,
avec un message constant, sans trace, sans verdict ni ligne au registre. Un candidat dont le rejeu ne se
reproduit pas n'est jamais promu : c'est un rejet compté, sans chiffre des étages masqués.
"""

import json
import sys
from pathlib import Path

import pytest

from moteur import bac_macos, verifier
from tests.test_bout_en_bout import _entiers
from tests.test_page import construire, donnees
from moteur.rejeu import rejouer
from tests.test_bout_en_bout import (REGLES, SANS_PIEGE, empreinte_de, lancer, lignes_du_registre,
                                     preparer, verdict_de)

MESSAGE_PANNE = "Erreur du moteur : panne du moteur pendant la vérification ; rien n'a été inscrit\n"
MESSAGE_REFERENCE = ("Erreur du moteur : la copie de la règle de référence ne correspond pas à "
                     "l'empreinte inscrite au registre\n")
CONFIRMEE = {"admis": True, "motif": "confirmée"}
NON_DETERMINISTE = Path(__file__).resolve().parent / "regles" / "non_deterministe.py"


def _appeler(capsys, racine, regle=REGLES / "toujours_3.py"):
    code = verifier.lancer(racine, "jouet", regle, "ada", "complet")
    return code, capsys.readouterr()


def _rien_d_ecrit(racine: Path) -> bool:
    dossier = racine / "resultats" / "jouet"
    return lignes_du_registre(racine) == [] and not list(dossier.glob("*.json"))


# --- panne du moteur : code 2 -------------------------------------------------------------------

@pytest.mark.skipif(sys.platform != "darwin",
                    reason="simule l'absence de sandbox-exec : bac macOS seulement")
def test_bac_indisponible_code_2_sans_trace(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)
    monkeypatch.setattr(bac_macos, "SANDBOX_EXEC", tmp_path / "sandbox-exec-absent")
    code, sortie = _appeler(capsys, racine)
    assert code == verifier.CODE_ERREUR
    assert sortie.out == "" and sortie.err == MESSAGE_PANNE
    assert _rien_d_ecrit(racine)


def test_exception_inattendue_code_2_message_constant(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)

    def panne(*args, **kwargs):
        raise TypeError("détail interne qui ne doit pas sortir")

    monkeypatch.setattr(verifier, "rejouer", panne)
    code, sortie = _appeler(capsys, racine)
    assert code == verifier.CODE_ERREUR
    assert sortie.out == "" and sortie.err == MESSAGE_PANNE
    assert _rien_d_ecrit(racine)


# --- reproductibilité avant promotion -----------------------------------------------------------

def test_regle_non_deterministe_rejetee_comme_non_reproductible(tmp_path):
    """L'adresse d'un objet neuf (lue par repr) change d'un processus à l'autre et passe la forme."""
    racine = preparer(tmp_path, cachee=(SANS_PIEGE,) * 4, reserve=(SANS_PIEGE,) * 4)
    sortie = lancer(racine, NON_DETERMINISTE)
    assert sortie.returncode == 1, sortie.stderr
    resultat = verdict_de(sortie)
    assert resultat["statut"] == "rejetée"
    assert resultat["public"]["admis"] is True and resultat["cache"]["admis"] is True
    # Le motif a sa propre clé ; le bloc de la réserve reste ce qu'elle a dit (elle l'avait admise).
    assert resultat["reproductible"] is False
    assert resultat["reserve"] == CONFIRMEE
    assert list(_entiers(resultat["cache"])) == [] and list(_entiers(resultat["reserve"])) == []
    assert [e["statut"] for e in lignes_du_registre(racine)] == ["rejetée"]
    # La page publie la clé telle quelle.
    assert construire(racine).returncode == 0
    (publie,) = donnees(racine)["defis"][0]["verdicts"]
    assert publie["reproductible"] is False and publie["reserve"] == CONFIRMEE


def test_double_rejeu_par_doublure_bilans_differents(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path, reserve=(SANS_PIEGE, SANS_PIEGE))
    appels = {}

    def doublure(defi, regle, suite, interdits=()):
        bilan = rejouer(defi, regle, suite, interdits)
        if Path(regle).name != verifier.COPIE_CANDIDAT:
            return bilan
        cle = tuple(s["nom"] for s in suite)
        appels[cle] = appels.get(cle, 0) + 1
        if appels[cle] == 1:
            return bilan
        nom = next(iter(bilan))
        return {**bilan, nom: {**bilan[nom], "cout": {"Z": bilan[nom]["cout"]["Z"] + 1}}}

    monkeypatch.setattr(verifier, "rejouer", doublure)
    code, sortie = _appeler(capsys, racine)
    assert code == verifier.CODE_REFUS, sortie.err
    assert appels[("calme-1", "calme-2")] == 2  # le second rejeu s'arrête au premier écart
    resultat = json.loads(sortie.out)
    assert resultat["statut"] == "rejetée"
    assert resultat["reproductible"] is False and resultat["reserve"] == CONFIRMEE
    assert [e["statut"] for e in lignes_du_registre(racine)] == ["rejetée"]


def test_regle_deterministe_rejouee_deux_fois_puis_promue(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)
    rejeux = []

    def espion(defi, regle, suite, interdits=()):
        rejeux.append(Path(regle).name)
        return rejouer(defi, regle, suite, interdits)

    monkeypatch.setattr(verifier, "rejouer", espion)
    code, sortie = _appeler(capsys, racine)
    assert code == 0
    assert "reproductible" not in json.loads(sortie.out)  # la clé ne paraît que pour un écart
    assert rejeux.count(verifier.COPIE_CANDIDAT) == 6
    assert rejeux.count(verifier.COPIE_REFERENCE) == 3


# --- intégrité de la copie de la référence -------------------------------------------------------

def _promouvoir_toujours_3(racine: Path) -> Path:
    assert lancer(racine, REGLES / "toujours_3.py").returncode == 0
    return racine / "resultats" / "jouet" / "regles" / f"{empreinte_de(REGLES / 'toujours_3.py')}.py"


def test_copie_de_reference_modifiee_apres_promotion(tmp_path):
    racine = preparer(tmp_path)
    copie = _promouvoir_toujours_3(racine)
    copie.write_bytes((REGLES / "toujours_5.py").read_bytes())
    avant = lignes_du_registre(racine)
    sortie = lancer(racine, REGLES / "toujours_4.py", "bob")
    assert sortie.returncode == 2
    assert sortie.stdout == "" and "Traceback" not in sortie.stderr
    assert sortie.stderr == MESSAGE_REFERENCE
    assert lignes_du_registre(racine) == avant
    assert len(list((racine / "resultats" / "jouet").glob("*.json"))) == 1


def test_copie_de_reference_absente(tmp_path):
    racine = preparer(tmp_path)
    _promouvoir_toujours_3(racine).unlink()
    avant = lignes_du_registre(racine)
    sortie = lancer(racine, REGLES / "toujours_4.py", "bob")
    assert sortie.returncode == 2
    assert sortie.stdout == "" and "Traceback" not in sortie.stderr
    assert lignes_du_registre(racine) == avant
