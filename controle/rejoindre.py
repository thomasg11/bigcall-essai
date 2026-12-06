"""« Rejoindre un projet » : lecture d'une demande ouverte par formulaire et ajout du participant.

Fonctions pures, sans aucun appel à GitHub. Le formulaire `.github/ISSUE_TEMPLATE/rejoindre.yml` rend sa
réponse dans le corps de la demande, en Markdown : un titre `### <libellé>`, une ligne vide, la valeur. Ce
corps est du texte libre (modifiable après coup, et une demande peut être créée sans le formulaire) : il est
lu strictement et comparé à la liste des projets. Les raisons de `Refus` sont publiques : phrases fixes en
français, qui ne recopient jamais le texte du corps.

Les arrivées ne s'inscrivent pas dans un journal : le site les lit dans les participants du projet
(`web/lib/projets/valider.mjs`). `ajouter` suffit donc.
"""

from __future__ import annotations

import copy
import re
from datetime import date

from controle.soumission import Refus, compte_github

# Libellé du champ du formulaire ; le test vérifie qu'il est celui de `rejoindre.yml`.
LIBELLE_PROJET = "Projet à rejoindre"
CORPS_MAX = 2000
ROLE_PARTICIPANT = {"fr": "participant", "en": "participant"}
SANS_REPONSE = "_No response_"

_TITRE = f"### {LIBELLE_PROJET}"
_JOUR = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

R_CORPS = "La demande est illisible ; ouvre une nouvelle demande avec le formulaire « Rejoindre un projet »."
R_LONG = "La demande est trop longue ; ouvre une nouvelle demande avec le formulaire « Rejoindre un projet »."
R_SECTION = (f"La demande doit contenir une seule fois la réponse « {LIBELLE_PROJET} » du formulaire ; "
             "ouvre une nouvelle demande avec le formulaire « Rejoindre un projet ».")
R_VIDE = "Choisis un projet dans la liste du formulaire « Rejoindre un projet »."
R_VALEUR = ("La réponse doit être un seul nom de projet, choisi dans la liste du formulaire ; "
            "ouvre une nouvelle demande avec le formulaire « Rejoindre un projet ».")
R_INCONNU = "Ce projet n'existe pas ; choisis-en un dans la liste du formulaire « Rejoindre un projet »."
R_COMPTE = "Le compte qui demande n'a pas la forme d'un identifiant GitHub ; la demande ne peut être lue."


def lire_projet(corps: str, projets: list[str]) -> str:
    """Rend le projet choisi dans le corps de la demande, s'il figure exactement dans `projets`.

    Exige une seule section `### <LIBELLE_PROJET>`, dont le contenu (jusqu'au titre `### ` suivant) est une
    seule ligne non vide, égale à un élément de `projets` après retrait des espaces de bord. Lève `Refus`
    pour tout le reste ; `ValueError` si `projets` n'est pas une liste de chaînes (erreur de l'appelant).
    """
    connus = _projets(projets)
    lignes = _lignes(corps)
    valeur = _valeur_de_la_section(lignes)
    if valeur not in connus:
        raise Refus(R_INCONNU)
    return valeur


def ajouter(projet_json: dict, compte: str, jour: str) -> dict:
    """Rend une copie profonde de `projet_json` où `compte` figure parmi les participants.

    Le nouveau participant est ajouté en fin de liste, rôle `ROLE_PARTICIPANT`, arrivée `jour`
    (`AAAA-MM-JJ`). Si le compte y figure déjà, sans tenir compte de la casse (porteur compris), la copie
    est rendue inchangée : rôle et date d'arrivée sont gardés. L'entrée n'est jamais modifiée.

    Lève `Refus` si `compte` n'est pas un identifiant GitHub ; `ValueError` si `jour` n'est pas une date
    réelle `AAAA-MM-JJ` ou si `projet_json` n'a pas une liste de participants lisible.
    """
    nouveau = _compte(compte)
    jour = _jour(jour)
    presents = _comptes_presents(projet_json)
    copie = copy.deepcopy(projet_json)
    if nouveau.lower() in presents:
        return copie
    participant = {"compte": nouveau, "role": dict(ROLE_PARTICIPANT), "arrivee": jour}
    return {**copie, "participants": [*copie["participants"], participant]}


# --- lecture du corps --------------------------------------------------------------------------------

def _projets(projets: object) -> frozenset[str]:
    if type(projets) is not list or any(type(p) is not str for p in projets):
        raise ValueError("projets : liste de noms de projets attendue")
    return frozenset(projets)


def _lignes(corps: object) -> list[str]:
    if type(corps) is not str:
        raise Refus(R_CORPS)
    if len(corps) > CORPS_MAX:
        raise Refus(R_LONG)
    return corps.splitlines()


def _valeur_de_la_section(lignes: list[str]) -> str:
    titres = [i for i, ligne in enumerate(lignes) if ligne.strip() == _TITRE]
    if len(titres) != 1:
        raise Refus(R_SECTION)
    contenu = []
    for ligne in lignes[titres[0] + 1:]:
        if ligne.lstrip().startswith("### "):
            break
        if ligne.strip():
            contenu.append(ligne.strip())
    if not contenu or contenu == [SANS_REPONSE]:
        raise Refus(R_VIDE)
    if len(contenu) != 1:
        raise Refus(R_VALEUR)
    return contenu[0]


# --- ajout ------------------------------------------------------------------------------------------

def _compte(compte: object) -> str:
    try:
        return compte_github(compte)  # type: ignore[arg-type]
    except ValueError:
        raise Refus(R_COMPTE) from None


def _jour(jour: object) -> str:
    if type(jour) is not str or not _JOUR.fullmatch(jour):
        raise ValueError("jour : date AAAA-MM-JJ attendue")
    try:
        date.fromisoformat(jour)
    except ValueError:
        raise ValueError("jour : date réelle attendue") from None
    return jour


def _comptes_presents(projet_json: object) -> frozenset[str]:
    if type(projet_json) is not dict or type(projet_json.get("participants")) is not list:
        raise ValueError("projet : liste « participants » attendue")
    participants = projet_json["participants"]
    if any(type(p) is not dict or type(p.get("compte")) is not str for p in participants):
        raise ValueError("projet : chaque participant doit avoir un « compte » texte")
    return frozenset(p["compte"].lower() for p in participants)
