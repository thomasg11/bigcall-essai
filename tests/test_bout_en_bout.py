"""Commande `python3 -m moteur verifier` de bout en bout, sur le défi jouet dans une racine temporaire."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from moteur import verifier
from moteur.forme import empreinte
from moteur.rejeu import RejetDeRejeu, rejouer

RACINE_DEPOT = Path(__file__).resolve().parent.parent
JOUET = RACINE_DEPOT / "tests" / "defis" / "jouet"
REGLES = RACINE_DEPOT / "tests" / "regles" / "jouet"
SANS_PIEGE = [None, None, None]


def preparer(tmp_path: Path, cachee=(SANS_PIEGE,), reserve=(SANS_PIEGE,), graines=True,
             modele: Path = JOUET) -> Path:
    racine = tmp_path / "racine"
    shutil.copytree(modele, racine / "defis" / modele.name, ignore=shutil.ignore_patterns("__pycache__"))
    if graines:
        ecrire_graines(racine, {"cachee": list(cachee), "reserve": list(reserve)}, modele.name)
    return racine


def ecrire_graines(racine: Path, contenu, defi="jouet") -> None:
    dossier = racine / "prive" / defi
    dossier.mkdir(parents=True, exist_ok=True)
    texte = contenu if isinstance(contenu, str) else json.dumps(contenu)
    (dossier / "graines.json").write_text(texte, encoding="utf-8")


def lancer(racine: Path, regle: Path, auteur="ada", defi="jouet", *options):
    commande = [sys.executable, "-m", "moteur", "verifier", defi, str(regle), "--auteur", auteur,
                "--racine", str(racine), *options]
    return subprocess.run(commande, cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=300)


def verdict_de(sortie: subprocess.CompletedProcess) -> dict:
    return json.loads(sortie.stdout)


def lignes_du_registre(racine: Path, defi="jouet") -> list[dict]:
    fichier = racine / "resultats" / defi / "registre.jsonl"
    if not fichier.exists():
        return []
    return [json.loads(ligne) for ligne in fichier.read_text(encoding="utf-8").splitlines()]


def credits(racine: Path) -> dict:
    return verifier.Registre(racine / "resultats" / "jouet" / "registre.jsonl").credits()


def empreinte_de(chemin: Path) -> str:
    return empreinte(chemin.read_bytes())


# --- les scénarios du brief ---------------------------------------------------------------------

def test_regle_gagnante_promue_et_devient_reference(tmp_path):
    racine = preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_3.py")
    assert sortie.returncode == 0, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "promue"
    assert verdict["reference"]["empreinte"] == empreinte_de(JOUET / "temoin.py")
    fichier = racine / "resultats" / "jouet" / f"{verdict['empreinte']}.json"
    assert json.loads(fichier.read_text(encoding="utf-8")) == verdict
    assert credits(racine) == {"ada": 1}

    sortie = lancer(racine, REGLES / "toujours_3_variante.py", "bob")
    assert sortie.returncode == 1
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "rejetée"
    assert verdict["public"]["admis"] is True
    assert verdict["cache"]["motif"] == "objectif non réduit"
    assert credits(racine) == {"ada": 1}


def test_reference_apres_promotion_est_la_regle_promue(tmp_path):
    racine = preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_3.py").returncode == 0
    sortie = lancer(racine, REGLES / "toujours_4.py")
    assert sortie.returncode == 0, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["reference"]["empreinte"] == empreinte_de(REGLES / "toujours_3.py")
    ecrit = json.loads((racine / "resultats" / "jouet" / f"{verdict['empreinte']}.json").read_text())
    assert ecrit["reference"]["empreinte"] == empreinte_de(REGLES / "toujours_3.py")
    assert lignes_du_registre(racine)[-1]["parent"] == empreinte_de(REGLES / "toujours_3.py")


def test_doublon(tmp_path):
    racine = preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_3.py").returncode == 0
    copie = tmp_path / "copie.py"
    copie.write_bytes((REGLES / "toujours_3.py").read_bytes() + b"\n# un commentaire en plus\n")
    sortie = lancer(racine, copie, "bob")
    assert sortie.returncode == 1
    assert verdict_de(sortie)["statut"] == "doublon"
    assert lignes_du_registre(racine)[-1]["statut"] == "doublon"
    assert credits(racine) == {"ada": 1}


def test_quota(tmp_path):
    racine = preparer(tmp_path)
    for nom in ("toujours_3.py", "toujours_4.py", "toujours_1.py"):
        assert lancer(racine, REGLES / nom).returncode in (0, 1)
    sortie = lancer(racine, REGLES / "toujours_0.py")
    assert sortie.returncode == 1
    assert verdict_de(sortie)["statut"] == "quota"
    assert [e["statut"] for e in lignes_du_registre(racine)][-1] == "quota"


def test_forme(tmp_path):
    racine = preparer(tmp_path)
    mauvaise = tmp_path / "mauvaise.py"
    mauvaise.write_text("import os\n\ndef decider(etat):\n    return 2\n", encoding="utf-8")
    sortie = lancer(racine, mauvaise)
    assert sortie.returncode == 1
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "forme"
    assert "os" in verdict["message"]


def test_etage_public_n_ouvre_pas_prive(tmp_path):
    racine = preparer(tmp_path, graines=False)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", "jouet", "--etage", "public")
    assert sortie.returncode == 0, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["public"]["admis"] is True
    assert verdict["cache"] is None and verdict["reserve"] is None
    assert not (racine / "prive").exists()


def test_rejet_a_l_etage_public(tmp_path):
    # Les graines sont lues avant tout jugement (constat « défi épuisé ») ; le rejet public les laisse muettes.
    racine = preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_1.py")
    assert sortie.returncode == 1, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "rejetée"
    assert verdict["public"]["motif"] == "objectif non réduit"
    assert verdict["public"]["bilans"]["candidat"]["calme-1"]["perte"] == {"Z": 12}
    assert verdict["cache"] is None


def test_verdict_ne_revele_rien_du_cache(tmp_path):
    # Piège caché sur les jours 1 et 2 : la règle « toujours 4 » y casse 2 fois. Ni le nom
    # « graine-… », ni la valeur 2, ni aucun chiffre caché ne doivent sortir.
    racine = preparer(tmp_path, cachee=([4, 4, None], [None, 4, 4]))
    sortie = lancer(racine, REGLES / "toujours_4.py")
    assert sortie.returncode == 1, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "rejetée"
    assert verdict["cache"] == {"admis": False, "motif": "garde-fou",
                                "cedes": [{"garde_fou": "casse", "zone": "Z"}]}
    texte = sortie.stdout + (racine / "resultats" / "jouet" / f"{verdict['empreinte']}.json").read_text()
    assert "graine" not in texte
    assert 2 not in set(_entiers(verdict))
    for cle in ("avant", "apres", "objectif_reference", "objectif_candidat", "scenario", "jour"):
        assert cle not in json.dumps(verdict["cache"])


def _entiers(valeur):
    if isinstance(valeur, bool):
        return
    if isinstance(valeur, int):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from _entiers(v)
    elif isinstance(valeur, list):
        for v in valeur:
            yield from _entiers(v)


def test_reserve_infirme(tmp_path):
    racine = preparer(tmp_path, cachee=(SANS_PIEGE,), reserve=([4, None, None],))
    sortie = lancer(racine, REGLES / "toujours_4.py")
    assert sortie.returncode == 1, sortie.stderr
    verdict = verdict_de(sortie)
    assert verdict["statut"] == "rejetée"
    assert verdict["cache"]["admis"] is True
    assert verdict["reserve"] == {"admis": False, "motif": "non confirmée"}  # réserve muette
    assert credits(racine) == {}


def test_defi_ferme(tmp_path):
    racine = tmp_path / "racine"
    shutil.copytree(RACINE_DEPOT / "defis" / "eau-archive", racine / "defis" / "eau-archive",
                    ignore=shutil.ignore_patterns("__pycache__"))
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", "eau-archive")
    assert sortie.returncode == 2
    assert "fermé aux soumissions" in sortie.stderr
    assert "Traceback" not in sortie.stderr
    assert sortie.stdout == ""
    assert lignes_du_registre(racine, "eau-archive") == []


# --- erreurs d'usage et du moteur ---------------------------------------------------------------

@pytest.mark.parametrize("defi", ["../x", "a/b", "..", "jo uet", ""])
def test_defi_invalide(tmp_path, defi):
    racine = preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", defi)
    assert sortie.returncode == 2
    assert "Traceback" not in sortie.stderr
    assert lignes_du_registre(racine) == []


@pytest.mark.parametrize("auteur", ["", "a" * 41, "ada lovelace", "ada\nx", "é", "a/b"])
def test_auteur_invalide(tmp_path, auteur):
    racine = preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_3.py", auteur)
    assert sortie.returncode == 2
    assert "Traceback" not in sortie.stderr
    assert lignes_du_registre(racine) == []


def test_erreur_du_moteur_n_inscrit_rien(tmp_path):
    racine = preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_3.py").returncode == 0
    ecrire_graines(racine, "ceci n'est pas du JSON")
    sortie = lancer(racine, REGLES / "toujours_4.py")
    assert sortie.returncode == 2
    assert "Traceback" not in sortie.stderr
    assert sortie.stdout == ""
    assert len(lignes_du_registre(racine)) == 1


def test_graines_mal_formees(tmp_path):
    racine = preparer(tmp_path)
    ecrire_graines(racine, {"cachee": [SANS_PIEGE]})
    sortie = lancer(racine, REGLES / "toujours_3.py")
    assert sortie.returncode == 2
    assert lignes_du_registre(racine) == []


# --- en processus : espions sur rejouer ----------------------------------------------------------

def _appeler(capsys, racine, regle, etage="complet"):
    code = verifier.lancer(racine, "jouet", regle, "ada", etage)
    sortie = capsys.readouterr()
    return code, sortie


@pytest.mark.parametrize("etage", ["public", "complet"])
def test_interdits_toujours_passes(tmp_path, monkeypatch, capsys, etage):
    racine = preparer(tmp_path)
    appels = []

    def espion(defi, regle, suite, interdits=()):
        appels.append(tuple(interdits))
        return rejouer(defi, regle, suite, interdits)

    monkeypatch.setattr(verifier, "rejouer", espion)
    code, _ = _appeler(capsys, racine, REGLES / "toujours_3.py", etage)
    assert code == 0
    attendus = {(racine / "prive").resolve(), (racine / "resultats").resolve()}
    assert len(appels) == (2 if etage == "public" else 9)  # 6 + second rejeu du candidat promu
    assert all(attendus <= {Path(p).resolve() for p in interdits} for interdits in appels)


def test_exception_pendant_le_cache(tmp_path, monkeypatch, capsys):
    # La règle ne peut pas distinguer les suites ; l'espion fait jouer une règle qui lève
    # à la place du candidat, sur la suite cachée seulement, par le vrai bac.
    racine = preparer(tmp_path)

    def espion(defi, regle, suite, interdits=()):
        cachee = suite[0]["nom"].startswith("graine")
        if cachee and Path(regle).name == verifier.COPIE_CANDIDAT:
            regle = REGLES / "plante.py"
        return rejouer(defi, regle, suite, interdits)

    monkeypatch.setattr(verifier, "rejouer", espion)
    code, sortie = _appeler(capsys, racine, REGLES / "toujours_3.py")
    assert code == 1
    assert "Traceback" not in sortie.err
    verdict = json.loads(sortie.out)
    assert verdict["statut"] == "rejetée"
    assert verdict["cache"] == {"admis": False, "motif": "rejet à l'exécution",
                                "raison": "erreur de la règle"}
    assert verdict["reserve"] is None
    assert lignes_du_registre(racine)[-1]["statut"] == "rejetée"


def test_rejet_de_la_reference_est_une_erreur_du_moteur(tmp_path, monkeypatch, capsys):
    racine = preparer(tmp_path)

    def espion(defi, regle, suite, interdits=()):
        if Path(regle).name == verifier.COPIE_REFERENCE:
            raise RejetDeRejeu(0, 1, "la règle a échoué : RuntimeError")
        return rejouer(defi, regle, suite, interdits)

    monkeypatch.setattr(verifier, "rejouer", espion)
    code, sortie = _appeler(capsys, racine, REGLES / "toujours_3.py")
    assert code == 2
    assert sortie.out == ""
    assert "Traceback" not in sortie.err and sortie.err.strip()
    assert lignes_du_registre(racine) == []


def test_inscription_concurrente_devient_doublon(tmp_path, monkeypatch, capsys):
    # Deux lancements simultanés : le second voit, au moment d'inscrire, l'empreinte déjà jugée.
    racine = preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_3.py").returncode == 0
    monkeypatch.setattr(verifier.Registre, "deja_vue", _deja_vue_une_fois_faux())
    code, sortie = _appeler(capsys, racine, REGLES / "toujours_3.py")
    assert code == 1
    assert json.loads(sortie.out)["statut"] == "doublon"
    assert [e["statut"] for e in lignes_du_registre(racine)] == ["promue", "doublon"]


def _deja_vue_une_fois_faux():
    vrai = verifier.Registre.deja_vue
    appels = []

    def deja_vue(self, empreinte_):
        appels.append(empreinte_)
        return False if len(appels) == 1 else vrai(self, empreinte_)

    return deja_vue
