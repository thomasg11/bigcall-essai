"""Durée fixe de la tâche de jugement : budget de chaque règle et marge du moteur.

Un jugement complet rejoue la référence une fois sur chaque suite, puis le candidat sur chaque suite et une
seconde fois sur chacune (reproductibilité). Sans borne commune, chaque rejeu étant borné séparément, une
règle lente exprès ferait durer le jugement plus de trois heures, au-delà de toute durée fixe raisonnable.

Le moteur reçoit donc `--budget BUDGET_JUGEMENT` : temps total (horloge monotone) accordé à tous les rejeux
de la référence, puis, à nouveau, à tous ceux du candidat. Référence hors budget : panne du moteur (code 2,
aucun verdict) ; candidat hors budget : rejet au verdict fixe. Le reste du travail du moteur (contrôles,
arrêt du dernier conteneur, conclusion) tient dans `MARGE_BUDGET` (`moteur/__main__.py`, mesure au rapport
de la tâche 10). `--duree-min DUREE_JUGEMENT` vaut exactement 2 × budget + marge, le minimum que le moteur
accepte avec ce budget : la commande rend la main à `DUREE_JUGEMENT` secondes, quoi que fassent les règles.

Limite : la marge ne borne pas un Docker en panne lente (démarrage et arrêt de chaque conteneur, hors
règle) ; au-delà, la durée varie, et `timeout-minutes` coupe la tâche.
"""

from __future__ import annotations

from moteur.__main__ import DUREE_MAX, MARGE_BUDGET

PUBLICS_MAX = 6     # scénarios publics d'un défi (vérifié par test sur `defis/`)
CACHES_MAX = 8      # graines cachées d'un défi (refusé au-delà par `juge.ecrire_graines`)
RESERVE_MAX = 8     # graines de réserve d'un défi (idem)
BUDGET_JUGEMENT = 600                                      # secondes, `--budget`
DUREE_JUGEMENT = int(2 * BUDGET_JUGEMENT + MARGE_BUDGET)   # secondes, `--duree-min`
MARGE_TACHE = 900   # secondes : récupération du code, image, appels à l'API, pièce jointe

if DUREE_JUGEMENT > DUREE_MAX:
    raise ImportError("durée du jugement au-delà de ce que le moteur accepte")


def minutes_de_la_tache() -> int:
    """`timeout-minutes` de la tâche de jugement : la durée fixe et la marge, arrondies au-dessus."""
    return -(-int(DUREE_JUGEMENT + MARGE_TACHE) // 60)
