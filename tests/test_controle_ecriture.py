"""Tâche d'écriture en fonctions pures (`controle.ecriture`) : commentaire public, entrée du registre, décision
de fusionner et de fermer, à partir d'un verdict réel du moteur et de la soumission contrôlée."""

import copy
import dataclasses
import re

import pytest

from controle import ecriture
from controle.ecriture import (Ecriture, bloc_litteral, code_en_ligne, meme_empreinte, meme_reference, nombre,
                               preparer, suite)
from controle.soumission import Soumission
from moteur import registre
from tests.test_verdict_fichier import CONFIRMEE, FORGES, NON_CONFIRMEE, _change, reels  # noqa: F401

# « jeu » en radical (attrape « rejeu ») ; « game » en mot entier (pas de faux positif anglais connu)
INTERDITS = re.compile(r"gagnant|meilleur|victoire|winner|winning|best|victory|jeu|\bgames?\b", re.IGNORECASE)
FERMER = {"promue": False, "rejetée": False, "forme": True, "doublon": True, "quota": True}


def soumission_de(verdict: dict, **autres) -> Soumission:
    champs = {"defi": verdict["defi"], "compte": verdict["auteur"], "nom": "regle",
              "chemin": f"soumissions/{verdict['defi']}/{verdict['auteur']}/regle.py", **autres}
    return Soumission(**champs)


def ecrire(verdict: dict, langue: str = "fr", **autres) -> Ecriture:
    return preparer(verdict, soumission_de(verdict, **autres), langue)


def hors_blocs(texte: str) -> str:
    """Le commentaire sans ses blocs de code clôturés."""
    sortie, lignes, i = [], texte.split("\n"), 0
    while i < len(lignes):
        ouverture = re.match(r"(`{3,})", lignes[i])
        if ouverture:
            barriere, i = ouverture.group(1), i + 1
            while i < len(lignes) and not re.fullmatch(f"{barriere}`*", lignes[i]):
                i += 1
            i += 1
            continue
        sortie.append(lignes[i])
        i += 1
    return "\n".join(sortie)


def hors_code(texte: str) -> str:
    """Le commentaire sans ses blocs clôturés ni ses spans de code : ce que Markdown interpréterait."""
    ligne = hors_blocs(texte)
    return re.sub(r"(`+) .*? \1(?!`)|(`+)[^` ][^`]*?\2(?!`)", "", ligne)


def section(commentaire: str, titre: str) -> str:
    debut = commentaire.index(titre)
    fin = commentaire.find("\n#", debut + 1)
    return commentaire[debut:] if fin < 0 else commentaire[debut:fin]


# --- un cas par statut ----------------------------------------------------------------------------

@pytest.mark.parametrize("cas", ["promue", "doublon", "public_objectif", "public_execution", "forme", "quota",
                                 "cache_garde_fou", "reserve", "non_reproductible"])
@pytest.mark.parametrize("langue", ["fr", "en"])
def test_chaque_verdict_reel(reels, cas, langue):
    verdict = reels[cas]
    avant = copy.deepcopy(verdict)
    soumission = soumission_de(verdict)
    rendu = preparer(verdict, soumission, langue)
    assert verdict == avant
    assert isinstance(rendu, Ecriture)
    registre.valider(rendu.entree_registre)
    assert tuple(rendu.entree_registre) == registre.CHAMPS
    assert rendu.entree_registre == {"quand": verdict["quand"], "auteur": soumission.compte,
                                     "empreinte": verdict["empreinte"],
                                     "parent": verdict["reference"]["empreinte"],
                                     "statut": verdict["statut"], "version_charte": verdict["version_charte"]}
    assert rendu.fusionner is (verdict["statut"] == "promue")
    if langue == "fr":
        assert f"statut : {verdict['statut']}" in rendu.commentaire.split("\n")[0].lower().replace(
            "refusée à la forme", "forme").replace("quota atteint", "quota")
    assert rendu.fermer is FERMER[verdict["statut"]]
    assert not INTERDITS.search(rendu.commentaire)
    assert len(rendu.commentaire) <= ecriture.COMMENTAIRE_MAX


def test_ecriture_est_immuable(reels):
    rendu = ecrire(reels["promue"])
    with pytest.raises(dataclasses.FrozenInstanceError):
        rendu.fusionner = False


def test_entree_inscriptible_au_registre(reels, tmp_path):
    journal = registre.Registre(tmp_path / "registre.jsonl")
    for cas in ("public_objectif", "forme", "doublon", "quota"):
        journal.inscrire(ecrire(reels[cas]).entree_registre)
    journal.inscrire(ecrire(reels["promue"]).entree_registre, source=b"def decider(etat):\n    return 3\n")
    assert [e["statut"] for e in journal.entrees()] == ["rejetée", "forme", "doublon", "quota", "promue"]


# --- le commentaire -------------------------------------------------------------------------------

def test_promue_conforme_a_soumettre_au_vote(reels):
    commentaire = ecrire(reels["promue"]).commentaire
    premiere = commentaire.split("\n")[0]
    assert "promue" in premiere.lower()
    assert "conforme à la charte, à soumettre au vote" in commentaire
    assert "pas encore ouvert" in commentaire and "contre-épreuve" in commentaire
    assert "Réserve : confirmée" in commentaire
    anglais = ecrire(reels["promue"], "en").commentaire
    assert "complies with the charter, to be submitted to the vote" in anglais
    assert "not open yet" in anglais


def test_bilan_public_zone_par_zone_en_tableau(reels):
    commentaire = ecrire(reels["promue"]).commentaire
    assert "| `calme-1` | `perte` | `Z` | 9 | 6 |" in commentaire
    assert "| `calme-2` | `casse` | `Z` | 0 | 0 |" in commentaire
    execution = ecrire(reels["public_execution"]).commentaire
    assert "| `calme-1` | `perte` | `Z` | 6 | — |" in execution
    assert "RuntimeError" in execution


def test_suite_cachee_dit_quel_garde_fou_a_cede_sans_chiffre(reels):
    commentaire = ecrire(reels["cache_garde_fou"]).commentaire
    cachee = section(commentaire, "### Suite cachée")
    assert "`casse`" in cachee and "`Z`" in cachee
    assert not re.search(r"\d", cachee)
    assert "Réserve : non jouée" in commentaire


def test_reserve_non_confirmee_sans_rien_d_autre(reels):
    commentaire = ecrire(reels["reserve"]).commentaire
    assert "Réserve : non confirmée\n" in commentaire
    assert not ecrire(reels["reserve"]).fusionner


def test_non_reproductible_le_dit(reels):
    commentaire = ecrire(reels["non_reproductible"]).commentaire
    assert "reproduit" in commentaire and not INTERDITS.search(commentaire)
    assert INTERDITS.search("Rejeu : x") and INTERDITS.search("a game") and not INTERDITS.search("jour joué")


@pytest.mark.parametrize("cas", ["promue", "public_objectif", "forme", "doublon", "quota"])
@pytest.mark.parametrize("langue", ["fr", "en"])
def test_commentaire_ne_dit_rien_de_l_action_a_venir(reels, cas, langue):
    commentaire = ecrire(reels[cas], langue).commentaire
    assert not re.search(r"fusionn|est fermée|devient la référence|merged|is closed|becomes", commentaire)


@pytest.mark.parametrize("cas, attendu", [
    ("forme", "nouvelle pull request"), ("doublon", "déjà été jugée"), ("quota", "demain")])
def test_refus_avant_jugement_dit_quoi_faire(reels, cas, attendu):
    commentaire = ecrire(reels[cas]).commentaire
    assert attendu in commentaire
    assert "Suite publique" not in commentaire


def test_compte_vient_de_la_soumission(reels):
    commentaire = ecrire(reels["promue"]).commentaire
    assert "`ada`" in commentaire and "@ada" not in commentaire
    assert f"`{reels['promue']['empreinte']}`" in commentaire
    assert f"`{reels['promue']['reference']['empreinte']}`" in commentaire


# --- texte hostile --------------------------------------------------------------------------------

HOSTILES = ["`" * 12 + " fin", "```\n# Titre\n```", "</details><details open>", "<img src=x onerror=alert(1)>",
            "@everyone @ada", "[x](javascript:alert(1))", "![i](http://x/i.png)", "voir #123 et GH-1",
            "ligne\nsuivante\r\n## titre", "a‮b⁦c", "nul\x00octet", "| a | b |", "**gras** _it_",
            "\\`échappé\\`", "``", " ` ", "x" * 5000]


@pytest.mark.parametrize("charge", HOSTILES)
def test_bloc_litteral_ne_peut_pas_etre_ferme(charge):
    bloc = bloc_litteral(charge)
    premiere, milieu, derniere = bloc.split("\n")
    barriere = premiere[:len(premiere) - len("text")]
    assert set(barriere) == {"`"} and len(barriere) >= 3 and derniere == barriere
    assert not re.search("`" * len(barriere), milieu)
    assert all(c.isprintable() for c in milieu)
    assert len(milieu) <= ecriture.TEXTE_MAX + 1


@pytest.mark.parametrize("charge", HOSTILES)
def test_code_en_ligne_reste_une_seule_cellule(charge):
    span = code_en_ligne(charge)
    assert "\n" not in span and "|" not in span
    assert all(c.isprintable() for c in span)
    run = re.match(r"`+", span).group(0)
    assert span.endswith(run) and "`" * len(run) not in span[len(run):-len(run)]
    assert hors_code(span) == ""


@pytest.fixture
def sans_schema(monkeypatch):
    """Le rendu seul, sans le schéma : l'échappement ne doit pas dépendre de ce que `valider` accepte."""
    monkeypatch.setattr(ecriture, "valider", copy.deepcopy)


def inerte(commentaire: str) -> str:
    visible = hors_code(commentaire)
    for motif in ("<", ">", "@", "](", "#1", "javascript", "**gras", "onerror"):
        assert motif not in visible, (motif, visible)
    assert all(c.isprintable() or c == "\n" for c in commentaire)
    rangees = [ligne for ligne in hors_blocs(commentaire).split("\n") if ligne.startswith("|")]
    assert all(ligne.count("|") == 6 for ligne in rangees)
    return visible


@pytest.mark.parametrize("charge", HOSTILES)
def test_message_hostile_reste_inerte_dans_le_commentaire(reels, sans_schema, charge):
    visible = inerte(ecrire(_change(reels["forme"], ("message",), charge)).commentaire)
    assert visible == hors_code(ecrire(_change(reels["forme"], ("message",), "inoffensif")).commentaire)


@pytest.mark.parametrize("charge", HOSTILES)
def test_noms_et_raison_hostiles_restent_inertes(reels, sans_schema, charge):
    verdict = _change(reels["public_execution"], ("public", "raison"), charge)
    verdict = _change(verdict, ("public", "bilans", "reference"), {charge: {charge: {charge: 1}}})
    cache = _change(reels["cache_garde_fou"], ("cache", "cedes"), [{"garde_fou": charge, "zone": charge}])
    inerte(ecrire(cache).commentaire)
    assert "| 1 | — |" in inerte(ecrire(verdict).commentaire)


def test_longueur_bornee_avec_verdict_maximal(reels, sans_schema):
    noms = [f"{c}{'m' * 39}" for c in "abcdefghijklmnopqrstuvwxyzABCDEF"]
    scenarios = ["calme-1"] + [f"s{i:03d}" for i in range(99)]
    bilan = {s: {m: {z: 10 ** 12 for z in noms} for m in noms} for s in scenarios}
    verdict = _change(reels["public_execution"], ("public", "bilans", "reference"), bilan)
    commentaire = ecrire(verdict).commentaire
    assert len(commentaire) <= ecriture.COMMENTAIRE_MAX < 65_536
    assert "102400" in commentaire  # nombre total de lignes du bilan, dit au lecteur
    forme = ecrire(_change(reels["forme"], ("message",), "`" * 100_000)).commentaire
    assert len(forme) <= ecriture.COMMENTAIRE_MAX


# --- verdicts refusés : rien n'est préparé --------------------------------------------------------

@pytest.mark.parametrize("cas", sorted(FORGES))
def test_verdict_forge_refuse(reels, cas):
    source, forger = FORGES[cas]
    verdict = forger(reels[source])
    soumission = soumission_de(reels[source])
    with pytest.raises(ValueError):
        preparer(verdict, soumission)


@pytest.mark.parametrize("forger", [
    lambda v: _change(v, ("reserve",), NON_CONFIRMEE),
    lambda v: _change(_change(v, ("reserve",), NON_CONFIRMEE), ("reserve", "admis"), True),
    lambda v: _change(v, ("reproductible",), False),
    lambda v: _change(v, ("cache",), {"admis": False, "motif": "garde-fou",
                                      "cedes": [{"garde_fou": "casse", "zone": "Z"}]}),
])
def test_promue_incoherente_jamais_fusionnee(reels, forger):
    with pytest.raises(ValueError):
        ecrire(forger(reels["promue"]))


def test_rejetee_avec_reserve_confirmee_non_fusionnee(reels):
    rendu = ecrire(reels["non_reproductible"])
    assert reels["non_reproductible"]["reserve"] == CONFIRMEE
    assert (rendu.fusionner, rendu.fermer) == (False, False)


ADA = Soumission("jouet", "ada", "r", "soumissions/jouet/ada/r.py")


@pytest.mark.parametrize("appel", [
    lambda v: ecrire(v, compte="bob"), lambda v: ecrire(v, compte="ADA"), lambda v: ecrire(v, defi="energie"),
    lambda v: preparer(None, ADA), lambda v: preparer([], ADA), lambda v: preparer("promue", ADA),
    lambda v: ecrire(v, "de"), lambda v: ecrire(v, ""), lambda v: ecrire(v, None), lambda v: ecrire(v, "FR"),
    lambda v: preparer(v, None), lambda v: preparer(v, {"defi": "jouet"}),
    lambda v: preparer(v, Soumission("jouet", "ada\n@x", "r", "soumissions/jouet/ada/r.py"))])
def test_autre_soumission_ou_entree_invalide(reels, appel):
    with pytest.raises(ValueError):
        appel(reels["promue"])


# --- empreinte ------------------------------------------------------------------------------------

def test_meme_empreinte_et_meme_reference(reels):
    verdict = reels["promue"]
    assert meme_empreinte(verdict, verdict["empreinte"]) is True
    assert meme_empreinte(verdict, "0" * 64) is False
    for invalide in (verdict["empreinte"].upper(), "", None, verdict["empreinte"] + "0"):
        with pytest.raises(ValueError):
            meme_empreinte(verdict, invalide)
    with pytest.raises(ValueError):
        meme_empreinte(_change(verdict, ("empreinte",), "z" * 64), "0" * 64)
    assert meme_reference(verdict, verdict["reference"]["empreinte"]) is True
    assert meme_reference(verdict, verdict["empreinte"]) is False
    with pytest.raises(ValueError):
        meme_reference(verdict, "témoin")
    with pytest.raises(ValueError):
        meme_reference({"statut": "promue"}, "0" * 64)


# --- suite : phrase fixe après l'action -----------------------------------------------------------

@pytest.mark.parametrize("langue", ["fr", "en"])
@pytest.mark.parametrize("issue", ["fusionnee", "fusion_echouee", "fermee", "ecart"])
def test_suite_phrase_fixe(langue, issue):
    phrase = suite(langue, issue)
    assert phrase == ecriture.SUITES[langue][issue] and phrase.isprintable()
    assert not re.search(r"[<>@`#\[\]|]", phrase) and not INTERDITS.search(phrase)


def test_suite_dit_l_issue():
    assert "fusionnée" in suite("fr", "fusionnee") and "merged" in suite("en", "fusionnee")
    assert "reste ouverte" in suite("fr", "fusion_echouee") and "stays open" in suite("en", "fusion_echouee")
    assert not re.search(r"regardera|will look", suite("fr", "fusion_echouee") + suite("en", "fusion_echouee"))
    assert not re.search(r"\d|heure|jour|bientôt|soon|hour|day", suite("fr", "fusion_echouee")
                         + suite("en", "fusion_echouee"))
    assert "rien n'a été fusionné" in suite("fr", "ecart") and "compté" in suite("fr", "ecart")
    assert "nothing was merged" in suite("en", "ecart") and "counts" in suite("en", "ecart")
    assert "ecart_non_inscrit" not in ecriture.SUITES["fr"]
    assert set(ecriture.SUITES["fr"]) == set(ecriture.SUITES["en"])
    for langue, issue in [("de", "fermee"), ("fr", "fusionnée"), ("fr", None), (None, "ecart")]:
        with pytest.raises(ValueError):
            suite(langue, issue)


# --- nombres : une seule voie, entier exact et borné ----------------------------------------------

NOMBRES_HOSTILES = ["<img src=x onerror=alert(1)> @everyone #1 | x |\n# T", "12", float("nan"), float("inf"),
                    1e308, 3.0, True, None, 10 ** 13, -(10 ** 13), [1]]


@pytest.mark.parametrize("valeur", NOMBRES_HOSTILES)
def test_nombre_exige_un_entier_borne(valeur):
    assert (nombre(0), nombre(-3), nombre(10 ** 12)) == ("0", "-3", "1000000000000")
    with pytest.raises(ValueError):
        nombre(valeur)


def _avec_cede_public(verdict: dict) -> dict:
    cede = {"garde_fou": "casse", "zone": "Z", "scenario": "calme-1", "avant": 0, "apres": 2}
    return _change(_change(verdict, ("public", "motif"), "garde-fou"), ("public", "cedes"), [cede])


CELLULES = {
    "bilan référence": ("promue", ("public", "bilans", "reference", "calme-2", "cout", "Z")),
    "bilan candidat": ("promue", ("public", "bilans", "candidat", "calme-2", "cout", "Z")),
    "bilan référence seul": ("public_execution", ("public", "bilans", "reference", "calme-1", "perte", "Z")),
    "objectif référence": ("promue", ("public", "objectif_reference")),
    "objectif candidat": ("promue", ("public", "objectif_candidat")),
    "jour du rejet": ("public_execution", ("public", "jour")),
    "cédé avant": ("cede_public", ("public", "cedes", 0, "avant")),
    "cédé après": ("cede_public", ("public", "cedes", 0, "apres")),
}


@pytest.mark.parametrize("valeur", NOMBRES_HOSTILES)
@pytest.mark.parametrize("cellule", sorted(CELLULES))
def test_nombre_hostile_dans_chaque_cellule(reels, sans_schema, cellule, valeur):
    source, chemin = CELLULES[cellule]
    base = _avec_cede_public(reels["public_objectif"]) if source == "cede_public" else reels[source]
    assert ecrire(base).commentaire  # la base se rend, le refus vient bien de la valeur
    with pytest.raises(ValueError):
        ecrire(_change(base, chemin, valeur))


# --- schéma court-circuité : ValueError seule, jamais fusionner à tort ----------------------------

@pytest.mark.parametrize("forger", [
    lambda v: _change(v, ("public", "motif"), "triomphe"),
    lambda v: _change(v, ("public", "motif"), ["admis"]),
    lambda v: _change(v, ("cache", "motif"), "inconnu"),
    lambda v: _change(v, ("cache",), {"admis": False, "motif": "rejet à l'exécution", "raison": "x"}),
    lambda v: _change(v, ("statut",), "fusionnée"),
    lambda v: _change(v, ("reference", "origine"), "magie"),
    lambda v: _change(v, ("public",), None),
    lambda v: _change(v, ("public", "bilans"), "x"),
    lambda v: _change(v, ("public", "objectif_candidat"), float("inf")),
    lambda v: _change(v, ("reserve",), {"admis": "oui"}),
    lambda v: _change(v, ("quand",), "hier"),
    lambda v: _change(v, ("empreinte",), "z"),
    lambda v: {k: x for k, x in v.items() if k != "reference"},
])
def test_verdict_incoherent_hors_schema_donne_value_error(reels, sans_schema, forger):
    with pytest.raises(ValueError):
        ecrire(forger(reels["promue"]))


@pytest.mark.parametrize("forger", [
    lambda v: _change(v, ("public", "admis"), False),
    lambda v: _change(v, ("cache", "admis"), False),
    lambda v: _change(v, ("cache",), None),
    lambda v: _change(v, ("reserve",), NON_CONFIRMEE),
    lambda v: _change(v, ("reserve",), {"admis": 1, "motif": "confirmée"}),
    lambda v: _change(v, ("reproductible",), False),
    lambda v: _change(v, ("statut",), "rejetée"),
])
def test_fusionner_tient_sans_le_schema(reels, sans_schema, forger):
    assert ecrire(reels["promue"]).fusionner is True
    try:
        rendu = ecrire(forger(reels["promue"]))
    except ValueError:
        return
    assert rendu.fusionner is False
