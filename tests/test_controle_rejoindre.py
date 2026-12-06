"""« Rejoindre un projet » : lecture du corps de la demande et ajout du participant (fonctions pures).

Le formulaire `.github/ISSUE_TEMPLATE/rejoindre.yml` est lu ici par un petit lecteur ciblé (la bibliothèque
standard n'a pas de lecteur YAML) : il ne sait lire que la forme simple de ce fichier, et le test échoue si
cette forme change.
"""

import copy
import json
import re
from pathlib import Path

import pytest

from controle.rejoindre import (
    CORPS_MAX,
    LIBELLE_PROJET,
    ROLE_PARTICIPANT,
    ajouter,
    lire_projet,
)
from controle.soumission import Refus

RACINE = Path(__file__).resolve().parent.parent
FORMULAIRE = RACINE / ".github" / "ISSUE_TEMPLATE" / "rejoindre.yml"
CONFIG = RACINE / ".github" / "ISSUE_TEMPLATE" / "config.yml"
EXEMPLE = RACINE / "tests" / "donnees" / "rejoindre-projet.json"
PROJETS = ["energie", "eau-2"]
TITRE = f"### {LIBELLE_PROJET}"


def corps(valeur: str, avant: str = "", apres: str = "") -> str:
    """Corps tel que GitHub le rend pour un formulaire : titre, ligne vide, valeur."""
    return f"{avant}{TITRE}\n\n{valeur}{apres}"


def refus(texte, projets=PROJETS) -> str:
    with pytest.raises(Refus) as info:
        lire_projet(texte, projets)
    return info.value.raison_publique


def projet() -> dict:
    """Copie fixe d'un projet.json (forme de projets/energie/projet.json au 4/12)."""
    return {
        "slug": "energie",
        "ordre": 1,
        "type": "mesurable",
        "titre": {"fr": "Énergie", "en": "Energy"},
        "probleme": {"fr": "Enjeu.", "en": "Stake."},
        "resume": {"fr": "Résumé.", "en": "Summary."},
        "defi": "energie",
        "en_suspens": None,
        "participants": [
            {"compte": "tom06700", "role": {"fr": "porteur du projet", "en": "project lead"},
             "arrivee": "2026-12-04"},
        ],
    }


# --- lire_projet : cas valides ---------------------------------------------

def test_corps_du_formulaire_lu():
    assert lire_projet(corps("energie"), PROJETS) == "energie"
    assert lire_projet(corps("eau-2"), PROJETS) == "eau-2"


def test_fins_de_ligne_windows_et_espaces_de_bord():
    assert lire_projet(f"{TITRE}\r\n\r\n  eau-2  \r\n", PROJETS) == "eau-2"


def test_autres_sections_ignorees():
    texte = corps("energie", avant="### Autre\n\nbonjour\n\n", apres="\n\n### Encore\n\nx\n")
    assert lire_projet(texte, PROJETS) == "energie"


# --- lire_projet : refus (Review Focus 4) ----------------------------------

@pytest.mark.parametrize("valeur", [
    "inconnu", "Energie", "ENERGIE", "énergie", "energie/../eau-2", "../energie", "energie;rm -rf /",
    "$(id)", "`id`", "energie && echo x", "_No response_", "energie​", "eau-2\x00",
])
def test_valeur_hors_liste_refusee(valeur):
    raison = refus(corps(valeur))
    assert valeur.strip() not in raison or valeur.strip() == ""


def test_texte_multi_ligne_refuse():
    refus(corps("energie\nrm -rf /"))
    refus(corps("energie\n\nautre ligne"))
    refus(corps("energie\r\n$(curl x)"))


def test_valeur_vide_refusee():
    refus(corps(""))
    refus(corps("   \n\n  "))
    refus(corps("", apres="\n### Autre\n\nenergie\n"))


def test_section_absente_refusee():
    refus("")
    refus("energie")
    refus("### Projet\n\nenergie")
    refus(f"## {LIBELLE_PROJET}\n\nenergie")
    refus(f"#### {LIBELLE_PROJET}\n\nenergie")


def test_section_en_double_refusee():
    refus(corps("energie", apres=f"\n\n{TITRE}\n\nenergie\n"))
    refus(corps("energie", apres=f"\n\n{TITRE}\n\neau-2\n"))


@pytest.mark.parametrize("texte", [None, 3, b"### x", ["energie"], {"projet": "energie"}])
def test_corps_qui_n_est_pas_une_chaine_refuse(texte):
    refus(texte)


def test_corps_trop_long_refuse():
    refus(corps("energie", apres="\n" + " " * CORPS_MAX))


def test_raison_publique_ne_recopie_jamais_le_corps():
    secret = "valeur-piegee-xyz"
    textes = [corps(secret), corps("energie", apres=f"\n{secret}"), secret,
              corps(secret, apres=f"\n\n{TITRE}\n\n{secret}")]
    for texte in textes:
        assert secret not in refus(texte)


def test_liste_de_projets_vide_refuse_tout():
    refus(corps("energie"), projets=[])


def test_liste_de_projets_mal_formee_est_une_erreur_de_programmation():
    with pytest.raises(ValueError):
        lire_projet(corps("energie"), "energie")
    with pytest.raises(ValueError):
        lire_projet(corps("energie"), [1])


# --- ajouter ---------------------------------------------------------------

def test_participant_ajoute_en_fin_de_liste():
    resultat = ajouter(projet(), "Ada-Lovelace", "2026-12-05")
    assert resultat["participants"][0] == projet()["participants"][0]
    assert resultat["participants"][1] == {
        "compte": "Ada-Lovelace", "role": ROLE_PARTICIPANT, "arrivee": "2026-12-05"}
    assert {k: v for k, v in resultat.items() if k != "participants"} == {
        k: v for k, v in projet().items() if k != "participants"}


def test_role_participant():
    assert ROLE_PARTICIPANT == {"fr": "participant", "en": "participant"}


def test_entree_non_mutee_et_copie_profonde():
    entree = projet()
    avant = copy.deepcopy(entree)
    resultat = ajouter(entree, "ada", "2026-12-05")
    assert entree == avant
    resultat["participants"][0]["role"]["fr"] = "modifié"
    resultat["participants"][1]["role"]["fr"] = "modifié"
    assert entree == avant
    assert ROLE_PARTICIPANT == {"fr": "participant", "en": "participant"}


def test_double_adhesion_sans_doublon():
    une = ajouter(projet(), "ada", "2026-12-05")
    deux = ajouter(une, "ada", "2026-12-09")
    assert deux == une
    assert [p["compte"] for p in deux["participants"]] == ["tom06700", "ada"]


def test_casse_du_compte_ignoree_et_role_et_date_conserves():
    une = ajouter(projet(), "Ada", "2026-12-05")
    assert ajouter(une, "ADA", "2026-12-09") == une
    porteur = ajouter(projet(), "TOM06700", "2026-12-09")
    assert porteur == projet()


def test_idempotent_rend_quand_meme_une_copie():
    entree = projet()
    resultat = ajouter(entree, "tom06700", "2026-12-09")
    assert resultat == entree and resultat is not entree
    assert resultat["participants"] is not entree["participants"]


def test_ordre_des_participants_existants_inchange():
    entree = projet()
    entree["participants"].append({"compte": "zed", "role": ROLE_PARTICIPANT, "arrivee": "2026-12-04"})
    entree["participants"].append({"compte": "bob", "role": ROLE_PARTICIPANT, "arrivee": "2026-12-04"})
    resultat = ajouter(entree, "ada", "2026-12-05")
    assert [p["compte"] for p in resultat["participants"]] == ["tom06700", "zed", "bob", "ada"]


@pytest.mark.parametrize("compte", ["", "-ada", "ada-", "a--b", "a" * 40, "ada lovelace", "adà", None, 3,
                                    "ada\n", "../x"])
def test_compte_invalide_refuse(compte):
    entree = projet()
    with pytest.raises(Refus) as info:
        ajouter(entree, compte, "2026-12-05")
    if isinstance(compte, str) and compte:
        assert compte not in info.value.raison_publique
    assert entree == projet()


@pytest.mark.parametrize("jour", ["2026-02-30", "2026-13-01", "26-12-05", "2026-12-5", "2026-12-05T00:00",
                                  " 2026-12-05", "２０２６-12-05", "", None, 20261205])
def test_jour_invalide(jour):
    with pytest.raises(ValueError):
        ajouter(projet(), "ada", jour)


@pytest.mark.parametrize("mauvais", [None, [], "x", {"slug": "energie"}, {"participants": "x"},
                                     {"participants": [{"role": {}}]}, {"participants": [{"compte": 3}]},
                                     {"participants": ["ada"]}])
def test_projet_mal_forme(mauvais):
    with pytest.raises(ValueError):
        ajouter(mauvais, "ada", "2026-12-05")


# --- fichier d'exemple partagé avec le test JavaScript ----------------------

def test_fichier_d_exemple_est_ce_que_produit_ajouter():
    """`tests/donnees/rejoindre-projet.json` est validé par `web/tests/rejoindre.test.mjs` contre le
    schéma du site (`web/lib/projets/valider.mjs`). S'il diverge, le régénérer avec la même entrée."""
    attendu = ajouter(projet(), "Ada-Lovelace", "2026-12-05")
    assert json.loads(EXEMPLE.read_text(encoding="utf-8")) == attendu


def test_ajout_sur_les_vrais_projets_garde_la_forme_des_participants():
    for fichier in sorted((RACINE / "projets").glob("*/projet.json")):
        reel = json.loads(fichier.read_text(encoding="utf-8"))
        resultat = ajouter(reel, "Ada-Lovelace", "2026-12-05")
        nouveau = resultat["participants"][-1]
        assert set(nouveau) == set(reel["participants"][0])
        assert set(nouveau["role"]) == set(reel["participants"][0]["role"])


# --- formulaire et configuration -------------------------------------------

def _bloc_liste_deroulante(lignes: list[str]) -> list[str]:
    """Lignes de l'unique élément `- type: dropdown` du formulaire (lecteur ciblé, pas un lecteur YAML)."""
    debuts = [i for i, l in enumerate(lignes) if re.fullmatch(r"  - type: \w+", l)]
    listes = [i for i in debuts if lignes[i] == "  - type: dropdown"]
    assert len(listes) == 1, "le formulaire doit avoir exactement une liste déroulante"
    suivants = [i for i in debuts if i > listes[0]]
    return lignes[listes[0]: suivants[0] if suivants else len(lignes)]


def _formulaire() -> tuple[str, list[str], list[str]]:
    lignes = FORMULAIRE.read_text(encoding="utf-8").splitlines()
    bloc = _bloc_liste_deroulante(lignes)
    libelles = [m.group(1) for l in bloc if (m := re.fullmatch(r"      label: (.+)", l))]
    assert len(libelles) == 1
    i = bloc.index("      options:")
    options = []
    for ligne in bloc[i + 1:]:
        m = re.fullmatch(r"        - (\S+)", ligne)
        if not m:
            break
        options.append(m.group(1))
    return libelles[0], options, lignes


def test_libelle_du_formulaire_est_celui_de_la_constante():
    libelle, _, _ = _formulaire()
    assert libelle == LIBELLE_PROJET


def test_options_du_formulaire_sont_les_projets_reels():
    _, options, _ = _formulaire()
    reels = sorted(p.parent.name for p in (RACINE / "projets").glob("*/projet.json"))
    assert reels, "aucun projet trouvé"
    assert sorted(options) == reels
    assert len(options) == len(set(options))


def test_liste_deroulante_obligatoire_et_simple():
    _, _, lignes = _formulaire()
    bloc = _bloc_liste_deroulante(lignes)
    assert "      required: true" in bloc
    assert not any(re.match(r"\s+multiple: true", l) for l in bloc)
    assert not any(re.match(r"\s+default:", l) for l in bloc)


def test_formulaire_en_francais_et_annonce_le_compte_public():
    texte = FORMULAIRE.read_text(encoding="utf-8")
    assert re.search(r"^name: \S", texte, re.M)
    assert re.search(r"^description: \S", texte, re.M)
    assert re.search(r"^title: \S", texte, re.M)
    assert "compte GitHub" in texte and "publiquement" in texte
    assert "http" not in texte


def test_demandes_libres_desactivees():
    texte = CONFIG.read_text(encoding="utf-8")
    assert re.search(r"^blank_issues_enabled: false$", texte, re.M)
    assert "contact_links" not in texte and "http" not in texte
