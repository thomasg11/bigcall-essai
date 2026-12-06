"""Commandes `python3 -m moteur verifier <defi> <regle.py> --auteur <nom> [--etage …] [--racine …]
[--sortie FICHIER] [--silence] [--duree-min SECONDES] [--budget SECONDES]`
et `python3 -m moteur page [--racine …] [--sortie …]`.

Pour une tâche dont le journal et la durée sont publics :
- `--sortie` : le verdict JSON va dans ce fichier (écriture atomique, droits 0600) et rien sur la sortie
  standard (le descripteur 1 est redirigé vers /dev/null pendant la vérification) ;
- `--silence` (exige `--sortie`) : rien non plus sur la sortie d'erreur (descripteur 2 redirigé, sous-processus
  et avertissements compris) ; une panne, quelle qu'en soit la cause, n'écrit que `MESSAGE_SILENCE` ;
- `--duree-min` : la commande ne rend la main qu'après cette durée depuis son lancement (horloge monotone),
  verdict rendu, erreur du moteur ou argument invalide ; une interruption (130) n'attend pas. Le fichier et
  le message de panne ne sont écrits qu'après l'attente : leur horodatage ne dit rien de la durée du travail ;
- `--budget B` : temps total (horloge monotone) accordé à tous les rejeux de la référence (dépassé : panne
  du moteur, code 2) ; le candidat reçoit ensuite B / `verifier.FRACTION_CANDIDAT` (le quart) pour tous les
  siens, toutes suites et second rejeu compris (épuisé : rejet au verdict fixe `moteur.verdict.epuise`).
  Avec `--duree-min`, celle-ci doit valoir au moins `2 × B + MARGE_BUDGET` (majoration large de B + B / 4) :
  la marge couvre le reste du travail du moteur, pour que la durée de la commande ne dépende jamais de ce
  que font les règles.
"""

import argparse
import json
import math
import os
import sys
import tempfile
import time
import warnings
from contextlib import contextmanager
from pathlib import Path

from moteur import page, verifier

MESSAGE_SILENCE = "Erreur du moteur : aucun verdict rendu."
DUREE_MAX = 3600.0
# Secondes : le travail du moteur hors des deux budgets. Pire cas, d'après les constantes du bac en conteneur
# (`moteur/bac_conteneur.py` ; recalculé par `tests/test_budget.py::test_pire_cas_hors_budget_sous_la_marge`) :
# - avant les rejeux, vérification de l'image : un appel `docker`, DELAI_DOCKER ;
# - référence : sa dernière réponse juste avant son échéance, puis le démontage de son dernier conteneur,
#   `docker kill` + `docker rm` + vérification de disparition (attente et dernier appel) : 4 × DELAI_DOCKER ;
# - candidat : un démarrage lancé juste avant son échéance (jusqu'à DEMARRAGE_MAX, que l'échéance ne coupe
#   pas), la première question qui lève aussitôt, puis le même démontage : DEMARRAGE_MAX + 4 × DELAI_DOCKER.
# Soit DELAI_DOCKER + 4 × DELAI_DOCKER + DEMARRAGE_MAX + 4 × DELAI_DOCKER = 20 + 80 + 110 = 210 s < 300 s ;
# le reste (contrôles, comparaisons, conclusion) se mesure en secondes (≈ 3 s, rapport de la tâche 10).
# Une référence hors de son échéance arrête tout (code 2) : ce chemin-là est plus court.
MARGE_BUDGET = 300.0
OPTION_SILENCE, OPTION_DUREE = "--silence", "--duree-min"


class _ErreurDArguments(Exception):
    def __init__(self, parseur: argparse.ArgumentParser, message: str):
        super().__init__(message)
        self.parseur, self.message = parseur, message


class _Parseur(argparse.ArgumentParser):
    """Une erreur d'usage remonte au lieu de sortir : `main` attend la durée minimale avant de la dire."""

    def error(self, message: str):
        raise _ErreurDArguments(self, message)


def _type(validateur):
    def convertir(texte: str) -> str:
        try:
            return validateur(texte)
        except ValueError as erreur:
            raise argparse.ArgumentTypeError(str(erreur)) from None
    return convertir


def duree(texte: str) -> float:
    try:
        valeur = float(texte)
    except ValueError:
        raise ValueError("durée invalide : un nombre de secondes est attendu") from None
    if not math.isfinite(valeur) or not 0 <= valeur <= DUREE_MAX:
        raise ValueError(f"durée invalide : entre 0 et {DUREE_MAX:g} secondes")
    return valeur


def budget(texte: str) -> float:
    try:
        valeur = float(texte)
    except ValueError:
        raise ValueError("budget invalide : un nombre de secondes est attendu") from None
    maximum = (DUREE_MAX - MARGE_BUDGET) / 2
    if not math.isfinite(valeur) or not 0 < valeur <= maximum:
        raise ValueError(f"budget invalide : plus de 0 et au plus {maximum:g} secondes")
    return valeur


def _exiger_la_marge(verif: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """Avec un budget, la durée minimale (si elle est demandée) couvre les deux budgets et la marge."""
    if args.budget is not None and args.duree_min > 0 and args.duree_min < 2 * args.budget + MARGE_BUDGET:
        verif.error(f"{OPTION_DUREE} doit valoir au moins deux fois --budget plus {MARGE_BUDGET:g} secondes "
                    f"(référence, candidat et marge du moteur)")


def analyser(arguments: list[str]) -> argparse.Namespace:
    parseur = _Parseur(prog="python3 -m moteur", description="Moteur de vérification.")
    commandes = parseur.add_subparsers(dest="commande", required=True)
    verif = commandes.add_parser("verifier", help="vérifie une règle soumise à un défi", allow_abbrev=False)
    verif.add_argument("defi", type=_type(verifier.nom_de_defi), help="nom du dossier du défi")
    verif.add_argument("regle", type=Path, help="fichier de la règle (.py)")
    verif.add_argument("--auteur", required=True, type=_type(verifier.nom_d_auteur))
    verif.add_argument("--etage", choices=verifier.ETAGES, default="complet")
    verif.add_argument("--racine", type=Path, default=Path.cwd())
    verif.add_argument("--sortie", type=Path, default=None, help="fichier où écrire le verdict JSON")
    verif.add_argument(OPTION_SILENCE, action="store_true", help="rien sur les sorties (exige --sortie)")
    verif.add_argument(OPTION_DUREE, type=_type(duree), default=0.0, dest="duree_min",
                       help="durée minimale de la commande, en secondes")
    verif.add_argument("--budget", type=_type(budget), default=None,
                       help="temps total accordé aux rejeux de la référence, en secondes ; le candidat "
                            f"en reçoit 1/{verifier.FRACTION_CANDIDAT} pour tous les siens")
    donnees = commandes.add_parser("page", help="rassemble les verdicts publics pour la page des résultats")
    donnees.add_argument("--racine", type=Path, default=Path.cwd())
    donnees.add_argument("--sortie", type=Path, default=None,
                         help="fichier écrit (par défaut <racine>/site/donnees.json)")
    args = parseur.parse_args(arguments)
    if args.commande == "verifier" and args.silence and args.sortie is None:
        verif.error("--silence exige --sortie")
    if args.commande == "verifier":
        _exiger_la_marge(verif, args)
    return args


def main(arguments: list[str]) -> int:
    debut = time.monotonic()
    try:
        args = analyser(arguments)
    except _ErreurDArguments as erreur:
        return _erreur_d_usage(arguments, erreur, debut)
    if args.commande == "page":
        return page.lancer(args.racine, args.sortie)
    if args.sortie is None:
        code = verifier.lancer(args.racine, args.defi, args.regle, args.auteur, args.etage, args.budget)
        return code if code == verifier.CODE_INTERRUPTION else _attendre(debut, args.duree_min, code)
    return _verifier_en_fichier(args, debut)


# --- erreurs d'usage -----------------------------------------------------------------------------

def _options_brutes(arguments: list[str]) -> tuple[bool, float]:
    """Silence et durée lues sans l'analyseur, qui vient d'échouer ; une durée illisible vaut 0."""
    valeur = None
    for position, argument in enumerate(arguments):
        if argument.startswith(OPTION_DUREE + "="):
            valeur = argument.partition("=")[2]
        elif argument == OPTION_DUREE and position + 1 < len(arguments):
            valeur = arguments[position + 1]
    try:
        attente = duree(valeur) if valeur is not None else 0.0
    except ValueError:
        attente = 0.0
    return OPTION_SILENCE in arguments, attente


def _erreur_d_usage(arguments: list[str], erreur: _ErreurDArguments, debut: float) -> int:
    silence, attente = _options_brutes(arguments)
    _attendre(debut, attente, 0)
    if silence:
        _dire_la_panne()
        raise SystemExit(verifier.CODE_ERREUR)
    argparse.ArgumentParser.error(erreur.parseur, erreur.message)  # usage et message, puis sortie 2


# --- vérification en fichier ---------------------------------------------------------------------

def _verifier_en_fichier(args: argparse.Namespace, debut: float) -> int:
    message = None
    with _sorties_closes(args.silence):
        try:
            code, resultat, message = _juger(args)
            if code != verifier.CODE_INTERRUPTION:
                _attendre(debut, args.duree_min, code)
                if resultat is not None:
                    ecrire_atomiquement(args.sortie, resultat)
        except KeyboardInterrupt:
            code, message = verifier.CODE_INTERRUPTION, "vérification interrompue"
        except OSError:
            code, message = verifier.CODE_ERREUR, "écriture du verdict impossible"
        except Exception:
            code, message = verifier.CODE_ERREUR, verifier.MESSAGE_PANNE
    if message is not None:
        _dire_la_panne() if args.silence else verifier.signaler(message, code)
    return code


def _juger(args: argparse.Namespace) -> tuple[int, dict | None, str | None]:
    if args.sortie.is_dir():
        return verifier.CODE_ERREUR, None, "la sortie désignée est un dossier"
    if not args.sortie.parent.is_dir():
        return verifier.CODE_ERREUR, None, "le dossier de la sortie n'existe pas"
    return verifier.executer(args.racine, args.defi, args.regle, args.auteur, args.etage, args.budget)


def _attendre(debut: float, attente: float, code: int) -> int:
    """Rend la main au plus tôt `attente` secondes après `debut` (horloge monotone)."""
    while (reste := debut + attente - time.monotonic()) > 0:
        time.sleep(reste)
    return code


def _dire_la_panne() -> None:
    print(MESSAGE_SILENCE, file=sys.stderr, flush=True)


@contextmanager
def _sorties_closes(silence: bool):
    """Redirige le descripteur 1 (et 2 si `silence`) vers /dev/null : écritures indirectes comprises."""
    descripteurs = (1, 2) if silence else (1,)
    sys.stdout.flush()
    sys.stderr.flush()
    nul = os.open(os.devnull, os.O_WRONLY)
    sauves = [(fd, os.dup(fd)) for fd in descripteurs]
    try:
        for fd, _ in sauves:
            os.dup2(nul, fd)
        with warnings.catch_warnings():
            if silence:
                warnings.simplefilter("ignore")
            yield
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        for fd, copie in sauves:
            os.dup2(copie, fd)
            os.close(copie)
        os.close(nul)


def ecrire_atomiquement(cible: Path, verdict: dict) -> None:
    """Fichier temporaire (0600) dans le même dossier, puis remplacement : la cible n'est jamais partielle.

    Un arrêt brutal (SIGKILL, coupure) pendant l'écriture peut laisser un `.<nom>.*` temporaire à côté de
    la cible ; la cible elle-même reste absente ou entière.
    """
    cible = Path(cible)
    if cible.is_dir():
        raise IsADirectoryError("la sortie désignée est un dossier")
    octets = (json.dumps(verdict, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    descripteur, temporaire = tempfile.mkstemp(dir=cible.parent, prefix=f".{cible.name}.")
    try:
        with os.fdopen(descripteur, "wb") as flux:
            flux.write(octets)
            flux.flush()
            os.fsync(flux.fileno())
        os.replace(temporaire, cible)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def _quitter_en_silence(arguments: list[str]) -> None:
    """En silence, sortie immédiate : rien de l'arrêt de l'interpréteur ne vient parler sur les flux."""
    try:
        code = main(arguments)
    except SystemExit as sortie:
        code = sortie.code if isinstance(sortie.code, int) else verifier.CODE_ERREUR
    except KeyboardInterrupt:  # avant ou après les sorties closes : pas de trace, pas d'attente
        code = verifier.CODE_INTERRUPTION
        _dire_la_panne()
    except BaseException:
        code = verifier.CODE_ERREUR
        _dire_la_panne()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


if __name__ == "__main__":
    if OPTION_SILENCE in sys.argv[1:]:
        _quitter_en_silence(sys.argv[1:])
    sys.exit(main(sys.argv[1:]))
