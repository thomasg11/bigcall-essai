"""Règle d'essai du défi ÉNERGIE : le témoin, plus un achat au plafond quand la prévision annonce le froid.

Les jours doux, le témoin laisse inutilisée une part du plafond d'achat. Quand la prévision à trois jours
descend sous le seuil, cette règle achète au plafond : le surplus charge la batterie avant la vague.
"""

ZONES = ("Nord", "Sud")
SEUIL_FROID = 0  # degrés : en dessous, le froid est annoncé


def decider(etat):
    manques = {z: max(0, etat["foyers"][z] + etat["activite"][z] - etat["production"][z]) for z in ZONES}
    surplus = sum(max(0, etat["production"][z] - etat["foyers"][z] - etat["activite"][z]) for z in ZONES)
    total = sum(manques.values())
    pris = min(etat["batterie"], total)
    decharge = {z: pris * manques[z] // total if total else 0 for z in ZONES}
    besoin = max(0, total - surplus - sum(decharge.values()))
    if min(etat["prevision"]) <= SEUIL_FROID:
        besoin = etat["achat_max"]
    return {"achat": min(etat["achat_max"], etat["achat_restant"], besoin), "decharge": decharge}
