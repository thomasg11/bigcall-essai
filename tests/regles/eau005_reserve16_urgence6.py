"""Règle EAU-005 figée (jours_reserve=16, jours_urgence=6) : portage de `donor_reserve`.

Part du transfert du témoin (liaison réversible fixe) et le réduit pour garder 16 jours d'usages
essentiels chez le donneur, sauf si le receveur a moins de 6 jours d'autonomie : on rend alors le
transfert du témoin tel quel.
"""

JOURS_RESERVE = 16
JOURS_URGENCE = 6

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30
PLANCHER = 20
ESSENTIEL = (13 + 8, 11 + 6)


def _temoin(etat):
    propose = etat["transfert_propose"]
    if propose:
        return propose
    a, b = etat["stocks"]
    if b * CAPACITE[0] <= a * CAPACITE[1]:
        return 0
    return -max(0, min(TRANSFERT_MAX, etat["budget_restant"],
                       CAPACITE[0] * CIBLE // 100 - a,
                       b - max(ESSENTIEL[1], CAPACITE[1] * PLANCHER // 100)))


def decider(etat):
    base = _temoin(etat)
    if base == 0:
        return 0
    stocks = etat["stocks"]
    donneur, receveur = (0, 1) if base > 0 else (1, 0)
    if stocks[receveur] < JOURS_URGENCE * ESSENTIEL[receveur]:
        return base
    marge = max(0, stocks[donneur] - JOURS_RESERVE * ESSENTIEL[donneur])
    quantite = min(abs(base), marge)
    return quantite if base > 0 else -quantite
