"""Vérifications d'avant jugement (`controle.juge`), borne de durée (`controle.duree`) et fichiers d'échange
(`controle.fichiers`) : quota et doublon lus au registre, graines écrites seulement en dernier et en 0600,
valeurs transmises aux étapes suivantes du contrôle sans injection possible."""

import json
import math
import stat
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from controle import duree, fichiers, juge
from moteur import forme
from moteur.__main__ import DUREE_MAX, MARGE_BUDGET, _ErreurDArguments, analyser
from moteur.registre import Registre

RACINE_DEPOT = Path(__file__).resolve().parent.parent
REGLE = b"def decider(etat):\n    return 1\n"
JOUR = date(2026, 12, 4)


def inscrire(dossier: Path, defi: str, auteur: str, empreinte: str, statut: str = "rejetée",
             quand: str = "2026-12-04T10:00:00+00:00") -> None:
    registre = Registre(dossier / "resultats" / defi / "registre.jsonl")
    entree = {"quand": quand, "auteur": auteur, "empreinte": empreinte, "parent": "0" * 64,
              "statut": statut, "version_charte": "1"}
    registre.inscrire(entree)


# --- empreinte et registre -------------------------------------------------------------------------

def test_empreinte_est_celle_du_moteur():
    assert juge.empreinte_de_regle(REGLE) == forme.empreinte(REGLE)
    assert juge.empreinte_de_regle(REGLE + b"\n# commentaire\n") == forme.empreinte(REGLE)
    illisible = b"def (:\n"
    assert len(juge.empreinte_de_regle(illisible)) == 64


def test_etat_du_registre_libre_sans_registre(tmp_path):
    assert juge.etat_du_registre(tmp_path / "resultats", "energie", "ada", "1" * 64, JOUR) == "libre"


def test_quota_compte_les_jugements_du_jour_de_ce_compte(tmp_path):
    for i in range(2):
        inscrire(tmp_path, "energie", "ada", str(i) * 64)
    inscrire(tmp_path, "energie", "bob", "7" * 64)
    inscrire(tmp_path, "energie", "ada", "8" * 64, quand="2026-12-03T23:59:59+00:00")
    inscrire(tmp_path, "energie", "ada", "9" * 64, statut="forme")
    resultats = tmp_path / "resultats"
    assert juge.etat_du_registre(resultats, "energie", "ada", "a" * 64, JOUR) == "libre"
    inscrire(tmp_path, "energie", "ada", "2" * 64)
    assert juge.etat_du_registre(resultats, "energie", "ada", "a" * 64, JOUR) == "quota"
    assert juge.etat_du_registre(resultats, "eau-2", "ada", "a" * 64, JOUR) == "libre"


def test_doublon_par_empreinte_quel_que_soit_le_compte(tmp_path):
    inscrire(tmp_path, "energie", "bob", "3" * 64)
    assert juge.etat_du_registre(tmp_path / "resultats", "energie", "ada", "3" * 64, JOUR) == "doublon"


# --- copie des résultats -------------------------------------------------------------------------

def test_copier_resultats_du_seul_defi(tmp_path):
    donnees, racine = tmp_path / "donnees", tmp_path / "racine"
    inscrire(donnees, "energie", "ada", "1" * 64)
    inscrire(donnees, "eau-2", "ada", "2" * 64)
    racine.mkdir()
    juge.copier_resultats(donnees, racine, "energie")
    assert (racine / "resultats" / "energie" / "registre.jsonl").is_file()
    assert not (racine / "resultats" / "eau-2").exists()


def test_copier_resultats_sans_registre_ne_cree_rien(tmp_path):
    (tmp_path / "racine").mkdir()
    juge.copier_resultats(tmp_path / "donnees", tmp_path / "racine", "energie")
    assert not (tmp_path / "racine" / "resultats").exists()


def test_copier_resultats_refuse_un_lien(tmp_path):
    donnees, racine = tmp_path / "donnees", tmp_path / "racine"
    inscrire(donnees, "energie", "ada", "1" * 64)
    (donnees / "resultats" / "energie" / "lien").symlink_to("/etc/passwd")
    racine.mkdir()
    with pytest.raises(ValueError):
        juge.copier_resultats(donnees, racine, "energie")


# --- graines -------------------------------------------------------------------------------------

def test_nom_de_la_variable_des_graines():
    assert juge.variable_des_graines("energie") == "GRAINES_ENERGIE"
    assert juge.variable_des_graines("eau-2") == "GRAINES_EAU_2"


def graines(cachee=8, reserve=8) -> str:
    return json.dumps({"cachee": list(range(cachee)), "reserve": list(range(100, 100 + reserve))})


def test_graines_ecrites_en_0600_dans_un_dossier_0700(tmp_path):
    chemin = juge.ecrire_graines(tmp_path, "energie", graines())
    assert chemin == tmp_path / "prive" / "energie" / "graines.json"
    assert stat.S_IMODE(chemin.stat().st_mode) == 0o600
    assert stat.S_IMODE(chemin.parent.stat().st_mode) == 0o700
    assert json.loads(chemin.read_text()) == json.loads(graines())


def test_graines_jamais_ecrasees_ni_ecrites_par_un_lien(tmp_path):
    juge.ecrire_graines(tmp_path, "energie", graines())
    with pytest.raises(ValueError):
        juge.ecrire_graines(tmp_path, "energie", graines())
    autre = tmp_path / "autre"
    (autre / "prive" / "energie").mkdir(parents=True)
    (autre / "prive" / "energie" / "graines.json").symlink_to(tmp_path / "cible")
    with pytest.raises(ValueError):
        juge.ecrire_graines(autre, "energie", graines())
    assert not (tmp_path / "cible").exists()


@pytest.mark.parametrize("texte", [
    "", "pas du json", "[]", '{"cachee": [1]}', '{"cachee": [1], "reserve": [2], "autre": 3}',
    '{"cachee": 1, "reserve": [2]}', '{"cachee": [], "reserve": [2]}', graines(cachee=duree.CACHES_MAX + 1),
    graines(reserve=duree.RESERVE_MAX + 1), '{"cachee": [NaN], "reserve": [2]}',
])
def test_graines_mal_formees_refusees_sans_citer_leur_valeur(tmp_path, texte):
    with pytest.raises(ValueError) as erreur:
        juge.ecrire_graines(tmp_path, "energie", texte)
    assert "pas du json" not in str(erreur.value) and "NaN" not in str(erreur.value)
    assert not (tmp_path / "prive" / "energie" / "graines.json").exists()


# --- règle ---------------------------------------------------------------------------------------

def test_regle_ecrite_une_seule_fois(tmp_path):
    chemin = tmp_path / "regle.py"
    juge.ecrire_regle(chemin, REGLE)
    assert chemin.read_bytes() == REGLE
    with pytest.raises(ValueError):
        juge.ecrire_regle(chemin, REGLE)


def test_taille_max_de_la_regle_est_celle_du_moteur():
    assert juge.TAILLE_REGLE_MAX == forme.TAILLE_MAX


# --- durée ---------------------------------------------------------------------------------------

def test_duree_du_jugement_est_deux_budgets_plus_marge():
    assert duree.DUREE_JUGEMENT == 2 * duree.BUDGET_JUGEMENT + MARGE_BUDGET <= DUREE_MAX
    assert (duree.BUDGET_JUGEMENT, duree.DUREE_JUGEMENT) == (600, 1500)
    assert minutes_de_la_tache_attendues() == duree.minutes_de_la_tache() == 40


def minutes_de_la_tache_attendues() -> int:
    return math.ceil((duree.DUREE_JUGEMENT + duree.MARGE_TACHE) / 60)


def test_le_moteur_accepte_la_duree_du_jugement_avec_son_budget():
    """La paire passée par la tâche est acceptée ; une seconde de moins est refusée."""
    commande = ["verifier", "energie", "r.py", "--auteur", "ada", "--sortie", "v.json", "--silence",
                "--budget", str(duree.BUDGET_JUGEMENT)]
    args = analyser([*commande, "--duree-min", str(duree.DUREE_JUGEMENT)])
    assert (args.budget, args.duree_min) == (duree.BUDGET_JUGEMENT, duree.DUREE_JUGEMENT)
    with pytest.raises(_ErreurDArguments):
        analyser([*commande, "--duree-min", str(duree.DUREE_JUGEMENT - 1)])


def test_scenarios_publics_des_defis_sous_la_borne():
    from moteur.defi import charger
    for dossier in sorted((RACINE_DEPOT / "defis").iterdir()):
        if (dossier / "charte.json").is_file():
            assert len(charger(dossier).scenarios.publics()) <= duree.PUBLICS_MAX, dossier.name


# --- fichiers d'échange --------------------------------------------------------------------------

def test_lire_json_strict_et_borne(tmp_path):
    chemin = tmp_path / "r.json"
    chemin.write_text('{"a": [1, 2]}')
    assert fichiers.lire_json(chemin, 100) == {"a": [1, 2]}
    for texte in ('{"a": 1, "a": 2}', '{"a": NaN}', "{", '{"a": "' + "x" * 200 + '"}'):
        chemin.write_text(texte)
        with pytest.raises(ValueError):
            fichiers.lire_json(chemin, 100)
    lien = tmp_path / "lien.json"
    lien.symlink_to(chemin)
    with pytest.raises(ValueError):
        fichiers.lire_json(lien, 1000)


def test_sorties_ajoutees_au_fichier_d_environnement(tmp_path):
    cible = tmp_path / "env"
    cible.write_text("AVANT=1\n")
    fichiers.ecrire_sorties(cible, {"NUMERO": "7", "CIRCUIT": "oui", "DEFI": "eau-2"})
    assert cible.read_text() == "AVANT=1\nNUMERO=7\nCIRCUIT=oui\nDEFI=eau-2\n"


@pytest.mark.parametrize("valeurs", [
    {"NUMERO": "7\nLD_PRELOAD=/tmp/x"}, {"NUMERO": "7\rX=1"}, {"numero": "7"}, {"GITHUB_PATH": "x"},
    {"NUMERO": "a b"}, {"NUMERO": "$(id)"}, {"NUMERO": "x" * 201}, {"NUMERO": 7}, {"BASH_ENV": "x"},
])
def test_sorties_refusent_toute_valeur_qui_injecterait(tmp_path, valeurs):
    cible = tmp_path / "env"
    with pytest.raises(ValueError):
        fichiers.ecrire_sorties(cible, valeurs)
    assert not cible.exists() or cible.read_text() == ""


def test_ecrire_json_exclusif(tmp_path):
    chemin = tmp_path / "x.json"
    fichiers.ecrire_json(chemin, {"a": "é"})
    assert json.loads(chemin.read_text(encoding="utf-8")) == {"a": "é"}
    with pytest.raises(ValueError):
        fichiers.ecrire_json(chemin, {})


def test_jour_utc_du_moteur():
    instant = datetime(2026, 12, 4, 23, 30, tzinfo=timezone.utc)
    assert juge.jour_utc(instant) == date(2026, 12, 4)


# --- tour 1 : défi exact et ouvert ----------------------------------------------------------------

def defis(tmp_path, ouvert=True, signee="proprietaire") -> Path:
    dossier = tmp_path / "defis"
    (dossier / "energie").mkdir(parents=True)
    charte = {"ouvert": ouvert, "signee_par": signee}
    (dossier / "energie" / "charte.json").write_text(json.dumps(charte), encoding="utf-8")
    return dossier


def test_defi_ouvert_exact(tmp_path):
    juge.exiger_defi_ouvert(defis(tmp_path), "energie")


@pytest.mark.parametrize("nom", ["Energie", "ENERGIE", "energie ", "eau-2", "", ".", ".."])
def test_defi_au_nom_inexact_refuse(tmp_path, nom):
    from controle.api import HorsCircuit
    with pytest.raises(HorsCircuit):
        juge.exiger_defi_ouvert(defis(tmp_path), nom)


@pytest.mark.parametrize("ouvert,signee", [(False, "proprietaire"), (True, None), (True, ""), ("oui", "proprietaire")])
def test_defi_ferme_refuse(tmp_path, ouvert, signee):
    from controle.api import HorsCircuit
    with pytest.raises(HorsCircuit):
        juge.exiger_defi_ouvert(defis(tmp_path, ouvert, signee), "energie")


def test_defi_lien_ou_charte_illisible_refuse(tmp_path):
    from controle.api import HorsCircuit
    dossier = defis(tmp_path)
    (dossier / "lien").symlink_to(dossier / "energie")
    with pytest.raises(HorsCircuit):
        juge.exiger_defi_ouvert(dossier, "lien")
    (dossier / "energie" / "charte.json").write_text("{", encoding="utf-8")
    with pytest.raises(HorsCircuit):
        juge.exiger_defi_ouvert(dossier, "energie")


def test_les_defis_du_depot_sont_fermes_aujourd_hui():
    from controle.api import HorsCircuit
    for nom in ("energie", "eau-2"):
        with pytest.raises(HorsCircuit):
            juge.exiger_defi_ouvert(RACINE_DEPOT / "defis", nom)
