"""« Rejoindre » côté contrôle (`controle.adhesion`) : la demande est lue dans le fichier de l'événement
(jamais par interpolation dans une commande), les participants vivent sur la branche de données, le
commentaire est une phrase fixe."""

import json
from pathlib import Path

import pytest

from controle import adhesion
from controle.rejoindre import LIBELLE_PROJET, R_INCONNU

RACINE_DEPOT = Path(__file__).resolve().parent.parent
PROJETS = RACINE_DEPOT / "projets"
JOUR = "2026-12-04"


def evenement(corps: str | None, login: str = "ada", numero: int = 5) -> dict:
    return {"issue": {"number": numero, "body": corps, "user": {"login": login}}}


def corps(projet: str) -> str:
    return f"### {LIBELLE_PROJET}\n\n{projet}\n"


def test_projets_connus_sont_les_dossiers_avec_projet_json():
    assert set(adhesion.projets_connus(PROJETS)) == {"energie", "eau-2"}


def test_adhesion_ecrit_les_participants_sur_la_branche_de_donnees(tmp_path):
    rendu = adhesion.adherer(evenement(corps("energie")), PROJETS, tmp_path, JOUR)
    assert rendu.numero == 5 and rendu.ajout is True and rendu.projet == "energie"
    contenu = json.loads((tmp_path / "participants" / "energie.json").read_text(encoding="utf-8"))
    comptes = [p["compte"] for p in contenu["participants"]]
    depart = json.loads((PROJETS / "energie" / "projet.json").read_text(encoding="utf-8"))["participants"]
    assert comptes == [p["compte"] for p in depart] + ["ada"]
    assert "`ada`" in rendu.commentaire and "`energie`" in rendu.commentaire


def test_double_adhesion_sans_doublon_ni_ecriture(tmp_path):
    adhesion.adherer(evenement(corps("energie")), PROJETS, tmp_path, JOUR)
    avant = (tmp_path / "participants" / "energie.json").read_bytes()
    rendu = adhesion.adherer(evenement(corps("energie"), login="ADA"), PROJETS, tmp_path, "2026-12-05")
    assert rendu.ajout is False
    assert (tmp_path / "participants" / "energie.json").read_bytes() == avant


@pytest.mark.parametrize("texte", [None, "", corps("inconnu"), corps("energie\n$(rm -rf /)"),
                                   corps("../energie"), corps("energie") * 2])
def test_demande_piegee_refusee_sans_rien_ecrire(tmp_path, texte):
    rendu = adhesion.adherer(evenement(texte), PROJETS, tmp_path, JOUR)
    assert rendu.ajout is False and rendu.projet is None
    assert not (tmp_path / "participants").exists()
    assert "$(" not in rendu.commentaire and "inconnu" not in rendu.commentaire


def test_refus_publie_la_raison_fixe(tmp_path):
    rendu = adhesion.adherer(evenement(corps("inconnu")), PROJETS, tmp_path, JOUR)
    assert rendu.commentaire == R_INCONNU + "\n"


@pytest.mark.parametrize("evt", [{}, {"issue": None}, {"issue": {"number": "5", "body": "", "user": {"login": "a"}}},
                                 {"issue": {"number": 5, "body": 3, "user": {"login": "a"}}},
                                 {"issue": {"number": 5, "body": "", "user": None}}])
def test_evenement_de_forme_inattendue(tmp_path, evt):
    with pytest.raises(ValueError):
        adhesion.adherer(evt, PROJETS, tmp_path, JOUR)


def test_compte_invalide_refuse_sans_ecrire(tmp_path):
    rendu = adhesion.adherer(evenement(corps("energie"), login="-pirate"), PROJETS, tmp_path, JOUR)
    assert rendu.ajout is False
    assert not (tmp_path / "participants").exists()


def test_fichier_de_participants_lien_refuse(tmp_path):
    (tmp_path / "participants").mkdir()
    (tmp_path / "participants" / "energie.json").symlink_to(tmp_path / "ailleurs.json")
    with pytest.raises(ValueError):
        adhesion.adherer(evenement(corps("energie")), PROJETS, tmp_path, JOUR)


# --- tour 1 : participants copiés là où le site les lit --------------------------------------------

def test_participants_ecrits_par_rejoindre_sont_copies_pour_le_site(tmp_path):
    donnees, cible = tmp_path / "donnees", tmp_path / "resultats"
    adhesion.adherer(evenement(corps("energie")), PROJETS, donnees, JOUR)
    assert adhesion.copier_participants(donnees, cible, PROJETS) == ["energie.json"]
    assert ((cible / "participants" / "energie.json").read_bytes()
            == (donnees / "participants" / "energie.json").read_bytes())


def test_sans_participants_rien_a_copier(tmp_path):
    assert adhesion.copier_participants(tmp_path / "donnees", tmp_path / "r", PROJETS) == []
    assert not (tmp_path / "r").exists()


@pytest.mark.parametrize("piege", ["lien", "inconnu", "dossier", "dossier_lien"])
def test_copie_des_participants_refuse_les_pieges(tmp_path, piege):
    source = tmp_path / "donnees" / "participants"
    source.mkdir(parents=True)
    (tmp_path / "ailleurs.json").write_text("{}")
    if piege == "lien":
        (source / "energie.json").symlink_to(tmp_path / "ailleurs.json")
    elif piege == "inconnu":
        (source / "autre.json").write_text("{}")
    elif piege == "dossier":
        (source / "energie.json").mkdir()
    else:
        source.rmdir()
        source.symlink_to(tmp_path)
    with pytest.raises(ValueError):
        adhesion.copier_participants(tmp_path / "donnees", tmp_path / "r", PROJETS)
