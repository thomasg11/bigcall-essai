"""Règle d'admission : compare le bilan d'une règle candidate à celui de la référence, selon la charte.

L'objectif est jugé sur le pire épisode (le maximum, sur les scénarios, de sa mesure). En zone « * », sa
valeur dans un scénario est celle de la mesure sans zone si elle existe, sinon la somme de ses zones
(« toutes zones confondues ») : cela vaut pour toute mesure entière positive ou nulle. Chaque
garde-fou est comparé scénario par scénario : par zone (portée « zone ») ou sur la somme des zones
(portée « total »). Toute hausse, même de 1, cède. Un contrôle sur des totaux de la suite masquerait
une aggravation dans un épisode : il n'y en a aucun ici. Tout vient de la charte, rien du domaine.
"""

from dataclasses import dataclass

ZONE_GLOBALE = "*"
MOTIF_ADMIS = "admis"
MOTIF_OBJECTIF = "objectif non réduit"
MOTIF_GARDE_FOU = "garde-fou"


@dataclass(frozen=True)
class Cede:
    garde_fou: str
    zone: str
    scenario: str
    avant: int
    apres: int


@dataclass(frozen=True)
class Decision:
    admis: bool
    objectif_reference: int
    objectif_candidat: int
    cedes: tuple[Cede, ...]
    motif: str


def comparer(charte: dict, reference: dict, candidat: dict, strict: bool = True) -> Decision:
    """Décide si le candidat est admis face à la référence (`strict=False` : égalité admise)."""
    _exiger_memes_scenarios(reference, candidat)
    objectif = charte["objectif"]
    obj_ref = _pire_episode(reference, objectif["mesure"], objectif["zone"], "référence")
    obj_cand = _pire_episode(candidat, objectif["mesure"], objectif["zone"], "candidat")
    reduit = obj_cand < obj_ref if strict else obj_cand <= obj_ref
    cedes = tuple(sorted(
        (c for gf in charte["garde_fous"] for c in _cedes_du_garde_fou(gf, reference, candidat)),
        key=lambda c: (c.garde_fou, c.zone, c.scenario),
    ))
    motif = MOTIF_GARDE_FOU if cedes else (MOTIF_ADMIS if reduit else MOTIF_OBJECTIF)
    return Decision(admis=motif == MOTIF_ADMIS, objectif_reference=obj_ref,
                    objectif_candidat=obj_cand, cedes=cedes, motif=motif)


def _exiger_memes_scenarios(reference: dict, candidat: dict) -> None:
    if set(reference) != set(candidat):
        seuls_ref = sorted(set(reference) - set(candidat))
        seuls_cand = sorted(set(candidat) - set(reference))
        raise ValueError(f"les deux bilans n'ont pas les mêmes scénarios (seulement dans la référence : "
                         f"{seuls_ref} ; seulement dans le candidat : {seuls_cand})")


def _valeurs(bilan: dict, scenario: str, mesure: str, cote: str) -> dict:
    mesures = bilan[scenario]
    if mesure not in mesures:
        raise ValueError(f"bilan {cote} : la mesure {mesure!r} manque au scénario {scenario!r}")
    return mesures[mesure]


def _valeur(bilan: dict, scenario: str, mesure: str, zone: str, cote: str) -> int:
    valeurs = _valeurs(bilan, scenario, mesure, cote)
    if zone not in valeurs:
        raise ValueError(f"bilan {cote} : la zone {zone!r} manque à la mesure {mesure!r} "
                         f"du scénario {scenario!r}")
    return valeurs[zone]


def valeur_objectif(valeurs: dict, zone: str) -> int | None:
    """Valeur d'une mesure ({zone: valeur}) pour la zone de l'objectif, ou None si elle manque.

    Zone « * » : la valeur sans zone si la mesure en a une, sinon la somme de ses zones.
    """
    if zone in valeurs:
        return valeurs[zone]
    if zone == ZONE_GLOBALE and valeurs:
        return sum(valeurs.values())
    return None


def _valeur_objectif(bilan: dict, scenario: str, mesure: str, zone: str, cote: str) -> int:
    valeur = valeur_objectif(_valeurs(bilan, scenario, mesure, cote), zone)
    if valeur is None:
        raise ValueError(f"bilan {cote} : la zone {zone!r} manque à la mesure {mesure!r} "
                         f"du scénario {scenario!r}")
    return valeur


def _pire_episode(bilan: dict, mesure: str, zone: str, cote: str) -> int:
    if not bilan:
        raise ValueError(f"bilan {cote} vide : aucun scénario à comparer")
    return max(_valeur_objectif(bilan, s, mesure, zone, cote) for s in bilan)


def _cedes_du_garde_fou(garde_fou: dict, reference: dict, candidat: dict) -> list[Cede]:
    nom, mesure = garde_fou["nom"], garde_fou["mesure"]
    comparer_scenario = _par_total if garde_fou["portee"] == "total" else _par_zone
    return [Cede(nom, zone, scenario, avant, apres)
            for scenario in sorted(reference)
            for zone, avant, apres in comparer_scenario(reference, candidat, scenario, mesure)
            if apres > avant]


def _par_total(reference: dict, candidat: dict, scenario: str, mesure: str) -> list[tuple]:
    avant = sum(_valeurs(reference, scenario, mesure, "référence").values())
    apres = sum(_valeurs(candidat, scenario, mesure, "candidat").values())
    return [(ZONE_GLOBALE, avant, apres)]


def _par_zone(reference: dict, candidat: dict, scenario: str, mesure: str) -> list[tuple]:
    zones = sorted(set(_valeurs(reference, scenario, mesure, "référence"))
                   | set(_valeurs(candidat, scenario, mesure, "candidat")))
    return [(zone,
             _valeur(reference, scenario, mesure, zone, "référence"),
             _valeur(candidat, scenario, mesure, zone, "candidat"))
            for zone in zones]
