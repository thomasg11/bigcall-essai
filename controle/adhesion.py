"""Contrôle « Rejoindre » : de l'événement GitHub (fichier `$GITHUB_EVENT_PATH`) à la liste des participants.

La demande est lue dans le fichier de l'événement, jamais interpolée dans une commande. Le projet est
validé par `controle.rejoindre.lire_projet` contre les dossiers de `projets/` (ceux qui ont un
`projet.json`). Les participants ne sont pas écrits dans `projets/` de la branche principale (protégée,
relecture humaine) mais sur la branche de données `registre`, dans `participants/<projet>.json`
(`{"participants": [...]}`), partant de la liste de `projets/<projet>/projet.json` au premier ajout. Le
contrôle `site` copie cette liste pour le site (`copier_participants`, commande `participants`).
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from controle.fichiers import creer, lire_json, lire_octets
from controle.rejoindre import ajouter, lire_projet
from controle.soumission import Refus

DOSSIER = "participants"
TAILLE_MAX = 1024 * 1024


@dataclass(frozen=True)
class Adhesion:
    numero: int
    ajout: bool
    projet: str | None
    commentaire: str


def projets_connus(dossier_projets: Path) -> list[str]:
    return sorted(d.name for d in Path(dossier_projets).iterdir()
                  if d.is_dir() and not d.is_symlink() and (d / "projet.json").is_file())


def _demande(evenement: object) -> tuple[int, object, str]:
    issue = evenement.get("issue") if type(evenement) is dict else None
    if type(issue) is not dict or type(issue.get("number")) is not int or type(issue.get("user")) is not dict:
        raise ValueError("événement illisible")
    corps = issue.get("body")
    if corps is not None and type(corps) is not str:
        raise ValueError("événement illisible")
    return issue["number"], issue["user"].get("login"), corps or ""


def _participants(donnees: Path, dossier_projets: Path, projet: str) -> tuple[Path, dict]:
    fichier = Path(donnees) / DOSSIER / f"{projet}.json"
    if fichier.is_symlink():
        raise ValueError("fichier de participants refusé")
    source = fichier if fichier.exists() else Path(dossier_projets) / projet / "projet.json"
    contenu = lire_json(source, TAILLE_MAX)
    if type(contenu) is not dict or type(contenu.get("participants")) is not list:
        raise ValueError("liste de participants illisible")
    return fichier, {"participants": contenu["participants"]}


def _ecrire(fichier: Path, contenu: dict) -> None:
    fichier.parent.mkdir(parents=True, exist_ok=True)
    octets = (json.dumps(contenu, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    descripteur, temporaire = tempfile.mkstemp(dir=fichier.parent, prefix=f".{fichier.name}.")
    try:
        with os.fdopen(descripteur, "wb") as flux:
            flux.write(octets)
        os.replace(temporaire, fichier)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def adherer(evenement: object, dossier_projets: Path, donnees: Path, jour: str) -> Adhesion:
    """Lit la demande, ajoute le compte aux participants du projet choisi s'il n'y est pas déjà.

    Un refus (projet inconnu, réponse piégée, compte invalide) rend la raison publique fixe et n'écrit
    rien ; un événement de forme inattendue lève `ValueError`.
    """
    numero, login, corps = _demande(evenement)
    try:
        projet = lire_projet(corps, projets_connus(dossier_projets))
        fichier, avant = _participants(donnees, dossier_projets, projet)
        apres = ajouter(avant, login, jour)
    except Refus as refus:
        return Adhesion(numero=numero, ajout=False, projet=None, commentaire=refus.raison_publique + "\n")
    compte = apres["participants"][-1]["compte"] if apres != avant else None
    if compte is None:
        texte = f"Ton compte participe déjà au projet `{projet}` : rien à changer."
        return Adhesion(numero=numero, ajout=False, projet=projet, commentaire=texte + "\n")
    _ecrire(fichier, apres)
    texte = (f"Bienvenue : le compte `{compte}` est ajouté aux participants du projet `{projet}`. "
             "Il apparaîtra sur le site à sa prochaine publication.")
    return Adhesion(numero=numero, ajout=True, projet=projet, commentaire=texte + "\n")


def copier_participants(donnees: Path, cible: Path, dossier_projets: Path) -> list[str]:
    """Copie `donnees/participants/<projet>.json` (fichiers ordinaires, projets connus seulement, 1 Mio au
    plus) dans `cible/participants/`, là où le site les lit (`BIGCALL_REGISTRE/participants/`). Rien
    d'autre n'est copié ; un lien, un dossier ou un nom inconnu arrête tout (`ValueError`). Sans dossier
    `participants/` sur la branche de données : rien à copier. Rend les noms copiés."""
    source = Path(donnees) / DOSSIER
    if not source.exists() and not source.is_symlink():
        return []
    if source.is_symlink() or not source.is_dir():
        raise ValueError("dossier de participants refusé")
    connus = {f"{p}.json" for p in projets_connus(dossier_projets)}
    noms = sorted(os.listdir(source))
    if any(n not in connus for n in noms):
        raise ValueError("fichier de participants inattendu")
    destination = Path(cible) / DOSSIER
    destination.mkdir(parents=True, exist_ok=False)
    for nom in noms:
        creer(destination / nom, lire_octets(source / nom, TAILLE_MAX))
    return noms
