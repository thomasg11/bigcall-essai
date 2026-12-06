"""Scénarios du bassin d'archive : apports quotidiens fictifs sur 90 jours (portage d'EAU-004).

Un scénario s'écrit {"nom": str, "apports": [[a, b], …]}. Une graine s'écrit
[graine_aleatoire, fenetres_A, fenetres_B], chaque fenêtre étant [debut, fin, baisse_en_pourcent].
"""

import random

DUREE = 90
DEBITS_MOYENS = (37, 31)
BRUIT = 6
# Sécheresses d'entraînement de `defi.scenarios("train")` : (graine, début, durée, sévérité).
ENTRAINEMENT_DEFI = ((104, 24, 55, 60), (123, 17, 62, 70), (155, 32, 48, 62))
# Sécheresses d'entraînement ajoutées par EAU-004 : (graine, fenêtres A, fenêtres B).
ENTRAINEMENT_EAU004 = (
    (4501, ((16, 84, 76),), ((35, 57, 38),)),
    (4502, ((29, 55, 33),), ((16, 84, 76),)),
    (4503, ((8, 44, 74),), ((44, 87, 74),)),
)


def publics() -> list[dict]:
    """Les six scénarios d'entraînement d'EAU-004 (`eau004.training()`)."""
    return _entrainement_defi() + generer(ENTRAINEMENT_EAU004, "ea004-train")


def generer(graines: list, etiquette: str = "graine") -> list[dict]:
    """Un scénario par graine, nommé `<etiquette>-<rang>` (portage de `eau004.generate`)."""
    return [
        {"nom": f"{etiquette}-{i}", "apports": _apports(graine, fenetres_a, fenetres_b)}
        for i, (graine, fenetres_a, fenetres_b) in enumerate(graines, 1)
    ]


def _apports(graine: int, fenetres_a, fenetres_b) -> list[list[int]]:
    alea = random.Random(graine)
    apports = []
    for jour in range(DUREE):
        apports.append([
            max(0, moyen * (100 - _baisse(fenetres, jour)) // 100 + alea.randint(-BRUIT, BRUIT))
            for moyen, fenetres in zip(DEBITS_MOYENS, (fenetres_a, fenetres_b))
        ])
    return apports


def _baisse(fenetres, jour: int) -> int:
    return max((baisse for debut, fin, baisse in fenetres if debut <= jour < fin), default=0)


def _entrainement_defi() -> list[dict]:
    scenarios = []
    for i, (graine, debut, duree, severite) in enumerate(ENTRAINEMENT_DEFI, 1):
        alea = random.Random(graine)
        apports = []
        for jour in range(DUREE):
            baisse = severite if debut <= jour < debut + duree else 0
            apports.append([max(0, moyen * (100 - baisse) // 100 + alea.randint(-BRUIT, BRUIT))
                            for moyen in DEBITS_MOYENS])
        scenarios.append({"nom": f"train-{i}", "apports": apports})
    return scenarios
