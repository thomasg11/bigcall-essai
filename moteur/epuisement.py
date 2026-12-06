"""Défi épuisé : la référence a atteint le plancher de l'objectif sur une suite masquée.

L'objectif se juge sur le pire épisode, en amélioration stricte aux étages caché et de réserve. Quand le
pire épisode de la référence vaut le plancher (0 pour un objectif à réduire) sur l'une de ces suites, plus
aucune règle ne peut être promue. Le plancher 0 vaut pour toute mesure entière positive ou nulle, compte de
jours ou quantité ; en zone « * » sur une mesure par zone, il faut que la somme des zones soit nulle dans
chaque scénario de la suite. `verifier` le constate avant de juger le candidat et refuse en code 2,
sans rien inscrire : ce constat ne dépend que de la référence et des suites, jamais du candidat.

Le marqueur `resultats/<defi>/epuise.json` le fait savoir à la page, qui ne rejoue rien. Il ne contient que
la référence (son empreinte, ou « témoin ») et la version de la charte pour lesquelles le constat vaut : ni
laquelle des deux suites, ni aucun chiffre. `verifier` l'écrit quand il constate l'épuisement avant un
jugement, et au mieux à une promotion qui met la nouvelle référence au plancher (un échec d'écriture y est
ignoré : le constat suivant le reposera). Il ne le retire qu'à la vérification complète suivante qui ne
constate plus l'épuisement. La page l'ignore s'il ne nomme plus la référence et la version de charte
courantes ; mais des graines renouvelées sans changement de version laissent la page afficher « épuisé » à
tort jusqu'à la prochaine soumission.
"""

import json
import os
import tempfile
from pathlib import Path

from moteur.admission import valeur_objectif

MARQUEUR = "epuise.json"
CLES_MARQUEUR = {"reference", "version_charte"}
PLANCHERS = {"moins": 0}  # sens de l'objectif → plancher
MESSAGE = ("défi épuisé : la référence a atteint le plancher de l'objectif ; plus aucune règle ne peut être "
           "promue. La suite est une décision humaine, par une nouvelle version de la charte. Rien n'a été "
           "inscrit ; l'essai n'est pas compté.")


class MarqueurIllisible(Exception):
    """Le marqueur d'épuisement existe mais ne se lit pas."""


def au_plancher(charte: dict, bilans: list[dict]) -> bool:
    """Vrai si, dans l'un des bilans, le pire épisode de l'objectif vaut le plancher de son sens."""
    objectif = charte["objectif"]
    plancher = PLANCHERS.get(objectif.get("sens"))
    if plancher is None or objectif.get("agregat") != "pire_episode":
        return False
    mesure, zone = objectif["mesure"], objectif["zone"]
    return any(bilan and max(valeur_objectif(scenario[mesure], zone) for scenario in bilan.values())
               <= plancher for bilan in bilans)


def marquer(dossier: Path, reference: str, version_charte: str) -> None:
    """Écrit le marqueur, atomiquement."""
    dossier.mkdir(parents=True, exist_ok=True)
    contenu = json.dumps({"reference": reference, "version_charte": version_charte}, ensure_ascii=False)
    descripteur, temporaire = tempfile.mkstemp(dir=dossier, prefix=f".{MARQUEUR}.")
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8") as flux:
            flux.write(contenu + "\n")
        os.replace(temporaire, dossier / MARQUEUR)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def retirer(dossier: Path) -> None:
    (dossier / MARQUEUR).unlink(missing_ok=True)


def lire(dossier: Path) -> dict | None:
    """Le marqueur, ou None s'il n'existe pas ; `MarqueurIllisible` s'il ne se lit pas."""
    fichier = dossier / MARQUEUR
    if not fichier.exists():
        return None
    try:
        contenu = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise MarqueurIllisible(f"marqueur de défi épuisé illisible : {MARQUEUR}") from None
    if not isinstance(contenu, dict) or set(contenu) != CLES_MARQUEUR \
            or not all(isinstance(v, str) for v in contenu.values()):
        raise MarqueurIllisible(f"marqueur de défi épuisé illisible : {MARQUEUR}")
    return contenu


def vaut_pour(marqueur: dict | None, reference: str, version_charte: str) -> bool:
    return marqueur == {"reference": reference, "version_charte": version_charte}
