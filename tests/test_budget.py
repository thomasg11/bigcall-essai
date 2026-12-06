"""Budget global de temps d'une vérification (`--budget`) : une règle lente exprès est rejetée avec un motif
fixe, au même verdict quel que soit l'étage où le budget cède ; une règle honnête n'est pas affectée.

La règle lente ne passerait pas le contrôle de forme (`import time`) : comme `test_exception_pendant_le_cache`,
un espion la fait jouer à la place du candidat, par le vrai bac, sur les seules suites visées.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from controle.ecriture import TEXTES, preparer as preparer_ecriture
from controle.soumission import Soumission
from controle.verdict_schema import valider
from moteur import __main__ as point_d_entree, bac_conteneur, bac_macos, verifier
from moteur.bac import TempsEpuise
from moteur.rejeu import rejouer
from moteur.verdict import MOTIF_REJET, RAISON_BUDGET
from tests.test_bout_en_bout import RACINE_DEPOT, REGLES, SANS_PIEGE, lignes_du_registre, preparer

BUDGET = 16.0          # le candidat en a le quart : 4 s
DELAI_COURT = 3.0       # délai par scénario raccourci : la règle lente dort 3 × 0,8 s, juste dessous
SOMME_LENTE = 0.8
TROIS = (SANS_PIEGE,) * 3
ETAGES_DU_CANDIDAT = ("public", "caché", "réserve", "second rejeu")
TOLERANCE = 0.05


def regle_lente(dossier: Path, somme: float = SOMME_LENTE) -> Path:
    chemin = dossier / "lente.py"
    chemin.write_text(f"import time\n\n\ndef decider(etat):\n    time.sleep({somme})\n    return 3\n",
                      encoding="utf-8")
    return chemin


@pytest.fixture
def delai_court(monkeypatch):
    for module in (bac_macos, bac_conteneur):
        monkeypatch.setattr(module, "DELAI_PAR_SCENARIO", DELAI_COURT)


def espion_lent(lente: Path, cibles: set, journal: list):
    """Fait jouer `lente` à la place du candidat sur les appels d'indices `cibles` (0 : public, 1 : caché,
    2 : réserve, 3 : second rejeu, sur la suite publique) ; note l'étage où le budget a cédé."""
    appels = []

    def espion(defi, regle, suite, interdits=(), **options):
        if Path(regle).name != verifier.COPIE_CANDIDAT:
            return rejouer(defi, regle, suite, interdits, **options)
        indice = len(appels)
        appels.append(indice)
        try:
            return rejouer(defi, lente if indice in cibles else regle, suite, interdits, **options)
        except TempsEpuise:
            journal.append(ETAGES_DU_CANDIDAT[min(indice, 3)])
            raise
    return espion


def sans_heure(verdict: dict) -> dict:
    return {cle: valeur for cle, valeur in verdict.items() if cle != "quand"}


# --- moteur ---------------------------------------------------------------------------------------

def test_la_regle_lente_tient_sous_le_delai_sans_budget(tmp_path, delai_court):
    """Témoin de l'essai : sans budget, la règle lente n'est rejetée pour aucun délai."""
    racine = preparer(tmp_path)
    defi = verifier._ouvrir_defi(racine, "jouet")
    bilan = rejouer(defi, regle_lente(tmp_path), defi.scenarios.publics())
    assert set(bilan) == {"calme-1", "calme-2"}


def test_regle_lente_epuise_le_budget_et_est_rejetee(tmp_path, monkeypatch, delai_court):
    racine, journal = preparer(tmp_path, cachee=TROIS, reserve=TROIS), []
    monkeypatch.setattr(verifier, "rejouer", espion_lent(regle_lente(tmp_path), {0, 1, 2, 3}, journal))
    debut = time.monotonic()
    resultat = verifier.verifier(racine, "jouet", REGLES / "toujours_3.py", "ada", "complet", BUDGET)
    duree = time.monotonic() - debut
    assert journal == ["public"]
    # référence (rapide) + B / 4 + fin du scénario en cours : bien avant B, le candidat est arrêté
    assert duree < BUDGET / verifier.FRACTION_CANDIDAT + 3 < BUDGET
    assert resultat["statut"] == "rejetée"
    assert resultat["public"]["raison"] == RAISON_BUDGET
    assert resultat["cache"] is None and resultat["reserve"] is None
    assert valider(resultat) == resultat
    assert lignes_du_registre(racine)[-1]["statut"] == "rejetée"


@pytest.mark.parametrize("cible", [0, 1, 2, 3])
def test_meme_verdict_quel_que_soit_l_etage_ou_le_budget_cede(tmp_path, monkeypatch, delai_court, cible):
    lente, journal = regle_lente(tmp_path), []
    racine = preparer(tmp_path / "r", cachee=TROIS, reserve=TROIS)
    monkeypatch.setattr(verifier, "rejouer", espion_lent(lente, {cible}, journal))
    resultat = verifier.verifier(racine, "jouet", REGLES / "toujours_3.py", "ada", "complet", BUDGET)
    assert journal == [ETAGES_DU_CANDIDAT[cible]]
    reference = verifier._ouvrir_defi(racine, "jouet")
    bilan_ref = rejouer(reference, reference.temoin, reference.scenarios.publics())
    assert sans_heure(resultat) == {
        "statut": "rejetée", "empreinte": resultat["empreinte"], "auteur": "ada",
        "reference": resultat["reference"], "defi": "jouet", "version_charte": "1",
        "public": {"admis": False, "motif": MOTIF_REJET, "raison": RAISON_BUDGET,
                   "bilans": {"reference": bilan_ref, "candidat": None}},
        "cache": None, "reserve": None}
    assert verifier.CODES.get(resultat["statut"], verifier.CODE_REFUS) == verifier.CODE_REFUS


def test_regle_honnete_non_affectee(tmp_path):
    sans = verifier.verifier(preparer(tmp_path / "a"), "jouet", REGLES / "toujours_3.py", "ada", "complet")
    avec = verifier.verifier(preparer(tmp_path / "b"), "jouet", REGLES / "toujours_3.py", "ada", "complet",
                             30.0)
    assert avec["statut"] == "promue"
    assert sans_heure(avec) == sans_heure(sans)


def test_deux_echeances_la_reference_puis_le_candidat(tmp_path, monkeypatch):
    """La référence a son échéance pour tous ses rejeux ; celle du candidat ne part qu'après le dernier
    rejeu de la référence : une référence lente (sous son budget) ne coûte rien au candidat. La référence
    a le budget entier, le candidat son quart."""
    racine, echeances = preparer(tmp_path), {verifier.COPIE_REFERENCE: [], verifier.COPIE_CANDIDAT: []}

    def espion(defi, regle, suite, interdits=(), **options):
        echeances[Path(regle).name].append(options["echeance"])
        if Path(regle).name == verifier.COPIE_REFERENCE:
            time.sleep(0.25)
        return rejouer(defi, regle, suite, interdits, **options)

    monkeypatch.setattr(verifier, "rejouer", espion)
    debut = time.monotonic()
    resultat = verifier.verifier(racine, "jouet", REGLES / "toujours_3.py", "ada", "complet", 8.0)
    fin = time.monotonic()
    assert resultat["statut"] == "promue"
    (de_la_reference,), (du_candidat,) = (set(e) for e in echeances.values())
    assert len(echeances[verifier.COPIE_REFERENCE]) == 3 and len(echeances[verifier.COPIE_CANDIDAT]) == 6
    assert debut + 8.0 <= de_la_reference < debut + 8.2
    assert debut + 3 * 0.25 + 2.0 <= du_candidat < fin + 2.0 < de_la_reference


def test_le_candidat_n_a_que_le_quart_du_budget(tmp_path, monkeypatch, delai_court):
    """Un candidat qui épuise B / 4 est rejeté au motif fixe alors qu'il resterait du temps sous B ; la même
    règle lente, rejouée comme référence avec le même B, passe."""
    lente, journal = regle_lente(tmp_path), []
    racine = preparer(tmp_path / "r", cachee=TROIS, reserve=TROIS)
    monkeypatch.setattr(verifier, "rejouer", espion_lent(lente, {0}, journal))
    debut = time.monotonic()
    resultat = verifier.verifier(racine, "jouet", REGLES / "toujours_3.py", "ada", "complet", 8.0)
    assert journal == ["public"] and resultat["public"]["raison"] == RAISON_BUDGET
    assert time.monotonic() - debut < 8.0 / 2      # rejeté à ≈ 2 s : il restait du temps sous B
    defi = verifier._ouvrir_defi(racine, "jouet")
    assert set(rejouer(defi, lente, defi.scenarios.publics(), (), echeance=time.monotonic() + 8.0)) == {
        "calme-1", "calme-2"}                     # 2 × 2,4 s : tient dans B, pas dans B / 4


@pytest.mark.parametrize("etage", ["public", "complet"])
def test_reference_lente_est_une_panne_du_moteur(tmp_path, monkeypatch, delai_court, etage):
    """Référence hors de son échéance : code 2, aucun verdict, rien d'inscrit, jamais un rejet du candidat."""
    racine, lente = preparer(tmp_path / "r", cachee=TROIS, reserve=TROIS), regle_lente(tmp_path)

    def espion(defi, regle, suite, interdits=(), **options):
        regle = lente if Path(regle).name == verifier.COPIE_REFERENCE else regle
        return rejouer(defi, regle, suite, interdits, **options)

    monkeypatch.setattr(verifier, "rejouer", espion)
    debut = time.monotonic()
    code, resultat, message = verifier.executer(racine, "jouet", REGLES / "toujours_3.py", "ada", etage, 2.0)
    assert time.monotonic() - debut < 2.0 + 2
    assert (code, resultat, message) == (verifier.CODE_ERREUR, None, verifier.MESSAGE_REFERENCE_LENTE)
    assert lignes_du_registre(racine) == []
    assert not list((racine / "resultats" / "jouet").glob("*.json"))


@pytest.mark.parametrize("budget", [0.0, -1.0, float("nan"), float("inf")])
def test_budget_invalide_refuse(tmp_path, budget):
    with pytest.raises(verifier.ErreurDeVerification):
        verifier.verifier(preparer(tmp_path), "jouet", REGLES / "toujours_3.py", "ada", "complet", budget)
    assert lignes_du_registre(tmp_path / "racine") == []


# --- commande -------------------------------------------------------------------------------------

def _commande(racine: Path, *options) -> list[str]:
    return ["verifier", "jouet", str(REGLES / "toujours_3.py"), "--auteur", "ada", "--racine", str(racine),
            *options]


def test_duree_min_sous_deux_budgets_et_marge_refusee(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(point_d_entree, "MARGE_BUDGET", 1.0)
    debut = time.monotonic()
    with pytest.raises(SystemExit) as sortie:   # 1,9 < 2 × 0,5 + 1 (mais ≥ 0,5 + 1)
        point_d_entree.main(_commande(preparer(tmp_path), "--budget", "0.5", "--duree-min", "1.9"))
    assert sortie.value.code == 2
    assert time.monotonic() - debut >= 1.9 - TOLERANCE  # l'erreur d'usage attend la durée minimale
    assert "--duree-min" in capsys.readouterr().err
    assert lignes_du_registre(tmp_path / "racine") == []


def test_marge_et_bornes_coherentes():
    assert point_d_entree.MARGE_BUDGET == 300.0
    maximum = (point_d_entree.DUREE_MAX - point_d_entree.MARGE_BUDGET) / 2
    assert maximum == 1650 and point_d_entree.budget(str(maximum)) == maximum
    for texte in ("0", "-1", "nan", "inf", "x", str(maximum + 1)):
        with pytest.raises(ValueError):
            point_d_entree.budget(texte)


def test_budget_avec_duree_suffisante_ou_sans_duree_accepte(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(point_d_entree, "MARGE_BUDGET", 0.5)
    code = point_d_entree.main(_commande(preparer(tmp_path), "--budget", "20"))
    assert code == 0 and json.loads(capsys.readouterr().out)["statut"] == "promue"
    args = point_d_entree.analyser(_commande(tmp_path, "--budget", "2", "--duree-min", "4.5"))
    assert (args.budget, args.duree_min) == (2.0, 4.5)
    assert point_d_entree.analyser(_commande(tmp_path)).budget is None


# --- vrai sous-processus : durée totale = durée minimale --------------------------------------------

DUREE_MIN = 13.0
BUDGET_COURT = 6.0     # candidat : 1,5 s ; 2 × 6 + 0,5 ≤ 13


@pytest.mark.parametrize("cible", [0, 1, 2])
def test_duree_totale_constante_en_sous_processus(tmp_path, cible):
    racine = preparer(tmp_path / "r", cachee=TROIS, reserve=TROIS)
    cible_verdict = tmp_path / "sortie" / "verdict.json"
    cible_verdict.parent.mkdir()
    sortie, duree = _lancer_lent(tmp_path, racine, cible_verdict, str(cible))
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (1, "", "")
    assert DUREE_MIN - TOLERANCE <= duree <= DUREE_MIN + 1.5   # démarrage et arrêt de l'interpréteur
    verdict = json.loads(cible_verdict.read_text(encoding="utf-8"))
    assert verdict["public"]["raison"] == RAISON_BUDGET and verdict["cache"] is None


def test_reference_lente_en_sous_processus_panne_a_duree_constante(tmp_path):
    racine = preparer(tmp_path / "r", cachee=TROIS, reserve=TROIS)
    cible_verdict = tmp_path / "sortie" / "verdict.json"
    cible_verdict.parent.mkdir()
    sortie, duree = _lancer_lent(tmp_path, racine, cible_verdict, "reference")
    assert (sortie.returncode, sortie.stdout) == (2, "")
    assert sortie.stderr == point_d_entree.MESSAGE_SILENCE + "\n"
    assert DUREE_MIN - TOLERANCE <= duree <= DUREE_MIN + 1.5
    assert list(cible_verdict.parent.iterdir()) == [] and lignes_du_registre(racine) == []


def _lancer_lent(tmp_path: Path, racine: Path, cible_verdict: Path, cible: str):
    """La vraie commande, en silence, avec la règle lente à la place du candidat (indice) ou de la référence.
    `MARGE_BUDGET` vaut 0,5 s dans le sous-processus."""
    commande = [sys.executable, "-m", "tests.lanceur_budget", str(regle_lente(tmp_path, 0.5)), cible,
                "0.5", *_commande(racine, "--sortie", str(cible_verdict), "--silence",
                                  "--budget", str(BUDGET_COURT), "--duree-min", str(DUREE_MIN))]
    debut = time.monotonic()
    sortie = subprocess.run(commande, cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=120)
    return sortie, time.monotonic() - debut


# --- schéma et écriture ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def epuise(tmp_path_factory) -> dict:
    base = tmp_path_factory.mktemp("epuise")
    with pytest.MonkeyPatch.context() as patch:
        for module in (bac_macos, bac_conteneur):
            patch.setattr(module, "DELAI_PAR_SCENARIO", DELAI_COURT)
        patch.setattr(verifier, "rejouer", espion_lent(regle_lente(base), {0}, []))
        return verifier.verifier(preparer(base), "jouet", REGLES / "toujours_3.py", "ada", "complet", 4.0)


def _avec(verdict: dict, cle: str, valeur) -> dict:
    return {**verdict, cle: valeur}


def test_schema_accepte_le_motif_fixe_et_rien_d_autre(epuise):
    assert valider(epuise) == epuise
    public = epuise["public"]
    forges = [
        _avec(epuise, "public", {**public, "admis": True}),
        _avec(epuise, "public", {**public, "raison": RAISON_BUDGET + " "}),
        _avec(epuise, "public", {**public, "bilans": {**public["bilans"],
                                                      "candidat": public["bilans"]["reference"]}}),
        _avec(epuise, "public", {**public, "scenario": None, "jour": 1}),
        _avec(epuise, "cache", {"admis": False, "motif": MOTIF_REJET, "raison": RAISON_BUDGET}),
        _avec(epuise, "statut", "promue"),
    ]
    for forge in forges:
        with pytest.raises(ValueError):
            valider(forge)


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_ecriture_rend_le_texte_fixe(epuise, langue):
    soumission = Soumission(defi="jouet", compte="ada", nom="regle", chemin="soumissions/jouet/ada/regle.py")
    rendu = preparer_ecriture(epuise, soumission, langue)
    assert TEXTES[langue]["epuise"] in rendu.commentaire
    assert TEXTES[langue]["cache"] not in rendu.commentaire   # rien sur les étages masqués
    assert TEXTES[langue]["public"] not in rendu.commentaire
    assert (rendu.fusionner, rendu.fermer, rendu.entree_registre["statut"]) == (False, False, "rejetée")


# --- marge : pire cas hors budget, recalculé à partir des constantes ------------------------------

def test_pire_cas_hors_budget_sous_la_marge():
    """Le calcul écrit au-dessus de `MARGE_BUDGET` (`moteur/__main__.py`), refait avec les constantes."""
    demontage = 4 * bac_conteneur.DELAI_DOCKER       # kill, rm, disparition (attente + dernier appel)
    image = bac_conteneur.DELAI_DOCKER                # vérification de l'image, avant les rejeux
    reference = demontage                             # dernier conteneur, après sa dernière réponse
    candidat = bac_conteneur.DEMARRAGE_MAX + demontage  # démarrage en cours à l'échéance, puis démontage
    assert image + reference + candidat == 210
    assert image + reference + candidat < point_d_entree.MARGE_BUDGET
