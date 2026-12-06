"""Schéma fermé du verdict rendu par `python3 -m moteur verifier … --etage complet`.

La tâche d'écriture ne fait confiance au fichier reçu qu'après `charger` (fichier borné, JSON strict) puis
`valider` (forme exacte du moteur et cohérence interne) : ni champ inconnu, ni texte libre, ni structure
inattendue ; la décision est une de celles que le moteur aurait pu rendre.

Formes : refus avant jugement (`forme`, `doublon`, `quota`) : étages nuls, `message` obligatoire ;
jugement (`promue`, `rejetée`) : public joué, caché si le public admet, réserve si le caché admet ;
`rejetée` exige un étage refusé ou `"reproductible": false` ; `promue`, le caché admis et la réserve
confirmée. Budget épuisé : rejet à l'exécution du public sans scénario, raison fixe `RAISON_BUDGET`.
Hors schéma : « admise à l'étage public » (jamais transmise à l'écriture) ; « défi épuisé » et les erreurs
du moteur sortent en code 2 sans verdict.

Noms (mesures, zones, garde-fous, scénarios) : lettres latines accentuées, chiffres, `_`, `-`, 40 au plus,
ou `*` pour la zone : sans lire la charte, cet alphabet couvre les défis du dépôt (`activité` compris).
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
import builtins
import stat
from datetime import datetime
from pathlib import Path

from moteur.admission import MOTIF_ADMIS, MOTIF_GARDE_FOU, MOTIF_OBJECTIF
from moteur.conclusion import MESSAGE_DOUBLON
from moteur.forme import IMPORTS_PERMIS, NOMS_PERMIS
from moteur.registre import ESSAIS_PAR_JOUR
from moteur.rejeu import JOURS_MAX, RAISON_HORS_LIMITES
from moteur.verdict import (MOTIF_CONFIRMEE, MOTIF_NON_CONFIRMEE, MOTIF_REJET, RAISON_BUDGET, RAISON_DELAI,
                            RAISON_REGLE, RAISON_SIMULATEUR)

TAILLE_MAX = 256 * 1024
MESSAGE_MAX = 1000       # un refus de forme cite la liste des noms permis (≈ 400 caractères) et un nom
NOM_MAX = 40
DEFI_MAX = 64
SCENARIOS_MAX = 100
MESURES_MAX = 32
ZONES_MAX = 32
CEDES_PUBLICS_MAX = 512
CEDES_CACHES_MAX = 64
ENTIER_MAX = 10 ** 12
MESSAGE_QUOTA = f"Au plus {ESSAIS_PAR_JOUR} essais par jour ; réessayez demain."

_LETTRE = "0-9A-Za-zÀ-ÖØ-öø-ÿ"
_NOM = re.compile(rf"[{_LETTRE}][{_LETTRE}_-]{{0,{NOM_MAX - 1}}}")
_EMPREINTE = re.compile(r"[0-9a-f]{64}")
_AUTEUR = re.compile(r"[A-Za-z0-9_-]{1,40}")
_DEFI = re.compile(rf"[A-Za-z0-9-]{{1,{DEFI_MAX}}}")
_VERSION = re.compile(r"(?:[0-9]{1,6}(?:\.[0-9]{1,6}){0,3})?")
_QUAND = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+00:00")

ENTETE = {"statut", "empreinte", "auteur", "quand", "reference", "defi", "version_charte",
          "public", "cache", "reserve"}
FORMES_PAR_STATUT = {"promue": "jugement", "rejetée": "jugement", "forme": "refus", "doublon": "refus",
                     "quota": "refus"}
MESSAGES_FIXES = {"doublon": MESSAGE_DOUBLON, "quota": MESSAGE_QUOTA}


class _Refus(ValueError):
    pass


def _exiger(condition: bool, raison: str) -> None:
    if not condition:
        raise _Refus(f"verdict refusé : {raison}")


# --- types et textes -----------------------------------------------------------------------------

def _objet(valeur, cles: set, facultatives: set = frozenset(), ou: str = "") -> dict:
    _exiger(type(valeur) is dict, f"objet attendu ({ou})")
    _exiger(cles <= set(valeur) <= cles | facultatives, f"champs inattendus ou manquants ({ou})")
    return valeur


def _booleen(valeur, ou: str) -> bool:
    _exiger(type(valeur) is bool, f"booléen attendu ({ou})")
    return valeur


def _entier(valeur, ou: str, minimum: int = -ENTIER_MAX, maximum: int = ENTIER_MAX) -> int:
    _exiger(type(valeur) is int and minimum <= valeur <= maximum, f"entier borné attendu ({ou})")
    return valeur


def _texte(valeur, motif: re.Pattern, ou: str) -> str:
    _exiger(type(valeur) is str and motif.fullmatch(valeur) is not None, f"texte invalide ({ou})")
    return valeur


def _nom(valeur, ou: str) -> str:
    return _texte(valeur, _NOM, ou)


def _zone(valeur, ou: str) -> str:
    return valeur if valeur == "*" else _nom(valeur, ou)


def _liste(valeur, maximum: int, ou: str) -> list:
    _exiger(type(valeur) is list and len(valeur) <= maximum, f"liste bornée attendue ({ou})")
    return valeur


def _message(valeur, statut: str) -> None:
    if statut in MESSAGES_FIXES:
        _exiger(valeur == MESSAGES_FIXES[statut], "message inattendu")
        return
    _exiger(type(valeur) is str and len(valeur) <= MESSAGE_MAX and message_de_forme_connu(valeur),
            "message de refus à la forme hors gabarit")


# --- textes fermés : raisons de rejet et messages de refus à la forme -----------------------------
# Constante ou gabarit fermé (identifiants courts, entiers, listes fixes) : ni lien, ni @, ni <, ni [, `, #,
# saut de ligne, ni « www. ».

RAISONS_FIXES = frozenset({
    RAISON_HORS_LIMITES, "la règle n'est plus en cours d'exécution", "réponse reçue avant la question",
    "la règle s'est arrêtée sans répondre", "délai dépassé : la règle n'a pas lu l'état du jour à temps",
    "délai dépassé : la règle a mis trop de temps à répondre", "réponse trop longue",
    "réponse illisible : plusieurs réponses pour un seul jour",
    "réponse illisible : la règle n'a pas rendu du JSON", "réponse illisible : la règle n'a pas suivi le protocole",
})
PREFIXE_ECHEC = "la règle a échoué : "
EXCEPTIONS_NATIVES = frozenset(nom for nom, objet in vars(builtins).items()
                               if isinstance(objet, type) and issubclass(objet, BaseException))


def raison_connue(texte: str) -> bool:
    """Raison publique d'un rejet à l'exécution : constante du bac, ou échec sur une exception native."""
    nom = texte[len(PREFIXE_ECHEC):] if texte.startswith(PREFIXE_ECHEC) else None
    return texte in RAISONS_FIXES or nom == "exception inconnue" or nom in EXCEPTIONS_NATIVES


_IDENT = rf"[A-Za-zÀ-ÖØ-öø-ÿ_][0-9A-Za-zÀ-ÖØ-öø-ÿ_]{{0,{NOM_MAX - 1}}}"
CASES = {
    "ENTIER": r"[0-9]{1,12}",
    "IDENT": _IDENT,
    "MODULE_SOUMIS": rf"{_IDENT}(?:\.{_IDENT}){{0,3}}",
    "IMPORTS": re.escape(", ".join(IMPORTS_PERMIS)),
}
# Gabarits des messages de `RejetDeForme` (moteur/forme.py), dans l'ordre du fichier. MODULE est un module
# permis ; dans un même gabarit, MODULE, SOUS_MODULE et NOMS_DU_MODULE désignent le même module.
GABARITS_FORME = (
    ("Le fichier doit être encodé en UTF-8 (octet invalide en position ", "ENTIER", ")."),
    ("Erreur de syntaxe ligne ", "ENTIER", " : lancez python3 -m py_compile sur votre fichier pour en voir "
     "le détail."),
    ("Erreur de syntaxe : lancez python3 -m py_compile sur votre fichier pour en voir le détail.",),
    ("MODULE", ".", "IDENT", " n'est pas dans la liste des noms permis de ", "MODULE", " (permis : ",
     "NOMS_DU_MODULE", ")."),
    ("Import refusé : « ", "MODULE_SOUMIS", " » n'est pas permis (permis : ", "IMPORTS", ")."),
    ("Import relatif refusé : seuls les modules permis peuvent être importés.",),
    ("« from ", "MODULE", " import * » est refusé : importez les noms un par un.",),
    ("Import refusé : « ", "SOUS_MODULE", " » ; seul un module de premier niveau s'importe "
     "(par exemple « import ", "MODULE", " »)."),
    ("Attribut refusé : « ", "IDENT", " » (aucun attribut ne peut commencer par _)."),
    ("Attribut refusé : « ", "IDENT", " » n'est pas permis dans une règle."),
    ("Nom ou attribut refusé : « ", "IDENT", " » (aucun nom ne peut commencer par __)."),
    ("Nom refusé : « ", "IDENT", " » n'est pas permis dans une règle."),
    ("Le nom « ", "IDENT", " » ne peut pas désigner deux modules."),
    ("Le module ", "MODULE", " ne se modifie pas : « ", "IDENT", ".", "IDENT", " »."),
    ("« ", "IDENT", " » désigne le module ", "MODULE", " : il ne s'emploie que sous la forme ", "IDENT",
     ".nom, avec un nom de la liste permise."),
    ("La règle doit définir, au niveau du module, une fonction « def decider(etat): ».",),
    ("La fonction decider doit prendre un seul paramètre : decider(etat).",),
    ("Fichier trop gros : taille ", "ENTIER", " octets, au plus ", "ENTIER", " octets."),
)
_CASES_DE_MODULE = {"MODULE", "SOUS_MODULE", "NOMS_DU_MODULE"}


def _case(nom: str, module: str | None) -> str:
    if nom in CASES:
        return f"(?:{CASES[nom]})"
    if nom == "MODULE":
        return re.escape(module)
    if nom == "SOUS_MODULE":
        return rf"{re.escape(module)}(?:\.{_IDENT}){{1,3}}"
    if nom == "NOMS_DU_MODULE":
        return re.escape(", ".join(sorted(NOMS_PERMIS[module])))
    return re.escape(nom)


def _compiler(gabarit: tuple) -> list[re.Pattern]:
    modules = IMPORTS_PERMIS if _CASES_DE_MODULE & set(gabarit) else (None,)
    return [re.compile("".join(_case(morceau, module) for morceau in gabarit)) for module in modules]


_MESSAGES_FORME = tuple(motif for gabarit in GABARITS_FORME for motif in _compiler(gabarit))


def message_de_forme_connu(texte: str) -> bool:
    if re.search(r"www\.", texte, re.IGNORECASE):
        return False
    return any(motif.fullmatch(texte) for motif in _MESSAGES_FORME)


# --- en-tête -------------------------------------------------------------------------------------

def _entete(verdict: dict) -> None:
    _texte(verdict["empreinte"], _EMPREINTE, "empreinte")
    _texte(verdict["auteur"], _AUTEUR, "auteur")
    _texte(verdict["quand"], _QUAND, "quand")
    try:
        datetime.fromisoformat(verdict["quand"])
    except ValueError:
        raise _Refus("verdict refusé : date invalide") from None
    reference = _objet(verdict["reference"], {"empreinte", "origine"}, ou="reference")
    _texte(reference["empreinte"], _EMPREINTE, "reference")
    _exiger(reference["origine"] in ("témoin", "promue"), "origine de la référence inconnue")
    _texte(verdict["defi"], _DEFI, "defi")
    _texte(verdict["version_charte"], _VERSION, "version_charte")


# --- étage public --------------------------------------------------------------------------------

def _bilan(valeur, ou: str) -> dict:
    _exiger(type(valeur) is dict and 0 < len(valeur) <= SCENARIOS_MAX, f"bilan invalide ({ou})")
    for scenario, mesures in valeur.items():
        _nom(scenario, ou)
        _exiger(type(mesures) is dict and 0 < len(mesures) <= MESURES_MAX, f"mesures invalides ({ou})")
        for mesure, zones in mesures.items():
            _nom(mesure, ou)
            _exiger(type(zones) is dict and 0 < len(zones) <= ZONES_MAX, f"zones invalides ({ou})")
            for zone, nombre in zones.items():
                _zone(zone, ou)
                _entier(nombre, ou)
    return valeur


def _bilans(valeur, candidat_attendu: bool) -> tuple[dict, dict | None]:
    bilans = _objet(valeur, {"reference", "candidat"}, ou="bilans")
    reference = _bilan(bilans["reference"], "bilan de référence")
    if not candidat_attendu:
        _exiger(bilans["candidat"] is None, "bilan du candidat inattendu après un rejet")
        return reference, None
    candidat = _bilan(bilans["candidat"], "bilan du candidat")
    _exiger(set(candidat) == set(reference), "les deux bilans n'ont pas les mêmes scénarios")
    return reference, candidat


def _public(bloc) -> bool:
    _exiger(type(bloc) is dict, "étage public absent")
    if bloc.get("motif") == MOTIF_REJET:
        return _public_rejet(bloc)
    _objet(bloc, {"admis", "motif", "objectif_reference", "objectif_candidat", "cedes", "bilans"}, ou="public")
    reference, _ = _bilans(bloc["bilans"], candidat_attendu=True)
    ref, cand = _entier(bloc["objectif_reference"], "objectif"), _entier(bloc["objectif_candidat"], "objectif")
    cedes = [_cede_public(c, reference) for c in _liste(bloc["cedes"], CEDES_PUBLICS_MAX, "cedes")]
    _exiger(cedes == sorted(set(cedes)), "cédés non triés ou répétés")
    attendu = MOTIF_GARDE_FOU if cedes else (MOTIF_ADMIS if cand <= ref else MOTIF_OBJECTIF)
    _exiger(bloc["motif"] == attendu, "motif de l'étage public incohérent")
    return _admission(bloc, attendu == MOTIF_ADMIS)


def _cede_public(valeur, reference: dict) -> tuple:
    cede = _objet(valeur, {"garde_fou", "zone", "scenario", "avant", "apres"}, ou="cédé public")
    _exiger(cede["scenario"] in reference, "scénario de cédé inconnu")
    avant, apres = _entier(cede["avant"], "avant"), _entier(cede["apres"], "apres")
    _exiger(apres > avant, "cédé sans hausse")
    return _nom(cede["garde_fou"], "garde-fou"), _zone(cede["zone"], "zone"), cede["scenario"]


def _public_rejet(bloc: dict) -> bool:
    if set(bloc) == {"admis", "motif", "raison", "bilans"}:
        _exiger(bloc["raison"] in (RAISON_SIMULATEUR, RAISON_BUDGET), "raison inattendue")
        _bilans(bloc["bilans"], candidat_attendu=False)
        return _admission(bloc, False)
    _objet(bloc, {"admis", "motif", "scenario", "jour", "raison", "bilans"}, ou="public")
    reference, _ = _bilans(bloc["bilans"], candidat_attendu=False)
    _exiger(bloc["scenario"] is None or bloc["scenario"] in reference, "scénario du rejet inconnu")
    _entier(bloc["jour"], "jour", 1, JOURS_MAX)
    _exiger(type(bloc["raison"]) is str and raison_connue(bloc["raison"]), "raison inconnue")
    return _admission(bloc, False)


def _admission(bloc: dict, admis: bool) -> bool:
    _exiger(_booleen(bloc["admis"], "admis") is admis, "admission incohérente avec le motif")
    return admis


# --- étages masqués ------------------------------------------------------------------------------

def _cache(bloc) -> bool:
    if type(bloc) is dict and bloc.get("motif") == MOTIF_REJET:
        _objet(bloc, {"admis", "motif", "raison"}, ou="caché")
        _exiger(bloc["raison"] in (RAISON_DELAI, RAISON_REGLE, RAISON_SIMULATEUR), "raison masquée inconnue")
        return _admission(bloc, False)
    _objet(bloc, {"admis", "motif", "cedes"}, ou="caché")
    cedes = [_cede_cache(c) for c in _liste(bloc["cedes"], CEDES_CACHES_MAX, "cedes cachés")]
    _exiger(cedes == sorted(set(cedes)), "cédés cachés non triés ou répétés")
    if cedes:
        _exiger(bloc["motif"] == MOTIF_GARDE_FOU, "motif de l'étage caché incohérent")
    else:
        _exiger(bloc["motif"] in (MOTIF_ADMIS, MOTIF_OBJECTIF), "motif de l'étage caché incohérent")
    return _admission(bloc, bloc["motif"] == MOTIF_ADMIS)


def _cede_cache(valeur) -> tuple:
    cede = _objet(valeur, {"garde_fou", "zone"}, ou="cédé caché")
    return _nom(cede["garde_fou"], "garde-fou"), _zone(cede["zone"], "zone")


def _reserve(bloc) -> bool:
    _exiger(bloc in ({"admis": True, "motif": MOTIF_CONFIRMEE}, {"admis": False, "motif": MOTIF_NON_CONFIRMEE})
            and type(bloc["admis"]) is bool, "réserve invalide")
    return bloc["admis"]


# --- statut et cohérence -------------------------------------------------------------------------

def _refus_avant_jugement(verdict: dict) -> None:
    _exiger(set(verdict) == ENTETE | {"message"}, "champs inattendus ou manquants")
    _exiger(verdict["public"] is None and verdict["cache"] is None and verdict["reserve"] is None,
            "un refus avant jugement ne joue aucun étage")
    _message(verdict["message"], verdict["statut"])


def _jugement(verdict: dict) -> None:
    _exiger(ENTETE <= set(verdict) <= ENTETE | {"reproductible"}, "champs inattendus ou manquants")
    admis = [_public(verdict["public"])]
    for cle, juger in (("cache", _cache), ("reserve", _reserve)):
        if admis[-1]:
            _exiger(verdict[cle] is not None, "étage suivant manquant après une admission")
            admis.append(juger(verdict[cle]))
        else:
            _exiger(verdict[cle] is None, "étage joué après un refus")
    tous_admis = len(admis) == 3 and all(admis)
    if "reproductible" in verdict:
        _exiger(verdict["reproductible"] is False and tous_admis, "clé reproductible incohérente")
    promue = tous_admis and "reproductible" not in verdict
    _exiger(promue is (verdict["statut"] == "promue"), "statut incohérent avec les étages")
    if promue:
        _exiger(verdict["empreinte"] != verdict["reference"]["empreinte"], "promue sur sa propre référence")


def valider(objet) -> dict:
    """Rend une copie du verdict s'il a exactement une forme que le moteur produit ; sinon `ValueError`."""
    _exiger(type(objet) is dict, "objet attendu")
    forme = FORMES_PAR_STATUT.get(objet.get("statut")) if type(objet.get("statut")) is str else None
    _exiger(forme is not None, "statut inconnu")
    _exiger(ENTETE <= set(objet), "champs manquants")
    _entete(objet)
    (_refus_avant_jugement if forme == "refus" else _jugement)(objet)
    return copy.deepcopy(objet)


# --- fichier -------------------------------------------------------------------------------------

def _sans_doublon(paires: list) -> dict:
    cles = [cle for cle, _ in paires]
    _exiger(len(cles) == len(set(cles)), "clé répétée")
    return dict(paires)


def _constante(nom: str):
    raise _Refus("verdict refusé : constante non standard")


def _lire_borne(chemin: Path, taille_max: int) -> bytes:
    try:
        descripteur = os.open(chemin, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        raise _Refus("verdict refusé : fichier illisible") from None
    try:
        _exiger(stat.S_ISREG(os.fstat(descripteur).st_mode), "fichier ordinaire attendu")
        octets = b""
        while len(octets) <= taille_max and (morceau := os.read(descripteur, taille_max + 1 - len(octets))):
            octets += morceau
    except OSError:
        raise _Refus("verdict refusé : fichier illisible") from None
    finally:
        os.close(descripteur)
    _exiger(len(octets) <= taille_max, "fichier trop gros")
    return octets


def charger(chemin: Path, taille_max: int = TAILLE_MAX) -> dict:
    """Lit un verdict depuis un fichier borné, en JSON strict, puis le valide."""
    _exiger(type(taille_max) is int and taille_max > 0, "taille maximale invalide")
    octets = _lire_borne(Path(chemin), taille_max)
    try:
        objet = json.loads(octets.decode("utf-8"), object_pairs_hook=_sans_doublon,
                           parse_constant=_constante, parse_float=_flottant)
    except _Refus:
        raise
    except (ValueError, RecursionError):
        raise _Refus("verdict refusé : JSON invalide") from None
    return valider(objet)


def _flottant(texte: str) -> float:
    valeur = float(texte)
    _exiger(math.isfinite(valeur), "nombre non fini")
    return valeur
