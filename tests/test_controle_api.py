"""Lecture stricte des réponses de l'API GitHub (`controle.api`) : pull request retrouvée par l'empreinte du
commit, tête inchangée, fichier lu dans l'arbre du commit exact (mode, taille), octets du blob vérifiés par
leur empreinte git. Tout écart sort du circuit (`HorsCircuit`), jamais une autre exception."""

import base64
import copy
import hashlib

import pytest

from controle import api
from controle.api import HorsCircuit

DEPOT = "labo/essai"
BRANCHE = "main"
SHA = "a" * 40
ARBRE = "b" * 40
CHEMIN = "soumissions/energie/ada/regle.py"
SOURCE = b"def decider(etat):\n    return 1\n"


def hachage(octets: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(octets) + octets).hexdigest()


BLOB = hachage(SOURCE)


def pr(**autres) -> dict:
    base = {"number": 7, "state": "open", "user": {"login": "ada"},
            "head": {"sha": SHA, "repo": {"full_name": "ada/essai"}},
            "base": {"ref": BRANCHE, "repo": {"full_name": DEPOT}}}
    return {**base, **autres}


def arbre(*entrees, tronque=False) -> dict:
    defaut = ({"path": CHEMIN, "mode": "100644", "type": "blob", "sha": BLOB, "size": len(SOURCE)},)
    return {"sha": ARBRE, "truncated": tronque, "tree": list(entrees or defaut)}


def blob(octets: bytes = SOURCE, **autres) -> dict:
    contenu = base64.encodebytes(octets).decode("ascii")  # avec des sauts de ligne, comme l'API
    return {"sha": hachage(octets), "size": len(octets), "encoding": "base64", "content": contenu, **autres}


# --- retrouver la pull request ---------------------------------------------------------------------

def test_trouve_la_pull_request_par_l_empreinte_du_commit():
    pages = [[pr(number=3, head={"sha": "c" * 40}), pr()], [pr(number=9, head={"sha": "d" * 40})]]
    assert api.trouver_pull_request(pages, SHA, DEPOT, BRANCHE) == 7


@pytest.mark.parametrize("pages", [
    [], [[]], [[pr(head={"sha": "c" * 40})]],          # aucune
    [[pr(), pr(number=8)]],                              # deux pull requests sur le même commit
    [[pr(base={"ref": "autre", "repo": {"full_name": DEPOT}})]],
    [[pr(base={"ref": BRANCHE, "repo": {"full_name": "autre/depot"}})]],
    [[pr(state="closed")]],
    {"pas": "une liste"}, [["texte"]], ["texte"], [[pr()], "texte"], "x", None,
])
def test_pull_request_introuvable_ou_ambigue_sort_du_circuit(pages):
    with pytest.raises(HorsCircuit):
        api.trouver_pull_request(pages, SHA, DEPOT, BRANCHE)


def test_empreinte_de_commit_invalide_est_une_erreur_de_l_appelant():
    with pytest.raises(ValueError):
        api.trouver_pull_request([[pr()]], "A" * 40, DEPOT, BRANCHE)


# --- tête de la pull request -----------------------------------------------------------------------

def test_lire_pull_request_rend_le_compte_de_l_auteur():
    assert api.lire_pull_request(pr(), 7, SHA, DEPOT, BRANCHE) == "ada"
    assert api.lire_pull_request(pr(base={"ref": BRANCHE, "repo": {"full_name": "Labo/Essai"}}),
                                 7, SHA, DEPOT, BRANCHE) == "ada"


@pytest.mark.parametrize("modif", [
    {"head": {"sha": "c" * 40}},                    # tête déplacée depuis le jugement
    {"state": "closed"}, {"number": 8}, {"number": "7"},
    {"user": {"login": "-ada"}}, {"user": {"login": "ada\nCIRCUIT=oui"}}, {"user": None},
    {"base": {"ref": "autre", "repo": {"full_name": DEPOT}}},
    {"base": {"ref": BRANCHE, "repo": {"full_name": "pirate/essai"}}},
    {"head": None}, {"base": "main"},
])
def test_pull_request_qui_ne_correspond_plus_sort_du_circuit(modif):
    with pytest.raises(HorsCircuit):
        api.lire_pull_request(pr(**modif), 7, SHA, DEPOT, BRANCHE)


@pytest.mark.parametrize("reponse", [None, [], "texte", {"message": "Not Found"}])
def test_reponse_de_forme_inattendue_sort_du_circuit(reponse):
    with pytest.raises(HorsCircuit):
        api.lire_pull_request(reponse, 7, SHA, DEPOT, BRANCHE)


# --- fichiers de la pull request -------------------------------------------------------------------

def test_fichiers_sur_une_page_et_sur_plusieurs():
    un = {"filename": CHEMIN, "status": "added"}
    assert api.fichiers_de_pages([[un]]) == [un]
    assert api.fichiers_de_pages([un]) == [un]
    assert api.fichiers_de_pages([[un], [un]]) == [un, un]
    with pytest.raises(HorsCircuit):
        api.fichiers_de_pages({"message": "Not Found"})


# --- commit et arbre -------------------------------------------------------------------------------

def test_arbre_du_commit():
    assert api.arbre_du_commit({"sha": SHA, "tree": {"sha": ARBRE}}, SHA) == ARBRE


@pytest.mark.parametrize("commit", [
    {"sha": "c" * 40, "tree": {"sha": ARBRE}}, {"sha": SHA, "tree": {"sha": "court"}}, {"sha": SHA},
    {"sha": SHA, "tree": None}, [], None,
])
def test_commit_inattendu_sort_du_circuit(commit):
    with pytest.raises(HorsCircuit):
        api.arbre_du_commit(commit, SHA)


def test_entree_du_fichier_rend_l_empreinte_du_blob():
    autre = {"path": "README.md", "mode": "100644", "type": "blob", "sha": "c" * 40, "size": 3}
    dossier = {"path": "soumissions", "mode": "040000", "type": "tree", "sha": "d" * 40}
    entree = arbre()["tree"][0]
    assert api.entree_du_fichier(arbre(autre, dossier, entree), ARBRE, CHEMIN, 1000) == BLOB
    executable = {**entree, "mode": "100755"}
    assert api.entree_du_fichier(arbre(executable), ARBRE, CHEMIN, 1000) == BLOB


def test_lien_symbolique_refuse():
    lien = {"path": CHEMIN, "mode": "120000", "type": "blob", "sha": BLOB, "size": 12}
    with pytest.raises(HorsCircuit, match="lien symbolique"):
        api.entree_du_fichier(arbre(lien), ARBRE, CHEMIN, 1000)


def test_fichier_trop_gros_refuse():
    gros = {**arbre()["tree"][0], "size": 1001}
    with pytest.raises(HorsCircuit, match="trop gros"):
        api.entree_du_fichier(arbre(gros), ARBRE, CHEMIN, 1000)


@pytest.mark.parametrize("entrees,tronque", [
    ((), False),                                            # fichier absent (arbre vide)
    (({"path": "autre.py", "mode": "100644", "type": "blob", "sha": BLOB, "size": 3},), False),
    (({"path": CHEMIN, "mode": "160000", "type": "commit", "sha": BLOB},), False),   # sous-module
    (({"path": CHEMIN, "mode": "040000", "type": "tree", "sha": BLOB},), False),     # dossier
    (({"path": CHEMIN, "mode": "100644", "type": "blob", "sha": "court", "size": 3},), False),
    (({"path": CHEMIN, "mode": "100644", "type": "blob", "sha": BLOB, "size": "3"},), False),
    (({"path": CHEMIN, "mode": "100644", "type": "blob", "sha": BLOB, "size": True},), False),
    (({"path": CHEMIN, "mode": "100644", "type": "blob", "sha": BLOB, "size": 3},) * 2, False),
    (None, True),                                           # arbre tronqué
])
def test_arbre_inattendu_sort_du_circuit(entrees, tronque):
    reponse = {"sha": ARBRE, "truncated": tronque, "tree": list(entrees or ())}
    if entrees is None:
        reponse = arbre(tronque=True)
    with pytest.raises(HorsCircuit):
        api.entree_du_fichier(reponse, ARBRE, CHEMIN, 1000)


def test_arbre_d_un_autre_commit_sort_du_circuit():
    with pytest.raises(HorsCircuit):
        api.entree_du_fichier({**arbre(), "sha": "c" * 40}, ARBRE, CHEMIN, 1000)


# --- octets du blob --------------------------------------------------------------------------------

def test_octets_du_blob_verifies_par_l_empreinte_git():
    assert api.octets_du_blob(blob(), BLOB, 1000) == SOURCE
    assert api.hachage_git(SOURCE) == BLOB


def test_blob_remplace_refuse():
    """L'API rendrait d'autres octets sous la même empreinte : l'empreinte git recalculée les trahit."""
    faux = {**blob(), "content": base64.b64encode(b"def decider(etat):\n    return 2\n").decode()}
    with pytest.raises(HorsCircuit):
        api.octets_du_blob(faux, BLOB, 1000)


@pytest.mark.parametrize("modif", [
    {"encoding": "utf-8"}, {"size": len(SOURCE) + 1}, {"content": "@@@"}, {"content": None},
    {"sha": "c" * 40}, {"size": None},
])
def test_blob_inattendu_sort_du_circuit(modif):
    with pytest.raises(HorsCircuit):
        api.octets_du_blob({**blob(), **modif}, BLOB, 1000)


def test_blob_trop_gros_refuse_meme_si_l_arbre_disait_autre_chose():
    gros = b"#" * 2000
    with pytest.raises(HorsCircuit, match="trop gros"):
        api.octets_du_blob(blob(gros), hachage(gros), 1000)


def test_les_entrees_ne_sont_pas_modifiees():
    reponse, pages = arbre(), [[pr()]]
    avant = copy.deepcopy((reponse, pages))
    api.entree_du_fichier(reponse, ARBRE, CHEMIN, 1000)
    api.trouver_pull_request(pages, SHA, DEPOT, BRANCHE)
    assert (reponse, pages) == avant


# --- tour 1 : pull request à commenter, pièce jointe, fichier rattaché au commit -------------------

def pr_etat(numero, sha, etat="open", depot_tete="ada/essai", branche_tete="regle", base=DEPOT):
    return {"number": numero, "state": etat, "head": {"sha": sha, "ref": branche_tete,
                                                     "repo": {"full_name": depot_tete}},
            "base": {"ref": BRANCHE, "repo": {"full_name": base}}, "user": {"login": "ada"}}


def test_pull_request_a_commenter_par_l_empreinte_meme_fermee():
    pages = [[pr_etat(3, "c" * 40), pr_etat(7, SHA, etat="closed")]]
    assert api.pull_request_a_commenter(pages, SHA, DEPOT, "ada/essai", "regle") == 7


def test_pull_request_a_commenter_par_sa_branche_quand_la_tete_a_bouge():
    pages = [[pr_etat(9, "c" * 40, branche_tete="autre"), pr_etat(7, "d" * 40), pr_etat(5, "e" * 40)]]
    assert api.pull_request_a_commenter(pages, SHA, DEPOT, "ada/essai", "regle") == 7   # la plus récente


@pytest.mark.parametrize("pages", [[[]], [[pr_etat(7, "d" * 40, depot_tete="bob/essai")]],
                                   [[pr_etat(7, SHA, base="autre/depot")]], {"x": 1}])
def test_pull_request_a_commenter_introuvable(pages):
    assert api.pull_request_a_commenter(pages, SHA, DEPOT, "ada/essai", "regle") is None


def test_pull_request_a_commenter_ambigue_par_l_empreinte():
    pages = [[pr_etat(7, SHA), pr_etat(8, SHA)]]
    assert api.pull_request_a_commenter(pages, SHA, DEPOT, "ada/essai", "regle") is None


def test_artefact_du_verdict():
    liste = {"total_count": 2, "artifacts": [{"id": 11, "name": "bilan"}, {"id": 12, "name": "verdict"}]}
    assert api.artefact(liste, "verdict") == 12
    for mauvaise in ({"artifacts": []}, {"artifacts": [{"id": 1, "name": "verdict"}] * 2},
                     {"artifacts": [{"id": "1", "name": "verdict"}]}, [], None):
        with pytest.raises(HorsCircuit):
            api.artefact(mauvaise, "verdict")


def entree(chemin, mode="100644", taille=len(SOURCE), sha=BLOB):
    return {"path": chemin, "mode": mode, "type": "blob", "sha": sha, "size": taille}


def test_pull_request_a_commenter_ignore_les_elements_mal_formes():
    pages = [[{"number": 1, "base": {"repo": "texte"}}, {"number": 2, "base": "x", "head": None},
              pr_etat(7, SHA)]]
    assert api.pull_request_a_commenter(pages, SHA, DEPOT, "ada/essai", "regle") == 7


# --- tour 3 : sous-arbres, fichier nouveau du dossier, verdicts en attente, référence ---------------

D = "d" * 40
M = "e" * 40
AUTRE = hachage(b"autre\n")


def dossier(nom, sha=D):
    return {"path": nom, "mode": "040000", "type": "tree", "sha": sha}


def niveau(*entrees, sha=ARBRE, tronque=False):
    return {"sha": sha, "truncated": tronque, "tree": list(entrees)}


def test_sous_arbre_par_nom_exact_ou_sans_casse():
    racine = niveau(dossier("soumissions"), entree("README.md"), dossier("Ada", "c" * 40))
    assert api.sous_arbre(racine, ARBRE, "soumissions") == ("soumissions", D)
    assert api.sous_arbre(racine, ARBRE, "ada") is None
    assert api.sous_arbre(racine, ARBRE, "ada", casse_libre=True) == ("Ada", "c" * 40)
    assert api.sous_arbre(racine, ARBRE, "absent") is None


@pytest.mark.parametrize("reponse,nom", [
    (niveau(dossier("x"), tronque=True), "x"),                         # tronqué
    (niveau(dossier("x"), sha=D), "x"),                               # autre arbre
    (niveau(entree("x")), "x"),                                       # un fichier, pas un dossier
    (niveau(dossier("Ada"), dossier("ada", D)), "ADA"),               # ambigu sans casse
    ({"message": "Not Found"}, "x"),
])
def test_sous_arbre_refuse(reponse, nom):
    with pytest.raises(HorsCircuit):
        api.sous_arbre(reponse, ARBRE, nom, casse_libre=nom == "ADA")


def test_fichier_nouveau_du_dossier_face_a_la_branche_principale():
    commit = niveau(entree("ancienne.py", sha=AUTRE), entree("regle.py"), sha=D)
    principal = niveau(entree("ancienne.py", sha=AUTRE), sha=M)
    assert api.fichier_nouveau(commit, D, principal, M, 1000) == ("regle.py", BLOB)
    assert api.fichier_nouveau(niveau(entree("regle.py"), sha=D), D, None, None, 1000) == ("regle.py", BLOB)


def test_meme_chemin_fusionne_ailleurs_avec_d_autres_octets_reste_rattachable():
    commit = niveau(entree("regle.py"), sha=D)
    principal = niveau(entree("regle.py", sha=AUTRE), sha=M)
    assert api.fichier_nouveau(commit, D, principal, M, 1000) == ("regle.py", BLOB)


@pytest.mark.parametrize("commit,principal", [
    (niveau(entree("regle.py"), sha=D), niveau(entree("regle.py"), sha=M)),                 # rien de nouveau
    (niveau(entree("a.py"), entree("b.py", sha=AUTRE), sha=D), None),                       # deux nouveaux
    (niveau(entree("regle.py", mode="120000"), sha=D), None),                                # lien
    (niveau(entree("regle.py", taille=5000), sha=D), None),                                  # trop gros
    (niveau(entree("regle.py", mode="160000"), sha=D), None),                                # sous-module
    (niveau(entree("regle.py"), sha=D, tronque=True), None),
])
def test_fichier_nouveau_refuse(commit, principal):
    with pytest.raises(HorsCircuit):
        api.fichier_nouveau(commit, D, principal, None if principal is None else M, 1000)


def test_commit_de_la_branche_principale():
    ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}}
    assert api.commit_de_ref(ref, "main") == SHA
    for mauvaise in (dict(ref, ref="refs/heads/autre"), dict(ref, object={"type": "tag", "sha": SHA}), [ref]):
        with pytest.raises(HorsCircuit):
            api.commit_de_ref(mauvaise, "main")
