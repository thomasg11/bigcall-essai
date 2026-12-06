"""`python3 -m controle` : la chaîne des étapes des contrôles GitHub, rejouée avec des réponses d'API écrites
dans des fichiers (comme `gh api … > fichier.json`). Cas hostiles : tête déplacée, second fichier ajouté
après coup, fichier remplacé entre le jugement et l'écriture, lien symbolique, fichier trop gros, réponse
de forme inattendue, verdict d'une autre soumission, injection dans le fichier d'environnement."""

import base64
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from controle.__main__ import PYTHON_DU_BAC, main
from controle.api import hachage_git
from controle.ecriture import suite
from moteur.registre import Registre
from tests.test_bout_en_bout import JOUET, REGLES, preparer
from tests.test_verdict_fichier import reels  # noqa: F401

RACINE_DEPOT = Path(__file__).resolve().parent.parent
DEPOT, BRANCHE = "labo/essai", "main"
SHA, ARBRE = "a" * 40, "b" * 40
SOURCE = (REGLES / "toujours_3.py").read_bytes()
CHEMIN = "soumissions/jouet/ada/regle.py"


def ecrire(dossier: Path, nom: str, objet) -> Path:
    chemin = dossier / nom
    chemin.write_text(json.dumps(objet), encoding="utf-8")
    return chemin


def env(chemin: Path) -> dict:
    if not chemin.exists():
        return {}
    return dict(ligne.split("=", 1) for ligne in chemin.read_text().splitlines())


def pr(sha=SHA, login="ada", numero=7) -> dict:
    return {"number": numero, "state": "open", "user": {"login": login}, "head": {"sha": sha},
            "base": {"ref": BRANCHE, "repo": {"full_name": DEPOT}}}


def reponses(dossier: Path, source: bytes = SOURCE, mode: str = "100644", fichiers=None, tete=SHA,
              compte: str = "ada") -> dict:
    dossier.mkdir(parents=True, exist_ok=True)
    blob = hachage_git(source)
    chemin = CHEMIN.replace("/ada/", f"/{compte}/")
    return {
        "pulls": ecrire(dossier, "pulls.json", [[pr(sha=tete, login=compte)]]),
        "pr": ecrire(dossier, "pr.json", pr(sha=tete, login=compte)),
        "fichiers": ecrire(dossier, "fichiers.json",
                           [fichiers or [{"filename": chemin, "status": "added"}]]),
        "commit": ecrire(dossier, "commit.json", {"sha": SHA, "tree": {"sha": ARBRE}}),
        "arbre": ecrire(dossier, "arbre.json", {"sha": ARBRE, "truncated": False, "tree": [
            {"path": chemin, "mode": mode, "type": "blob", "sha": blob, "size": len(source)}]}),
        "blob": ecrire(dossier, "blob.json", {"sha": blob, "size": len(source), "encoding": "base64",
                                              "content": base64.encodebytes(source).decode()}),
        "sha_blob": blob,
        "compte": compte,
        "entree": {"path": "regle.py", "mode": mode, "type": "blob", "sha": blob, "size": len(source)},
    }


def racine_de(t: Path) -> Path:
    """Racine de moteur du défi jouet (ouvert et signé), créée une fois par test."""
    racine = t / "moteur" / "racine"
    return racine if racine.exists() else preparer(t / "moteur", graines=False)


def trouver(t: Path, r: dict, sorties: Path) -> dict:
    """Pull request et soumission, comme dans les deux tâches."""
    commun = ["--sorties", str(sorties)]
    assert main(["reperer", "--pulls", str(r["pulls"]), "--sha", SHA, "--depot", DEPOT, "--branche", BRANCHE,
                 *commun]) == 0
    if env(sorties).get("CIRCUIT") != "oui":
        return env(sorties)
    assert main(["soumission", "--pr", str(r["pr"]), "--fichiers", str(r["fichiers"]), "--commit",
                 str(r["commit"]), "--numero", env(sorties)["NUMERO"], "--sha", SHA, "--depot", DEPOT,
                 "--branche", BRANCHE, "--defis", str(racine_de(t) / "defis"),
                 "--sortie", str(t / "soumission.json"), *commun]) == 0
    return env(sorties)


def relire(t: Path, r: dict, sorties: Path) -> dict:
    """Étapes de la tâche de jugement : pull request, soumission, arbre, blob, règle."""
    commun = ["--sorties", str(sorties)]
    if trouver(t, r, sorties).get("CIRCUIT") != "oui":
        return env(sorties)
    assert main(["blob", "--arbre", str(r["arbre"]), "--attendu", env(sorties)["ARBRE"], "--soumission",
                 str(t / "soumission.json"), *commun]) == 0
    if env(sorties).get("CIRCUIT") != "oui":
        return env(sorties)
    assert main(["regle", "--blob", str(r["blob"]), "--attendu", env(sorties)["BLOB"], "--sortie",
                 str(t / "regle.py"), *commun]) == 0
    return env(sorties)


# --- jugement --------------------------------------------------------------------------------------

def test_chaine_du_jugement_jusqu_aux_graines(tmp_path, monkeypatch):
    r, sorties = reponses(tmp_path / "api"), tmp_path / "env"
    valeurs = relire(tmp_path, r, sorties)
    assert valeurs["CIRCUIT"] == "oui" and valeurs["NUMERO"] == "7" and valeurs["AUTEUR"] == "ada"
    assert valeurs["DEFI"] == "jouet" and valeurs["BLOB"] == r["sha_blob"]
    assert (tmp_path / "regle.py").read_bytes() == SOURCE
    racine = racine_de(tmp_path)
    assert main(["racine", "--donnees", str(tmp_path / "donnees"), "--racine", str(racine), "--soumission",
                 str(tmp_path / "soumission.json"), "--regle", str(tmp_path / "regle.py"), "--sorties",
                 str(sorties)]) == 0
    assert env(sorties)["GRAINES"] == "oui"
    monkeypatch.setenv("GRAINES_JOUET", json.dumps({"cachee": [[None, None, None]], "reserve": [[None] * 3]}))
    assert main(["graines", "--racine", str(racine), "--soumission", str(tmp_path / "soumission.json")]) == 0
    assert oct((racine / "prive" / "jouet" / "graines.json").stat().st_mode & 0o777) == "0o600"


@pytest.mark.parametrize("cas", ["tete_deplacee", "deux_fichiers", "lien", "trop_gros", "autre_compte",
                                 "fichier_modifie"])
def test_jugement_hors_circuit_avant_toute_graine(tmp_path, cas):
    options = {
        "tete_deplacee": {"tete": "c" * 40},
        "deux_fichiers": {"fichiers": [{"filename": CHEMIN, "status": "added"},
                                       {"filename": "moteur/bac.py", "status": "modified"}]},
        "lien": {"mode": "120000"},
        "trop_gros": {"source": b"#" * 60_000},
        "autre_compte": {"fichiers": [{"filename": "soumissions/jouet/bob/regle.py", "status": "added"}]},
        "fichier_modifie": {"fichiers": [{"filename": CHEMIN, "status": "modified"}]},
    }[cas]
    r, sorties = reponses(tmp_path / "api", **options), tmp_path / "env"
    assert relire(tmp_path, r, sorties)["CIRCUIT"] == "non"
    assert not (tmp_path / "regle.py").exists()


def test_reponse_de_forme_inattendue_hors_circuit(tmp_path):
    r, sorties = reponses(tmp_path / "api"), tmp_path / "env"
    ecrire(tmp_path / "api", "pulls.json", {"message": "Bad credentials"})
    assert relire(tmp_path, r, sorties)["CIRCUIT"] == "non"


def test_graines_absentes_sont_une_erreur_muette(tmp_path, monkeypatch, capsys):
    r, sorties = reponses(tmp_path / "api"), tmp_path / "env"
    relire(tmp_path, r, sorties)
    monkeypatch.setenv("GRAINES_JOUET", "valeur-secrete-mal-formee")
    assert main(["graines", "--racine", str(tmp_path), "--soumission", str(tmp_path / "soumission.json")]) == 2
    sortie = capsys.readouterr()
    assert "valeur-secrete" not in sortie.out + sortie.err


def test_quota_atteint_pas_de_graines(tmp_path):
    r, sorties = reponses(tmp_path / "api"), tmp_path / "env"
    relire(tmp_path, r, sorties)
    from datetime import datetime, timezone
    maintenant = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    for i in range(3):
        Registre(tmp_path / "donnees" / "resultats" / "jouet" / "registre.jsonl").inscrire(
            {"quand": maintenant, "auteur": "ada", "empreinte": str(i) * 64, "parent": "0" * 64,
             "statut": "rejetée", "version_charte": "1"})
    racine = racine_de(tmp_path)
    assert main(["racine", "--donnees", str(tmp_path / "donnees"), "--racine", str(racine), "--soumission",
                 str(tmp_path / "soumission.json"), "--regle", str(tmp_path / "regle.py"), "--sorties",
                 str(sorties)]) == 0
    assert env(sorties)["GRAINES"] == "non"
    # Chemin rapide : ni graines (`prive/` absent) ni image ; le moteur s'arrête au quota, avant tout étage.
    assert not (racine / "prive").exists()
    from moteur.__main__ import main as moteur
    verdict = tmp_path / "rapide" / "verdict.json"
    verdict.parent.mkdir()
    assert moteur(["verifier", "jouet", str(tmp_path / "regle.py"), "--auteur", "ada", "--etage", "complet",
                   "--racine", str(racine), "--sortie", str(verdict), "--silence"]) == 1
    assert json.loads(verdict.read_text())["statut"] == "quota"
    assert main(["verdict-juge", "--verdict", str(verdict), "--refus", "oui"]) == 0


def test_chemin_rapide_n_admet_qu_un_refus(tmp_path, reels):
    for statut in ("promue", "public_objectif"):
        chemin = ecrire(tmp_path, f"{statut}.json", reels[statut])
        assert main(["verdict-juge", "--verdict", str(chemin), "--refus", "oui"]) == 2
        assert main(["verdict-juge", "--verdict", str(chemin), "--refus", "non"]) == 0
        assert main(["verdict-juge", "--verdict", str(chemin)]) == 0


def test_seule_l_etape_du_registre_decide_des_graines():
    """`GRAINES` n'est écrit que par `racine`, avant l'étape des graines : le chemin rapide ne peut pas
    être choisi après leur lecture."""
    import re
    sources = "".join(p.read_text(encoding="utf-8") for p in (RACINE_DEPOT / "controle").glob("*.py"))
    assert len(re.findall(r'"GRAINES":', sources)) == 1
    assert '{"EMPREINTE": empreinte, "GRAINES":' in sources


# --- écriture --------------------------------------------------------------------------------------

D2, C3, M3 = "d" * 40, "c" * 40, "e" * 40


def arbres(tmp_path, r, principal=None) -> list[str]:
    """Le dossier du défi et celui du compte au commit jugé ; s'il y a lieu, le dossier du compte sur la
    branche principale (réponses de `GET …/git/trees/{sha}`, non récursives)."""
    niveau = lambda sha, *entrees: {"sha": sha, "truncated": False, "tree": list(entrees)}
    defi = ecrire(tmp_path, "c2.json", niveau(D2, {"path": r["compte"], "mode": "040000", "type": "tree", "sha": C3}))
    compte = ecrire(tmp_path, "c3.json", niveau(C3, r["entree"]))
    options = ["--defi-arbre", str(defi), "--defi-attendu", D2, "--compte-arbre", str(compte), "--compte-attendu", C3]
    if principal is not None:
        options += ["--principal", str(ecrire(tmp_path, "m3.json", niveau(M3, *principal))), "--principal-attendu", M3]
    return options


def ecriture(tmp_path, verdict, r, principal=None) -> tuple[int, dict]:
    """Étapes de la tâche d'écriture, dans l'ordre du contrôle : verdict reçu, rattaché au fichier nouveau du
    dossier du compte au commit jugé, pull request relue, puis plan normal (frais, pull request intacte) ou
    plan d'écart. Aucune issue sans plan : le contrôle s'arrête en erreur (code 2) ou inscrit."""
    sorties, racine = tmp_path / "env", racine_de(tmp_path)
    (tmp_path / "verdict").mkdir()
    ecrire(tmp_path / "verdict", "verdict.json", verdict)
    commun = ["--dossier", str(tmp_path / "verdict"), "--sorties", str(sorties)]
    assert main(["recu", *commun]) == 0
    assert main(["rattacher", *arbres(tmp_path, r, principal), "--sha", SHA, "--defis", str(racine / "defis"),
                 "--sortie", str(tmp_path / "rattachee.json"), *commun]) == 0
    if env(sorties)["RATTACHE"] != "oui":
        return 0, env(sorties)
    assert main(["regle", "--blob", str(r["blob"]), "--attendu", env(sorties)["BLOB"], "--sortie",
                 str(tmp_path / "regle.py"), "--sorties", str(sorties), "--drapeau", "RATTACHE"]) == 0
    code = 0
    if trouver(tmp_path, r, sorties).get("CIRCUIT") == "oui" and env(sorties)["FRAIS"] == "oui":
        code = main(["ecriture", "--soumission", str(tmp_path / "soumission.json"), "--rattachee",
                     str(tmp_path / "rattachee.json"), "--regle", str(tmp_path / "regle.py"), "--donnees",
                     str(tmp_path / "donnees"), "--racine", str(racine), "--plan", str(tmp_path / "plan.json"),
                     *commun])
    if code == 0 and (env(sorties).get("CIRCUIT") != "oui" or env(sorties)["FRAIS"] != "oui"):
        code = main(["ecart", "--rattachee", str(tmp_path / "rattachee.json"), "--regle",
                     str(tmp_path / "regle.py"), "--plan", str(tmp_path / "plan.json"), *commun])
    return code, env(sorties)


def inscrire(tmp_path) -> int:
    return main(["inscrire", "--plan", str(tmp_path / "plan.json"), "--dossier", str(tmp_path / "verdict"),
                 "--regle", str(tmp_path / "regle.py"), "--donnees", str(tmp_path / "donnees")])


def registre(tmp_path) -> list:
    chemin = tmp_path / "donnees" / "resultats" / "jouet" / "registre.jsonl"
    return [e["statut"] for e in Registre(chemin).entrees()] if chemin.exists() else []


def test_chaine_de_l_ecriture_d_une_promotion(tmp_path, reels):
    code, valeurs = ecriture(tmp_path, reels["promue"], reponses(tmp_path / "api"))
    assert code == 0 and valeurs["CIRCUIT"] == "oui" and valeurs["ACTION"] == "fusionner"
    assert valeurs["PLAN"] == "oui" and inscrire(tmp_path) == 0 and registre(tmp_path) == ["promue"]
    assert main(["fusion", "--soumission", str(tmp_path / "soumission.json"), "--sortie",
                 str(tmp_path / "fusion.json")]) == 0
    assert json.loads((tmp_path / "fusion.json").read_text())["sha"] == SHA
    assert main(["commentaire", "--plan", str(tmp_path / "plan.json"), "--issue", "fusion_echouee",
                 "--sortie", str(tmp_path / "corps.json")]) == 0
    corps = json.loads((tmp_path / "corps.json").read_text(encoding="utf-8"))["body"]
    assert corps.endswith(suite("fr", "fusion_echouee") + "\n")


def test_verdict_d_autres_octets_que_le_commit_est_forge_et_arrete_tout(tmp_path, reels):
    """Le commit jugé est fixe : des octets différents de l'empreinte du verdict ne peuvent venir que d'un
    verdict forgé. Rien n'est inscrit (jamais sous le nom de quelqu'un), le contrôle échoue (code 2)."""
    r = reponses(tmp_path / "api", source=SOURCE.replace(b"3", b"4"))
    code, valeurs = ecriture(tmp_path, reels["promue"], r)
    assert code == 2 and valeurs["CIRCUIT"] == "non" and "PLAN" not in valeurs
    assert not (tmp_path / "plan.json").exists()


CHEMIN_CAROL = CHEMIN.replace("/ada/", "/carol/")


@pytest.mark.parametrize("options", [
    {"fichiers": [{"filename": CHEMIN_CAROL, "status": "added"},
                  {"filename": ".github/workflows/x.yml", "status": "added"}]},
    {"tete": "c" * 40},                                  # tête déplacée (ou pull request fermée)
])
def test_ecart_force_d_un_rejet_compte_quand_meme(tmp_path, reels, options):
    """Forcer un écart après avoir lu le verdict public n'épargne pas le quota (C1)."""
    r = reponses(tmp_path / "api", source=(REGLES / "toujours_1.py").read_bytes(), compte="carol", **options)
    code, valeurs = ecriture(tmp_path, reels["public_objectif"], r)
    assert code == 0 and valeurs["CIRCUIT"] == "non" and valeurs["PLAN"] == "oui"
    assert inscrire(tmp_path) == 0 and registre(tmp_path) == ["rejetée"]
    assert main(["commentaire", "--plan", str(tmp_path / "plan.json"), "--issue", "ecart", "--sortie",
                 str(tmp_path / "c.json")]) == 0


def test_ecart_force_d_une_promotion_ni_fusion_ni_reference(tmp_path, reels):
    code, valeurs = ecriture(tmp_path, reels["promue"], reponses(tmp_path / "api", tete="c" * 40))
    assert valeurs["CIRCUIT"] == "non" and valeurs["PLAN"] == "oui"
    assert inscrire(tmp_path) == 0 and registre(tmp_path) == ["écartée"]
    assert main(["commentaire", "--plan", str(tmp_path / "plan.json"), "--issue", "ecart", "--sortie",
                 str(tmp_path / "c.json")]) == 0
    assert json.loads((tmp_path / "c.json").read_text(encoding="utf-8")) == {"body": suite("fr", "ecart") + "\n"}


def test_verdict_d_une_autre_soumission(tmp_path, reels):
    autre = copy.deepcopy(reels["promue"])
    autre["auteur"] = "bob"
    code, valeurs = ecriture(tmp_path, autre, reponses(tmp_path / "api"))
    assert code == 0 and valeurs["RATTACHE"] == "non" and not (tmp_path / "plan.json").exists()  # garde rouge


def test_verdict_en_retard_inscrit_sans_fusion(tmp_path, reels):
    en_retard = dict(copy.deepcopy(reels["public_objectif"]), quand="2026-01-01T00:00:00+00:00")
    r = reponses(tmp_path / "api", source=(REGLES / "toujours_1.py").read_bytes(), compte="carol")
    code, valeurs = ecriture(tmp_path, en_retard, r)
    assert code == 0 and valeurs["FRAIS"] == "non" and valeurs["CIRCUIT"] == "oui" and "ACTION" not in valeurs
    assert valeurs["PLAN"] == "oui" and inscrire(tmp_path) == 0 and registre(tmp_path) == ["rejetée"]


def test_meme_chemin_fusionne_par_une_autre_copie_reste_compte(tmp_path, reels):
    """Deux copies, même chemin, octets différents ; l'autre a été fusionnée pendant l'attente."""
    r = reponses(tmp_path / "api", source=(REGLES / "toujours_1.py").read_bytes(), compte="carol", tete="c" * 40)
    deja = dict(r["entree"], sha="f" * 40)
    code, valeurs = ecriture(tmp_path, reels["public_objectif"], r, principal=[deja])
    assert code == 0 and valeurs["RATTACHE"] == "oui" and valeurs["PLAN"] == "oui"
    assert inscrire(tmp_path) == 0 and registre(tmp_path) == ["rejetée"]


def test_fichier_identique_deja_sur_la_branche_principale_n_est_pas_rattachable(tmp_path, reels):
    r = reponses(tmp_path / "api")
    code, valeurs = ecriture(tmp_path, reels["promue"], r, principal=[r["entree"]])
    assert valeurs["RATTACHE"] == "non"


def test_verdict_forge_est_une_erreur_sans_plan(tmp_path, reels):
    forge = copy.deepcopy(reels["promue"])
    forge["statut"] = "gagnante"
    with pytest.raises(AssertionError):     # `rattacher` échoue (code 2) : la tâche s'arrête
        ecriture(tmp_path, forge, reponses(tmp_path / "api"))
    assert not (tmp_path / "plan.json").exists()


def test_verdict_recu_perime_ou_mal_emballe(tmp_path, reels):
    dossier = tmp_path / "v"
    dossier.mkdir()
    ecrire(dossier, "verdict.json", reels["promue"])
    assert main(["recu", "--dossier", str(dossier), "--sorties", str(tmp_path / "env")]) == 0
    assert env(tmp_path / "env")["FRAIS"] == "oui" and env(tmp_path / "env")["AUTEUR_VERDICT"] == "ada"
    ancien = dict(copy.deepcopy(reels["promue"]), quand="2026-01-01T00:00:00+00:00")
    ecrire(dossier, "verdict.json", ancien)
    assert main(["recu", "--dossier", str(dossier), "--sorties", str(tmp_path / "env")]) == 0
    assert env(tmp_path / "env")["FRAIS"] == "non"
    ecrire(dossier, "autre.json", {})
    assert main(["recu", "--dossier", str(dossier), "--sorties", str(tmp_path / "env")]) == 2


def test_verdict_juge_valide_avant_d_etre_joint(tmp_path, reels):
    assert main(["verdict-juge", "--verdict", str(ecrire(tmp_path, "v.json", reels["promue"]))]) == 0
    assert main(["verdict-juge", "--verdict", str(ecrire(tmp_path, "f.json", {"statut": "x"}))]) == 2


def test_pull_request_relue_avant_la_fusion(tmp_path):
    for tete, attendu in ((SHA, "oui"), ("c" * 40, "non")):
        chemin = ecrire(tmp_path, "pr.json", pr(sha=tete))
        assert main(["avant-fusion", "--pr", str(chemin), "--numero", "7", "--sha", SHA, "--depot", DEPOT,
                     "--branche", BRANCHE, "--sorties", str(tmp_path / f"env{attendu}")]) == 0
        assert env(tmp_path / f"env{attendu}")["FUSION"] == attendu
    ferme = dict(pr(), state="closed")
    assert main(["avant-fusion", "--pr", str(ecrire(tmp_path, "f.json", ferme)), "--numero", "7", "--sha", SHA,
                 "--depot", DEPOT, "--branche", BRANCHE, "--sorties", str(tmp_path / "envf")]) == 0
    assert env(tmp_path / "envf")["FUSION"] == "non"


def test_artefact_et_pull_request_a_commenter(tmp_path):
    liste = ecrire(tmp_path, "l.json", {"total_count": 1, "artifacts": [{"id": 42, "name": "verdict"}]})
    assert main(["artefact", "--liste", str(liste), "--nom", "verdict", "--sorties", str(tmp_path / "e")]) == 0
    assert env(tmp_path / "e")["ARTEFACT"] == "42"
    pulls = ecrire(tmp_path, "p.json", [[dict(pr(), state="closed")]])
    assert main(["a-commenter", "--pulls", str(pulls), "--sha", SHA, "--depot", DEPOT, "--depot-tete", "x/y",
                 "--branche-tete", "b", "--sorties", str(tmp_path / "e")]) == 0
    assert env(tmp_path / "e")["NUMERO_COMMENTAIRE"] == "7"


def test_commentaire_d_ecart_sans_plan_refuse(tmp_path):
    assert main(["commentaire", "--issue", "ecart", "--sortie", str(tmp_path / "c.json")]) == 2


# --- forme, rejoindre, divers ----------------------------------------------------------------------

def test_forme_d_une_pull_request_qui_n_est_pas_une_soumission(tmp_path):
    fichiers = ecrire(tmp_path, "f.json", [[{"filename": "moteur/bac.py", "status": "modified"}]])
    assert main(["forme", "--fichiers", str(fichiers), "--auteur", "ada", "--racine", str(tmp_path),
                 "--sorties", str(tmp_path / "env"), "--resume", str(tmp_path / "resume.md")]) == 0
    assert env(tmp_path / "env") == {"SOUMISSION": "non"}


def test_forme_refuse_un_lien_et_publie_la_raison(tmp_path):
    fichiers = ecrire(tmp_path, "f.json", [[{"filename": CHEMIN, "status": "added"}]])
    (tmp_path / CHEMIN).parent.mkdir(parents=True)
    (tmp_path / CHEMIN).symlink_to("/etc/passwd")
    assert main(["forme", "--fichiers", str(fichiers), "--auteur", "ada", "--racine", str(tmp_path),
                 "--sorties", str(tmp_path / "env"), "--resume", str(tmp_path / "resume.md")]) == 1
    assert "lien symbolique" in (tmp_path / "resume.md").read_text(encoding="utf-8")


def test_forme_accepte_une_soumission(tmp_path):
    fichiers = ecrire(tmp_path, "f.json", [[{"filename": CHEMIN, "status": "added"}]])
    (tmp_path / CHEMIN).parent.mkdir(parents=True)
    (tmp_path / CHEMIN).write_bytes(SOURCE)
    assert main(["forme", "--fichiers", str(fichiers), "--auteur", "ada", "--racine", str(tmp_path),
                 "--sorties", str(tmp_path / "env"), "--resume", str(tmp_path / "resume.md")]) == 0
    assert env(tmp_path / "env") == {"SOUMISSION": "oui", "DEFI": "jouet", "CHEMIN": CHEMIN, "AUTEUR": "ada"}


def test_rejoindre_par_le_fichier_de_l_evenement(tmp_path):
    corps = "### Projet à rejoindre\n\nenergie\n"
    evenement = ecrire(tmp_path, "evt.json", {"issue": {"number": 4, "body": corps, "user": {"login": "ada"}}})
    assert main(["rejoindre", "--evenement", str(evenement), "--projets", str(RACINE_DEPOT / "projets"),
                 "--donnees", str(tmp_path / "donnees"), "--jour", "2026-12-04", "--commentaire",
                 str(tmp_path / "c.json"), "--sorties", str(tmp_path / "env")]) == 0
    assert env(tmp_path / "env") == {"NUMERO": "4", "AJOUT": "oui"}


@pytest.mark.parametrize("arguments", [
    ["reperer", "--pulls", "x", "--sha", "HEAD", "--depot", DEPOT, "--branche", BRANCHE, "--sorties", "e"],
    ["soumission", "--pr", "x", "--fichiers", "x", "--commit", "x", "--numero", "7; id", "--sha", SHA,
     "--depot", DEPOT, "--branche", BRANCHE, "--sortie", "s", "--sorties", "e"],
])
def test_arguments_invalides_refuses(arguments):
    with pytest.raises(SystemExit):
        main(arguments)


def test_image_lue_dans_le_code_du_bac():
    sortie = subprocess.run([sys.executable, "-m", "controle", "image"], cwd=RACINE_DEPOT, capture_output=True,
                            text=True, timeout=60, check=True).stdout
    from moteur.bac_conteneur import IMAGE
    assert sortie == IMAGE + "\n" and IMAGE.startswith("python@sha256:")


def test_version_de_python_du_controle_est_celle_de_l_image():
    texte = (RACINE_DEPOT / "moteur" / "bac_conteneur.py").read_text(encoding="utf-8")
    assert f"python:{PYTHON_DU_BAC[0]}.{PYTHON_DU_BAC[1]}-slim" in texte
    code = main(["verifier-python"])
    assert code == (0 if sys.version_info[:2] == PYTHON_DU_BAC else 2)


def test_arbre_du_commit_juge(tmp_path):
    commit = ecrire(tmp_path, "c.json", {"sha": SHA, "tree": {"sha": ARBRE}})
    assert main(["arbre", "--commit", str(commit), "--sha", SHA, "--sorties", str(tmp_path / "e")]) == 0
    assert env(tmp_path / "e")["ARBRE"] == ARBRE
    assert main(["arbre", "--commit", str(commit), "--sha", "c" * 40, "--sorties", str(tmp_path / "f")]) == 2


def test_descendre_un_niveau_d_arbre(tmp_path, capsys):
    niveau = ecrire(tmp_path, "n.json", {"sha": ARBRE, "truncated": False, "tree": [
        {"path": "Ada", "mode": "040000", "type": "tree", "sha": C3}]})
    base = ["descendre", "--arbre", str(niveau), "--attendu", ARBRE]
    assert main([*base, "--nom", "ada"]) == 0 and capsys.readouterr().out == "absent\n"
    assert main([*base, "--nom", "ada", "--casse-libre", "oui"]) == 0 and capsys.readouterr().out == C3 + "\n"
    assert main([*base, "--nom", "ada", "--casse-libre", "oui", "--rendre", "nom"]) == 0
    assert capsys.readouterr().out == "Ada\n"
    assert main([*base, "--nom", "bob", "--obligatoire", "oui"]) == 2
    with pytest.raises(SystemExit):
        main([*base, "--nom", "../x"])


def test_reference_de_la_branche_principale(tmp_path, capsys):
    ref = ecrire(tmp_path, "r.json", {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}})
    assert main(["ref", "--ref", str(ref), "--branche", "main"]) == 0 and capsys.readouterr().out == SHA + "\n"
    assert main(["ref", "--ref", str(ref), "--branche", "autre"]) == 2
