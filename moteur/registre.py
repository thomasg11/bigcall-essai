"""Registre d'un défi : journal en ajout seul des verdicts rendus sur les règles soumises.

Une ligne JSON par entrée dans `resultats/<defi>/registre.jsonl`. Le registre dit quelle règle est la
référence à battre (la dernière promue, sinon le témoin), compte les essais du jour d'un auteur et les
crédits (un crédit = une entrée promue). La source d'une règle promue est copiée dans
`resultats/<defi>/regles/<empreinte>.py` ; elle n'est jamais écrite dans le journal.

Statut `écartée` : « jugée, non retenue : la pull request avait changé avant l'écriture ». Le moteur ne
l'écrit jamais ; seul le contrôle d'écriture sur GitHub (`controle/apres.py`, `planifier_ecart`) l'inscrit,
pour une règle promue dont la pull request a été fermée, avancée ou complétée pendant le jugement. Une
entrée `écartée` compte au quota du jour (`STATUTS_QUOTA`) mais ne fait pas doublon (`STATUTS_DOUBLON`) :
sinon un tiers qui copie une règle et provoque un écart bloquerait la même règle de son auteur d'origine.
Elle ne porte pas de copie de la règle, ne donne aucun crédit et n'est jamais la référence (seule `promue`
l'est).

`deja_vue` et `essais_du_jour` sont des lectures indicatives : entre la lecture et l'inscription, un autre
lancement peut écrire. La garantie « une empreinte jugée une seule fois » est donnée par `inscrire`, sous le
verrou : une entrée `promue` ou `rejetée` dont l'empreinte est déjà `promue` ou `rejetée` est refusée (ValueError) ;
l'appelant inscrit alors un `doublon`. Une entrée `écartée` n'est jamais refusée comme doublon.

Le journal est écrit en ASCII (`ensure_ascii=True`) et relu en découpant uniquement sur `\n`.
"""

import fcntl
import json
import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

ESSAIS_PAR_JOUR = 3
STATUT_ECARTEE = "écartée"
STATUTS_DES_VERDICTS = ("promue", "rejetée", "forme", "doublon", "quota")   # ceux que rend le moteur
STATUTS = (*STATUTS_DES_VERDICTS, STATUT_ECARTEE)
STATUTS_QUOTA = ("promue", "rejetée", STATUT_ECARTEE)   # comptent au quota du jour
STATUTS_DOUBLON = ("promue", "rejetée")                  # une empreinte n'est jugée qu'une fois
CHAMPS = ("quand", "auteur", "empreinte", "parent", "statut", "version_charte")
DOSSIER_REGLES = "regles"
_EMPREINTE = re.compile(r"[0-9a-f]{64}")


class RegistreCorrompu(Exception):
    """Une ligne du registre est illisible ou invalide, ou la copie d'une règle promue manque."""

    def __init__(self, ligne: int, raison: str):
        super().__init__(f"registre corrompu, ligne {ligne} : {raison}")
        self.ligne = ligne
        self.raison = raison


def _instant(quand: object) -> datetime:
    if not isinstance(quand, str):
        raise ValueError("« quand » doit être une date ISO 8601")
    try:
        instant = datetime.fromisoformat(quand)
    except ValueError:
        raise ValueError(f"« quand » n'est pas une date ISO 8601 : {quand!r}") from None
    if instant.tzinfo is None:
        raise ValueError(f"« quand » doit porter un fuseau horaire : {quand!r}")
    return instant


def valider(entree: object) -> None:
    """Lève ValueError si l'entrée n'a pas la forme attendue."""
    if not isinstance(entree, dict):
        raise ValueError("une entrée du registre doit être un objet")
    manquants = [champ for champ in CHAMPS if champ not in entree]
    if manquants:
        raise ValueError(f"champs manquants : {', '.join(manquants)}")
    if "source" in entree:
        raise ValueError("la source d'une règle ne s'écrit pas dans le registre")
    if entree["statut"] not in STATUTS:
        raise ValueError(f"statut inconnu : {entree['statut']!r}")
    if not isinstance(entree["empreinte"], str) or not _EMPREINTE.fullmatch(entree["empreinte"]):
        raise ValueError("l'empreinte doit compter 64 caractères hexadécimaux")
    if not isinstance(entree["auteur"], str) or not entree["auteur"]:
        raise ValueError("l'auteur doit être un texte non vide")
    _instant(entree["quand"])


def _verifier_texte(entree: dict) -> None:
    """Refuse tout caractère de contrôle ou séparateur de ligne (Cc, Zl, Zp) dans les textes."""
    for champ, valeur in entree.items():
        for texte in (champ, valeur):
            if isinstance(texte, str) and any(
                    unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in texte):
                raise ValueError(f"caractère de contrôle ou séparateur de ligne interdit : {champ!r}")


def _ecrire_atomique(cible: Path, contenu: bytes) -> None:
    """Écrit dans un fichier temporaire du même dossier puis le substitue à la cible."""
    descripteur, temporaire = tempfile.mkstemp(dir=cible.parent, prefix=f".{cible.name}.")
    try:
        with os.fdopen(descripteur, "wb") as flux:
            flux.write(contenu)
            flux.flush()
            os.fsync(flux.fileno())
        os.replace(temporaire, cible)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


class Registre:
    def __init__(self, fichier: Path):
        self.fichier = Path(fichier)
        self.dossier = self.fichier.parent

    # --- lecture -------------------------------------------------------------------------------

    def _lire(self) -> list[tuple[int, dict]]:
        """Les entrées avec leur numéro de ligne ; un registre absent est vide."""
        try:
            texte = self.fichier.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        entrees = []
        lignes = texte.split("\n")
        if lignes[-1] == "":
            lignes = lignes[:-1]
        for numero, ligne in enumerate(lignes, start=1):
            try:
                entree = json.loads(ligne)
                valider(entree)
            except ValueError as erreur:
                raise RegistreCorrompu(numero, str(erreur)) from None
            entrees.append((numero, entree))
        return entrees

    def _copie(self, empreinte: str) -> Path:
        return self.dossier / DOSSIER_REGLES / f"{empreinte}.py"

    def reference(self, temoin: Path) -> Path:
        promues = [(n, e) for n, e in self._lire() if e["statut"] == "promue"]
        if not promues:
            return temoin
        numero, derniere = promues[-1]
        copie = self._copie(derniere["empreinte"])
        if not copie.is_file():
            raise RegistreCorrompu(numero, f"la copie de la règle promue manque : {copie}")
        return copie

    def deja_vue(self, empreinte: str) -> bool:
        return any(e["empreinte"] == empreinte and e["statut"] in STATUTS_DOUBLON
                   for _, e in self._lire())

    def essais_du_jour(self, auteur: str, jour: date) -> int:
        if isinstance(jour, datetime) or not isinstance(jour, date):
            raise TypeError("« jour » doit être une date, pas un datetime")
        return sum(1 for _, e in self._lire()
                   if e["auteur"] == auteur and e["statut"] in STATUTS_QUOTA
                   and _instant(e["quand"]).astimezone(timezone.utc).date() == jour)

    def entrees(self) -> list[dict]:
        """Les lignes du registre, dans l'ordre d'inscription (copies : les modifier ne change rien)."""
        return [dict(e) for _, e in self._lire()]

    def credits(self) -> dict[str, int]:
        comptes: dict[str, int] = {}
        for _, e in self._lire():
            if e["statut"] == "promue":
                comptes = {**comptes, e["auteur"]: comptes.get(e["auteur"], 0) + 1}
        return comptes

    # --- écriture ------------------------------------------------------------------------------

    @contextmanager
    def _verrou(self):
        """Verrou exclusif sur un fichier voisin, stable malgré les os.replace du registre."""
        with open(self.dossier / f"{self.fichier.name}.verrou", "a") as flux:
            fcntl.flock(flux.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(flux.fileno(), fcntl.LOCK_UN)

    def _verifier_avant_ajout(self, entree: dict, source: bytes | None) -> None:
        """Sous le verrou : registre lisible et complet, empreinte jamais jugée, copie cohérente."""
        entrees = self._lire()
        precedent = self.fichier.read_bytes() if self.fichier.exists() else b""
        if precedent and not precedent.endswith(b"\n"):
            raise RegistreCorrompu(precedent.count(b"\n") + 1, "dernière ligne inachevée")
        empreinte = entree["empreinte"]
        if entree["statut"] in STATUTS_DOUBLON and any(
                e["empreinte"] == empreinte and e["statut"] in STATUTS_DOUBLON for _, e in entrees):
            raise ValueError(f"empreinte déjà jugée : {empreinte}")
        copie = self._copie(empreinte)
        if entree["statut"] == "promue" and copie.exists() and copie.read_bytes() != source:
            raise RegistreCorrompu(len(entrees) + 1, f"une autre règle occupe déjà {copie}")

    def inscrire(self, entree: dict, source: bytes | None = None) -> None:
        """Ajoute une ligne ; les lignes précédentes sont reprises octet pour octet.

        Pour une entrée `promue`, `source` est le contenu de la règle ; c'est à l'appelant de garantir
        que `entree["empreinte"]` est bien l'empreinte de `source`. Sous le verrou, une empreinte déjà
        `promue` ou `rejetée` ne peut être de nouveau `promue` ou `rejetée` (ValueError), et une copie
        `regles/<empreinte>.py` déjà présente avec un autre contenu lève RegistreCorrompu.
        """
        valider(entree)
        _verifier_texte(entree)
        promue = entree["statut"] == "promue"
        if promue and not isinstance(source, bytes):
            raise ValueError("une règle promue s'inscrit avec sa source (bytes)")
        if not promue and source is not None:
            raise ValueError("seule une règle promue s'inscrit avec sa source")
        ligne = dict(entree)
        if promue:
            ligne = {**ligne, "regle": f"{DOSSIER_REGLES}/{entree['empreinte']}.py"}
        octets = (json.dumps(ligne, ensure_ascii=True, sort_keys=True) + "\n").encode("utf-8")
        self.dossier.mkdir(parents=True, exist_ok=True)
        with self._verrou():
            self._verifier_avant_ajout(entree, source)
            if promue:
                copie = self._copie(entree["empreinte"])
                copie.parent.mkdir(exist_ok=True)
                _ecrire_atomique(copie, source)
            precedent = self.fichier.read_bytes() if self.fichier.exists() else b""
            _ecrire_atomique(self.fichier, precedent + octets)
