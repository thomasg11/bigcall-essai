"""Règle EAU 2 naïve : pomper chaque jour le plus possible des réservoirs vers le tampon, pour « faire
des réserves », avec le transfert du témoin. L'eau mise de côté n'est jamais rendue.
"""

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30
PLANCHER = 20
ESSENTIEL = (13 + 8, 11 + 6)
POMPAGE_MAX = 8
COUT_POMPAGE = 2  # unités de budget par unité pompée (README du défi)
TAMPON_CAPACITE = 150


def transfert(etat):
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
    envoi = transfert(etat)
    stocks = etat["stocks"]
    reste = min(TAMPON_CAPACITE - etat["tampon"], (etat["budget_restant"] - abs(envoi)) // COUT_POMPAGE)
    vers = [0, 0]
    for i in range(2):
        donneur = stocks[i] - (envoi if i == 0 else -envoi)
        vers[i] = max(0, min(POMPAGE_MAX, reste, donneur))
        reste -= vers[i]
    return {"transfert": envoi, "vers_tampon": vers, "depuis_tampon": [0, 0]}
