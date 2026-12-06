"""Page des résultats : rassemble les verdicts publics de chaque défi dans `site/donnees.json`.

Ne lit que `defis/<defi>/charte.json`, `resultats/<defi>/registre.jsonl`, les verdicts publics
`resultats/<defi>/<empreinte>.json` et le marqueur de défi épuisé `resultats/<defi>/epuise.json` (écrit par
`verifier`, voir `moteur/epuisement.py` ; il ne vaut que pour la référence et la version de charte qu'il
nomme). N'ouvre jamais `prive/` et ne rejoue rien : aucun chiffre caché ne
peut sortir d'ici, puisque seuls des verdicts déjà publics sont lus.

Les verdicts listés sont ceux que le registre dit jugés (`promue`, `rejetée`) : chacun doit avoir son
fichier, lisible. Une entrée `écartée` (écrite par le contrôle d'écriture sur GitHub) est comptée parmi les
essais mais n'a pas de verdict publié ici : elle n'est ni une règle conforme ni une référence. Un verdict sans ligne au registre (orphelin d'une vérification interrompue) n'est pas
montré. Toute incohérence lève `ErreurDePage` : la page précédente reste en place, jamais une page partielle.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

from moteur import epuisement
from moteur.admission import ZONE_GLOBALE, valeur_objectif
from moteur.conclusion import STATUTS_JUGES
from moteur.registre import STATUTS, Registre, RegistreCorrompu

CODE_ERREUR = 2
_TEMOIN = Path("témoin")
CLES_VERDICT = {"statut", "empreinte", "auteur", "quand", "reference", "defi", "version_charte",
                "public", "cache", "reserve", "reproductible"}  # « reproductible » : false seulement
_CLES_MASQUEES = {"admis", "motif", "cedes", "raison"}
CLES_ETAGES = {"public": _CLES_MASQUEES | {"objectif_reference", "objectif_candidat", "bilans", "scenario", "jour"},
               "cache": _CLES_MASQUEES, "reserve": {"admis", "motif"}}  # réserve muette : confirmée ou non
CLES_CEDES = {"public": {"garde_fou", "zone", "scenario", "avant", "apres"},
              "cache": {"garde_fou", "zone"}, "reserve": set()}


class ErreurDePage(Exception):
    """Les données d'un défi ne se rassemblent pas : message court, destiné à l'opérateur."""


# --- point d'entrée ------------------------------------------------------------------------------

def lancer(racine: Path, sortie: Path | None = None) -> int:
    """Écrit les données de la page et rend le code de sortie (0 ou 2)."""
    racine = Path(racine)
    cible = Path(sortie) if sortie is not None else racine / "site" / "donnees.json"
    try:
        _ecrire_atomique(cible, rassembler(racine))
    except ErreurDePage as erreur:
        return _signaler(str(erreur))
    except OSError:
        return _signaler(f"lecture ou écriture impossible pendant la construction de {cible.name}")
    print(f"Page des résultats écrite : {cible}")
    return 0


def _signaler(message: str) -> int:
    print(f"Erreur du moteur : {message}", file=sys.stderr)
    return CODE_ERREUR


def rassembler(racine: Path) -> dict:
    """Les données de la page : un objet par défi, dans l'ordre des noms."""
    dossiers = sorted(c.parent for c in (Path(racine) / "defis").glob("*/charte.json"))
    return {"defis": [_defi(racine, dossier) for dossier in dossiers]}


# --- un défi -------------------------------------------------------------------------------------

def _defi(racine: Path, dossier: Path) -> dict:
    nom = dossier.name
    charte = _lire_charte(dossier / "charte.json", nom)
    resultats = Path(racine) / "resultats" / nom
    registre = Registre(resultats / "registre.jsonl")
    try:
        entrees = registre.entrees()
        reference = registre.reference(_TEMOIN)
        credits = registre.credits()
        marqueur = epuisement.lire(resultats)
    except (RegistreCorrompu, epuisement.MarqueurIllisible) as erreur:
        raise ErreurDePage(f"défi {nom} : {erreur}") from None
    nom_reference = "témoin" if reference == _TEMOIN else reference.stem
    verdicts = _verdicts(resultats, entrees, nom)
    return {
        "nom": nom,
        "ouvert": bool(charte.get("ouvert")) and bool(charte.get("signee_par")),
        "charte": charte,
        "reference": None if reference == _TEMOIN else reference.stem,
        "epuise": epuisement.vaut_pour(marqueur, nom_reference, str(charte.get("version", ""))),
        "credits": credits,
        "compteurs": {statut: sum(1 for e in entrees if e["statut"] == statut) for statut in STATUTS},
        "verdicts": verdicts,
        "lectures": {v["empreinte"]: lire_bilan(charte, (v.get("public") or {}).get("bilans")) for v in verdicts},
    }


def _lire_charte(fichier: Path, nom: str) -> dict:
    try:
        charte = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ErreurDePage(f"défi {nom} : charte illisible") from None
    if not isinstance(charte, dict):
        raise ErreurDePage(f"défi {nom} : charte illisible (un objet JSON est attendu)")
    return charte


def _verdicts(resultats: Path, entrees: list[dict], nom: str) -> list[dict]:
    """Les verdicts jugés, du plus récent au plus ancien (à égalité, le dernier inscrit d'abord)."""
    juges = [(rang, e) for rang, e in enumerate(entrees) if e["statut"] in STATUTS_JUGES]
    recents = sorted(juges, key=lambda paire: (paire[1]["quand"], paire[0]), reverse=True)
    return [_lire_verdict(resultats / f"{e['empreinte']}.json", e, nom) for _, e in recents]


def _lire_verdict(fichier: Path, entree: dict, nom: str) -> dict:
    if not fichier.is_file():
        raise ErreurDePage(f"défi {nom} : verdict manquant pour une règle jugée ({fichier.name})")
    try:
        verdict = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ErreurDePage(f"défi {nom} : verdict illisible : {fichier.name}") from None
    if not isinstance(verdict, dict) or any(verdict.get(champ) != entree[champ]
                                            for champ in ("statut", "empreinte", "auteur")):
        raise ErreurDePage(f"défi {nom} : verdict illisible : {fichier.name} ne correspond pas au registre")
    inconnue = _cle_inconnue(verdict)
    if inconnue:
        raise ErreurDePage(f"défi {nom} : verdict {fichier.name} : clé inattendue « {inconnue} », rien n'est publié")
    return verdict


def _cle_inconnue(verdict: dict) -> str | None:
    """La première clé hors de la liste blanche de `moteur/verdict.py`, ou None."""
    inconnues = sorted(set(verdict) - CLES_VERDICT)
    if "reproductible" in verdict and verdict["reproductible"] is not False:
        inconnues.append("reproductible")
    for etage, admises in CLES_ETAGES.items():
        contenu = verdict.get(etage)
        if contenu is not None and not isinstance(contenu, dict):
            inconnues.append(etage)
        elif contenu is not None:
            inconnues += [f"{etage}.{cle}" for cle in sorted(set(contenu) - admises)]
            cedes = contenu.get("cedes") or []
            inconnues += [f"{etage}.cedes" for cede in (cedes if isinstance(cedes, list) else [cedes])
                          if not isinstance(cede, dict) or set(cede) - CLES_CEDES[etage]]
    return inconnues[0] if inconnues else None


# --- lecture du bilan public : ne qualifie que ce que l'admission juge, là où elle le juge -----

def lire_bilan(charte: dict, bilans: dict | None) -> dict | None:
    """Lignes « référence → candidat » par mesure et par zone, plus le pire épisode de l'objectif.

    Qualifiées (« mieux », « pire », « égal ») : les cases d'un garde-fou de portée « zone », la ligne
    « total des zones » d'un garde-fou de portée « total », et le pire épisode de l'objectif. Le reste
    garde valeurs et écart, sans qualificatif.
    """
    if not isinstance(bilans, dict) or not isinstance(bilans.get("reference"), dict):
        return None
    ref, cand = bilans["reference"], bilans.get("candidat")
    cand = cand if isinstance(cand, dict) else None
    scenarios = list(ref)
    par_portee = _garde_fous_par_portee(charte)
    lignes = []
    for mesure, zones in _mesures_et_zones(ref, cand):
        noms_zone = par_portee["zone"].get(mesure, [])
        lignes += [_ligne(mesure, z, noms_zone, [(_val(ref, s, mesure, z), _val(cand, s, mesure, z))
                                                for s in scenarios]) for z in zones]
        noms_total = par_portee["total"].get(mesure, [])
        if noms_total:
            lignes.append(_ligne(mesure, None, noms_total, [(_total(ref, s, mesure), _total(cand, s, mesure))
                                                            for s in scenarios]))
    return {"scenarios": scenarios, "objectif": _objectif(charte.get("objectif"), ref, cand), "lignes": lignes}


def _garde_fous_par_portee(charte: dict) -> dict:
    portees: dict = {"zone": {}, "total": {}}
    for gf in charte.get("garde_fous") or []:
        par_mesure = portees.get(gf.get("portee"), {})
        par_mesure[gf.get("mesure")] = [*par_mesure.get(gf.get("mesure"), []), gf.get("nom")]
    return portees


def _mesures_et_zones(ref: dict, cand: dict | None) -> list[tuple[str, list[str]]]:
    zones: dict = {}
    for bilan in (ref, cand or {}):
        for mesures in bilan.values():
            for mesure, valeurs in mesures.items():
                zones[mesure] = sorted(set(zones.get(mesure, [])) | set(valeurs))
    return list(zones.items())


def _val(bilan: dict | None, scenario: str, mesure: str, zone: str) -> int | None:
    return (bilan or {}).get(scenario, {}).get(mesure, {}).get(zone)


def _total(bilan: dict | None, scenario: str, mesure: str) -> int | None:
    valeurs = (bilan or {}).get(scenario, {}).get(mesure)
    return sum(valeurs.values()) if valeurs else None


def _sens(avant: int | None, apres: int | None) -> str | None:
    if avant is None or apres is None:
        return None
    return "pire" if apres > avant else "mieux" if apres < avant else "égal"


def _ligne(mesure: str, zone: str | None, garde_fous: list, paires: list) -> dict:
    juge = bool(garde_fous)
    return {"mesure": mesure, "zone": zone, "total": zone is None, "garde_fous": garde_fous,
            "cases": [{"reference": a, "candidat": b,
                       "ecart": None if a is None or b is None else b - a,
                       "sens": _sens(a, b) if juge else None} for a, b in paires]}


def _pire_episode(bilan: dict | None, mesure: str, zone: str) -> int | None:
    valeurs = [valeur_objectif((bilan or {}).get(s, {}).get(mesure) or {}, zone) for s in (bilan or {})]
    return max((v for v in valeurs if v is not None), default=None)


def _objectif(objectif: dict | None, ref: dict, cand: dict | None) -> dict | None:
    if not isinstance(objectif, dict) or (objectif.get("agregat"), objectif.get("sens")) != ("pire_episode", "moins"):
        return None
    mesure, zone = objectif.get("mesure"), objectif.get("zone", ZONE_GLOBALE)
    avant, apres = _pire_episode(ref, mesure, zone), _pire_episode(cand, mesure, zone)
    return {"mesure": mesure, "zone": zone, "reference": avant, "candidat": apres,
            "ecart": None if avant is None or apres is None else apres - avant, "sens": _sens(avant, apres)}


# --- écriture ------------------------------------------------------------------------------------

def _ecrire_atomique(cible: Path, donnees: dict) -> None:
    """Écrit dans un fichier temporaire du même dossier puis le substitue à la cible."""
    cible.parent.mkdir(parents=True, exist_ok=True)
    octets = (json.dumps(donnees, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    descripteur, temporaire = tempfile.mkstemp(dir=cible.parent, prefix=f".{cible.name}.")
    try:
        with os.fdopen(descripteur, "wb") as flux:
            flux.write(octets)
            flux.flush()
            os.fsync(flux.fileno())
        os.chmod(temporaire, 0o644)
        os.replace(temporaire, cible)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise
