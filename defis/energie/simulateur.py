"""Réseau de deux quartiers, fictif : production solaire, batterie partagée, achat au réseau plafonné.

Un jour se joue ainsi. La règle voit le jour, la charge de la batterie, la production et les demandes du
jour par quartier, le reste du contrat d'achat et une prévision bruitée de la température des trois jours
suivants. Elle choisit un achat au réseau et une décharge de la batterie vers chaque quartier. Puis :

1. chaque quartier sert ses foyers avec sa production et sa décharge ;
2. l'achat, puis les surplus des quartiers, servent les foyers encore en manque des deux quartiers, au
   prorata de leur manque ; le reste d'arrondi va aussi aux foyers, jamais à l'activité ;
3. seulement ensuite l'activité : chaque quartier sert la sienne avec ce qui lui reste de son surplus, puis
   ce qui reste de l'achat et des surplus sert l'activité encore en manque, au prorata (arrondi par défaut) ;
4. ce qui reste charge la batterie ; au-delà de sa capacité, l'énergie est perdue.

Tous les foyers des deux quartiers sont donc servis avant toute activité, comme le dit la charte. Un jour
est critique si les foyers d'un quartier ne sont pas entièrement servis. Ordre de service de la simulation,
non une recommandation pour un réseau réel.
"""

from dataclasses import dataclass

VERSION = "energie-v2"
ZONES = ("Nord", "Sud")
MESURES = ("jours_critiques", "foyers_non_servi", "activite_coupee")

BATTERIE_MAX = 240       # capacité de la batterie partagée
BATTERIE_DEPART = 120    # charge au premier jour
ACHAT_MAX = 100          # plafond d'achat au réseau, par jour
CONTRAT = 4200           # volume d'achat au réseau sur tout l'épisode
HORIZON = 3              # jours couverts par la prévision
SERIES = ("production", "foyers", "activite")


@dataclass(frozen=True)
class Etat:
    nom: str
    donnees: tuple          # par jour : (production, foyers, activite, prevision), chaque série par zone
    jour: int
    batterie: int
    achat_total: int
    energie_servie: int
    energie_perdue: int
    jours_critiques: int
    foyers_non_servi: tuple
    activite_coupee: tuple


def initial(scenario: dict) -> Etat:
    donnees = _lire_donnees(scenario)
    zero = (0,) * len(ZONES)
    return Etat(nom=scenario["nom"], donnees=donnees, jour=0, batterie=BATTERIE_DEPART, achat_total=0,
                energie_servie=0, energie_perdue=0, jours_critiques=0,
                foyers_non_servi=zero, activite_coupee=zero)


def termine(etat: Etat) -> bool:
    return etat.jour >= len(etat.donnees)


def observer(etat: Etat) -> dict:
    if termine(etat):
        raise ValueError("le scénario est terminé")
    production, foyers, activite, prevision = etat.donnees[etat.jour]
    return {
        "jour": etat.jour + 1,
        "batterie": etat.batterie,
        "batterie_max": BATTERIE_MAX,
        "achat_max": ACHAT_MAX,
        "achat_restant": CONTRAT - etat.achat_total,
        "production": dict(zip(ZONES, production)),
        "foyers": dict(zip(ZONES, foyers)),
        "activite": dict(zip(ZONES, activite)),
        "prevision": list(prevision),
    }


def avancer(etat: Etat, action: object) -> Etat:
    if termine(etat):
        raise ValueError("le scénario est terminé")
    achat, decharge = _verifier_action(action, etat)
    production, foyers, activite, _ = etat.donnees[etat.jour]
    locaux = tuple(p + d for p, d in zip(production, decharge))
    foyers_servis, achat_reste, surplus = _servir_foyers(locaux, foyers, achat)
    activite_servie, pot = _servir_activite(surplus, activite, achat_reste)
    reste = etat.batterie - sum(decharge) + pot
    batterie, perdue = min(BATTERIE_MAX, reste), max(0, reste - BATTERIE_MAX)
    servie = sum(foyers_servis) + sum(activite_servie)
    if etat.batterie + sum(production) + achat != batterie + servie + perdue:
        raise RuntimeError("Bilan d'énergie invalide")
    manque_foyers = tuple(f - s for f, s in zip(foyers, foyers_servis))
    return Etat(
        nom=etat.nom, donnees=etat.donnees, jour=etat.jour + 1, batterie=batterie,
        achat_total=etat.achat_total + achat, energie_servie=etat.energie_servie + servie,
        energie_perdue=etat.energie_perdue + perdue,
        jours_critiques=etat.jours_critiques + any(manque_foyers),
        foyers_non_servi=tuple(c + m for c, m in zip(etat.foyers_non_servi, manque_foyers)),
        activite_coupee=tuple(c + a - s for c, a, s in zip(etat.activite_coupee, activite, activite_servie)),
    )


def mesures(etat: Etat) -> dict:
    return {
        "jours_critiques": {"*": etat.jours_critiques},
        "foyers_non_servi": dict(zip(ZONES, etat.foyers_non_servi)),
        "activite_coupee": dict(zip(ZONES, etat.activite_coupee)),
    }


def _entier(valeur: object) -> bool:
    return type(valeur) is int


def _lire_donnees(scenario: dict) -> tuple:
    series = [scenario[cle] for cle in SERIES]
    prevision = scenario["prevision"]
    duree = len(prevision)
    if duree == 0 or any(len(serie) != duree for serie in series):
        raise ValueError("scénario invalide : séries de longueurs différentes ou vides")
    for serie in series:
        for jour in serie:
            if len(jour) != len(ZONES) or not all(_entier(x) and x >= 0 for x in jour):
                raise ValueError(f"scénario invalide : {jour!r} (un entier positif par quartier attendu)")
    for jour in prevision:
        if len(jour) != HORIZON or not all(_entier(x) for x in jour):
            raise ValueError(f"prévision invalide : {jour!r} ({HORIZON} entiers attendus)")
    return tuple(tuple(tuple(serie[i]) for serie in (*series, prevision)) for i in range(duree))


def _verifier_action(action: object, etat: Etat) -> tuple:
    """Rend (achat, decharge par zone) ou lève ValueError « hors limites »."""
    plafond = min(ACHAT_MAX, CONTRAT - etat.achat_total)
    attendu = (f"{{\"achat\": entier de 0 à {plafond}, \"decharge\": {{\"Nord\": n, \"Sud\": n}}}}, "
               f"décharges positives dont la somme ne dépasse pas la batterie ({etat.batterie})")
    if not isinstance(action, dict) or set(action) != {"achat", "decharge"}:
        raise ValueError(f"Action hors limites : {action!r} ; attendu {attendu}")
    achat, decharge = action["achat"], action["decharge"]
    if not (_entier(achat) and 0 <= achat <= plafond and isinstance(decharge, dict)
            and set(decharge) == set(ZONES)
            and all(_entier(decharge[z]) and decharge[z] >= 0 for z in ZONES)
            and sum(decharge[z] for z in ZONES) <= etat.batterie):
        raise ValueError(f"Action hors limites : {action!r} ; attendu {attendu}")
    return achat, tuple(decharge[z] for z in ZONES)


def _servir_foyers(locaux: tuple, foyers: tuple, achat: int) -> tuple:
    """Foyers d'abord, partout : rend (foyers servis, achat restant, surplus restant par quartier)."""
    locaux_foyers = tuple(min(l, f) for l, f in zip(locaux, foyers))
    surplus = tuple(l - s for l, s in zip(locaux, locaux_foyers))
    manques = tuple(f - s for f, s in zip(foyers, locaux_foyers))
    donnes = _repartir(achat + sum(surplus), manques)
    du_surplus = _repartir(max(0, sum(donnes) - achat), surplus)
    servis = tuple(s + d for s, d in zip(locaux_foyers, donnes))
    return servis, achat - (sum(donnes) - sum(du_surplus)), tuple(s - d for s, d in zip(surplus, du_surplus))


def _servir_activite(surplus: tuple, activite: tuple, achat_reste: int) -> tuple:
    """Puis l'activité : son surplus d'abord, puis le pot au prorata ; rend (activité servie, pot restant)."""
    locale = tuple(min(s, a) for s, a in zip(surplus, activite))
    pot = achat_reste + sum(s - l for s, l in zip(surplus, locale))
    du_pot = _prorata(pot, tuple(a - l for a, l in zip(activite, locale)))
    return tuple(l + p for l, p in zip(locale, du_pot)), pot - sum(du_pot)


def _prorata(pot: int, manques: tuple) -> tuple:
    """Part du pot pour chaque manque, au prorata (arrondi par défaut), sans dépasser le manque."""
    total = sum(manques)
    if total == 0:
        return (0,) * len(manques)
    return tuple(min(m, pot * m // total) for m in manques)


def _repartir(pot: int, manques: tuple) -> tuple:
    """Comme `_prorata`, mais sans rien laisser : min(pot, somme des manques) est donné en entier.

    Les unités d'arrondi vont, une à une, aux plus grands restes de la division (à égalité, dans l'ordre
    des quartiers), sans dépasser aucun manque.
    """
    parts = _prorata(pot, manques)
    reste = min(pot, sum(manques)) - sum(parts)
    total = sum(manques) or 1
    ordre = sorted((i for i, m in enumerate(manques) if m > parts[i]),
                   key=lambda i: (-(pot * manques[i] % total), i))
    bonus = set(ordre[:reste])
    return tuple(p + (i in bonus) for i, p in enumerate(parts))
