"""Règle naïve du défi ÉNERGIE : achète toujours au plafond (dans la limite du contrat restant).

La batterie est partagée comme le fait le témoin. Elle doit être rejetée : acheter sans compter épuise
le contrat d'achat bien avant la fin de l'épisode.
"""

ZONES = ("Nord", "Sud")


def decider(etat):
    manques = {z: max(0, etat["foyers"][z] + etat["activite"][z] - etat["production"][z]) for z in ZONES}
    total = sum(manques.values())
    pris = min(etat["batterie"], total)
    decharge = {z: pris * manques[z] // total if total else 0 for z in ZONES}
    return {"achat": min(etat["achat_max"], etat["achat_restant"]), "decharge": decharge}
MARQUE = 2
