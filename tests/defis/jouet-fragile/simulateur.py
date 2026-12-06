"""Simulateur du défi de test « jouet fragile » : le jouet, avec des pannes provoquées par les pièges."""

VERSION = "1"
ZONES = ("Z",)
MESURES = ("perte", "cout", "casse")
DUREE = 3
ACTION_MIN = 0
ACTION_MAX = 5


def initial(scenario):
    pieges = tuple(scenario["pieges"])
    if len(pieges) != DUREE:
        raise ValueError(f"il faut {DUREE} pièges (None pour aucun), reçu {len(pieges)}")
    return {"pieges": pieges, "actions": ()}


def termine(etat):
    return len(etat["actions"]) >= DUREE


def observer(etat):
    return {"jour": len(etat["actions"]) + 1, "alerte": "alerte" in etat["pieges"]}


def avancer(etat, action):
    if "panne" in etat["pieges"]:
        raise TypeError("panne du simulateur")
    if "fragile" in etat["pieges"] and action == ACTION_MAX:
        raise TypeError("action mal formée laissée passer")
    est_entier = isinstance(action, int) and not isinstance(action, bool)
    if not est_entier or not ACTION_MIN <= action <= ACTION_MAX:
        raise ValueError(f"action hors limites : {action!r}")
    return {"pieges": etat["pieges"], "actions": etat["actions"] + (action,)}


def mesures(etat):
    actions = etat["actions"]
    casse = sum(1 for a, p in zip(actions, etat["pieges"]) if p is not None and a == p)
    return {
        "perte": {"Z": sum(ACTION_MAX - a for a in actions)},
        "cout": {"Z": sum(actions)},
        "casse": {"Z": casse},
    }
