"""Contrôle de forme d'une soumission arrivée par pull request.

Fonction pure, sans aucun appel à GitHub. Les raisons de `Refus` sont publiques (commentaire sur la pull
request) : phrases fixes en français, qui ne recopient jamais une valeur fournie par l'auteur de la pull
request. Seul l'identifiant du compte qui soumet, déjà validé par `compte_github`, peut y figurer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from moteur.verifier import nom_de_defi

RACINE = "soumissions"
EXTENSION = ".py"
CHEMIN_MAX = 200

_COMPTE_GITHUB = re.compile(r"[A-Za-z0-9](?:-?[A-Za-z0-9]){0,38}")
_NOM = re.compile(r"[a-z0-9-]{1,40}")

FORME = f"`{RACINE}/<defi>/<compte>/<nom>{EXTENSION}`"
R_LISTE = "La liste des fichiers de la pull request est illisible ; ouvre une nouvelle pull request."
R_UN_FICHIER = ("Une soumission ajoute un seul fichier, et rien d'autre : "
                "ouvre une pull request par soumission.")
R_ELEMENT = "Le fichier de la pull request est décrit de façon illisible ; ouvre une nouvelle pull request."
R_AJOUT = ("Une soumission est l'ajout d'un nouveau fichier : pas de modification, de renommage ni de "
           "suppression. Ajoute ta règle sous un nom neuf.")
R_AUTEUR = "Le compte qui soumet n'a pas la forme d'un identifiant GitHub ; la soumission ne peut être lue."
R_CHEMIN = (f"Le fichier doit être placé en {FORME}, sans `.` ni `..`, en caractères ASCII, "
            "sans sous-dossier.")
R_DEFI = "Le nom du défi dans le chemin n'est pas valide : lettres, chiffres et tirets seulement."
R_NOM = (f"Le nom du fichier doit faire 1 à 40 caractères parmi `a-z`, `0-9` et `-`, "
         f"suivi de `{EXTENSION}`.")


class Refus(Exception):
    """Soumission refusée ; `raison_publique` peut être publiée telle quelle."""

    def __init__(self, raison_publique: str) -> None:
        super().__init__(raison_publique)
        self.raison_publique = raison_publique


@dataclass(frozen=True)
class Soumission:
    defi: str
    compte: str
    nom: str
    chemin: str


def compte_github(texte: str) -> str:
    """Valide un identifiant GitHub : ASCII, lettres, chiffres, tirets simples, 39 caractères au plus,
    sans tiret en tête ni en fin. Toute valeur rendue est aussi acceptée par `moteur.verifier.nom_d_auteur`."""
    if type(texte) is not str or not _COMPTE_GITHUB.fullmatch(texte):
        raise ValueError("compte GitHub invalide : lettres, chiffres et tirets simples, 39 caractères au plus")
    return texte


def analyser(fichiers: list[dict], auteur: str) -> Soumission:
    """Contrôle la forme d'une pull request de soumission et rend la `Soumission` qu'elle porte.

    `fichiers` a la forme rendue par `GET /repos/{o}/{r}/pulls/{n}/files` ; `auteur` est le compte qui
    ouvre la pull request, lu dans l'événement. Toute liste de plus d'un élément est refusée : l'appelant
    peut donc ne lire que la première page (deux éléments suffisent à décider) sans rien laisser passer.

    `Soumission.compte` est `auteur` (casse canonique de GitHub) ; le dossier du chemin peut différer par la
    casse. Ce contrôle ne voit pas le mode du fichier : l'appelant lit la règle comme des octets par l'API et
    doit refuser un lien symbolique (mode 120000) avant de la juger.

    Lève `Refus` pour tout ce qui n'a pas exactement la forme attendue, jamais une autre exception.
    """
    compte = _compte_qui_soumet(auteur)
    chemin = _chemin_ajoute(fichiers)
    defi, dossier, nom = _segments(chemin)
    if dossier.lower() != compte.lower():
        raise Refus(f"Le fichier doit être dans ton dossier : `{RACINE}/<defi>/{compte}/`, "
                    "pas dans celui d'un autre compte.")
    return Soumission(defi=defi, compte=compte, nom=nom, chemin=chemin)


def _compte_qui_soumet(auteur: object) -> str:
    try:
        return compte_github(auteur)  # type: ignore[arg-type]
    except ValueError:
        raise Refus(R_AUTEUR) from None


def _chemin_ajoute(fichiers: object) -> str:
    if type(fichiers) is not list:
        raise Refus(R_LISTE)
    if len(fichiers) != 1:
        raise Refus(R_UN_FICHIER)
    element = fichiers[0]
    if type(element) is not dict:
        raise Refus(R_ELEMENT)
    chemin, statut = element.get("filename"), element.get("status")
    if type(chemin) is not str or type(statut) is not str:
        raise Refus(R_ELEMENT)
    if statut != "added" or "previous_filename" in element:
        raise Refus(R_AJOUT)
    return chemin


def _segments(chemin: str) -> tuple[str, str, str]:
    if len(chemin) > CHEMIN_MAX or not chemin.isascii() or not chemin.isprintable() or "\\" in chemin:
        raise Refus(R_CHEMIN)
    segments = chemin.split("/")
    if len(segments) != 4 or segments[0] != RACINE or any(s in ("", ".", "..") for s in segments):
        raise Refus(R_CHEMIN)
    _, defi, dossier, fichier = segments
    try:
        nom_de_defi(defi)
    except ValueError:
        raise Refus(R_DEFI) from None
    if not _COMPTE_GITHUB.fullmatch(dossier):
        raise Refus(R_CHEMIN)
    if not fichier.endswith(EXTENSION) or not _NOM.fullmatch(fichier[: -len(EXTENSION)]):
        raise Refus(R_NOM)
    return defi, dossier, fichier[: -len(EXTENSION)]
