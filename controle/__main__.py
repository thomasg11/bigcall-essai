"""`python3 -m controle <sous-commande>` : point d'entrée mince des contrôles GitHub (`.github/workflows/`).

Entrées par fichiers (réponses de `gh api`, fichier de l'événement) et par arguments déjà validés ; aucune
valeur n'est interpolée dans le shell. Sorties : fichiers, lignes `CLE=valeur` ajoutées à `--sorties`
(`$GITHUB_ENV`, valeurs validées par `controle.fichiers.ecrire_sorties`) et code de retour :
0 fait (y compris « hors circuit » : `CIRCUIT=non`), 1 refus publié (forme), 2 erreur. Le journal ne reçoit
que des phrases fixes : jamais une graine, un secret ni un texte venu de la pull request.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from controle import adhesion, api, fichiers, filet, juge
from controle.cli_commun import (_NOM_SUR, TAILLE_API, Erreur as _Erreur, _api, _ecrire_soumission, _hors_circuit,
                                 _lire_soumission)
from controle.cli_ecriture import (a_commenter, arbre, artefact, avant_fusion, commentaire, descendre, ecart,
                                   ecriture, fusion, inscrire, rattacher, recu, ref)
from controle.api import HorsCircuit
from controle.soumission import Refus, analyser
from controle.verdict_schema import charger

PYTHON_DU_BAC = (3, 12)   # version de l'image du bac (`moteur.bac_conteneur.IMAGE`, python:3.12-slim)
CODE_REFUS, CODE_ERREUR = 1, 2


# --- tâche de jugement (et relecture par la tâche d'écriture) ------------------------------------

def reperer(a: argparse.Namespace) -> int:
    try:
        numero = api.trouver_pull_request(_api(a.pulls), a.sha, a.depot, a.branche)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison)
    fichiers.ecrire_sorties(a.sorties, {"CIRCUIT": "oui", "NUMERO": str(numero)})
    return 0


def soumission(a: argparse.Namespace) -> int:
    try:
        auteur = api.lire_pull_request(_api(a.pr), a.numero, a.sha, a.depot, a.branche)
        rendu = analyser(api.fichiers_de_pages(_api(a.fichiers)), auteur)
        arbre = api.arbre_du_commit(_api(a.commit), a.sha)
        juge.exiger_defi_ouvert(a.defis, rendu.defi)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison)
    except Refus as refus:
        return _hors_circuit(a.sorties, refus.raison_publique.rstrip("."))
    _ecrire_soumission(a.sortie, rendu, a.numero, a.sha)
    fichiers.ecrire_sorties(a.sorties, {"AUTEUR": rendu.compte, "DEFI": rendu.defi, "ARBRE": arbre})
    return 0


def blob(a: argparse.Namespace) -> int:
    soumission_, _, _ = _lire_soumission(a.soumission)
    try:
        sha_blob = api.entree_du_fichier(_api(a.arbre), a.attendu, soumission_.chemin, juge.TAILLE_REGLE_MAX)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison)
    fichiers.ecrire_sorties(a.sorties, {"BLOB": sha_blob})
    return 0


def regle(a: argparse.Namespace) -> int:
    try:
        octets = api.octets_du_blob(_api(a.blob), a.attendu, juge.TAILLE_REGLE_MAX)
    except HorsCircuit as hors:
        return _hors_circuit(a.sorties, hors.raison, a.drapeau or "CIRCUIT")
    juge.ecrire_regle(a.sortie, octets)
    return 0


def racine(a: argparse.Namespace) -> int:
    soumission_, _, _ = _lire_soumission(a.soumission)
    juge.copier_resultats(a.donnees, a.racine, soumission_.defi)
    octets = fichiers.lire_octets(a.regle, juge.TAILLE_REGLE_MAX)
    empreinte = juge.empreinte_de_regle(octets)
    # Même ordre que le moteur : la forme d'abord (chemin rapide, sans graines ni durée fixe), puis le
    # registre (doublon, quota).
    etat = juge.FORME if juge.refusee_a_la_forme(octets) else juge.etat_du_registre(
        a.racine / "resultats", soumission_.defi, soumission_.compte, empreinte,
        juge.jour_utc(datetime.now(timezone.utc)))
    fichiers.ecrire_sorties(a.sorties, {"EMPREINTE": empreinte, "GRAINES": "oui" if etat == juge.LIBRE else "non"})
    return 0


def graines(a: argparse.Namespace) -> int:
    soumission_, _, _ = _lire_soumission(a.soumission)
    texte = os.environ.get(juge.variable_des_graines(soumission_.defi), "")
    try:
        juge.ecrire_graines(a.racine, soumission_.defi, texte)
    except ValueError:
        raise _Erreur("graines absentes ou mal formées pour ce défi") from None
    return 0


STATUTS_SANS_GRAINES = ("forme", "doublon", "quota")


def verdict_juge(a: argparse.Namespace) -> int:
    """Le verdict rendu par le moteur passe le schéma avant d'être joint (sinon : erreur, rien n'est joint).
    `--refus oui` (chemin rapide, sans graines ni image) : seul un refus d'avant les étages est admis."""
    verdict = charger(a.verdict)
    if a.refus == "oui" and verdict["statut"] not in STATUTS_SANS_GRAINES:
        raise _Erreur("verdict d'un jugement sur le chemin sans graines")
    return 0


# --- tâche d'écriture ----------------------------------------------------------------------------

def _pages(dossier: Path) -> list[object]:
    """Pages `1.json` … `k.json` écrites par la boucle du contrôle, dans l'ordre, sans trou."""
    noms = sorted(n for n in os.listdir(dossier) if re.fullmatch(r"[1-9][0-9]?\.json", n))
    noms = sorted(noms, key=lambda n: int(n[:-5]))
    if not noms or noms != [f"{i}.json" for i in range(1, len(noms) + 1)] or len(os.listdir(dossier)) != len(noms):
        raise _Erreur("pages des exécutions illisibles")
    return [_api(dossier / nom) for nom in noms]


def _lectures(dossier: Path) -> dict[str, list[list[object]]]:
    """`<conclusion>/tranches.txt` et, pour la i-ème tranche, `<conclusion>/<i>/<page>.json`."""
    lectures = {}
    for conclusion in filet.CONCLUSIONS:
        texte = fichiers.lire_octets(dossier / conclusion / "tranches.txt", 4096).decode("ascii")
        tranches = [filet.tranche_valide(ligne) for ligne in texte.splitlines()]
        lectures[conclusion] = [_pages(dossier / conclusion / str(i)) for i in range(1, len(tranches) + 1)]
    return lectures


def filet_soi(a: argparse.Namespace) -> int:
    """Auto-contrôle : l'exécution courante, relue, passe le tri du filet."""
    filet.exiger_courante(_api(a.execution), a.courante, a.id_depot, a.depot)
    return 0


def filet_fenetre(_a: argparse.Namespace) -> int:
    print(filet.fenetre(datetime.now(timezone.utc).date()))
    return 0


def filet_tranches(a: argparse.Namespace) -> int:
    """Les recherches à faire pour une conclusion, une par ligne, d'après la première page de toute la fenêtre."""
    for tranche in filet.tranches(_api(a.sonde), datetime.now(timezone.utc).date()):
        print(tranche)
    return 0


def filet_page(a: argparse.Namespace) -> int:
    """Code 0 si la page d'exécutions est pleine (il faut lire la suivante), 1 sinon."""
    return 0 if filet.page_pleine(_api(a.page)) else 1


def filet_candidats(a: argparse.Namespace) -> int:
    """Écrit sur la sortie, une par ligne, les exécutions du circuit dont il faut lire les pièces (entiers)."""
    for id_execution in filet.candidats(_lectures(a.executions), a.id_depot, a.depot, a.courante):
        print(id_execution)
    return 0


def en_attente(a: argparse.Namespace) -> int:
    """Avant de juger : aucun verdict d'une exécution précédente du circuit en attente d'inscription.
    Sinon le circuit s'arrête en erreur, et le message dit quelle exécution et quelle pièce jointe."""
    ids = filet.candidats(_lectures(a.executions), a.id_depot, a.depot, a.courante)
    pieces = {}
    for id_execution in ids:
        chemin = a.pieces / f"{id_execution}.json"
        if chemin.is_file():
            pieces[id_execution] = _api(chemin)
    bloquants = filet.bloquants(ids, pieces)
    if bloquants:
        id_execution, id_piece = bloquants[0]
        raise _Erreur(f"le verdict de l'exécution {id_execution} de jugement (pièce jointe {id_piece}) n'est "
                      "pas inscrit au registre ; circuit arrêté. Relancer cette exécution (« Re-run failed "
                      "jobs »), ou voir docs/mise-en-place-github.md, « Lever l'arrêt du circuit ».")
    return 0


# --- forme, rejoindre, divers --------------------------------------------------------------------

def forme(a: argparse.Namespace) -> int:
    liste = api.fichiers_de_pages(_api(a.fichiers))
    noms = [f.get("filename") for f in liste if type(f) is dict]
    if not any(type(n) is str and n.startswith("soumissions/") for n in noms):
        fichiers.ecrire_sorties(a.sorties, {"SOUMISSION": "non"})
        print("Cette pull request ne touche pas `soumissions/` : ce n'est pas une soumission.")
        return 0
    try:
        rendu = analyser(liste, a.auteur)
        chemin = a.racine / rendu.chemin
        if chemin.is_symlink() or not chemin.is_file():
            raise Refus("Le fichier de la soumission doit être un fichier ordinaire, pas un lien symbolique.")
        if chemin.stat().st_size > juge.TAILLE_REGLE_MAX:
            raise Refus(f"Le fichier de la soumission est trop gros : au plus {juge.TAILLE_REGLE_MAX} octets.")
    except Refus as refus:
        with open(a.resume, "a", encoding="utf-8") as flux:
            flux.write(f"### Soumission refusée\n\n{refus.raison_publique}\n")
        print(f"Soumission refusée : {refus.raison_publique}")
        return CODE_REFUS
    fichiers.ecrire_sorties(a.sorties, {"SOUMISSION": "oui", "DEFI": rendu.defi, "CHEMIN": rendu.chemin,
                                        "AUTEUR": rendu.compte})
    return 0


def participants(a: argparse.Namespace) -> int:
    adhesion.copier_participants(a.donnees, a.cible, a.projets)
    return 0


def rejoindre(a: argparse.Namespace) -> int:
    rendu = adhesion.adherer(fichiers.lire_json(a.evenement, TAILLE_API), a.projets, a.donnees, a.jour)
    fichiers.ecrire_json(a.commentaire, {"body": rendu.commentaire})
    fichiers.ecrire_sorties(a.sorties, {"NUMERO": str(rendu.numero), "AJOUT": "oui" if rendu.ajout else "non"})
    return 0


def image(_a: argparse.Namespace) -> int:
    from moteur.bac_conteneur import IMAGE
    print(IMAGE)
    return 0


def verifier_python(_a: argparse.Namespace) -> int:
    if sys.version_info[:2] != PYTHON_DU_BAC:
        raise _Erreur("la version de Python du contrôle n'est pas celle de l'image du bac")
    return 0


# --- analyse des arguments -----------------------------------------------------------------------

def _sha(texte: str) -> str:
    try:
        return api.sha_git(texte)
    except ValueError as erreur:
        raise argparse.ArgumentTypeError(str(erreur)) from None


def _drapeau(texte: str) -> str:
    if texte not in ("CIRCUIT", "RATTACHE"):
        raise argparse.ArgumentTypeError("drapeau inconnu")
    return texte




def _nom(texte: str) -> str:
    if not _NOM_SUR.fullmatch(texte) or texte in (".", ".."):
        raise argparse.ArgumentTypeError("nom refusé")
    return texte


def _oui(texte: str) -> str:
    if texte not in ("oui", "non"):
        raise argparse.ArgumentTypeError("oui ou non attendu")
    return texte


def _numero(texte: str) -> int:
    if not texte.isascii() or not texte.isdigit() or len(texte) > 9 or int(texte) <= 0:
        raise argparse.ArgumentTypeError("numéro de pull request invalide")
    return int(texte)


# Identifiants d'exécution (`github.run_id`, 11 chiffres en 2026) et de dépôt (`github.repository_id`) :
# des entiers 64 bits chez GitHub. Borne : 19 chiffres, la longueur de 2^63 − 1, et au plus 2^63 − 1.
_IDENTIFIANT = re.compile(r"[1-9][0-9]{0,18}")
IDENTIFIANT_MAX = 2 ** 63 - 1


def _identifiant(texte: str) -> int:
    if not _IDENTIFIANT.fullmatch(texte) or int(texte) > IDENTIFIANT_MAX:
        raise argparse.ArgumentTypeError("identifiant GitHub invalide : entier positif de 1 à 19 chiffres, "
                                         "sans signe, espace ni zéro de tête, au plus 2^63 − 1")
    return int(texte)


SOUS_COMMANDES = {
    "reperer": (reperer, {"pulls": Path, "sha": _sha, "depot": str, "branche": str, "sorties": Path}),
    "soumission": (soumission, {"pr": Path, "fichiers": Path, "commit": Path, "numero": _numero, "sha": _sha,
                                "depot": str, "branche": str, "defis": Path, "sortie": Path, "sorties": Path}),
    "blob": (blob, {"arbre": Path, "attendu": _sha, "soumission": Path, "sorties": Path}),
    "regle": (regle, {"blob": Path, "attendu": _sha, "sortie": Path, "sorties": Path, "drapeau": _drapeau}),
    "racine": (racine, {"donnees": Path, "racine": Path, "soumission": Path, "regle": Path, "sorties": Path}),
    "graines": (graines, {"racine": Path, "soumission": Path}),
    "verdict-juge": (verdict_juge, {"verdict": Path, "refus": _oui}),
    "artefact": (artefact, {"liste": Path, "nom": str, "sorties": Path}),
    "recu": (recu, {"dossier": Path, "sorties": Path}),
    "descendre": (descendre, {"arbre": Path, "attendu": _sha, "nom": _nom, "casse-libre": _oui,
                              "obligatoire": _oui, "rendre": str}),
    "ref": (ref, {"ref": Path, "branche": str}),
    "filet-soi": (filet_soi, {"execution": Path, "courante": _identifiant, "id-depot": _identifiant,
                              "depot": str}),
    "filet-fenetre": (filet_fenetre, {}),
    "filet-tranches": (filet_tranches, {"sonde": Path}),
    "filet-page": (filet_page, {"page": Path}),
    "filet-candidats": (filet_candidats, {"executions": Path, "id-depot": _identifiant, "depot": str,
                                          "courante": _identifiant}),
    "en-attente": (en_attente, {"executions": Path, "pieces": Path, "id-depot": _identifiant, "depot": str,
                                "courante": _identifiant}),
    "rattacher": (rattacher, {"dossier": Path, "defi-arbre": Path, "defi-attendu": _sha, "compte-arbre": Path,
                              "compte-attendu": _sha, "principal": Path, "principal-attendu": _sha, "sha": _sha,
                              "defis": Path, "sortie": Path, "sorties": Path}),
    "arbre": (arbre, {"commit": Path, "sha": _sha, "sorties": Path}),
    "a-commenter": (a_commenter, {"pulls": Path, "sha": _sha, "depot": str, "depot-tete": str,
                                  "branche-tete": str, "sorties": Path}),
    "ecriture": (ecriture, {"dossier": Path, "soumission": Path, "rattachee": Path, "regle": Path,
                            "donnees": Path, "racine": Path, "plan": Path, "sorties": Path}),
    "ecart": (ecart, {"dossier": Path, "rattachee": Path, "regle": Path, "plan": Path, "sorties": Path}),
    "avant-fusion": (avant_fusion, {"pr": Path, "numero": _numero, "sha": _sha, "depot": str, "branche": str,
                                    "sorties": Path}),
    "inscrire": (inscrire, {"plan": Path, "dossier": Path, "regle": Path, "donnees": Path}),
    "fusion": (fusion, {"soumission": Path, "sortie": Path}),
    "commentaire": (commentaire, {"plan": Path, "issue": str, "sortie": Path}),
    "forme": (forme, {"fichiers": Path, "auteur": str, "racine": Path, "sorties": Path, "resume": Path}),
    "participants": (participants, {"donnees": Path, "cible": Path, "projets": Path}),
    "rejoindre": (rejoindre, {"evenement": Path, "projets": Path, "donnees": Path, "jour": str,
                              "commentaire": Path, "sorties": Path}),
    "image": (image, {}),
    "verifier-python": (verifier_python, {}),
}
FACULTATIFS = {("commentaire", "plan"), ("verdict-juge", "refus"), ("regle", "drapeau"),
               ("descendre", "casse-libre"), ("descendre", "obligatoire"), ("descendre", "rendre"), ("rattacher", "principal"),
               ("rattacher", "principal-attendu"), ("arbre", "sorties")}


def analyser_arguments(arguments: list[str]) -> argparse.Namespace:
    parseur = argparse.ArgumentParser(prog="python3 -m controle", allow_abbrev=False)
    commandes = parseur.add_subparsers(dest="commande", required=True)
    for nom, (fonction, options) in SOUS_COMMANDES.items():
        sous = commandes.add_parser(nom, allow_abbrev=False)
        sous.set_defaults(fonction=fonction)
        for option, type_ in options.items():
            facultatif = (nom, option) in FACULTATIFS
            sous.add_argument(f"--{option}", type=type_, required=not facultatif, default=None)
    return parseur.parse_args(arguments)


def main(arguments: list[str]) -> int:
    args = analyser_arguments(arguments)
    try:
        return args.fonction(args)
    except _Erreur as erreur:
        print(f"Erreur du contrôle : {erreur}", file=sys.stderr)
    except filet.FiletIllisible as erreur:
        print(f"Erreur du contrôle ({args.commande}) : filet illisible, circuit arrêté : {erreur}.", file=sys.stderr)
    except (ValueError, OSError):
        print(f"Erreur du contrôle ({args.commande}) : entrée refusée ou illisible.", file=sys.stderr)
    return CODE_ERREUR


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
