"""Tâche d'écriture : ce qui se vérifie avant d'écrire, puis ce qui s'écrit, en fonctions courtes.

La tâche d'écriture ne reçoit du jugement que le fichier de verdict (lu par `verdict_schema.charger`). Elle
relit elle-même, par l'API, la pull request, sa liste de fichiers et les octets de la règle au commit jugé
(`controle.api`, `controle.soumission.analyser`), puis `planifier` exige :
- que l'empreinte des octets relus soit celle du verdict (`ecriture.meme_empreinte`) ;
- que la référence du verdict soit la référence courante du défi au registre (`ecriture.meme_reference`) ;
- que le verdict porte l'auteur et le défi de la soumission (`ecriture.preparer`).
Un seul écart lève `Ecart` : rien n'est fusionné, et le commentaire ne dit qu'une phrase fixe. L'essai est pourtant inscrit (`planifier_ecart`) dès que le verdict est bien celui de la règle du
commit jugé (même auteur, même défi, mêmes octets) : sinon forcer un écart (fermer la pull request, ajouter
un fichier, avancer la tête) ferait lire un verdict public sans user le quota. Une promotion écartée est
inscrite avec le statut `écartée` (`moteur.registre.STATUT_ECARTEE`) : comptée au quota, jamais doublon,
jamais référence, sans copie de la règle ni fichier de verdict. Le commentaire dit alors
`suite(langue, "ecart")` (essai compté) ; il n'y a plus d'écart sans inscription : un verdict qui ne se
rattache pas au commit jugé arrête le contrôle en erreur. Un verdict
invalide lève `ValueError` (ce n'est pas un écart : le fichier reçu est faux, la tâche échoue sans rien
écrire).

Ordre dans le contrôle : `inscrire` (branche `registre`), puis fusion ou fermeture, puis le commentaire,
qui dit ce qui s'est réellement passé (`corps_du_commentaire`).
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from controle import duree, ecriture
from controle.api import sha_git
from controle.fichiers import creer, ecrire_json, lire_json
from controle.juge import empreinte_de_regle
from controle.soumission import Soumission
from controle.verdict_schema import valider
from moteur.registre import CHAMPS, STATUT_ECARTEE, Registre

ACTIONS = ("fusionner", "fermer", "aucune")
ISSUES_PAR_ACTION = {"fusionner": ("fusionnee", "fusion_echouee"), "fermer": ("fermee",), "aucune": ("aucune",)}
PLAN_MAX = 256 * 1024
NOM_DU_VERDICT = "verdict.json"
ATTENTE_ECRITURE_MAX = 3600   # secondes : entre la fin du jugement et l'écriture (même contrôle, file `jugement`)
AVANCE_MAX = 300              # secondes : écart d'horloge toléré entre deux machines de GitHub


class Ecart(Exception):
    """Le verdict ne correspond plus à la pull request : rien n'est écrit ni fusionné."""


@dataclass(frozen=True)
class Plan:
    langue: str
    commentaire: str
    entree: dict
    action: str
    defi: str
    empreinte: str
    statut: str
    ecart: bool = False


# --- référence courante ------------------------------------------------------------------------------

def reference_courante(resultats_defi: Path, temoin: Path) -> str:
    """Empreinte de la référence du défi : dernière promue du registre, sinon le témoin. Une copie dont
    le contenu n'a plus l'empreinte inscrite est refusée (`ValueError`), comme le fait le moteur."""
    chemin = Registre(Path(resultats_defi) / "registre.jsonl").reference(Path(temoin))
    calculee = empreinte_de_regle(chemin.read_bytes())
    if chemin != Path(temoin) and calculee != chemin.stem:
        raise ValueError("la copie de la règle de référence ne correspond pas à son empreinte")
    return calculee


# --- le plan -----------------------------------------------------------------------------------------

def _action(rendu: ecriture.Ecriture) -> str:
    if rendu.fusionner:
        return "fusionner"
    return "fermer" if rendu.fermer else "aucune"


def planifier(verdict: dict, soumission: Soumission, octets: bytes, reference: str,
              langue: str = "fr") -> Plan:
    """Vérifie le verdict contre la règle relue et la référence courante, puis prépare l'écriture."""
    v = valider(verdict)   # verdict faux : ValueError, jamais un écart
    if type(octets) is not bytes:
        raise ValueError("octets de la règle attendus")
    if not ecriture.meme_empreinte(v, empreinte_de_regle(octets)):
        raise Ecart("empreinte différente de la règle relue")
    if not ecriture.meme_reference(v, reference):
        raise Ecart("référence différente de la référence courante")
    try:
        rendu = ecriture.preparer(v, soumission, langue)
    except ValueError:
        raise Ecart("verdict d'une autre soumission") from None
    return Plan(langue=langue, commentaire=rendu.commentaire, entree=dict(rendu.entree_registre),
                action=_action(rendu), defi=soumission.defi, empreinte=v["empreinte"], statut=v["statut"])


def planifier_ecart(verdict: dict, soumission: Soumission, octets: bytes, langue: str = "fr") -> Plan:
    """Écart constaté (pull request changée, introuvable, verdict en retard) : rien ne sera fusionné, mais
    l'essai est inscrit. Verdict d'autres octets ou d'une autre soumission que celle établie au commit
    jugé : `ValueError` (verdict forgé), rien n'est inscrit. Promotion : inscrite `écartée`, jamais `promue`.
    Commentaire : pour un jugement, la phrase fixe d'écart (essai compté) ; pour un refus d'avant jugement
    (forme, doublon, quota), le commentaire du refus, qui ne compte pas."""
    v = valider(verdict)
    if type(octets) is not bytes or not ecriture.meme_empreinte(v, empreinte_de_regle(octets)):
        raise ValueError("le verdict n'est pas celui de la règle relue")
    rendu = ecriture.preparer(v, soumission, langue)   # autre auteur ou autre défi : ValueError
    entree = dict(rendu.entree_registre)
    if v["statut"] == "promue":
        entree = {**entree, "statut": STATUT_ECARTEE}
    juge = v["statut"] in ("promue", "rejetée")
    commentaire = ecriture.suite(langue, "ecart") + "\n" if juge else rendu.commentaire
    return Plan(langue=langue, commentaire=commentaire, entree=entree,
                action="aucune", defi=soumission.defi, empreinte=v["empreinte"], statut=v["statut"], ecart=True)


# --- verdict reçu ------------------------------------------------------------------------------------

def verdict_recu(dossier: Path) -> Path:
    """Le dossier de la pièce jointe ne contient qu'un fichier ordinaire, `verdict.json` ; sinon ValueError."""
    dossier = Path(dossier)
    if dossier.is_symlink() or not dossier.is_dir():
        raise ValueError("pièce jointe illisible")
    noms = os.listdir(dossier)
    chemin = dossier / NOM_DU_VERDICT
    if noms != [NOM_DU_VERDICT] or chemin.is_symlink() or not chemin.is_file():
        raise ValueError("pièce jointe illisible")
    return chemin


def tolerance_fraicheur() -> int:
    """Âge maximal d'un verdict à l'écriture : tâche de jugement entière, puis attente de l'écriture."""
    return duree.minutes_de_la_tache() * 60 + ATTENTE_ECRITURE_MAX


def frais(verdict: dict, maintenant: datetime) -> bool:
    """Le verdict a été rendu pendant ce contrôle-ci, à l'écart d'horloge près."""
    age = (maintenant - datetime.fromisoformat(verdict["quand"])).total_seconds()
    return -AVANCE_MAX <= age <= tolerance_fraicheur()


def ecrire_plan(chemin: Path, plan: Plan) -> None:
    ecrire_json(chemin, asdict(plan))


def lire_plan(chemin: Path) -> Plan:
    """Relit un plan écrit par l'étape précédente de la même tâche, en contrôlant sa forme."""
    objet = lire_json(chemin, PLAN_MAX)
    champs = set(Plan.__dataclass_fields__)
    if type(objet) is not dict or set(objet) != champs:
        raise ValueError("plan illisible")
    if objet["action"] not in ACTIONS or objet["langue"] not in ecriture.LANGUES:
        raise ValueError("plan illisible")
    if not all(type(objet[c]) is str for c in champs - {"entree", "ecart"}) or type(objet["entree"]) is not dict:
        raise ValueError("plan illisible")
    if type(objet["ecart"]) is not bool or (objet["ecart"] and objet["action"] != "aucune"):
        raise ValueError("plan illisible")
    return Plan(**objet)


# --- inscription -------------------------------------------------------------------------------------

def inscrire(donnees: Path, plan: Plan, verdict: dict, octets: bytes) -> None:
    """Inscrit l'essai au registre de la branche de données ; pour un jugement, écrit aussi le verdict
    (`resultats/<defi>/<empreinte>.json`, jamais écrasé, retiré si l'inscription échoue) ; pour une
    promotion, la copie de la règle (par `Registre.inscrire`, qui refuse une empreinte déjà jugée)."""
    if empreinte_de_regle(octets) != plan.empreinte or verdict.get("empreinte") != plan.empreinte:
        raise ValueError("les octets ou le verdict ne sont pas ceux du plan")
    dossier = Path(donnees) / "resultats" / plan.defi
    dossier.mkdir(parents=True, exist_ok=True)
    registre = Registre(dossier / "registre.jsonl")
    if deja_inscrite(registre, plan.entree):   # contrôle relancé après une inscription réussie
        return
    try:
        _inscrire_sous_verrou(registre, dossier, plan, verdict, octets)
    finally:
        # Le verrou du registre ne doit pas être versé sur la branche de données.
        (dossier / "registre.jsonl.verrou").unlink(missing_ok=True)


def deja_inscrite(registre: Registre, entree: dict) -> bool:
    """Une ligne identique (mêmes champs du registre) existe déjà : relancer l'écriture n'inscrit pas deux fois."""
    return any(all(e.get(c) == entree.get(c) for c in CHAMPS) for e in registre.entrees())


def _inscrire_sous_verrou(registre: Registre, dossier: Path, plan: Plan, verdict: dict, octets: bytes) -> None:
    statut = plan.entree.get("statut")
    source = octets if statut == "promue" else None
    if statut not in ("promue", "rejetée"):   # refus et `écartée` : la ligne seule
        registre.inscrire(plan.entree, source)
        return
    cible = dossier / f"{plan.empreinte}.json"
    creer(cible, (json.dumps(verdict, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    try:
        registre.inscrire(plan.entree, source)
    except BaseException:
        os.unlink(cible)
        raise


# --- fusion et commentaire ---------------------------------------------------------------------------

def requete_fusion(soumission: Soumission, numero: int, sha: str) -> dict:
    """Corps de `PUT /repos/{o}/{r}/pulls/{n}/merge` : la fusion n'a lieu que si la tête est encore `sha`.
    Le titre est construit ici (jamais le titre de la pull request, texte libre de son auteur)."""
    if type(numero) is not int or numero <= 0:
        raise ValueError("numéro de pull request invalide")
    return {"sha": sha_git(sha), "merge_method": "squash",
            "commit_title": f"Soumission {soumission.chemin} (#{numero})", "commit_message": ""}


def corps_du_commentaire(plan: Plan | None, issue: str) -> dict:
    """Le commentaire publié après l'action : celui du verdict, puis la phrase fixe de ce qui s'est passé."""
    if issue == "ecart":
        if plan is None or not plan.ecart:
            raise ValueError("issue incohérente avec l'action prévue")
        return {"body": plan.commentaire}
    if plan is None or plan.ecart or issue not in ISSUES_PAR_ACTION[plan.action]:
        raise ValueError("issue incohérente avec l'action prévue")
    if issue == "aucune":
        return {"body": plan.commentaire}
    return {"body": plan.commentaire.rstrip("\n") + "\n\n" + ecriture.suite(plan.langue, issue) + "\n"}
