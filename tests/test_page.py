"""Commande `python3 -m moteur page` : rassemble les verdicts publics dans `site/donnees.json`."""

import ast
import io
import json
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from moteur import page
from moteur.admission import comparer
from moteur.defi import charger
from moteur.forme import empreinte
from tests.test_bout_en_bout import JOUET, REGLES, RACINE_DEPOT, _entiers, lancer, preparer

SENTINELLE_PRIVEE = "sentinelle-privee-7741"
STATUTS = ("promue", "rejetée", "forme", "doublon", "quota", "écartée")
SITE = RACINE_DEPOT / "site"
MOTS_DU_DOMAINE = re.compile(r"\b(eau|énergie|energie|batterie|tampon|foyers?|rivière|quartiers?|pompe\w*)\b",
                             re.IGNORECASE)


def construire(racine: Path, *options) -> subprocess.CompletedProcess:
    commande = [sys.executable, "-m", "moteur", "page", "--racine", str(racine), *options]
    return subprocess.run(commande, cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=60)


def donnees(racine: Path) -> dict:
    return json.loads((racine / "site" / "donnees.json").read_text(encoding="utf-8"))


def verdict_ecrit(racine: Path, empreinte_: str) -> dict:
    return json.loads((racine / "resultats" / "jouet" / f"{empreinte_}.json").read_text(encoding="utf-8"))


def poser_piege_prive(racine: Path) -> Path:
    """Un fichier sentinelle dans `prive/`, puis `prive/` rendu illisible."""
    prive = racine / "prive"
    (prive / "jouet" / "piege.json").write_text(json.dumps({"secret": SENTINELLE_PRIVEE}), encoding="utf-8")
    prive.chmod(0)
    return prive


@pytest.fixture
def deux_verdicts(tmp_path):
    # Piège caché sur les jours 1 et 2 : « toujours 4 » y casse 2 fois (repris de
    # test_verdict_ne_revele_rien_du_cache) ; « toujours 3 » n'y casse rien et est promue.
    racine = preparer(tmp_path, cachee=([4, 4, None], [None, 4, 4]))
    assert lancer(racine, REGLES / "toujours_3.py", "ada").returncode == 0
    assert lancer(racine, REGLES / "toujours_4.py", "bob").returncode == 1
    mauvaise = tmp_path / "mauvaise.py"
    mauvaise.write_text("import os\n\ndef decider(etat):\n    return 2\n", encoding="utf-8")
    assert lancer(racine, mauvaise, "bob").returncode == 1
    assert lancer(racine, REGLES / "plante.py", "carl").returncode == 1
    prive = poser_piege_prive(racine)
    yield racine
    prive.chmod(0o700)


# --- contenu --------------------------------------------------------------------------------------

def test_donnees_apres_deux_verdicts(deux_verdicts):
    racine = deux_verdicts
    sortie = construire(racine)
    assert sortie.returncode == 0, sortie.stderr
    (defi,) = donnees(racine)["defis"]
    assert defi["nom"] == "jouet" and defi["ouvert"] is True
    assert defi["charte"] == json.loads((JOUET / "charte.json").read_text(encoding="utf-8"))
    assert defi["credits"] == {"ada": 1}
    assert defi["reference"] == empreinte((REGLES / "toujours_3.py").read_bytes())
    assert defi["compteurs"] == {"promue": 1, "rejetée": 2, "forme": 1, "doublon": 0, "quota": 0, "écartée": 0}
    assert [(v["auteur"], v["statut"]) for v in defi["verdicts"]] == [
        ("carl", "rejetée"), ("bob", "rejetée"), ("ada", "promue")]
    for verdict in defi["verdicts"]:
        assert verdict == verdict_ecrit(racine, verdict["empreinte"])
    plante, cache, promue = defi["verdicts"]
    assert plante["public"]["motif"] == "rejet à l'exécution" and plante["public"]["bilans"]["candidat"] is None
    assert cache["cache"]["cedes"] == [{"garde_fou": "casse", "zone": "Z"}]
    assert promue["reserve"]["admis"] is True
    assert set(defi["lectures"]) == {v["empreinte"] for v in defi["verdicts"]}


def test_donnees_ne_contiennent_rien_du_cache_ni_de_prive(deux_verdicts):
    racine = deux_verdicts
    assert construire(racine).returncode == 0
    texte = (racine / "site" / "donnees.json").read_text(encoding="utf-8")
    assert "graine" not in texte and SENTINELLE_PRIVEE not in texte
    rejetee = donnees(racine)["defis"][0]["verdicts"][1]
    assert rejetee["auteur"] == "bob"
    assert rejetee["cache"] == {"admis": False, "motif": "garde-fou",
                                "cedes": [{"garde_fou": "casse", "zone": "Z"}]}
    assert 2 not in set(_entiers(rejetee))
    for cle in ("avant", "apres", "objectif_reference", "objectif_candidat", "scenario", "jour"):
        assert cle not in json.dumps(rejetee["cache"])


def test_n_ouvre_jamais_prive(deux_verdicts, monkeypatch):
    ouverts = []
    ouvrir = io.open

    def espion(fichier, *args, **kwargs):
        ouverts.append(str(fichier))
        return ouvrir(fichier, *args, **kwargs)

    monkeypatch.setattr(io, "open", espion)
    monkeypatch.setattr("builtins.open", espion)
    page.rassembler(deux_verdicts)
    assert ouverts and not [f for f in ouverts if "/prive" in f]


def test_page_ne_rejoue_rien():
    arbre = ast.parse((RACINE_DEPOT / "moteur" / "page.py").read_text(encoding="utf-8"))
    importes = {n.module for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom)}
    importes |= {a.name for n in ast.walk(arbre) if isinstance(n, ast.Import) for a in n.names}
    assert not importes & {"moteur.rejeu", "moteur.bac", "moteur.verifier", "moteur.ouvrier"}
    sortie = subprocess.run([sys.executable, "-c", "import sys, moteur.page; "
                             "print(sorted(m for m in sys.modules if m in ('moteur.rejeu', 'moteur.bac')))"],
                            cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=60)
    assert sortie.stdout.strip() == "[]", sortie.stderr


def test_defi_sans_resultat_apparait(tmp_path):
    racine = preparer(tmp_path, graines=False)
    shutil.copytree(RACINE_DEPOT / "defis" / "eau-archive", racine / "defis" / "eau-archive",
                    ignore=shutil.ignore_patterns("__pycache__"))
    assert construire(racine).returncode == 0
    archive, jouet = donnees(racine)["defis"]
    assert archive["nom"] == "eau-archive" and archive["ouvert"] is False
    assert archive["charte"]["signee_par"] is None
    for defi in (archive, jouet):
        assert defi["verdicts"] == [] and defi["credits"] == {} and defi["reference"] is None
        assert defi["compteurs"] == dict.fromkeys(STATUTS, 0)


def test_sortie_choisie(tmp_path):
    racine = preparer(tmp_path, graines=False)
    cible = tmp_path / "ailleurs" / "d.json"
    assert construire(racine, "--sortie", str(cible)).returncode == 0
    assert json.loads(cible.read_text(encoding="utf-8"))["defis"][0]["nom"] == "jouet"
    assert not (racine / "site").exists()


# --- pannes : erreur claire, aucune page partielle ------------------------------------------------

def _ancienne_page(racine: Path) -> Path:
    cible = racine / "site" / "donnees.json"
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_text('{"ancienne": true}', encoding="utf-8")
    return cible


def _echoue(racine: Path, attendu: str) -> None:
    cible = _ancienne_page(racine)
    sortie = construire(racine)
    assert sortie.returncode == 2
    assert attendu in sortie.stderr and "Traceback" not in sortie.stderr
    assert cible.read_text(encoding="utf-8") == '{"ancienne": true}'


def test_registre_corrompu(tmp_path):
    racine = preparer(tmp_path, graines=False)
    (racine / "resultats" / "jouet").mkdir(parents=True)
    (racine / "resultats" / "jouet" / "registre.jsonl").write_text("pas du json\n", encoding="utf-8")
    _echoue(racine, "registre corrompu")


def test_verdict_illisible(deux_verdicts):
    racine = deux_verdicts
    verdict = next((racine / "resultats" / "jouet").glob("*.json"))
    verdict.write_text("{tronqué", encoding="utf-8")
    _echoue(racine, f"verdict illisible : {verdict.name}")


def test_verdict_manquant(deux_verdicts):
    racine = deux_verdicts
    next((racine / "resultats" / "jouet").glob("*.json")).unlink()
    _echoue(racine, "verdict manquant")


@pytest.mark.parametrize("etage, cle", [(None, "secret"), ("cache", "avant"), ("reserve", "scenario"),
                                        ("reserve", "cedes"), ("reserve", "raison")])
def test_cle_inconnue_dans_un_verdict(deux_verdicts, etage, cle):
    racine = deux_verdicts
    fichier = next(f for f in (racine / "resultats" / "jouet").glob("*.json")
                   if json.loads(f.read_text(encoding="utf-8"))["statut"] == "promue")
    verdict = json.loads(fichier.read_text(encoding="utf-8"))
    modifie = ({**verdict, cle: 1} if etage is None else {**verdict, etage: {**verdict[etage], cle: 1}})
    fichier.write_text(json.dumps(modifie), encoding="utf-8")
    _echoue(racine, "clé inattendue")


@pytest.mark.parametrize("valeur", [True, "non", 0, None])
def test_cle_reproductible_seulement_faux(deux_verdicts, valeur):
    racine = deux_verdicts
    fichier = next(f for f in (racine / "resultats" / "jouet").glob("*.json")
                   if json.loads(f.read_text(encoding="utf-8"))["statut"] == "rejetée")
    verdict = json.loads(fichier.read_text(encoding="utf-8"))
    fichier.write_text(json.dumps({**verdict, "reproductible": valeur}), encoding="utf-8")
    _echoue(racine, "clé inattendue « reproductible »")


def test_charte_illisible(tmp_path):
    racine = preparer(tmp_path, graines=False)
    (racine / "defis" / "jouet" / "charte.json").write_text("[]", encoding="utf-8")
    _echoue(racine, "charte illisible")


# --- lecture du bilan : qualifier seulement ce que l'admission juge ----------------------------

CHARTE_DEUX_ZONES = {
    "objectif": {"mesure": "crit", "zone": "*", "sens": "moins", "agregat": "pire_episode"},
    "garde_fous": [{"nom": "g-zone", "mesure": "m1", "portee": "zone"},
                   {"nom": "g-total", "mesure": "m2", "portee": "total"}],
}


def _bilan_au_hasard(alea, scenarios=("s1", "s2", "s3")):
    return {s: {"crit": {"*": alea.randint(0, 9)},
                "m1": {z: alea.randint(0, 9) for z in ("A", "B")},
                "m2": {z: alea.randint(0, 9) for z in ("A", "B")},
                "libre": {z: alea.randint(0, 9) for z in ("A", "B")}} for s in scenarios}


def _marques(lecture, sens):
    return {(nom, "*" if ligne["total"] else ligne["zone"], scenario)
            for ligne in lecture["lignes"] for nom in ligne["garde_fous"]
            for scenario, case in zip(lecture["scenarios"], ligne["cases"]) if case["sens"] == sens}


def test_pire_marque_exactement_les_garde_fous_cedes():
    alea = random.Random(11)
    for _ in range(200):
        ref, cand = _bilan_au_hasard(alea), _bilan_au_hasard(alea)
        decision = comparer(CHARTE_DEUX_ZONES, ref, cand, strict=False)
        lecture = page.lire_bilan(CHARTE_DEUX_ZONES, {"reference": ref, "candidat": cand})
        assert _marques(lecture, "pire") == {(c.garde_fou, c.zone, c.scenario) for c in decision.cedes}
        objectif = lecture["objectif"]
        assert (objectif["reference"], objectif["candidat"]) == (decision.objectif_reference,
                                                                 decision.objectif_candidat)


def test_seuls_les_endroits_juges_sont_qualifies():
    alea = random.Random(3)
    lecture = page.lire_bilan(CHARTE_DEUX_ZONES, {"reference": _bilan_au_hasard(alea),
                                                  "candidat": _bilan_au_hasard(alea)})
    qualifiees = {(l["mesure"], l["zone"]) for l in lecture["lignes"]
                  if any(c["sens"] is not None for c in l["cases"])}
    assert qualifiees == {("m1", "A"), ("m1", "B"), ("m2", None)}
    assert [l["zone"] for l in lecture["lignes"] if l["mesure"] == "m2"] == ["A", "B", None]
    assert lecture["objectif"]["sens"] in ("mieux", "pire", "égal")


def test_lecture_sans_bilan_candidat():
    alea = random.Random(5)
    lecture = page.lire_bilan(CHARTE_DEUX_ZONES, {"reference": _bilan_au_hasard(alea), "candidat": None})
    assert all(c["candidat"] is None and c["sens"] is None for l in lecture["lignes"] for c in l["cases"])
    assert lecture["objectif"]["candidat"] is None and lecture["objectif"]["sens"] is None
    assert page.lire_bilan(CHARTE_DEUX_ZONES, None) is None


def test_objectif_toutes_zones_sur_mesure_par_zone_comme_l_admission():
    charte = {**CHARTE_DEUX_ZONES, "objectif": {**CHARTE_DEUX_ZONES["objectif"], "mesure": "m1"}}
    alea = random.Random(7)
    for _ in range(50):
        ref, cand = _bilan_au_hasard(alea), _bilan_au_hasard(alea)
        decision = comparer(charte, ref, cand, strict=False)
        objectif = page.lire_bilan(charte, {"reference": ref, "candidat": cand})["objectif"]
        assert (objectif["reference"], objectif["candidat"]) == (decision.objectif_reference,
                                                                 decision.objectif_candidat)
        assert objectif["reference"] == max(sum(s["m1"].values()) for s in ref.values())


def test_chartes_du_depot_ont_un_titre():
    for nom, titre in (("energie", "Énergie"), ("eau-2", "Eau 2"), ("eau-archive", "Eau — archive")):
        assert charger(RACINE_DEPOT / "defis" / nom).charte["titre"] == titre


# --- la page statique ----------------------------------------------------------------------------

def test_page_statique_sans_reseau_ni_html_injecte():
    index = (SITE / "index.html").read_text(encoding="utf-8")
    assert '<html lang="fr">' in index
    for fichier in ("index.html", "style.css", "app.js"):
        texte = (SITE / fichier).read_text(encoding="utf-8")
        assert not re.search(r"https?://|//[a-z0-9.-]+\.[a-z]{2,}/|@import", texte), fichier
        assert "innerHTML" not in texte and "insertAdjacentHTML" not in texte, fichier
    assert 'fetch("donnees.json"' in (SITE / "app.js").read_text(encoding="utf-8")
    assert "<noscript>" in index
    assert "overflow-x: hidden" not in (SITE / "style.css").read_text(encoding="utf-8")


def test_aucun_mot_du_domaine_dans_page_et_site():
    for chemin in (RACINE_DEPOT / "moteur" / "page.py", SITE / "index.html", SITE / "style.css",
                   SITE / "app.js"):
        trouve = MOTS_DU_DOMAINE.findall(chemin.read_text(encoding="utf-8"))
        assert not trouve, f"{chemin.name} : {trouve}"


def test_donnees_generees_ignorees_par_git():
    assert "site/donnees.json" in (RACINE_DEPOT / ".gitignore").read_text(encoding="utf-8").split()


def test_essai_ecarte_compte_sans_verdict_ni_credit_ni_reference(deux_verdicts):
    """Une entrée « écartée » (écrite par le contrôle d'écriture sur GitHub) n'est qu'un essai : comptée,
    jamais listée parmi les verdicts, sans crédit, sans changer la référence."""
    from moteur.registre import Registre
    racine = deux_verdicts
    assert construire(racine).returncode == 0
    (avant,) = donnees(racine)["defis"]
    entree = {"quand": "2026-12-04T10:00:00+00:00", "auteur": "dora", "empreinte": "e" * 64,
              "parent": avant["reference"], "statut": "écartée", "version_charte": avant["charte"]["version"]}
    Registre(racine / "resultats" / "jouet" / "registre.jsonl").inscrire(entree)
    sortie = construire(racine)
    assert sortie.returncode == 0, sortie.stderr
    (apres,) = donnees(racine)["defis"]
    assert apres["compteurs"] == {**avant["compteurs"], "écartée": 1}
    assert apres["verdicts"] == avant["verdicts"] and apres["credits"] == avant["credits"]
    assert apres["reference"] == avant["reference"]
