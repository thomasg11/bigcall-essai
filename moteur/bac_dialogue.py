"""Dialogue par tube avec l'ouvrier, commun aux bacs de chaque plateforme.

Le bac (macOS ou conteneur) lance un processus dont l'entrée et la sortie standard sont des tubes,
pose `self._processus`, `self._tampon` (octets reçus non encore consommés) et `self._fin_scenario`
(échéance du scénario, horloge monotone, déjà bornée par l'échéance commune), `self._echeance` (échéance
commune de la vérification, `math.inf` sans budget), et fournit `self._tuer()`. Ce mixin envoie l'état
du jour et lit la réponse sous les échéances : toute faute de la règle lève `Rejet`, dont la raison est un
texte public qui ne contient jamais de valeur tirée de l'état ; l'échéance commune passée, `TempsEpuise`.
"""

import builtins
import json
import os
import selectors
import time

from moteur.bac import DELAI_PAR_JOUR, REPONSE_MAX, Rejet, TempsEpuise

# Seuls les noms d'exceptions natives passent dans la raison : un nom choisi par la règle
# pourrait porter des valeurs de l'état.
_EXCEPTIONS_NATIVES = frozenset(
    nom for nom, objet in vars(builtins).items()
    if isinstance(objet, type) and issubclass(objet, BaseException))


def _raison_erreur(nom: object) -> str:
    natif = nom if isinstance(nom, str) and nom in _EXCEPTIONS_NATIVES else "exception inconnue"
    return f"la règle a échoué : {natif}"


def _refuser_constante(nom: str):
    raise ValueError("constante JSON non standard")


class Dialogue:
    """Mixin : `decider` et la lecture/écriture sous échéance sur les tubes de `self._processus`."""

    def _rejeter(self, raison: str) -> Rejet:
        self._tuer()
        return Rejet(raison)

    def _exiger_du_temps(self, fin: float | None = None) -> None:
        """Échéance commune passée, ou attente `fin` bornée par elle (un `select` peut rendre la main
        quelques microsecondes avant l'heure) : la règle est tuée, et rien ne dit où ni quand."""
        if time.monotonic() >= self._echeance or (fin is not None and fin >= self._echeance):
            self._tuer()
            raise TempsEpuise()

    def decider(self, etat: dict) -> object:
        """Envoie l'état du jour, rend l'action de la règle ; lève `Rejet` en cas de faute."""
        if self._processus is None or self._processus.returncode is not None:
            raise Rejet("la règle n'est plus en cours d'exécution")
        self._exiger_du_temps()
        fin = min(time.monotonic() + DELAI_PAR_JOUR, self._fin_scenario)
        self._exiger_silence()
        ligne = json.dumps({"etat": etat}, allow_nan=False) + "\n"
        self._ecrire(ligne.encode("utf-8"), fin)
        return self._lire_reponse(fin)

    def _exiger_silence(self) -> None:
        """Rien ne doit arriver de l'ouvrier avant la question : sinon, réponse forgée."""
        if self._tampon:
            raise self._rejeter("réponse reçue avant la question")
        with selectors.DefaultSelector() as selecteur:
            selecteur.register(self._processus.stdout, selectors.EVENT_READ)
            if not selecteur.select(0):
                return
        if os.read(self._processus.stdout.fileno(), 1):
            raise self._rejeter("réponse reçue avant la question")
        raise self._rejeter("la règle s'est arrêtée sans répondre")

    def _ecrire(self, donnees: bytes, fin: float) -> None:
        """Écrit l'état sans jamais bloquer au-delà de l'échéance du jour."""
        entree = self._processus.stdin
        with selectors.DefaultSelector() as selecteur:
            selecteur.register(entree, selectors.EVENT_WRITE)
            while donnees:
                reste = fin - time.monotonic()
                if reste <= 0 or not selecteur.select(reste):
                    self._exiger_du_temps(fin)
                    raise self._rejeter("délai dépassé : la règle n'a pas lu l'état du jour à temps")
                try:
                    ecrits = os.write(entree.fileno(), donnees)
                except BlockingIOError:
                    continue
                except OSError:
                    raise self._rejeter("la règle s'est arrêtée sans répondre") from None
                donnees = donnees[ecrits:]

    def _lire_reponse(self, fin: float) -> object:
        brut = self._lire_ligne(fin)
        if self._tampon:
            raise self._rejeter("réponse illisible : plusieurs réponses pour un seul jour")
        try:
            reponse = json.loads(brut, parse_constant=_refuser_constante)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise self._rejeter("réponse illisible : la règle n'a pas rendu du JSON") from None
        if isinstance(reponse, dict) and set(reponse) == {"action"}:
            return reponse["action"]
        if isinstance(reponse, dict) and set(reponse) == {"erreur"}:
            raise self._rejeter(_raison_erreur(reponse["erreur"]))
        raise self._rejeter("réponse illisible : la règle n'a pas suivi le protocole")

    def _lire_ligne(self, fin: float) -> bytes:
        """Lit une ligne de l'ouvrier avant l'échéance (jour et scénario)."""
        sortie = self._processus.stdout
        with selectors.DefaultSelector() as selecteur:
            selecteur.register(sortie, selectors.EVENT_READ)
            while b"\n" not in self._tampon:
                reste = fin - time.monotonic()
                if reste <= 0 or not selecteur.select(reste):
                    self._exiger_du_temps(fin)
                    raise self._rejeter("délai dépassé : la règle a mis trop de temps à répondre")
                morceau = os.read(sortie.fileno(), 65536)
                if not morceau:
                    raise self._rejeter("la règle s'est arrêtée sans répondre")
                self._tampon += morceau
                if len(self._tampon) > REPONSE_MAX:
                    raise self._rejeter("réponse trop longue")
        ligne, _, self._tampon = self._tampon.partition(b"\n")
        return ligne
