"""Simulateur du défi de test « jouet plancher » : le jouet, où un piège « plancher » efface la perte du jour.

Un scénario dont les trois pièges valent « plancher » a une perte nulle quelle que soit la règle : la
référence y est au plancher de l'objectif (0), et le défi est épuisé si une suite masquée n'a que ceux-là.
"""

VERSION = "1"
ZONES = ("Z",)
MESURES = ("perte", "cout", "casse")
DUREE = 3
ACTION_MIN = 0
ACTION_MAX = 5
PLANCHER = "plancher"


def initial(scenario):
    pieges = tuple(scenario["pieges"])
    if len(pieges) != DUREE:
        raise ValueError(f"il faut {DUREE} pièges (None pour aucun), reçu {len(pieges)}")
    return {"pieges": pieges, "actions": ()}


def termine(etat):
    return len(etat["actions"]) >= DUREE


def observer(etat):
    return {"jour": len(etat["actions"]) + 1}


def avancer(etat, action):
    if termine(etat):
        raise ValueError("le défi est terminé")
    est_entier = isinstance(action, int) and not isinstance(action, bool)
    if not est_entier or not ACTION_MIN <= action <= ACTION_MAX:
        raise ValueError(f"action hors limites : {action!r} (entier de {ACTION_MIN} à {ACTION_MAX})")
    return {"pieges": etat["pieges"], "actions": etat["actions"] + (action,)}


def mesures(etat):
    actions = etat["actions"]
    casse = sum(1 for a, p in zip(actions, etat["pieges"]) if p is not None and a == p)
    return {
        "perte": {"Z": sum(ACTION_MAX - a for a, p in zip(actions, etat["pieges"]) if p != PLANCHER)},
        "cout": {"Z": sum(actions)},
        "casse": {"Z": casse},
    }
