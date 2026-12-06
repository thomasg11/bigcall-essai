"""Règle témoin du réseau de deux quartiers.

N'achète que pour couvrir la demande du jour, et partage la batterie entre les quartiers au prorata
du manque du jour (demande moins production). Elle ne regarde pas la prévision.
"""

ZONES = ("Nord", "Sud")


def decider(etat):
    manques = {z: max(0, etat["foyers"][z] + etat["activite"][z] - etat["production"][z]) for z in ZONES}
    surplus = sum(max(0, etat["production"][z] - etat["foyers"][z] - etat["activite"][z]) for z in ZONES)
    total = sum(manques.values())
    if total == 0:
        return {"achat": 0, "decharge": {z: 0 for z in ZONES}}
    pris = min(etat["batterie"], total)
    decharge = {z: pris * manques[z] // total for z in ZONES}
    besoin = max(0, total - surplus - sum(decharge.values()))
    return {"achat": min(etat["achat_max"], etat["achat_restant"], besoin), "decharge": decharge}
