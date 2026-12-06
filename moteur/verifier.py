"""Vérification de bout en bout d'une règle soumise à un défi : de la forme au verdict public.

Disposition d'une racine : `defis/<defi>/`, `prive/<defi>/graines.json`, `resultats/<defi>/registre.jsonl`
et `resultats/<defi>/<empreinte>.json`. Déroulé, arrêté au premier refus : défi ouvert, forme, doublon,
quota, défi épuisé (référence rejouée sur les suites cachée et de réserve ; voir `moteur/epuisement.py`),
étage public, étage caché, suite de réserve, puis second rejeu du candidat (bilans identiques exigés
avant toute promotion). Une erreur du moteur (défi, registre, graines, faute de la référence, copie de la
référence qui n'a plus son empreinte) lève `ErreurDeVerification` et n'inscrit rien : l'essai n'est pas
compté au contributeur ; toute panne sort en code 2.
Une faute survenue pendant le rejeu du candidat, une fois la référence passée sur la même suite, est un
rejet compté : sinon un candidat pourrait sonder la suite cachée sans dépenser d'essai.

Une seule vérification à la fois par défi (verrou `resultats/<defi>/.verification.verrou`), du contrôle de
doublon à l'inscription. Les deux règles sont rejouées depuis des copies, chacune dans son propre dossier
temporaire : le bac ne lit pas `resultats/`, où vivent les règles promues, et la règle rejouée est
exactement la source lue, hachée et contrôlée. `prive/` et `resultats/` sont interdits à chaque rejeu.

Budget B (facultatif) : B secondes pour tous les rejeux de la référence (dépassé : panne, code 2), puis
B / `FRACTION_CANDIDAT` pour tous ceux du candidat (épuisé : rejet au verdict fixe `verdict.epuise`).
"""

import fcntl
import hashlib
import json
import re
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from moteur import epuisement, verdict
from moteur.conclusion import MESSAGE_DOUBLON, conclure as _conclure, resultat as _resultat
from moteur.erreurs import ErreurDeVerification
from moteur.admission import comparer
from moteur.defi import Defi, ErreurDeDefi, charger
from moteur.forme import RejetDeForme, controler, empreinte
from moteur.registre import ESSAIS_PAR_JOUR, Registre, RegistreCorrompu
from moteur.bac import TempsEpuise
from moteur.rejeu import ErreurDeRejeu, RejetDeRejeu, rejouer

ETAGES = ("public", "complet")
ETAGE_PUBLIC, ETAGE_CACHE, ETAGE_RESERVE = "public", "caché", "réserve"
COPIE_REFERENCE = "reference.py"
COPIE_CANDIDAT = "candidat.py"
VERROU = ".verification.verrou"
STATUT_PUBLIC = "admise à l'étage public"
MESSAGE_PANNE = "panne du moteur pendant la vérification ; rien n'a été inscrit"
MESSAGE_REFERENCE_LENTE = "la règle de référence a dépassé le temps accordé à ses rejeux"
MESSAGE_REFERENCE_ALTEREE = ("la copie de la règle de référence ne correspond pas à l'empreinte "
                             "inscrite au registre")
CODES = {"promue": 0, STATUT_PUBLIC: 0}
CODE_REFUS = 1
FRACTION_CANDIDAT = 4  # promue en 2 passes sous B / 4, une règle a ≈ 8 fois son temps comme référence (B)
CODE_ERREUR = 2
CODE_INTERRUPTION = 130
_NOM_DE_DEFI = re.compile(r"[A-Za-z0-9-]+")
_NOM_D_AUTEUR = re.compile(r"[A-Za-z0-9_-]{1,40}")


def nom_de_defi(texte: str) -> str:
    if not _NOM_DE_DEFI.fullmatch(texte):
        raise ValueError("nom de défi invalide : lettres, chiffres et tirets seulement")
    return texte


def nom_d_auteur(texte: str) -> str:
    if not _NOM_D_AUTEUR.fullmatch(texte):
        raise ValueError("auteur invalide : 1 à 40 caractères parmi lettres, chiffres, - et _")
    return texte


@dataclass(frozen=True)
class Essai:
    racine: Path
    defi: Defi
    registre: Registre
    auteur: str
    quand: datetime
    source: bytes
    empreinte: str
    reference: Path
    source_reference: bytes
    parent: str
    candidat: Path | None = None
    copie_reference: Path | None = None
    budget: float | None = None
    echeance: float | None = None

    @property
    def interdits(self) -> tuple[Path, ...]:
        return ((self.racine / "prive").resolve(), (self.racine / "resultats").resolve())

    @property
    def resultats(self) -> Path:
        return self.racine / "resultats" / self.defi.nom


# --- point d'entrée ------------------------------------------------------------------------------

def lancer(racine: Path, nom_defi: str, regle: Path, auteur: str, etage: str = "complet",
           budget: float | None = None) -> int:
    """Vérifie, écrit le verdict sur la sortie standard et rend le code de sortie (0, 1, 2 ou 130)."""
    code, resultat, message = executer(racine, nom_defi, regle, auteur, etage, budget)
    if resultat is None:
        return signaler(message, code)
    print(json.dumps(resultat, indent=2, ensure_ascii=False))
    return code


def executer(racine: Path, nom_defi: str, regle: Path, auteur: str, etage: str = "complet",
             budget: float | None = None) -> tuple[int, dict | None, str | None]:
    """Vérifie sans rien écrire sur les sorties : (code, verdict ou None, message d'erreur ou None)."""
    try:
        resultat = verifier(Path(racine), nom_defi, Path(regle), auteur, etage, budget)
    except ErreurDeVerification as erreur:
        return CODE_ERREUR, None, str(erreur)
    except OSError:
        return CODE_ERREUR, None, "lecture ou écriture impossible pendant la vérification"
    except KeyboardInterrupt:
        return CODE_INTERRUPTION, None, "vérification interrompue ; rien n'a été inscrit"
    except Exception:
        # Panne du moteur (bac indisponible, exception inattendue) : jamais lue comme un refus (1).
        return CODE_ERREUR, None, MESSAGE_PANNE
    return CODES.get(resultat["statut"], CODE_REFUS), resultat, None


def signaler(message: str, code: int) -> int:
    print(f"Erreur du moteur : {message}", file=sys.stderr)
    return code


def verifier(racine: Path, nom_defi: str, regle: Path, auteur: str, etage: str,
             budget: float | None = None) -> dict:
    _valider_arguments(nom_defi, auteur, etage, budget)
    try:
        defi = _ouvrir_defi(racine, nom_defi)
        with _verrou_du_defi(racine / "resultats" / nom_defi):
            return _verifier(racine, defi, regle, auteur, etage, budget)
    except (ErreurDeDefi, RegistreCorrompu) as erreur:
        raise ErreurDeVerification(str(erreur)) from None
    except ErreurDeRejeu:
        raise ErreurDeVerification("erreur du moteur pendant la vérification") from None


def _valider_arguments(nom_defi: str, auteur: str, etage: str, budget: float | None) -> None:
    if budget is not None and (type(budget) not in (int, float) or not 0 < budget < float("inf")):
        raise ErreurDeVerification("budget invalide : un nombre de secondes fini et positif est attendu")
    if etage not in ETAGES:
        raise ErreurDeVerification(f"étage inconnu : {etage} (admis : {', '.join(ETAGES)})")
    try:
        nom_de_defi(nom_defi)
        nom_d_auteur(auteur)
    except ValueError as erreur:
        raise ErreurDeVerification(str(erreur)) from None


def _ouvrir_defi(racine: Path, nom_defi: str) -> Defi:
    defi = charger(racine / "defis" / nom_defi)
    if not defi.charte.get("ouvert") or not defi.charte.get("signee_par"):
        raise ErreurDeVerification(f"le défi {nom_defi} est fermé aux soumissions")
    return defi


@contextmanager
def _verrou_du_defi(dossier: Path):
    """Une seule vérification à la fois par défi : verrou exclusif, bloquant, sur un fichier voisin."""
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / VERROU, "a") as flux:
        fcntl.flock(flux.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(flux.fileno(), fcntl.LOCK_UN)


def _verifier(racine: Path, defi: Defi, regle: Path, auteur: str, etage: str, budget: float | None) -> dict:
    essai = replace(_preparer(racine, defi, regle, auteur), budget=budget)
    try:
        controler(essai.source)
    except RejetDeForme as rejet:
        return _conclure(essai, "forme", message=str(rejet))
    if essai.registre.deja_vue(essai.empreinte):
        return _conclure(essai, "doublon", message=MESSAGE_DOUBLON)
    if essai.registre.essais_du_jour(auteur, essai.quand.date()) >= ESSAIS_PAR_JOUR:
        return _conclure(essai, "quota",
                         message=f"Au plus {ESSAIS_PAR_JOUR} essais par jour ; réessayez demain.")
    with ExitStack() as pile:
        dossiers = [Path(pile.enter_context(tempfile.TemporaryDirectory(prefix=f"verification-{r}-")))
                    for r in ("reference", "candidat")]
        return _etages(_copier_regles(essai, *dossiers), etage)


def _preparer(racine: Path, defi: Defi, regle: Path, auteur: str) -> Essai:
    try:
        source = regle.read_bytes()
    except OSError:
        raise ErreurDeVerification(f"règle illisible : {regle}") from None
    registre = Registre(racine / "resultats" / defi.nom / "registre.jsonl")
    reference = registre.reference(defi.temoin)
    try:
        source_reference = reference.read_bytes()
    except OSError:
        raise ErreurDeVerification("la règle de référence est illisible") from None
    if reference != defi.temoin and _empreinte_ou_hachage(source_reference) != reference.stem:
        raise ErreurDeVerification(MESSAGE_REFERENCE_ALTEREE)  # copie `regles/<empreinte>.py` retouchée
    return Essai(racine=racine, defi=defi, registre=registre, auteur=auteur,
                 quand=datetime.now(timezone.utc).replace(microsecond=0), source=source,
                 empreinte=_empreinte_ou_hachage(source), reference=reference,
                 source_reference=source_reference, parent=_empreinte_ou_hachage(source_reference))


def _empreinte_ou_hachage(source: bytes) -> str:
    """Empreinte normalisée ; pour une source qui ne s'analyse pas, le SHA-256 brut."""
    try:
        return empreinte(source)
    except RejetDeForme:
        return hashlib.sha256(source).hexdigest()


def _copier_regles(essai: Essai, dossier_reference: Path, dossier_candidat: Path) -> Essai:
    copie_reference, candidat = dossier_reference / COPIE_REFERENCE, dossier_candidat / COPIE_CANDIDAT
    copie_reference.write_bytes(essai.source_reference)
    candidat.write_bytes(essai.source)
    return replace(essai, candidat=candidat, copie_reference=copie_reference)


# --- étages --------------------------------------------------------------------------------------

def _etages(essai: Essai, etage: str) -> dict:  # la référence sous son échéance, puis le candidat
    essai = _avec_echeance(essai, 1)
    try:
        masquees = None if etage == "public" else _references_masquees(essai)
        suite = _suite(ETAGE_PUBLIC, essai.defi.scenarios.publics)
        bilan_ref = _rejouer_reference(essai, suite, ETAGE_PUBLIC)
    except TempsEpuise:
        raise ErreurDeVerification(MESSAGE_REFERENCE_LENTE) from None
    essai = _avec_echeance(essai, FRACTION_CANDIDAT)
    try:
        return _etages_du_candidat(essai, etage, masquees, suite, bilan_ref)
    except TempsEpuise:
        return _conclure(essai, "rejetée", corps=verdict.epuise(essai.defi, bilan_ref))


def _avec_echeance(essai: Essai, fraction: int) -> Essai:  # `budget / fraction` secondes à partir de maintenant
    return essai if essai.budget is None else replace(essai, echeance=time.monotonic() + essai.budget / fraction)


def _etages_du_candidat(essai: Essai, etage: str, masquees, suite: list[dict], bilan_ref: dict) -> dict:
    bilan_cand = _rejouer_candidat(essai, suite)
    publique = _decider(essai, bilan_ref, bilan_cand, ETAGE_PUBLIC)
    corps = _corps(essai, publique, bilan_ref, bilan_cand)
    if not _admis(publique):
        return _conclure(essai, "rejetée", corps=corps)
    if etage == "public":
        return _resultat(essai, STATUT_PUBLIC, corps)
    cachee, *joue_cache = _etage_secret(essai, *masquees[0], ETAGE_CACHE)
    corps = _corps(essai, publique, bilan_ref, bilan_cand, cachee)
    if not _admis(cachee):
        return _conclure(essai, "rejetée", corps=corps)
    reserve, *joue_reserve = _etage_secret(essai, *masquees[1], ETAGE_RESERVE)
    corps = _corps(essai, publique, bilan_ref, bilan_cand, cachee, reserve)
    if not _admis(reserve):
        return _conclure(essai, "rejetée", corps=corps)
    if not _reproductible(essai, ((suite, bilan_cand), joue_cache, joue_reserve)):
        return _conclure(essai, "rejetée", corps=verdict.non_reproductible(corps))
    resultat = _conclure(essai, "promue", corps=corps)
    if resultat["statut"] == "promue":
        _marquer_au_mieux(essai, [joue_cache[1], joue_reserve[1]])
    return resultat


def _marquer_au_mieux(essai: Essai, bilans: list[dict]) -> None:
    """Après une promotion inscrite, pose le marqueur si la nouvelle référence est au plancher.

    Au mieux : un échec ici ne doit pas faire passer une promotion inscrite pour une panne. Le constat
    suivant, fait avant le premier jugement, reposera le marqueur.
    """
    try:
        if _au_plancher(essai, bilans):
            epuisement.marquer(essai.resultats, essai.empreinte, _version(essai))
    except (OSError, ErreurDeVerification):
        pass


def _references_masquees(essai: Essai) -> tuple:
    """La référence rejouée sur les suites cachée et de réserve ; refus « défi épuisé » si elle y est au
    plancher de l'objectif. Rien ne dépend du candidat, et le refus ne dit pas quelle suite."""
    graines = _lire_graines(essai)
    masquees = []
    for cle, etage in (("cachee", ETAGE_CACHE), ("reserve", ETAGE_RESERVE)):
        suite = _suite(etage, essai.defi.scenarios.generer, graines[cle])
        masquees.append((suite, _rejouer_reference(essai, suite, etage)))
    if _au_plancher(essai, [bilan for _, bilan in masquees]):
        epuisement.marquer(essai.resultats, _nom_de_reference(essai), _version(essai))
        raise ErreurDeVerification(epuisement.MESSAGE)
    epuisement.retirer(essai.resultats)
    return tuple(masquees)


def _au_plancher(essai: Essai, bilans: list[dict]) -> bool:
    try:
        return epuisement.au_plancher(essai.defi.charte, bilans)
    except (ValueError, KeyError, TypeError):
        raise ErreurDeVerification("erreur du moteur pendant la vérification (étages masqués)") from None


def _nom_de_reference(essai: Essai) -> str:
    return "témoin" if essai.reference == essai.defi.temoin else essai.parent


def _version(essai: Essai) -> str:
    return str(essai.defi.charte.get("version", ""))


def _reproductible(essai: Essai, joues) -> bool:
    """Avant toute promotion, le candidat est rejoué sur chaque suite : mêmes bilans exigés."""
    for suite, bilan in joues:
        try:
            if _rejouer(essai, essai.candidat, suite) != bilan:
                return False
        except (RejetDeRejeu, ErreurDeRejeu):
            return False
    return True


def _corps(essai: Essai, publique, bilan_ref: dict, bilan_cand, cachee=None, reserve=None) -> dict:
    cand = bilan_cand if isinstance(bilan_cand, dict) else None
    return verdict.public(essai.defi, publique, cachee, bilan_ref, cand, decision_reserve=reserve)


def _admis(decision) -> bool:
    return not isinstance(decision, (RejetDeRejeu, ErreurDeRejeu)) and decision.admis


def _etage_secret(essai: Essai, suite: list[dict], bilan_ref: dict, etage: str) -> tuple:
    """Décision de l'étage, puis la suite et le bilan du candidat (pour le second rejeu)."""
    bilan_cand = _rejouer_candidat(essai, suite)
    return _decider(essai, bilan_ref, bilan_cand, etage), suite, bilan_cand


def _erreur(etage: str, detail: str) -> ErreurDeVerification:
    """Le détail (qui peut citer un indice de scénario) ne sort que pour l'étage public."""
    if etage == ETAGE_PUBLIC:
        return ErreurDeVerification(detail)
    return ErreurDeVerification(f"erreur du moteur pendant la vérification (étage {etage})")


def _suite(etage: str, fonction, *args) -> list[dict]:
    try:
        suite = fonction(*args)
    except Exception:
        raise _erreur(etage, "le défi n'a pas pu produire sa suite de scénarios") from None
    if not isinstance(suite, list) or not all(isinstance(s, dict) and "nom" in s for s in suite):
        raise _erreur(etage, "le défi a produit une suite de scénarios invalide")
    return suite


def _rejouer_reference(essai: Essai, suite: list[dict], etage: str) -> dict:
    try:
        return _rejouer(essai, essai.copie_reference, suite)
    except (RejetDeRejeu, ErreurDeRejeu) as faute:
        raise _erreur(etage, f"la règle de référence n'a pas pu être rejouée ({faute})") from None


def _rejouer_candidat(essai: Essai, suite: list[dict]) -> object:  # `TempsEpuise` remonte à `_etages`
    try:
        return _rejouer(essai, essai.candidat, suite)
    except (RejetDeRejeu, ErreurDeRejeu) as faute:
        return faute


def _rejouer(essai: Essai, regle: Path, suite: list[dict]) -> dict:
    if essai.echeance is None:  # sans budget : l'appel d'avant le budget, à l'identique
        return rejouer(essai.defi, regle, suite, essai.interdits)
    return rejouer(essai.defi, regle, suite, essai.interdits, echeance=essai.echeance)


def _decider(essai: Essai, bilan_ref: dict, bilan_cand, etage: str):
    if not isinstance(bilan_cand, dict):
        return bilan_cand
    try:
        return comparer(essai.defi.charte, bilan_ref, bilan_cand, strict=etage != ETAGE_PUBLIC)
    except (ValueError, KeyError, TypeError):
        raise _erreur(etage, "les bilans de la référence et du candidat ne se comparent pas") from None


def _lire_graines(essai: Essai) -> dict:
    fichier = essai.racine / "prive" / essai.defi.nom / "graines.json"
    try:
        graines = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ErreurDeVerification("graines illisibles") from None
    if not isinstance(graines, dict) or not all(isinstance(graines.get(k), list)
                                                for k in ("cachee", "reserve")):
        raise ErreurDeVerification("graines illisibles : listes « cachee » et « reserve » attendues")
    return graines
