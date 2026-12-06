"""Scénarios du défi jouet plancher (ceux du jouet)."""

SANS_PIEGE = [None, None, None]


def publics():
    return [
        {"nom": "calme-1", "pieges": list(SANS_PIEGE)},
        {"nom": "calme-2", "pieges": list(SANS_PIEGE)},
    ]


def generer(graines):
    return [
        {"nom": f"graine-{i}", "pieges": list(g) if isinstance(g, list) else list(SANS_PIEGE)}
        for i, g in enumerate(graines, start=1)
    ]
