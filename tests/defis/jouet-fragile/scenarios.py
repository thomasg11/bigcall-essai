"""Scénarios du défi de test « jouet fragile »."""

SANS_PIEGE = [None, None, None]


def publics():
    return [
        {"nom": "calme-1", "pieges": list(SANS_PIEGE)},
        {"nom": "calme-2", "pieges": list(SANS_PIEGE)},
    ]


def generer(graines):
    return [_scenario(i, g) for i, g in enumerate(graines, start=1)]


def _scenario(i, graine):
    if isinstance(graine, dict):
        return {"nom": graine["nom"], "pieges": list(graine["pieges"])}
    return {"nom": f"graine-{i}", "pieges": list(graine) if isinstance(graine, list) else list(SANS_PIEGE)}
