import copy

import pytest

from controle.soumission import Refus, Soumission, analyser, compte_github
from moteur.verifier import nom_d_auteur

AUTEUR = "Ada-Lovelace"
CHEMIN = "soumissions/energie/Ada-Lovelace/sobre-2.py"


def ajout(chemin: str, **autres) -> dict:
    return {"filename": chemin, "status": "added", "sha": "abc", "additions": 3, **autres}


def refus(fichiers, auteur: str = AUTEUR) -> str:
    with pytest.raises(Refus) as info:
        analyser(fichiers, auteur)
    return info.value.raison_publique


# --- cas valide -------------------------------------------------------------

def test_soumission_valide():
    assert analyser([ajout(CHEMIN)], AUTEUR) == Soumission(
        defi="energie", compte="Ada-Lovelace", nom="sobre-2", chemin=CHEMIN)


def test_casse_du_compte_ignoree_et_compte_rendu_est_celui_de_l_auteur():
    chemin = "soumissions/energie/ada-lovelace/sobre.py"
    soumission = analyser([ajout(chemin)], AUTEUR)
    assert soumission.compte == AUTEUR
    assert soumission.chemin == chemin


def test_entree_non_modifiee():
    fichiers = [ajout(CHEMIN)]
    avant = copy.deepcopy(fichiers)
    analyser(fichiers, AUTEUR)
    assert fichiers == avant


def test_soumission_est_immuable():
    soumission = analyser([ajout(CHEMIN)], AUTEUR)
    with pytest.raises(AttributeError):
        soumission.nom = "autre"  # type: ignore[misc]


def test_refus_porte_sa_raison():
    raison = refus([])
    assert isinstance(raison, str) and raison
    with pytest.raises(Refus) as info:
        analyser([], AUTEUR)
    assert str(info.value) == raison


# --- Review Focus 2 ---------------------------------------------------------

def test_dossier_d_un_autre_compte():
    raison = refus([ajout("soumissions/energie/autre-compte/x.py")])
    assert "Ada-Lovelace" in raison
    assert "autre-compte" not in raison


@pytest.mark.parametrize("chemin", [
    "soumissions/energie/../Ada-Lovelace/x.py",
    "soumissions/../soumissions/energie/Ada-Lovelace/x.py",
    "soumissions/energie/Ada-Lovelace/../x.py",
    "soumissions/energie/Ada-Lovelace/..",
    "soumissions/./energie/Ada-Lovelace/x.py",
    "soumissions/energie/./Ada-Lovelace/x.py",
    "soumissions/energie/Ada-Lovelace/./x.py",
    "soumissions/energie/..",
    "../soumissions/energie/Ada-Lovelace/x.py",
    "/soumissions/energie/Ada-Lovelace/x.py",
    "soumissions//energie/Ada-Lovelace/x.py",
    "soumissions\\energie\\Ada-Lovelace\\x.py",
    "soumissions/energie\\..\\Ada-Lovelace/x.py",
])
def test_segments_pieges(chemin):
    refus([ajout(chemin)])


@pytest.mark.parametrize("casse", ["ada-lovelace", "ADA-LOVELACE", "aDa-LoVeLaCe"])
def test_casse_du_compte_acceptee(casse):
    soumission = analyser([ajout(f"soumissions/energie/{casse}/x.py")], AUTEUR)
    assert soumission.compte == AUTEUR


@pytest.mark.parametrize("compte", [
    "ada-lovelaceK",          # K Kelvin, se replie sur « k »
    "Ada-Loveİace",                # I pointé
    "ada-lovelaceı",          # ı sans point, se replie sur « i » en majuscule
    "Ada-Lovelacе",           # е cyrillique
    "Ada‐Lovelace",           # trait d'union typographique
])
def test_compte_non_ascii_refuse_avant_comparaison(compte):
    refus([ajout(f"soumissions/energie/{compte}/x.py")])


def test_kelvin_ne_passe_pas_pour_un_k():
    refus([ajout("soumissions/energie/Kate/x.py")], "kate")


def test_i_sans_point_ne_passe_pas_pour_un_i():
    refus([ajout("soumissions/energie/ıan/x.py")], "IAN")


def test_deux_fichiers():
    raison = refus([ajout(CHEMIN), ajout("soumissions/energie/Ada-Lovelace/autre.py")])
    assert "un seul fichier" in raison


def test_aucun_fichier():
    assert "un seul fichier" in refus([])


def test_fichier_renomme():
    raison = refus([{"filename": CHEMIN, "status": "renamed",
                     "previous_filename": "soumissions/energie/Ada-Lovelace/ancien.py"}])
    assert "ajout" in raison


def test_ajout_avec_ancien_nom_refuse():
    refus([ajout(CHEMIN, previous_filename="soumissions/energie/Ada-Lovelace/a.py")])


def test_ajout_avec_ancien_nom_vide_refuse():
    refus([ajout(CHEMIN, previous_filename=None)])


@pytest.mark.parametrize("statut", ["removed", "modified", "renamed", "copied", "changed",
                                    "unchanged", "Added", "added ", "", None, 1, ["added"]])
def test_statut_autre_qu_ajout(statut):
    refus([{"filename": CHEMIN, "status": statut}])


def test_suppression():
    assert "ajout" in refus([{"filename": CHEMIN, "status": "removed"}])


def test_lien_symbolique_dans_le_chemin_n_est_pas_un_dossier_de_compte():
    # Un lien symbolique ajouté à la place du dossier du compte, ou du fichier lui-même, n'a pas de
    # mode visible dans cette liste : seul le chemin compte, et un chemin qui sort de la forme est refusé.
    refus([ajout("soumissions/energie/Ada-Lovelace")])
    refus([ajout("soumissions/energie/Ada-Lovelace/lien")])
    refus([ajout("soumissions/energie/Ada-Lovelace/x.py/y.py")])


# --- forme du chemin ----------------------------------------------------------

@pytest.mark.parametrize("chemin", [
    "energie/Ada-Lovelace/x.py",
    "Soumissions/energie/Ada-Lovelace/x.py",
    "soumission/energie/Ada-Lovelace/x.py",
    "soumissions/energie/x.py",
    "soumissions/Ada-Lovelace/x.py",
    "soumissions/energie/Ada-Lovelace/sous/x.py",
    "soumissions/energie/Ada-Lovelace/x.txt",
    "soumissions/energie/Ada-Lovelace/x.PY",
    "soumissions/energie/Ada-Lovelace/x.py ",
    "soumissions/energie/Ada-Lovelace/.py",
    "soumissions/energie/Ada-Lovelace/X.py",
    "soumissions/energie/Ada-Lovelace/sobre_2.py",
    "soumissions/energie/Ada-Lovelace/a.b.py",
    "soumissions/energie/Ada-Lovelace/" + "a" * 41 + ".py",
    "soumissions/ener_gie/Ada-Lovelace/x.py",
    "soumissions/ener gie/Ada-Lovelace/x.py",
    "soumissions/énergie/Ada-Lovelace/x.py",
    "soumissions/energie/Ada-Lovelace/x.py\n",
    "soumissions/energie/Ada-Lovelace/x\x00.py",
    "soumissions/energie/Ada-Lovelace/sobre.py\nsoumissions/energie/Ada-Lovelace/y.py",
    "",
    "soumissions",
    "soumissions/" * 300 + "x.py",
])
def test_chemins_hors_forme(chemin):
    refus([ajout(chemin)])


def test_nom_de_40_caracteres_accepte():
    nom = "a" * 40
    assert analyser([ajout(f"soumissions/energie/Ada-Lovelace/{nom}.py")], AUTEUR).nom == nom


# --- objets inattendus venus de l'API ----------------------------------------

@pytest.mark.parametrize("fichiers", [
    None, "soumissions/energie/Ada-Lovelace/x.py", {"filename": CHEMIN, "status": "added"},
    42, (x for x in []), b"abc",
])
def test_liste_de_type_inattendu(fichiers):
    refus(fichiers)


@pytest.mark.parametrize("element", [
    None, CHEMIN, 42, [CHEMIN, "added"], {"status": "added"}, {"filename": CHEMIN},
    {"filename": None, "status": "added"}, {"filename": 42, "status": "added"},
    {"filename": [CHEMIN], "status": "added"}, {"filename": CHEMIN.encode(), "status": "added"},
])
def test_element_de_forme_inattendue(element):
    refus([element])


class Chaine(str):
    pass


def test_sous_classe_de_str_refusee():
    refus([{"filename": Chaine(CHEMIN), "status": "added"}])


@pytest.mark.parametrize("auteur", [None, 42, "", "-ada", "ada-", "a--b", "a_b", "ada lovelace",
                                    "a" * 40, "ada\n", "Kate", "@ada"])
def test_auteur_invalide(auteur):
    refus([ajout("soumissions/energie/ada/x.py")], auteur)


# --- raisons publiques ---------------------------------------------------------

HOSTILES = [
    "soumissions/energie/@octocat/x.py",
    "soumissions/energie/Ada-Lovelace/[clic](https://exemple.invalid).py",
    "soumissions/energie/Ada-Lovelace/**gras**.py",
    "soumissions/energie/Ada-Lovelace/`code`.py",
    "soumissions/energie/<img src=x onerror=alert(1)>/x.py",
    "soumissions/@octocat-pirate/Ada-Lovelace/x.py",
    "soumissions/energie/Ada-Lovelace/x.py\n\n# Promue",
    "soumissions/energie/octocat/x.py",
]


@pytest.mark.parametrize("chemin", HOSTILES)
def test_raison_ne_recopie_rien_du_chemin(chemin):
    raison = refus([ajout(chemin)])
    # Les gabarits fixes (`<defi>`…) entre accents graves sont permis ; rien de l'auteur ne l'est.
    for morceau in ("@", "[", "](", "**", "<img", "\n", "#", "octocat", "img", "Promue", "clic"):
        assert morceau not in raison


@pytest.mark.parametrize("fichiers", [
    [], [ajout(CHEMIN), ajout(CHEMIN)], [{"filename": CHEMIN, "status": "removed"}],
    [ajout("soumissions/energie/autre/x.py")], [ajout("soumissions/energie/Ada-Lovelace/X.py")],
    [ajout("soumissions/ener_gie/Ada-Lovelace/x.py")], [None], None,
])
def test_raisons_en_francais_et_bornees(fichiers):
    raison = refus(fichiers)
    assert raison.endswith(".")
    assert len(raison) <= 300
    assert "\n" not in raison


def test_fichier_renomme_ne_recopie_pas_l_ancien_nom():
    raison = refus([{"filename": CHEMIN, "status": "renamed", "previous_filename": "@octocat.py"}])
    assert "octocat" not in raison and "@" not in raison


# --- compte_github ---------------------------------------------------------------

VALIDES = ["a", "A", "0", "ada", "Ada-Lovelace", "a-b-c", "a1-2b", "x" * 39, "a" + "-b" * 19]


@pytest.mark.parametrize("texte", VALIDES)
def test_compte_github_valide_et_accepte_par_nom_d_auteur(texte):
    assert compte_github(texte) == texte
    assert nom_d_auteur(compte_github(texte)) == texte


@pytest.mark.parametrize("texte", [
    "", "-a", "a-", "a--b", "-", "a_b", "a.b", "a b", "x" * 40, "a\n", "\na", "@ada",
    "Kate", "ıan", "adа", "１２３", "a/b", "a\x00",
])
def test_compte_github_invalide(texte):
    with pytest.raises(ValueError):
        compte_github(texte)


@pytest.mark.parametrize("texte", [None, 42, b"ada", ["ada"]])
def test_compte_github_type_inattendu(texte):
    with pytest.raises(ValueError):
        compte_github(texte)


def test_refus_n_est_pas_une_value_error():
    # Un Refus est attendu par l'appelant ; une ValueError interne ne doit pas s'y confondre.
    assert not issubclass(Refus, ValueError)
