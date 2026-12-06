"""Sous-commandes de la tâche d'écriture (`jugement.yml`, tâche `ecrire`) : verdict reçu, rattachement au
commit de l'événement par sous-arbres, relecture de la pull request, plan normal ou d'écart, inscription,
fusion, commentaire. Voir `controle/__main__.py` pour les conventions (entrées, sorties, codes)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

from controle import api, apres, fichiers, juge
from controle.api import HorsCircuit
from controle.cli_commun import (Erreur as _Erreur, _api, _ecrire_soumission, _hors_circuit, _lire_soumission,
                                 _nom_de_dossier)
from controle.soumission import Refus, analyser
from controle.verdict_schema import charger


def artefact(a: argparse.Namespace) -> int:
    fichiers.ecrire_sorties(a.sorties, {"ARTEFACT": str(api.artefact(_api(a.liste), a.nom))})
    return 0


def recu(a: argparse.Namespace) -> int:
    """La pièce jointe : un seul fichier `verdict.json`, valide (sinon erreur : le contrôle s'arrête et la
    pièce jointe reste, ce qui arrête le circuit). Fraîcheur : n'empêche que la fusion, jamais l'inscription."""
    verdict = charger(apres.verdict_recu(a.dossier))
    frais = apres.frais(verdict, datetime.now(timezone.utc))
    fichiers.ecrire_sorties(a.sorties, {"FRAIS": "oui" if frais else "non", "DEFI_VERDICT": verdict["defi"],
                                        "AUTEUR_VERDICT": verdict["auteur"]})
    return 0


def descendre(a: argparse.Namespace) -> int:
    """Un niveau d'arbre (`GET …/git/trees/{sha}`, non récursif) : écrit sur la sortie le sha du dossier
    `--nom` (ou son nom réel avec `--rendre nom`), `absent` s'il n'y est pas ; avec `--obligatoire`,
    absent est une erreur. Valeurs validées (40 hexadécimaux, ou nom de dossier sûr)."""
    try:
        trouve = api.sous_arbre(_api(a.arbre), a.attendu, a.nom, casse_libre=a.casse_libre == "oui")
    except HorsCircuit:
        raise _Erreur("arbre illisible ou ambigu") from None
    if trouve is None:
        if a.obligatoire == "oui":
            raise _Erreur("dossier absent du commit jugé")
        print("absent")
        return 0
    nom, sha = trouve
    print(_nom_de_dossier(nom) if a.rendre == "nom" else sha)
    return 0


def ref(a: argparse.Namespace) -> int:
    """Commit de la branche principale (`GET …/git/ref/heads/{branche}`), écrit sur la sortie."""
    try:
        print(api.commit_de_ref(_api(a.ref), a.branche))
    except HorsCircuit:
        raise _Erreur("référence de la branche principale illisible") from None
    return 0


def rattacher(a: argparse.Namespace) -> int:
    """L'essai établi par la tâche d'écriture à partir du commit de l'événement, jamais de la pull request :
    le dossier du compte (trouvé dans l'arbre du défi, casse libre) et son unique fichier nouveau face au
    même dossier de la branche principale. Écrit la soumission rattachée et le sha de son blob ; les octets
    seront comparés à l'empreinte du verdict (autre empreinte : verdict forgé, erreur)."""
    verdict = charger(apres.verdict_recu(a.dossier))
    principal = None if a.principal is None else _api(a.principal)
    try:
        trouve = api.sous_arbre(_api(a.defi_arbre), a.defi_attendu, verdict["auteur"], casse_libre=True)
        api_exiger_meme(trouve, a.compte_attendu)
        nom, sha_blob = api.fichier_nouveau(_api(a.compte_arbre), a.compte_attendu, principal,
                                            a.principal_attendu, juge.TAILLE_REGLE_MAX)
        chemin = f"soumissions/{verdict['defi']}/{trouve[0]}/{nom}"
        # Compte canonique : celui du verdict, que `analyser` compare au dossier sans tenir compte de la
        # casse (le dossier a été trouvé à ce nom, casse libre) ; jamais le nom du dossier, dont la casse
        # peut différer et ferait lever `ecriture._lier` sur un écart.
        rendu = analyser([{"filename": chemin, "status": "added"}], verdict["auteur"])
        juge.exiger_defi_ouvert(a.defis, rendu.defi)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison, "RATTACHE")
    except Refus as refus:
        return _hors_circuit(a.sorties, refus.raison_publique.rstrip("."), "RATTACHE")
    _ecrire_soumission(a.sortie, rendu, 0, a.sha)
    fichiers.ecrire_sorties(a.sorties, {"RATTACHE": "oui", "BLOB": sha_blob, "DEFI": rendu.defi})
    return 0


def api_exiger_meme(trouve: tuple[str, str] | None, sha: str) -> None:
    if trouve is None or trouve[1] != sha:
        raise HorsCircuit(api.R_ARBRE)


def arbre(a: argparse.Namespace) -> int:
    """Arbre d'un commit (`GET …/git/commits/{sha}`) : dans `--sorties` (`ARBRE`), ou sur la sortie."""
    try:
        sha_arbre = api.arbre_du_commit(_api(a.commit), a.sha)
    except HorsCircuit:
        raise _Erreur("commit illisible") from None
    if a.sorties is None:
        print(sha_arbre)
    else:
        fichiers.ecrire_sorties(a.sorties, {"ARBRE": sha_arbre})
    return 0


def a_commenter(a: argparse.Namespace) -> int:
    numero = api.pull_request_a_commenter(_api(a.pulls), a.sha, a.depot, a.depot_tete, a.branche_tete)
    fichiers.ecrire_sorties(a.sorties, {"NUMERO_COMMENTAIRE": "" if numero is None else str(numero)})
    return 0


def ecriture(a: argparse.Namespace) -> int:
    verdict = charger(apres.verdict_recu(a.dossier))
    soumission_, _, _ = _lire_soumission(a.soumission)
    rattachee, _, _ = _lire_soumission(a.rattachee)
    if rattachee.chemin != soumission_.chemin:
        return _hors_circuit(a.sorties, "le verdict ne correspond plus à la pull request")
    octets = fichiers.lire_octets(a.regle, juge.TAILLE_REGLE_MAX)
    temoin = a.racine / "defis" / soumission_.defi / "temoin.py"
    reference = apres.reference_courante(a.donnees / "resultats" / soumission_.defi, temoin)
    try:
        plan = apres.planifier(verdict, soumission_, octets, reference)
    except apres.Ecart:
        return _hors_circuit(a.sorties, "le verdict ne correspond plus à la pull request")
    apres.ecrire_plan(a.plan, plan)
    fichiers.ecrire_sorties(a.sorties, {"ACTION": plan.action, "PLAN": "oui"})
    return 0


def ecart(a: argparse.Namespace) -> int:
    """Écart constaté : le plan qui inscrit l'essai sans rien fusionner (voir `apres.planifier_ecart`)."""
    verdict = charger(apres.verdict_recu(a.dossier))
    rattachee, _, _ = _lire_soumission(a.rattachee)
    octets = fichiers.lire_octets(a.regle, juge.TAILLE_REGLE_MAX)
    try:
        plan = apres.planifier_ecart(verdict, rattachee, octets)
    except ValueError:
        raise _Erreur("le verdict n'est pas celui de la règle du commit jugé : verdict forgé, rien "
                      "n'est inscrit") from None
    apres.ecrire_plan(a.plan, plan)
    fichiers.ecrire_sorties(a.sorties, {"PLAN": "oui"})
    return 0


def avant_fusion(a: argparse.Namespace) -> int:
    """Relecture juste avant la fusion : ouverte, vers la branche principale, tête = commit jugé."""
    try:
        api.lire_pull_request(_api(a.pr), a.numero, a.sha, a.depot, a.branche)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison, "FUSION")
    fichiers.ecrire_sorties(a.sorties, {"FUSION": "oui"})
    return 0


def inscrire(a: argparse.Namespace) -> int:
    plan = apres.lire_plan(a.plan)
    apres.inscrire(a.donnees, plan, charger(apres.verdict_recu(a.dossier)), fichiers.lire_octets(a.regle, juge.TAILLE_REGLE_MAX))
    return 0


def fusion(a: argparse.Namespace) -> int:
    soumission_, numero, sha = _lire_soumission(a.soumission)
    fichiers.ecrire_json(a.sortie, apres.requete_fusion(soumission_, numero, sha))
    return 0


def commentaire(a: argparse.Namespace) -> int:
    plan = apres.lire_plan(a.plan) if a.plan is not None else None
    fichiers.ecrire_json(a.sortie, apres.corps_du_commentaire(plan, a.issue))
    return 0
