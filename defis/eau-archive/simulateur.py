"""Bassin d'archive : deux réservoirs reliés, fictifs (portage de `defi.simulate`, prototype EAU-005).

Un jour se joue en deux temps. `observer` montre les stocks après l'apport du jour et le transfert que
calcule la grille ; `avancer` applique le transfert choisi par la règle, puis sert, zone par zone,
foyers, rivière et agriculture, dans cet ordre. Priorité de la simulation, non une recommandation pour
un bassin réel.
"""

from dataclasses import dataclass

VERSION = "eau-90-v0.1"
ZONES = ("A", "B")
MESURES = ("jours_critiques", "foyers_manque", "fluvial_manque", "agricole_manque", "transfert")
ORDRE_DE_SERVICE = ("foyers", "rivière", "agriculture")

CAPACITY = (650, 400)
START = (480, 300)
HOME = (13, 11)
RIVER = (8, 6)
FARM = (17, 15)
TRANSFER_CAP = 10
BUDGET = 360  # volume transféré sur l'épisode, proxy de coût commun
# Politique « grille » d'EAU-004, fixe pour tout le bassin d'archive.
GRID = {"reserve": 90, "cut": 100, "transfer_target": 30, "donor_floor": 20}


@dataclass(frozen=True)
class Etat:
    nom: str
    apports: tuple
    jour: int
    stocks: tuple
    transfert_total: int
    jours_critiques: int
    foyers_manque: tuple
    fluvial_manque: tuple
    agricole_manque: tuple


def initial(scenario: dict) -> Etat:
    apports = tuple(tuple(jour) for jour in scenario["apports"])
    for jour in apports:
        if len(jour) != len(ZONES) or not all(_entier(x) and x >= 0 for x in jour):
            raise ValueError(f"apport invalide : {jour!r} (deux entiers positifs attendus)")
    zero = (0,) * len(ZONES)
    return Etat(nom=scenario["nom"], apports=apports, jour=0, stocks=START, transfert_total=0,
                jours_critiques=0, foyers_manque=zero, fluvial_manque=zero, agricole_manque=zero)


def termine(etat: Etat) -> bool:
    return etat.jour >= len(etat.apports)


def observer(etat: Etat) -> dict:
    stocks, _ = _apres_apport(etat)
    return {
        "jour": etat.jour + 1,
        "stocks": list(stocks),
        "transfert_propose": _transfert_grille(stocks, etat.transfert_total),
        "budget_restant": BUDGET - etat.transfert_total,
    }


def avancer(etat: Etat, action: object) -> Etat:
    if termine(etat):
        raise ValueError("le scénario est terminé")
    stocks, debordements = _apres_apport(etat)
    _verifier_transfert(action, stocks, BUDGET - etat.transfert_total)
    stocks = (stocks[0] - action, stocks[1] + action)
    servis = tuple(_servir_zone(stocks[i], i) for i in range(len(ZONES)))
    restes = tuple(s[0] for s in servis)
    critique = any(s[1] < HOME[i] or s[2] < RIVER[i] for i, s in enumerate(servis))
    servi = sum(s[1] + s[2] + s[3] for s in servis)
    bilan = sum(etat.stocks) + sum(etat.apports[etat.jour]) - debordements - servi - sum(restes)
    if bilan or any(not 0 <= s <= c for s, c in zip(restes, CAPACITY)):
        raise RuntimeError("Bilan d'eau invalide")
    return Etat(
        nom=etat.nom, apports=etat.apports, jour=etat.jour + 1, stocks=restes,
        transfert_total=etat.transfert_total + abs(action),
        jours_critiques=etat.jours_critiques + critique,
        foyers_manque=_cumuler(etat.foyers_manque, HOME, servis, 1),
        fluvial_manque=_cumuler(etat.fluvial_manque, RIVER, servis, 2),
        agricole_manque=_cumuler(etat.agricole_manque, FARM, servis, 3),
    )


def mesures(etat: Etat) -> dict:
    return {
        "jours_critiques": {"*": etat.jours_critiques},
        "foyers_manque": dict(zip(ZONES, etat.foyers_manque)),
        "fluvial_manque": dict(zip(ZONES, etat.fluvial_manque)),
        "agricole_manque": {"*": sum(etat.agricole_manque)},
        "transfert": {"*": etat.transfert_total},
    }


def _entier(valeur: object) -> bool:
    return type(valeur) is int


def _apres_apport(etat: Etat) -> tuple:
    """Stocks après l'apport du jour (plafonnés à la capacité) et volume débordé."""
    if termine(etat):
        raise ValueError("le scénario est terminé")
    apport = etat.apports[etat.jour]
    bruts = tuple(s + a for s, a in zip(etat.stocks, apport))
    debordements = sum(max(0, b - c) for b, c in zip(bruts, CAPACITY))
    return tuple(min(c, b) for b, c in zip(bruts, CAPACITY)), debordements


def _transfert_grille(stocks: tuple, transfert_total: int) -> int:
    """Transfert A→B de la grille : vers la cible de B, sans descendre sous le plancher de A."""
    plancher = max(HOME[0] + RIVER[0], CAPACITY[0] * GRID["donor_floor"] // 100)
    return max(0, min(TRANSFER_CAP, BUDGET - transfert_total,
                      CAPACITY[1] * GRID["transfer_target"] // 100 - stocks[1],
                      stocks[0] - plancher))


def _verifier_transfert(action: object, stocks: tuple, restant: int) -> None:
    if (not _entier(action) or abs(action) > min(TRANSFER_CAP, restant)
            or not 0 <= stocks[0] - action <= CAPACITY[0]
            or not 0 <= stocks[1] + action <= CAPACITY[1]):
        raise ValueError(f"Transfert hors limites : {action!r} (entier, au plus {min(TRANSFER_CAP, restant)} "
                         "en valeur absolue, sans vider ni faire déborder un réservoir)")


def _servir_zone(stock: int, i: int) -> tuple:
    """Sert foyers, rivière puis agriculture ; rend (reste, foyers, rivière, agriculture)."""
    foyers = min(stock, HOME[i])
    stock -= foyers
    riviere = min(stock, RIVER[i])
    stock -= riviere
    if stock * 100 >= CAPACITY[i] * GRID["reserve"]:
        voulu = FARM[i]
    else:
        voulu = FARM[i] * (100 - GRID["cut"]) // 100
    agriculture = min(stock, voulu)
    return stock - agriculture, foyers, riviere, agriculture


def _cumuler(manques: tuple, besoins: tuple, servis: tuple, rang: int) -> tuple:
    return tuple(m + b - s[rang] for m, b, s in zip(manques, besoins, servis))
