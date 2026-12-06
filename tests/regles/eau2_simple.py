"""Règle EAU 2 simple : le transfert du témoin, et 8 unités rendues du tampon à chaque réservoir sous 90 %
de sa capacité, tant que le tampon et le budget le permettent.
"""

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30
PLANCHER = 20
ESSENTIEL = (13 + 8, 11 + 6)
POMPAGE_MAX = 8
COUT_POMPAGE = 2  # unités de budget par unité pompée (README du défi)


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
    reste = min(etat["tampon"], (etat["budget_restant"] - abs(envoi)) // COUT_POMPAGE)
    rendus = [0, 0]
    for i in range(2):
        if stocks[i] * 100 < CAPACITE[i] * 90:
            rendus[i] = max(0, min(POMPAGE_MAX, reste))
            reste -= rendus[i]
    return {"transfert": envoi, "vers_tampon": [0, 0], "depuis_tampon": rendus}
