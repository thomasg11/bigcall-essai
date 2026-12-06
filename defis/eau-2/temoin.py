"""Règle témoin d'EAU 2 : la liaison réversible fixe du bassin d'archive (`fixed_reversible`, EAU-004).

Même transfert que le témoin d'archive ; le tampon n'est jamais pompé, dans aucun sens.
"""

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30  # % de la capacité visé chez le receveur (grille EAU-004)
PLANCHER = 20  # % de la capacité gardé chez le donneur (grille EAU-004)
ESSENTIEL = (13 + 8, 11 + 6)  # foyers + rivière, par jour et par zone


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
    return {"transfert": transfert(etat), "vers_tampon": [0, 0], "depuis_tampon": [0, 0]}
