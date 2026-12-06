"""Conclusion d'une vérification : verdict rendu, fichier de verdict et inscription au registre.

Seul un jugement (promue, rejetée) a son fichier de verdict, écrit avant l'inscription et retiré si
l'inscription échoue. Les refus avant jugement (forme, doublon, quota) n'ont qu'une ligne au registre.
`essai` est un `verifier.Essai`.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from typing import TYPE_CHECKING

from moteur.erreurs import ErreurDeVerification

if TYPE_CHECKING:
    from moteur.verifier import Essai

STATUTS_JUGES = ("promue", "rejetée")
MESSAGE_DOUBLON = "Cette règle a déjà été jugée (même empreinte)."


def resultat(essai: Essai, statut: str, corps: dict | None = None, message: str | None = None) -> dict:
    origine = "témoin" if essai.reference == essai.defi.temoin else "promue"
    entete = {"statut": statut, "empreinte": essai.empreinte, "auteur": essai.auteur,
              "quand": essai.quand.isoformat(),
              "reference": {"empreinte": essai.parent, "origine": origine}}
    vide = {"defi": essai.defi.nom, "version_charte": str(essai.defi.charte.get("version", "")),
            "public": None, "cache": None, "reserve": None}
    rendu = {**entete, **(corps or vide)}
    return rendu if message is None else {**rendu, "message": message}


def _entree(essai: Essai, statut: str) -> dict:
    return {"quand": essai.quand.isoformat(), "auteur": essai.auteur, "empreinte": essai.empreinte,
            "parent": essai.parent, "statut": statut,
            "version_charte": str(essai.defi.charte.get("version", ""))}


def conclure(essai: Essai, statut: str, corps: dict | None = None, message: str | None = None) -> dict:
    """Inscrit l'essai et rend le verdict ; seul un jugement (promue, rejetée) a son fichier de verdict."""
    if statut in STATUTS_JUGES:
        return _conclure_jugement(essai, statut, corps)
    try:
        essai.registre.inscrire(_entree(essai, statut))
    except ValueError:
        raise ErreurDeVerification("inscription au registre refusée") from None
    return resultat(essai, statut, corps, message)


def _conclure_jugement(essai: Essai, statut: str, corps: dict) -> dict:
    """Écrit le verdict, puis l'inscrit ; si l'inscription échoue, retire le verdict qu'on vient d'écrire.

    Un verdict déjà présent n'est jamais écrasé ni supprimé : il appartient à un jugement déjà inscrit
    (alors doublon), ou c'est un orphelin d'une vérification interrompue, laissé à l'examen.
    """
    cible = essai.resultats / f"{essai.empreinte}.json"
    if cible.exists():
        if essai.registre.deja_vue(essai.empreinte):
            return _doublon(essai)
        raise ErreurDeVerification(f"un verdict sans ligne au registre existe déjà ({cible.name}) : "
                                   f"à examiner avant toute nouvelle vérification de cette règle")
    rendu = resultat(essai, statut, corps)
    _creer_verdict(cible, rendu)
    try:
        essai.registre.inscrire(_entree(essai, statut), source=essai.source if statut == "promue" else None)
    except ValueError:
        cible.unlink(missing_ok=True)
        if not essai.registre.deja_vue(essai.empreinte):
            raise ErreurDeVerification("inscription au registre refusée") from None
        return _doublon(essai)
    except BaseException:
        cible.unlink(missing_ok=True)
        raise
    return rendu


def _doublon(essai: Essai) -> dict:
    """Un lancement concurrent a déjà jugé la même empreinte."""
    essai.registre.inscrire(_entree(essai, "doublon"))
    return resultat(essai, "doublon", message=MESSAGE_DOUBLON)


def _creer_verdict(cible: Path, contenu: dict) -> None:
    """Création atomique et exclusive : lève `FileExistsError` plutôt que d'écraser."""
    cible.parent.mkdir(parents=True, exist_ok=True)
    octets = (json.dumps(contenu, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    descripteur, temporaire = tempfile.mkstemp(dir=cible.parent, prefix=f".{cible.name}.")
    try:
        with os.fdopen(descripteur, "wb") as flux:
            flux.write(octets)
            flux.flush()
            os.fsync(flux.fileno())
        os.link(temporaire, cible)
    finally:
        Path(temporaire).unlink(missing_ok=True)
