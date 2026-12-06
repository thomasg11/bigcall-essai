"""Le filet du circuit : avant de juger, aucun verdict d'un jugement précédent ne doit attendre son
inscription au registre. Fonctions pures, sur les réponses de l'API écrites dans des fichiers.

Point de départ : les exécutions du contrôle de jugement lui-même, jamais la liste des pièces jointes du dépôt
(une copie peut y verser des milliers de pièces nommées `verdict`). `GET …/actions/workflows/jugement.yml/runs`
avec `event=workflow_run` : ce déclencheur n'exécute que le fichier de la branche principale, donc seuls de
vrais jugements, passés par la file unique, figurent dans cette liste (une version de `jugement.yml` modifiée
dans une pull request ne tourne que sur `pull_request`).

États lus : `failure`, `cancelled`, `timed_out` (`status=` accepte une conclusion, documenté). Une exécution
dont `juger` a joint un verdict et dont `ecrire` a échoué, a été annulée ou coupée a l'une de ces conclusions.
Non lues : `success` (l'écriture a fini, pièce effacée ; ou `juger` n'a rien joint, et alors `ecrire` est
sautée), `skipped`, et les exécutions en cours (la file unique n'en laisse tourner qu'une : la courante).

Fenêtre : créées depuis `JOURS` jours (rétention des pièces, 7 jours, plus un jour de marge). L'API ne rend
au plus que 1 000 résultats par recherche filtrée : une conclusion qui en a davantage est relue jour par
jour ; un jour qui en a encore davantage arrête le circuit (lecture incomplète, message fixe). Rien d'autre
n'est borné : tout ce qui tient dans la fenêtre est lu.

Second tri, sur chaque exécution : chemin `.github/workflows/jugement.yml`, événement `workflow_run`, dépôt
et dépôt de tête égaux à ce dépôt, et jamais l'exécution courante. L'exécution courante doit elle-même
passer ce tri (`exiger_courante`) : une hypothèse fausse sur ce que rend GitHub devient une panne visible.
Puis les pièces de chaque exécution retenue (`GET …/actions/runs/{id}/artifacts?name=verdict`) : une pièce
`verdict` non expirée bloque.

Exécutions trop courtes, ignorées avant tout appel par exécution (`trop_courte`) : un jugement qui lit les
graines rend la main au plus tôt après `controle.duree.DUREE_JUGEMENT` secondes (`--duree-min`, invariant du
contrôle) ; une exécution plus courte n'a donc pas lu les graines, et sa pièce éventuelle (refus rapide) ne
dit rien de caché. Une copie qui fait déborder la file crée ainsi des milliers d'exécutions annulées sans
dépenser un appel pour chacune. La durée est celle de la liste déjà lue : `updated_at - run_started_at`,
seulement pour une première tentative (`run_attempt` = 1). Une relance (« Re-run failed jobs ») remet ces
horodatages à ceux de la nouvelle tentative, qui peut être courte et garder la pièce d'un long jugement de
la tentative 1 : toute tentative autre que la première est relue. Durée non établie (champ absent, mal
formé, sans fuseau, fin avant le début) : l'exécution est relue, jamais ignorée.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from controle.duree import DUREE_JUGEMENT

CONTROLE = ".github/workflows/jugement.yml"
EVENEMENT = "workflow_run"
NOM = "verdict"
CONCLUSIONS = ("failure", "cancelled", "timed_out")
JOURS = 8
PAR_PAGE = 100
RESULTATS_MAX = 1000                      # par recherche filtrée (documenté)
PAGES_MAX = RESULTATS_MAX // PAR_PAGE
_TRANCHE = re.compile(r"\d{4}-\d{2}-\d{2}\.\.(\d{4}-\d{2}-\d{2}|\*)")


class FiletIllisible(ValueError):
    """Réponse inattendue ou lecture incomplète : le filet ne peut pas conclure (circuit arrêté)."""


def _exiger(condition: bool, raison: str = "réponse de l'API de forme inattendue") -> None:
    if not condition:
        raise FiletIllisible(raison)


def _entier(valeur: object) -> int:
    _exiger(type(valeur) is int and valeur > 0)
    return valeur


# --- tranches de temps ---------------------------------------------------------------------------------

def fenetre(aujourd_hui: date) -> str:
    """Toute la fenêtre, au format de recherche de `created` : `AAAA-MM-JJ..*`."""
    return f"{(aujourd_hui - timedelta(days=JOURS)).isoformat()}..*"


def jours(aujourd_hui: date) -> list[str]:
    """La même fenêtre, jour par jour (`AAAA-MM-JJ..AAAA-MM-JJ`), aujourd'hui compris."""
    return [f"{d}..{d}" for d in (aujourd_hui - timedelta(days=n) for n in range(JOURS, -1, -1))]


def _executions(page: object) -> tuple[int, list[dict]]:
    _exiger(type(page) is dict and type(page.get("total_count")) is int and page["total_count"] >= 0)
    liste = page.get("workflow_runs")
    _exiger(type(liste) is list and len(liste) <= PAR_PAGE and all(type(e) is dict for e in liste))
    return page["total_count"], liste


def page_pleine(page: object) -> bool:
    """`PAR_PAGE` exécutions sur la page : il peut y en avoir une suivante."""
    return len(_executions(page)[1]) == PAR_PAGE


def tranches(premiere_page: object, aujourd_hui: date) -> list[str]:
    """Les recherches à faire pour une conclusion : toute la fenêtre si elle tient sous la limite de l'API,
    sinon jour par jour."""
    total, _ = _executions(premiere_page)
    return [fenetre(aujourd_hui)] if total <= RESULTATS_MAX else jours(aujourd_hui)


def tranche_valide(texte: str) -> str:
    _exiger(bool(_TRANCHE.fullmatch(texte)), "tranche de temps invalide")
    return texte


# --- les exécutions ------------------------------------------------------------------------------------

def du_circuit(execution: object, id_depot: int, depot: str) -> bool:
    """Exécution de `jugement.yml`, par `workflow_run`, dans ce dépôt, avec ce dépôt pour tête."""
    _exiger(type(execution) is dict)
    _entier(execution.get("id"))
    depot_execution, tete = execution.get("repository"), execution.get("head_repository")
    _exiger(type(depot_execution) is dict and type(depot_execution.get("full_name")) is str)
    _exiger(type(tete) is dict and type(tete.get("id")) is int)
    _exiger(type(execution.get("path")) is str and type(execution.get("event")) is str)
    return (execution["path"] == CONTROLE and execution["event"] == EVENEMENT and tete["id"] == id_depot
            and depot_execution["full_name"].lower() == depot.lower())


def exiger_courante(execution: object, courante: int, id_depot: int, depot: str) -> None:
    """Auto-contrôle : l'exécution courante, relue, passe le tri du filet ; sinon le filet ne reconnaîtrait
    pas ses propres exécutions et serait vide sans le dire."""
    _exiger(type(execution) is dict and execution.get("id") == courante)
    _exiger(du_circuit(execution, id_depot, depot), "le filet ne reconnaît pas ses propres exécutions")


def _instant(valeur: object) -> datetime | None:
    if type(valeur) is not str:
        return None
    try:
        instant = datetime.fromisoformat(valeur)
    except ValueError:
        return None
    return instant if instant.tzinfo is not None else None


def trop_courte(execution: dict) -> bool:
    """Vrai seulement si la durée de cette première tentative est établie et inférieure à `DUREE_JUGEMENT` :
    elle n'a pas pu lire les graines. Tout doute : faux (l'exécution est relue)."""
    if type(execution.get("run_attempt")) is not int or execution["run_attempt"] != 1:
        return False
    debut, fin = _instant(execution.get("run_started_at")), _instant(execution.get("updated_at"))
    if debut is None or fin is None or fin < debut:
        return False
    return (fin - debut).total_seconds() < DUREE_JUGEMENT


def _lecture_complete(pages: list[object]) -> list[dict]:
    _exiger(type(pages) is list and 1 <= len(pages) <= PAGES_MAX)
    total = _executions(pages[0])[0]
    _exiger(total <= RESULTATS_MAX, "plus de 1 000 exécutions en un jour : lecture incomplète")
    lues = [e for page in pages for e in _executions(page)[1]]
    _exiger(len(lues) >= total or not page_pleine(pages[-1]), "pages d'exécutions manquantes")
    return lues


def candidats(lectures: dict[str, list[list[object]]], id_depot: int, depot: str, courante: int) -> list[int]:
    """Exécutions à relire : pour chaque conclusion, chaque tranche lue en entier ; seulement celles du
    circuit, jamais la courante."""
    _entier(id_depot)
    _exiger(type(lectures) is dict and set(lectures) == set(CONCLUSIONS))
    retenues = set()
    for conclusion, par_tranche in lectures.items():
        _exiger(type(par_tranche) is list and len(par_tranche) >= 1)
        for pages in par_tranche:
            for execution in _lecture_complete(pages):
                _exiger(execution.get("conclusion") == conclusion)
                if du_circuit(execution, id_depot, depot) and execution["id"] != courante \
                        and not trop_courte(execution):
                    retenues.add(execution["id"])
    return sorted(retenues)


def bloquants(ids: list[int], pieces: dict[int, object]) -> list[tuple[int, int]]:
    """(exécution, pièce) des pièces `verdict` non expirées de ces exécutions. Chaque exécution doit avoir
    été relue, sinon erreur : le filet ne conclut jamais sans avoir tout vu."""
    resultat = []
    for id_execution in ids:
        _exiger(id_execution in pieces, "pièces d'une exécution non relues")
        page = pieces[id_execution]
        _exiger(type(page) is dict and type(page.get("artifacts")) is list)
        _exiger(len(page["artifacts"]) < PAR_PAGE)
        for piece in page["artifacts"]:
            _exiger(type(piece) is dict and type(piece.get("name")) is str and type(piece.get("expired")) is bool)
            _entier(piece.get("id"))
            if piece["name"] == NOM and not piece["expired"]:
                resultat.append((id_execution, piece["id"]))
    return resultat
