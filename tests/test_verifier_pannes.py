"""Commande `verifier` face aux pannes : simulateur, écriture, interruption, lancements simultanés.

Aucune de ces pannes ne doit servir d'oracle sur la suite cachée : pas d'indice de scénario sur stderr,
pas de nom d'exception dans le verdict, et un essai compté dès que la faute vient du candidat.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from moteur import conclusion, verdict, verifier
from moteur.__main__ import main
from moteur.admission import Decision
from moteur.forme import empreinte
from moteur.rejeu import ErreurDeRejeu, RejetDeRejeu, rejouer
from tests.test_bout_en_bout import (RACINE_DEPOT, REGLES, SANS_PIEGE, lancer, lignes_du_registre,
                                     preparer, verdict_de)

FRAGILE = RACINE_DEPOT / "tests" / "defis" / "jouet-fragile"
REJET_SIMULATEUR = {"admis": False, "motif": "rejet à l'exécution", "raison": "erreur du simulateur"}


def _fichiers_de_verdict(racine: Path, defi="jouet") -> list[Path]:
    dossier = racine / "resultats" / defi
    return sorted(dossier.glob("*.json")) if dossier.exists() else []


def _sans_indice(texte: str) -> bool:
    return "indice" not in texte and "graine" not in texte and "Traceback" not in texte


# --- simulateur en panne -------------------------------------------------------------------------

def test_erreur_du_simulateur_provoquee_par_le_candidat_est_un_rejet_compte(tmp_path):
    racine = preparer(tmp_path, cachee=(["fragile", None, None],), modele=FRAGILE)
    sortie = lancer(racine, REGLES / "toujours_5.py", "ada", "jouet-fragile")
    assert sortie.returncode == 1, sortie.stderr
    assert sortie.stderr == ""
    resultat = verdict_de(sortie)
    assert resultat["statut"] == "rejetée"
    assert resultat["public"]["admis"] is True
    assert resultat["cache"] == REJET_SIMULATEUR
    assert resultat["reserve"] is None
    assert [e["statut"] for e in lignes_du_registre(racine, "jouet-fragile")] == ["rejetée"]


def test_simulateur_en_panne_pour_la_reference_est_une_erreur_du_moteur(tmp_path):
    racine = preparer(tmp_path, cachee=(["panne", None, None],), modele=FRAGILE)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", "jouet-fragile")
    assert sortie.returncode == 2
    assert sortie.stdout == ""
    assert "étage caché" in sortie.stderr and _sans_indice(sortie.stderr)
    assert lignes_du_registre(racine, "jouet-fragile") == []
    assert _fichiers_de_verdict(racine, "jouet-fragile") == []


def test_noms_de_scenario_en_double_restent_une_erreur_du_moteur(tmp_path):
    doubles = ({"nom": "x", "pieges": SANS_PIEGE}, {"nom": "x", "pieges": SANS_PIEGE})
    racine = preparer(tmp_path, cachee=doubles, modele=FRAGILE)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", "jouet-fragile")
    assert sortie.returncode == 2
    assert _sans_indice(sortie.stderr)
    assert lignes_du_registre(racine, "jouet-fragile") == []


def test_raison_constante_au_cache_quelle_que_soit_l_exception(tmp_path):
    racine = preparer(tmp_path, cachee=(["alerte", None, None],), modele=FRAGILE)
    verdicts = []
    for auteur, regle in (("ada", "alerte_keyerror.py"), ("bob", "alerte_zerodivision.py")):
        sortie = lancer(racine, REGLES / regle, auteur, "jouet-fragile")
        assert sortie.returncode == 1, sortie.stderr
        verdicts.append(verdict_de(sortie))
    assert verdicts[0]["cache"] == {"admis": False, "motif": "rejet à l'exécution",
                                    "raison": "erreur de la règle"}
    variables = ("empreinte", "auteur", "quand")
    assert [{k: v for k, v in r.items() if k not in variables} for r in verdicts] == [
        {k: v for k, v in verdicts[0].items() if k not in variables}] * 2


# --- écriture, inscription, interruption ----------------------------------------------------------

def _appeler(capsys, racine, regle=REGLES / "toujours_3.py"):
    code = verifier.lancer(racine, "jouet", regle, "ada", "complet")
    return code, capsys.readouterr()


def test_oserror_a_l_ecriture_du_verdict(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)

    def panne(*args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(conclusion, "_creer_verdict", panne)
    code, sortie = _appeler(capsys, racine)
    assert code == 2
    assert sortie.out == "" and "Traceback" not in sortie.err and sortie.err.strip()
    assert lignes_du_registre(racine) == []


def test_echec_d_inscription_ne_laisse_pas_de_verdict_orphelin(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)

    def panne(self, entree, source=None):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(verifier.Registre, "inscrire", panne)
    code, sortie = _appeler(capsys, racine)
    assert code == 2
    assert "Traceback" not in sortie.err
    assert _fichiers_de_verdict(racine) == []


def test_verdict_existant_jamais_ecrase(tmp_path, capsys):
    racine = preparer(tmp_path)
    orphelin = racine / "resultats" / "jouet" / f"{empreinte((REGLES / 'toujours_3.py').read_bytes())}.json"
    orphelin.parent.mkdir(parents=True)
    orphelin.write_text("orphelin", encoding="utf-8")
    code, sortie = _appeler(capsys, racine)
    assert code == 2 and "Traceback" not in sortie.err
    assert orphelin.read_text(encoding="utf-8") == "orphelin"
    assert lignes_du_registre(racine) == []


def test_interruption_code_130_sans_trace(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)

    def interrompre(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(verifier, "rejouer", interrompre)
    code, sortie = _appeler(capsys, racine)
    assert code == 130
    assert sortie.out == "" and "Traceback" not in sortie.err
    assert lignes_du_registre(racine) == []


def test_reference_et_candidat_dans_deux_dossiers_distincts(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)
    dossiers = {}

    def espion(defi, regle, suite, interdits=()):
        dossiers.setdefault(Path(regle).name, set()).add(Path(regle).parent)
        return rejouer(defi, regle, suite, interdits)

    monkeypatch.setattr(verifier, "rejouer", espion)
    code, _ = _appeler(capsys, racine)
    assert code == 0
    assert dossiers[verifier.COPIE_REFERENCE].isdisjoint(dossiers[verifier.COPIE_CANDIDAT])


def test_deux_lancements_simultanes_un_seul_jugement(tmp_path):
    racine = preparer(tmp_path)
    commande = [sys.executable, "-m", "moteur", "verifier", "jouet", str(REGLES / "toujours_3.py"),
                "--auteur", "ada", "--racine", str(racine)]
    processus = [subprocess.Popen(commande, cwd=RACINE_DEPOT, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) for _ in range(2)]
    sorties = [p.communicate(timeout=300) for p in processus]
    statuts = sorted(json.loads(sortie)["statut"] for sortie, _ in sorties)
    assert statuts == ["doublon", "promue"], sorties
    juges = [e for e in lignes_du_registre(racine) if e["statut"] in ("promue", "rejetée")]
    assert len(juges) == 1
    assert len(_fichiers_de_verdict(racine)) == 1


# --- verdict : raisons publiques et masquées ------------------------------------------------------

class _Defi:
    nom = "jouet"
    charte = {"version": "1"}


def test_verdict_erreur_du_simulateur_a_l_etage_public():
    corps = verdict.public(_Defi(), ErreurDeRejeu("scénario d'indice 1 : erreur du simulateur (TypeError)"),
                           None, {"calme-1": {}}, None)
    assert corps["public"] == {**REJET_SIMULATEUR, "bilans": {"reference": {"calme-1": {}}, "candidat": None}}


def test_verdict_raisons_masquees_en_trois_constantes():
    cas = {"délai dépassé : la règle a mis trop de temps à répondre": "délai",
           "la règle a échoué : KeyError": "erreur de la règle",
           "action hors limites": "erreur de la règle",
           "réponse illisible : la règle n'a pas rendu du JSON": "erreur de la règle"}
    for raison, attendu in cas.items():
        corps = verdict.public(_Defi(), _admise(), RejetDeRejeu(3, 2, raison), {}, {})
        assert corps["cache"] == {"admis": False, "motif": "rejet à l'exécution", "raison": attendu}


def test_verdict_public_garde_le_detail():
    corps = verdict.public(_Defi(), RejetDeRejeu(1, 2, "la règle a échoué : KeyError"), None,
                           {"calme-1": {}, "calme-2": {}}, None)
    assert corps["public"]["scenario"] == "calme-2"
    assert corps["public"]["jour"] == 2 and corps["public"]["raison"] == "la règle a échoué : KeyError"


def _admise() -> Decision:
    return Decision(admis=True, objectif_reference=9, objectif_candidat=6, cedes=(), motif="admis")


# --- commande, dans le processus (le reste des tests la lance par sous-processus) -----------------

def test_main_dans_le_processus(tmp_path, capsys):
    racine = preparer(tmp_path)
    code = main(["verifier", "jouet", str(REGLES / "toujours_3.py"), "--auteur", "ada",
                 "--racine", str(racine)])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["statut"] == "promue"


def test_main_auteur_invalide_erreur_d_usage(tmp_path, capsys):
    with pytest.raises(SystemExit) as sortie:
        main(["verifier", "jouet", str(REGLES / "toujours_3.py"), "--auteur", "a b",
              "--racine", str(preparer(tmp_path))])
    assert sortie.value.code == 2
    assert "auteur invalide" in capsys.readouterr().err
