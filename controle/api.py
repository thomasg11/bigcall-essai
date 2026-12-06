"""Lecture stricte des réponses de l'API GitHub, en fonctions pures (aucun appel réseau).

Le contrôle écrit chaque réponse dans un fichier (`gh api … > fichier.json`) ; ces fonctions la lisent sans
lui faire confiance. Tout ce qui n'a pas exactement la forme attendue lève `HorsCircuit` : la pull request
sort du circuit automatique (ni jugement caché, ni écriture). La raison est une phrase fixe, publique, qui
ne recopie aucune valeur de la réponse.

Pourquoi l'arbre git et le blob, et pas l'API des contenus : pour un lien symbolique vers un fichier du
dépôt, `GET /repos/{o}/{r}/contents/{chemin}` rend le contenu de la cible (documentation GitHub, « Get
repository content ») ; il ne permet donc pas de refuser un lien. L'arbre du commit donne le mode de chaque
entrée (`120000` pour un lien) ; le blob donne les octets, dont l'empreinte git est recalculée ici.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re

from controle.soumission import compte_github

SHA_GIT = re.compile(r"[0-9a-f]{40}")
MODES_ORDINAIRES = ("100644", "100755")
MODE_LIEN = "120000"

R_PULL_REQUEST = "pull request introuvable, ambiguë ou modifiée depuis le contrôle"
R_REPONSE = "réponse de l'API de forme inattendue"
R_ARBRE = "fichier de la soumission introuvable dans l'arbre du commit"
R_LIEN = "le fichier de la soumission est un lien symbolique"
R_MODE = "le fichier de la soumission n'est pas un fichier ordinaire"
R_TAILLE = "le fichier de la soumission est trop gros"
R_CASSE = "deux dossiers de ce compte ne diffèrent que par la casse dans l'arbre du commit"
R_BLOB = "octets du fichier illisibles ou différents de l'empreinte git"


class HorsCircuit(Exception):
    """La pull request sort du circuit automatique ; `raison` est une phrase fixe et publique."""

    def __init__(self, raison: str) -> None:
        super().__init__(raison)
        self.raison = raison


def _exiger(condition: bool, raison: str = R_REPONSE) -> None:
    if not condition:
        raise HorsCircuit(raison)


def sha_git(valeur: object) -> str:
    """Empreinte git (40 caractères hexadécimaux minuscules) fournie par l'appelant ; sinon `ValueError`."""
    if type(valeur) is not str or not SHA_GIT.fullmatch(valeur):
        raise ValueError("empreinte de commit invalide : 40 caractères hexadécimaux minuscules attendus")
    return valeur


def _champ(objet: object, *cles: str) -> object:
    for cle in cles:
        _exiger(type(objet) is dict and cle in objet)
        objet = objet[cle]
    return objet


def _sha(valeur: object) -> str:
    _exiger(type(valeur) is str and SHA_GIT.fullmatch(valeur) is not None)
    return valeur


# --- pull request ----------------------------------------------------------------------------------

def _elements(pages: object) -> list:
    """Pages de `gh api --paginate --slurp` (liste de listes), ou une seule page (liste d'objets)."""
    _exiger(type(pages) is list)
    if pages and all(type(page) is list for page in pages):
        return [element for page in pages for element in page]
    return list(pages)


def fichiers_de_pages(pages: object) -> list:
    """La liste des fichiers d'une pull request, à plat ; chaque élément est contrôlé par `analyser`."""
    return _elements(pages)


def trouver_pull_request(pages: object, sha: str, depot: str, branche: str) -> int:
    """Numéro de l'unique pull request ouverte vers `depot:branche` dont la tête est le commit `sha`.

    `workflow_run.pull_requests` est vide pour une pull request venue d'une copie : la pull request est
    retrouvée dans la liste des pull requests ouvertes du dépôt, par l'empreinte de sa tête.
    """
    sha = sha_git(sha)
    elements = _elements(pages)
    _exiger(all(type(e) is dict for e in elements))
    candidates = [e for e in elements if type(e.get("head")) is dict and e["head"].get("sha") == sha]
    _exiger(len(candidates) == 1, R_PULL_REQUEST)
    numero = candidates[0].get("number")
    _exiger(type(numero) is int and numero > 0, R_PULL_REQUEST)
    lire_pull_request(candidates[0], numero, sha, depot, branche)
    return numero


def lire_pull_request(pr: object, numero: int, sha: str, depot: str, branche: str) -> str:
    """Compte de l'auteur, si la pull request est toujours ouverte, vers `depot:branche`, de tête `sha`."""
    sha = sha_git(sha)
    _exiger(type(pr) is dict)
    _exiger(pr.get("number") == numero and type(pr.get("number")) is int, R_PULL_REQUEST)
    _exiger(pr.get("state") == "open", R_PULL_REQUEST)
    _exiger(_champ(pr, "head", "sha") == sha, R_PULL_REQUEST)
    _exiger(_champ(pr, "base", "ref") == branche, R_PULL_REQUEST)
    nom = _champ(pr, "base", "repo", "full_name")
    _exiger(type(nom) is str and nom.lower() == depot.lower(), R_PULL_REQUEST)
    try:
        return compte_github(_champ(pr, "user", "login"))
    except ValueError:
        raise HorsCircuit(R_PULL_REQUEST) from None


# --- commit, arbre, blob ---------------------------------------------------------------------------

def arbre_du_commit(commit: object, sha: str) -> str:
    """Empreinte de l'arbre du commit `sha` (`GET /repos/{o}/{r}/git/commits/{sha}`)."""
    _exiger(_champ(commit, "sha") == sha_git(sha))
    return _sha(_champ(commit, "tree", "sha"))


def entree_du_fichier(arbre: object, sha_arbre: str, chemin: str, taille_max: int) -> str:
    """Empreinte du blob de `chemin` dans l'arbre récursif (`GET …/git/trees/{arbre}?recursive=1`).

    Exige un arbre complet (`truncated` faux), une seule entrée à ce chemin, de type blob, en mode de
    fichier ordinaire (jamais `120000`, lien symbolique), de taille entière au plus `taille_max`.
    """
    _exiger(_champ(arbre, "sha") == sha_git(sha_arbre))
    _exiger(_champ(arbre, "truncated") is False)
    entrees = _champ(arbre, "tree")
    _exiger(type(entrees) is list and all(type(e) is dict for e in entrees))
    trouvees = [e for e in entrees if e.get("path") == chemin]
    _exiger(len(trouvees) == 1, R_ARBRE)
    _exiger(not _dossier_en_double(entrees, chemin), R_CASSE)
    entree = trouvees[0]
    _exiger(entree.get("mode") != MODE_LIEN, R_LIEN)
    _exiger(entree.get("mode") in MODES_ORDINAIRES and entree.get("type") == "blob", R_MODE)
    taille = entree.get("size")
    _exiger(type(taille) is int and taille >= 0)
    _exiger(taille <= taille_max, R_TAILLE)
    return _sha(entree.get("sha"))


def _dossier_en_double(entrees: list[dict], chemin: str) -> bool:
    """Vrai si le dossier du compte existe aussi sous une autre casse (`alice/` et `Alice/`) : la tâche
    d'écriture, qui le cherche casse libre, le trouverait ambigu et arrêterait le circuit."""
    parent, dossier = chemin.rsplit("/", 2)[:2]
    prefixe = parent + "/"
    for e in entrees:
        chemin_e = e.get("path")
        if type(chemin_e) is str and chemin_e.startswith(prefixe):
            nom = chemin_e[len(prefixe):].split("/", 1)[0]
            if nom != dossier and nom.lower() == dossier.lower():
                return True
    return False


def hachage_git(octets: bytes) -> str:
    """Empreinte git d'un blob : SHA-1 de « blob <taille>\\0 » suivi des octets."""
    return hashlib.sha1(b"blob %d\0" % len(octets) + octets).hexdigest()


def octets_du_blob(blob: object, sha_blob: str, taille_max: int) -> bytes:
    """Octets du blob (`GET …/git/blobs/{sha}`), dont l'empreinte git recalculée doit être `sha_blob`."""
    _exiger(_champ(blob, "sha") == sha_git(sha_blob))
    _exiger(_champ(blob, "encoding") == "base64")
    taille, contenu = _champ(blob, "size"), _champ(blob, "content")
    _exiger(type(taille) is int and type(contenu) is str and contenu.isascii())
    _exiger(taille <= taille_max and len(contenu) <= 2 * taille_max + 1024, R_TAILLE)
    try:
        octets = base64.b64decode("".join(contenu.split()), validate=True)
    except (binascii.Error, ValueError):
        raise HorsCircuit(R_BLOB) from None
    _exiger(len(octets) <= taille_max, R_TAILLE)
    _exiger(len(octets) == taille and hachage_git(octets) == sha_blob, R_BLOB)
    return octets


# --- tâche d'écriture : pull request à commenter, pièce jointe, fichier rattaché au commit ---------

def _texte_en(objet: object, *cles: str) -> str | None:
    try:
        valeur = _champ(objet, *cles)
    except HorsCircuit:
        return None
    return valeur if type(valeur) is str else None


def _de_ce_depot(e: dict, depot: str) -> bool:
    nom = _texte_en(e, "base", "repo", "full_name")
    return nom is not None and nom.lower() == depot.lower() and type(e.get("number")) is int


def pull_request_a_commenter(pages: object, sha: str, depot: str, depot_tete: str, branche_tete: str) -> int | None:
    """La pull request où dire ce qui s'est passé, même fermée ou avancée depuis le jugement ; `None` sinon.

    D'abord celle dont la tête est le commit jugé (une seule) ; sinon la plus récemment mise à jour dont la
    tête vient de la copie et de la branche de l'événement (`pages` triées par mise à jour décroissante).
    La copie de l'événement appartient à qui l'a poussée : ce choix ne peut désigner que sa pull request.
    Ne sert qu'à commenter ; jamais à décider d'écrire ou de fusionner.
    """
    sha = sha_git(sha)
    try:
        elements = [e for e in _elements(pages) if type(e) is dict and _de_ce_depot(e, depot)]
    except HorsCircuit:
        return None
    par_sha = [e for e in elements if _texte_en(e, "head", "sha") == sha]
    if par_sha:
        return par_sha[0]["number"] if len(par_sha) == 1 else None
    for e in elements:
        depot_e = _texte_en(e, "head", "repo", "full_name")
        if depot_e is not None and depot_e.lower() == depot_tete.lower() and _texte_en(e, "head", "ref") == branche_tete:
            return e["number"]
    return None


def artefact(liste: object, nom: str) -> int:
    """Identifiant de l'unique pièce jointe `nom` du contrôle (`GET …/actions/runs/{id}/artifacts`)."""
    elements = _champ(liste, "artifacts")
    _exiger(type(elements) is list and all(type(e) is dict for e in elements))
    trouves = [e for e in elements if e.get("name") == nom]
    _exiger(len(trouves) == 1)
    identifiant = trouves[0].get("id")
    _exiger(type(identifiant) is int and identifiant > 0)
    return identifiant


# --- rattachement au commit jugé, par sous-arbres (jamais l'arbre entier d'une branche) -------------

def _niveau(arbre: object, sha_arbre: str) -> list[dict]:
    """Les entrées d'un arbre non récursif (`GET …/git/trees/{sha}`), complet et du bon sha."""
    _exiger(_champ(arbre, "sha") == sha_git(sha_arbre))
    _exiger(_champ(arbre, "truncated") is False)
    entrees = _champ(arbre, "tree")
    _exiger(type(entrees) is list and all(type(e) is dict and type(e.get("path")) is str for e in entrees))
    return entrees


def sous_arbre(arbre: object, sha_arbre: str, nom: str, casse_libre: bool = False) -> tuple[str, str] | None:
    """(nom réel, sha) du dossier `nom` de cet arbre ; `None` s'il n'y est pas (un chemin absent n'est pas
    une erreur de l'API : c'est une entrée manquante du parent). Ambigu ou pas un dossier : `HorsCircuit`."""
    egal = (lambda n: n.lower() == nom.lower()) if casse_libre else (lambda n: n == nom)
    trouves = [e for e in _niveau(arbre, sha_arbre) if egal(e["path"])]
    if not trouves:
        return None
    _exiger(len(trouves) == 1, R_ARBRE)
    _exiger(trouves[0].get("type") == "tree" and trouves[0].get("mode") == "040000", R_ARBRE)
    return trouves[0]["path"], _sha(trouves[0].get("sha"))


def fichier_nouveau(arbre_compte: object, sha_compte: str, arbre_principal: object | None,
                    sha_principal: str | None, taille_max: int) -> tuple[str, str]:
    """L'unique entrée du dossier du compte, au commit jugé, absente du même dossier sur la branche
    principale ou d'un autre contenu ; rend (nom, sha du blob) après les refus de mode et de taille."""
    connus = set()
    if arbre_principal is not None:
        connus = {(e["path"], e.get("sha"), e.get("mode")) for e in _niveau(arbre_principal, sha_principal)}
    nouveaux = [e for e in _niveau(arbre_compte, sha_compte)
                if (e["path"], e.get("sha"), e.get("mode")) not in connus]
    _exiger(len(nouveaux) == 1, R_ARBRE)
    e = nouveaux[0]
    _exiger(e.get("mode") != "120000", R_LIEN)
    _exiger(e.get("mode") in ("100644", "100755") and e.get("type") == "blob", R_MODE)
    _exiger(type(e.get("size")) is int and 0 <= e["size"] <= taille_max, R_TAILLE)
    return e["path"], _sha(e.get("sha"))


def commit_de_ref(ref: object, branche: str) -> str:
    """Le commit de la branche (`GET …/git/ref/heads/{branche}`)."""
    _exiger(_champ(ref, "ref") == f"refs/heads/{branche}")
    _exiger(_champ(ref, "object", "type") == "commit")
    return _sha(_champ(ref, "object", "sha"))
