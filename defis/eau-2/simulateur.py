"""Bassin EAU 2 : les deux réservoirs du bassin d'archive et un bassin tampon partagé, fictifs.

Le code du bassin reprend celui de `defis/eau-archive/simulateur.py` (copie adaptée : les deux défis
restent autonomes), avec les mêmes constantes. Un jour se joue ainsi :

1. apport du jour ; ce qui dépasse la capacité d'un réservoir déborde dans le tampon, automatiquement
   et sans coût (A d'abord, puis B), dans la limite de sa place ; le reste est perdu ;
2. `observer` montre ce moment-là ; la règle rend son action ;
3. pompages : `depuis_tampon` (tampon → réservoir) ne rend que l'eau présente dans le tampon au début du
   jour, après la capture (pas de relais) ; `vers_tampon` (réservoir → tampon) est crédité ensuite ;
4. transfert entre réservoirs ;
5. service de chaque zone : foyers, rivière, agriculture, dans cet ordre.

Priorité de la simulation, non une recommandation pour un bassin réel.
"""

from dataclasses import dataclass

VERSION = "eau-2-v0.1"
ZONES = ("A", "B")
MESURES = ("jours_critiques", "foyers_manque", "fluvial_manque", "agricole_manque", "transfert")
ORDRE_DE_SERVICE = ("foyers", "rivière", "agriculture")

# Constantes du bassin d'archive (figées par le test de continuité).
CAPACITY = (650, 400)
START = (480, 300)
HOME = (13, 11)
RIVER = (8, 6)
FARM = (17, 15)
TRANSFER_CAP = 10
BUDGET = 360  # volume transféré et pompé sur l'épisode, proxy de coût commun
GRID = {"reserve": 90, "cut": 100, "transfer_target": 30, "donor_floor": 20}

# Paramètres propres au tampon (réglables, voir le README).
TAMPON_CAPACITE = 150
TAMPON_DEPART = 0
POMPAGE_MAX = 8  # par jour, par zone et par sens
COUT_POMPAGE = 2  # unités de budget par unité pompée
CLES_ACTION = ("transfert", "vers_tampon", "depuis_tampon")


@dataclass(frozen=True)
class Etat:
    nom: str
    apports: tuple
    jour: int
    stocks: tuple
    tampon: int
    budget_utilise: int
    transfert_total: int
    jours_critiques: int
    foyers_manque: tuple
    fluvial_manque: tuple
    agricole_manque: tuple


@dataclass(frozen=True)
class Action:
    transfert: int
    vers_tampon: tuple
    depuis_tampon: tuple

    @property
    def cout(self) -> int:
        return abs(self.transfert) + COUT_POMPAGE * (sum(self.vers_tampon) + sum(self.depuis_tampon))


def initial(scenario: dict) -> Etat:
    apports = tuple(tuple(jour) for jour in scenario["apports"])
    for jour in apports:
        if len(jour) != len(ZONES) or not all(_entier(x) and x >= 0 for x in jour):
            raise ValueError(f"apport invalide : {jour!r} (deux entiers positifs attendus)")
    zero = (0,) * len(ZONES)
    return Etat(nom=scenario["nom"], apports=apports, jour=0, stocks=START, tampon=TAMPON_DEPART,
                budget_utilise=0, transfert_total=0, jours_critiques=0,
                foyers_manque=zero, fluvial_manque=zero, agricole_manque=zero)


def termine(etat: Etat) -> bool:
    return etat.jour >= len(etat.apports)


def observer(etat: Etat) -> dict:
    stocks, tampon, _ = _apres_apport(etat)
    return {
        "jour": etat.jour + 1,
        "stocks": list(stocks),
        "tampon": tampon,
        "transfert_propose": _transfert_grille(stocks, etat.budget_utilise),
        "budget_restant": BUDGET - etat.budget_utilise,
    }


def avancer(etat: Etat, action: object) -> Etat:
    if termine(etat):
        raise ValueError("le scénario est terminé")
    stocks, tampon, perdu = _apres_apport(etat)
    choix = _lire_action(action)
    _verifier_action(choix, stocks, tampon, BUDGET - etat.budget_utilise)
    stocks, tampon = _pomper(stocks, tampon, choix)
    stocks = (stocks[0] - choix.transfert, stocks[1] + choix.transfert)
    servis = tuple(_servir_zone(stocks[i], i) for i in range(len(ZONES)))
    restes = tuple(s[0] for s in servis)
    _verifier_bilan(etat, perdu, servis, restes, tampon)
    critique = any(s[1] < HOME[i] or s[2] < RIVER[i] for i, s in enumerate(servis))
    return Etat(
        nom=etat.nom, apports=etat.apports, jour=etat.jour + 1, stocks=restes, tampon=tampon,
        budget_utilise=etat.budget_utilise + choix.cout,
        transfert_total=etat.transfert_total + abs(choix.transfert),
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
    """Stocks après l'apport (plafonnés), tampon après capture du débordement, volume perdu."""
    if termine(etat):
        raise ValueError("le scénario est terminé")
    bruts = tuple(s + a for s, a in zip(etat.stocks, etat.apports[etat.jour]))
    tampon, perdu = etat.tampon, 0
    for brut, capacite in zip(bruts, CAPACITY):
        surplus = max(0, brut - capacite)
        capte = min(surplus, TAMPON_CAPACITE - tampon)
        tampon, perdu = tampon + capte, perdu + surplus - capte
    return tuple(min(c, b) for b, c in zip(bruts, CAPACITY)), tampon, perdu


def _transfert_grille(stocks: tuple, budget_utilise: int) -> int:
    """Transfert A→B de la grille : vers la cible de B, sans descendre sous le plancher de A."""
    plancher = max(HOME[0] + RIVER[0], CAPACITY[0] * GRID["donor_floor"] // 100)
    return max(0, min(TRANSFER_CAP, BUDGET - budget_utilise,
                      CAPACITY[1] * GRID["transfer_target"] // 100 - stocks[1],
                      stocks[0] - plancher))


def _hors_limites(detail: str) -> ValueError:
    return ValueError(f"Action hors limites : {detail}")


def _lire_action(action: object) -> Action:
    """Forme de l'action : un dict aux trois clés exactes, entiers positifs (transfert : signé)."""
    if not isinstance(action, dict) or set(action) != set(CLES_ACTION):
        raise _hors_limites(f"{action!r} (un dict aux clés {', '.join(CLES_ACTION)} attendu)")
    if not _entier(action["transfert"]):
        raise _hors_limites(f"transfert {action['transfert']!r} (entier attendu)")
    pompages = []
    for cle in CLES_ACTION[1:]:
        valeur = action[cle]
        if (not isinstance(valeur, (list, tuple)) or len(valeur) != len(ZONES)
                or not all(_entier(x) and 0 <= x <= POMPAGE_MAX for x in valeur)):
            raise _hors_limites(f"{cle} {valeur!r} (deux entiers de 0 à {POMPAGE_MAX} attendus)")
        pompages.append(tuple(valeur))
    return Action(action["transfert"], pompages[0], pompages[1])


def _verifier_action(choix: Action, stocks: tuple, tampon: int, restant: int) -> None:
    if choix.cout > restant:
        raise _hors_limites(f"coût {choix.cout} au-delà du budget restant {restant}")
    if abs(choix.transfert) > TRANSFER_CAP:
        raise _hors_limites(f"transfert {choix.transfert} (au plus {TRANSFER_CAP} en valeur absolue)")
    if any(v > s for v, s in zip(choix.vers_tampon, stocks)):
        raise _hors_limites("vers_tampon prend plus que le stock du réservoir")
    if sum(choix.depuis_tampon) > tampon:
        # Pas de relais : on ne rend que l'eau déjà dans le tampon au début du jour (après la capture).
        raise _hors_limites(f"depuis_tampon rend {sum(choix.depuis_tampon)}, le tampon n'en a que {tampon}")
    pompes, tampon_apres = _pomper(stocks, tampon, choix)
    if not 0 <= tampon_apres <= TAMPON_CAPACITE:
        raise _hors_limites(f"le tampon finirait à {tampon_apres} (de 0 à {TAMPON_CAPACITE})")
    apres = (pompes[0] - choix.transfert, pompes[1] + choix.transfert)
    if any(not 0 <= s <= c for s, c in zip(pompes + apres, CAPACITY + CAPACITY)):
        raise _hors_limites("un réservoir serait vidé sous 0 ou au-dessus de sa capacité")


def _pomper(stocks: tuple, tampon: int, choix: Action) -> tuple:
    """Pompages simultanés : rend (stocks, tampon) après les deux sens."""
    nets = tuple(d - v for v, d in zip(choix.vers_tampon, choix.depuis_tampon))
    return tuple(s + n for s, n in zip(stocks, nets)), tampon - sum(nets)


def _verifier_bilan(etat: Etat, perdu: int, servis: tuple, restes: tuple, tampon: int) -> None:
    servi = sum(s[1] + s[2] + s[3] for s in servis)
    entree = sum(etat.stocks) + etat.tampon + sum(etat.apports[etat.jour])
    if (entree - perdu - servi - sum(restes) - tampon
            or any(not 0 <= s <= c for s, c in zip(restes, CAPACITY))
            or not 0 <= tampon <= TAMPON_CAPACITE):
        raise RuntimeError("Bilan d'eau invalide")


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
