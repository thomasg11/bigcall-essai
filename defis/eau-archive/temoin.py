"""Règle témoin du bassin d'archive : liaison réversible fixe (portage de `fixed_reversible`, EAU-004).

Garde le transfert A→B de la grille quand il existe ; sinon, envoie de B vers A si B est
proportionnellement plus plein que A, sans faire descendre B sous son plancher.
"""

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30  # % de la capacité visé chez le receveur (grille EAU-004)
PLANCHER = 20  # % de la capacité gardé chez le donneur (grille EAU-004)
ESSENTIEL = (13 + 8, 11 + 6)  # foyers + rivière, par jour et par zone


def decider(etat):
    propose = etat["transfert_propose"]
    if propose:
        return propose
    a, b = etat["stocks"]
    if b * CAPACITE[0] <= a * CAPACITE[1]:
        return 0
    return -max(0, min(TRANSFERT_MAX, etat["budget_restant"],
                       CAPACITE[0] * CIBLE // 100 - a,
                       b - max(ESSENTIEL[1], CAPACITE[1] * PLANCHER // 100)))
