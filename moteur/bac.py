"""Bac à sable : choisit l'isolation de la plateforme ; jamais d'exécution sans isolation.

macOS : `sandbox-exec` (`moteur/bac_macos.py`). Linux : un conteneur (`moteur/bac_conteneur.py`).
Ailleurs, `Bac` refuse d'entrer. Ce module ne porte que l'interface commune : `Bac`, `Rejet`, les
limites de délai et de taille, `MOTEUR_D_ISOLATION`. La classe du bac est résolue à la demande
(`from moteur.bac import Bac`) : le module de la plateforme n'est importé qu'à ce moment.

`Bac(regle, interdits=())` est un gestionnaire de contexte : un processus isolé par scénario ;
`.decider(etat)` rend l'action de la règle ou lève `Rejet`, dont la raison est un texte public qui ne
contient jamais de valeur tirée de l'état.

`Bac(regle, interdits=(), echeance=t)` : `t` est l'échéance commune d'une vérification (horloge monotone,
`--budget`) ; chaque attente est bornée par min(délai du jour, délai du scénario, `t`). L'échéance passée,
le bac tue la règle et lève `TempsEpuise`, qui ne porte ni jour, ni scénario, ni raison.
"""

import sys
from pathlib import Path

DELAI_PAR_JOUR = 2.0        # secondes, horloge murale
DELAI_PAR_SCENARIO = 60.0
CPU_MAX = 30                # secondes, RLIMIT_CPU
MEMOIRE_MAX = 512 * 2**20   # octets
FICHIERS_MAX = 16           # RLIMIT_NOFILE
REPONSE_MAX = 2**20         # octets d'une ligne de réponse

_MOTEURS = {"darwin": "sandbox-exec", "linux": "conteneur"}
_SANS_ISOLATION = "aucun"


class Rejet(Exception):
    """La règle a échoué dans le bac ; `raison` est publique et sans donnée de scénario."""

    def __init__(self, raison: str):
        super().__init__(raison)
        self.raison = raison


class TempsEpuise(Exception):
    """La règle a épuisé le temps total accordé à la vérification ; rien d'autre n'est dit."""


def moteur_d_isolation(plateforme: str) -> str:
    """Nom du moteur d'isolation d'une plateforme (`sys.platform`), « aucun » si elle n'en a pas."""
    return _MOTEURS.get(plateforme, _SANS_ISOLATION)


MOTEUR_D_ISOLATION = moteur_d_isolation(sys.platform)


class _BacSansIsolation:
    """Plateforme sans bac : même interface, mais l'entrée lève toujours `RuntimeError`."""

    def __init__(self, regle: Path, interdits: tuple[Path, ...] = ()):
        self._regle = Path(regle)
        self._interdits = tuple(Path(c) for c in interdits)

    def __enter__(self) -> "_BacSansIsolation":
        raise RuntimeError("aucune isolation disponible sur cette plateforme : le bac refuse de "
                           "lancer une règle sans isolation")

    def __exit__(self, *exc) -> None:
        return None

    def decider(self, etat: dict) -> object:
        raise RuntimeError("aucune isolation disponible sur cette plateforme")


def _bac_conteneur() -> type:
    try:
        from moteur.bac_conteneur import BacConteneur
    except ModuleNotFoundError as erreur:
        if erreur.name != "moteur.bac_conteneur":
            raise
        raise RuntimeError("le bac en conteneur (moteur/bac_conteneur.py) est introuvable : le bac "
                           "refuse de lancer une règle sans isolation") from None
    return BacConteneur


def _classe_du_bac(plateforme: str) -> type:
    if plateforme == "darwin":
        from moteur.bac_macos import Bac as BacMacos
        return BacMacos
    if plateforme == "linux":
        return _bac_conteneur()
    return _BacSansIsolation


def __getattr__(nom: str):
    """`Bac` se résout à la demande, selon la plateforme courante."""
    if nom == "Bac":
        return _classe_du_bac(sys.platform)
    raise AttributeError(f"module {__name__!r} has no attribute {nom!r}")
