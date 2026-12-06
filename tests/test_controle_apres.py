"""Vérifications d'avant écriture (`controle.apres`) : le verdict reçu est-il bien celui de la règle relue par
l'API, contre la référence courante ? Puis inscription au registre de la branche de données, requête de
fusion, corps du commentaire selon ce qui s'est réellement passé."""

import copy
import json
import shutil
from pathlib import Path

import pytest

from controle import apres
from controle.apres import Ecart
from controle.ecriture import suite
from controle.soumission import Soumission
from moteur.forme import empreinte
from moteur.registre import Registre
from tests.test_bout_en_bout import JOUET, REGLES
from tests.test_verdict_fichier import reels  # noqa: F401

TEMOIN = JOUET / "temoin.py"
SOURCE = (REGLES / "toujours_3.py").read_bytes()
SHA = "a" * 40
MAUVAISE = b"import os\n\ndef decider(etat):\n    return 2\n"
SOURCES = {"promue": SOURCE, "doublon": SOURCE, "forme": MAUVAISE,
           "public_objectif": (REGLES / "toujours_1.py").read_bytes(),
           "quota": (REGLES / "toujours_4.py").read_bytes(), "reserve": (REGLES / "toujours_4.py").read_bytes()}


def soumission_de(verdict: dict, compte: str | None = None) -> Soumission:
    compte = compte or verdict["auteur"]
    return Soumission(defi=verdict["defi"], compte=compte, nom="regle",
                      chemin=f"soumissions/{verdict['defi']}/{compte}/regle.py")


def reference() -> str:
    return empreinte(TEMOIN.read_bytes())


def planifier(verdict, octets=SOURCE, ref=None, compte=None):
    return apres.planifier(verdict, soumission_de(verdict, compte), octets, ref or reference())


def plan_de(reels, cas):
    """Plan d'un verdict réel, avec la règle et la référence de son propre jugement."""
    verdict = reels[cas]
    return planifier(verdict, octets=SOURCES[cas], ref=verdict["reference"]["empreinte"])


# --- référence courante ----------------------------------------------------------------------------

def test_reference_courante_sans_registre_est_le_temoin(tmp_path):
    assert apres.reference_courante(tmp_path / "resultats" / "jouet", TEMOIN) == reference()


def test_reference_courante_est_la_derniere_promue(tmp_path):
    dossier = tmp_path / "resultats" / "jouet"
    entree = {"quand": "2026-12-04T10:00:00+00:00", "auteur": "ada", "empreinte": empreinte(SOURCE),
              "parent": reference(), "statut": "promue", "version_charte": "1"}
    Registre(dossier / "registre.jsonl").inscrire(entree, source=SOURCE)
    assert apres.reference_courante(dossier, TEMOIN) == empreinte(SOURCE)


def test_copie_retouchee_de_la_reference_refusee(tmp_path):
    dossier = tmp_path / "resultats" / "jouet"
    entree = {"quand": "2026-12-04T10:00:00+00:00", "auteur": "ada", "empreinte": empreinte(SOURCE),
              "parent": reference(), "statut": "promue", "version_charte": "1"}
    Registre(dossier / "registre.jsonl").inscrire(entree, source=SOURCE)
    (dossier / "regles" / f"{empreinte(SOURCE)}.py").write_bytes(b"def decider(etat):\n    return 0\n")
    with pytest.raises(ValueError):
        apres.reference_courante(dossier, TEMOIN)


# --- le plan ---------------------------------------------------------------------------------------

def test_plan_d_une_promotion(reels):
    plan = planifier(reels["promue"])
    assert plan.action == "fusionner"
    assert plan.entree["empreinte"] == empreinte(SOURCE) == reels["promue"]["empreinte"]
    assert plan.statut == "promue" and plan.defi == "jouet"


@pytest.mark.parametrize("cas,action", [("forme", "fermer"), ("quota", "fermer"), ("doublon", "fermer"),
                                        ("public_objectif", "aucune"), ("reserve", "aucune")])
def test_plan_par_statut(reels, cas, action):
    assert plan_de(reels, cas).action == action


def test_fichier_remplace_entre_le_jugement_et_l_ecriture(reels):
    """Les octets relus par l'API ne sont plus ceux qui ont été jugés : aucune écriture."""
    with pytest.raises(Ecart):
        planifier(reels["promue"], octets=SOURCE.replace(b"3", b"4"))


def test_verdict_d_une_autre_soumission(reels):
    with pytest.raises(Ecart):
        planifier(reels["promue"], compte="mallory")
    autre_defi = Soumission(defi="energie", compte="ada", nom="regle", chemin="soumissions/energie/ada/regle.py")
    with pytest.raises(Ecart):
        apres.planifier(reels["promue"], autre_defi, SOURCE, reference())


def test_promotion_jugee_contre_une_ancienne_reference(reels):
    with pytest.raises(Ecart):
        planifier(reels["promue"], ref="f" * 64)


def test_verdict_invalide_n_est_pas_un_ecart(reels):
    forge = copy.deepcopy(reels["promue"])
    forge["reserve"] = {"admis": True, "motif": "confirmée", "en plus": 1}
    with pytest.raises(ValueError) as erreur:
        planifier(forge)
    assert not isinstance(erreur.value, Ecart)


def test_plan_aller_retour_par_fichier(reels, tmp_path):
    plan = planifier(reels["promue"])
    chemin = tmp_path / "plan.json"
    apres.ecrire_plan(chemin, plan)
    assert apres.lire_plan(chemin) == plan


def test_plan_lu_refuse_une_action_inconnue(reels, tmp_path):
    chemin = tmp_path / "plan.json"
    apres.ecrire_plan(chemin, planifier(reels["promue"]))
    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    chemin.unlink()
    chemin.write_text(json.dumps({**contenu, "action": "tout-supprimer"}), encoding="utf-8")
    with pytest.raises(ValueError):
        apres.lire_plan(chemin)


# --- inscription -----------------------------------------------------------------------------------

def test_inscrire_une_promotion_ecrit_registre_copie_et_verdict(reels, tmp_path):
    verdict = reels["promue"]
    plan = planifier(verdict)
    apres.inscrire(tmp_path, plan, verdict, SOURCE)
    dossier = tmp_path / "resultats" / "jouet"
    registre = Registre(dossier / "registre.jsonl")
    assert [e["statut"] for e in registre.entrees()] == ["promue"]
    assert (dossier / "regles" / f"{plan.empreinte}.py").read_bytes() == SOURCE
    assert json.loads((dossier / f"{plan.empreinte}.json").read_text(encoding="utf-8")) == verdict
    assert apres.reference_courante(dossier, TEMOIN) == plan.empreinte


def test_inscrire_un_refus_n_ecrit_que_la_ligne(reels, tmp_path):
    verdict = reels["quota"]
    plan = plan_de(reels, "quota")
    apres.inscrire(tmp_path, plan, verdict, SOURCES["quota"])
    dossier = tmp_path / "resultats" / "jouet"
    assert [e["statut"] for e in Registre(dossier / "registre.jsonl").entrees()] == ["quota"]
    assert sorted(p.name for p in dossier.iterdir() if not p.name.startswith(".")) == ["registre.jsonl"]


def test_inscrire_deux_fois_la_meme_empreinte_refuse_sans_laisser_de_verdict(reels, tmp_path):
    verdict = reels["promue"]
    plan = planifier(verdict)
    apres.inscrire(tmp_path, plan, verdict, SOURCE)
    autre = tmp_path / "autre"
    shutil.copytree(tmp_path / "resultats", autre / "resultats")
    (autre / "resultats" / "jouet" / f"{plan.empreinte}.json").unlink()
    from dataclasses import replace
    second = replace(plan, entree={**plan.entree, "quand": "2026-12-05T00:00:00+00:00"})   # un autre essai
    with pytest.raises(ValueError):
        apres.inscrire(autre, second, verdict, SOURCE)
    assert not (autre / "resultats" / "jouet" / f"{plan.empreinte}.json").exists()


def test_inscrire_refuse_des_octets_qui_ne_sont_pas_ceux_du_plan(reels, tmp_path):
    verdict = reels["promue"]
    with pytest.raises(ValueError):
        apres.inscrire(tmp_path, planifier(verdict), verdict, SOURCE.replace(b"3", b"4"))
    assert not (tmp_path / "resultats").exists()


# --- fusion et commentaire -------------------------------------------------------------------------

def test_requete_de_fusion_liee_au_commit_juge(reels):
    soumission = soumission_de(reels["promue"])
    requete = apres.requete_fusion(soumission, 12, SHA)
    assert requete == {"sha": SHA, "merge_method": "squash",
                       "commit_title": f"Soumission {soumission.chemin} (#12)", "commit_message": ""}
    with pytest.raises(ValueError):
        apres.requete_fusion(soumission, 12, "HEAD")


@pytest.mark.parametrize("cas,issue", [("promue", "fusionnee"), ("promue", "fusion_echouee"),
                                       ("quota", "fermee"), ("forme", "fermee")])
def test_commentaire_dit_ce_qui_s_est_reellement_passe(reels, cas, issue):
    plan = plan_de(reels, cas)
    corps = apres.corps_du_commentaire(plan, issue)
    assert corps == {"body": plan.commentaire.rstrip("\n") + "\n\n" + suite("fr", issue) + "\n"}


def test_commentaire_sans_suite_quand_rien_n_a_ete_fait(reels):
    plan = plan_de(reels, "public_objectif")
    assert apres.corps_du_commentaire(plan, "aucune") == {"body": plan.commentaire}


def test_plus_d_ecart_sans_plan_d_inscription():
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(None, "ecart")


def test_commentaire_d_ecart_refuse_un_plan_normal(reels):
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(plan_de(reels, "promue"), "ecart")


@pytest.mark.parametrize("issue", ["inconnue", "", "ecart\n"])
def test_issue_inconnue_refusee(reels, issue):
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(planifier(reels["promue"]), issue)


def test_l_issue_doit_suivre_l_action(reels):
    plan = planifier(reels["promue"])
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(plan, "fermee")      # une promotion n'est jamais « fermée »
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(plan, "aucune")
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(plan_de(reels, "quota"), "fusionnee")


# --- tour 1 : écart inscrit au registre (quota), verdict reçu, fraîcheur ---------------------------

def plan_ecart(reels, cas, compte=None):
    verdict = reels[cas]
    return apres.planifier_ecart(verdict, soumission_de(verdict, compte), SOURCES[cas])


def test_ecart_d_un_rejet_est_inscrit_et_compte_au_quota(reels, tmp_path):
    plan = plan_ecart(reels, "public_objectif")
    assert plan.ecart and plan.action == "aucune" and plan.statut == "rejetée" and plan.entree
    apres.inscrire(tmp_path, plan, reels["public_objectif"], SOURCES["public_objectif"])
    registre = Registre(tmp_path / "resultats" / "jouet" / "registre.jsonl")
    assert [e["statut"] for e in registre.entrees()] == ["rejetée"]
    assert registre.deja_vue(plan.empreinte)


def test_ecart_d_une_promotion_inscrit_ecartee_jamais_reference(reels, tmp_path):
    plan = plan_ecart(reels, "promue")
    assert plan.ecart and plan.entree["statut"] == "écartée" and plan.action == "aucune"
    apres.inscrire(tmp_path, plan, reels["promue"], SOURCE)
    dossier = tmp_path / "resultats" / "jouet"
    registre = Registre(dossier / "registre.jsonl")
    assert [e["statut"] for e in registre.entrees()] == ["écartée"]
    assert not registre.deja_vue(plan.empreinte) and registre.credits() == {}     # quota, pas doublon
    from datetime import datetime
    jour = datetime.fromisoformat(plan.entree["quand"]).date()
    assert registre.essais_du_jour(plan.entree["auteur"], jour) == 1
    assert apres.reference_courante(dossier, TEMOIN) == reference()
    assert not (dossier / "regles").exists() and not (dossier / f"{plan.empreinte}.json").exists()


@pytest.mark.parametrize("cas", ["forme", "quota", "doublon"])
def test_ecart_d_un_refus_avant_jugement_inscrit_sans_compter(reels, cas, tmp_path):
    plan = plan_ecart(reels, cas)
    apres.inscrire(tmp_path, plan, reels[cas], SOURCES[cas])
    registre = Registre(tmp_path / "resultats" / "jouet" / "registre.jsonl")
    assert [e["statut"] for e in registre.entrees()] == [cas]
    corps = apres.corps_du_commentaire(plan, "ecart")["body"]
    assert "compté" not in corps and corps == plan.commentaire     # le refus, qui ne compte pas


def test_ecart_refuse_un_verdict_d_un_autre_auteur_ou_d_autres_octets(reels):
    with pytest.raises(ValueError):
        plan_ecart(reels, "public_objectif", compte="bob")
    with pytest.raises(ValueError):
        apres.planifier_ecart(reels["public_objectif"], soumission_de(reels["public_objectif"]), SOURCE)


def test_commentaire_d_un_ecart_inscrit_ne_dit_que_la_phrase_fixe(reels):
    corps = apres.corps_du_commentaire(plan_ecart(reels, "public_objectif"), "ecart")
    assert corps == {"body": suite("fr", "ecart") + "\n"}
    with pytest.raises(ValueError):
        apres.corps_du_commentaire(plan_ecart(reels, "public_objectif"), "aucune")


def test_plan_d_ecart_aller_retour(reels, tmp_path):
    plan = plan_ecart(reels, "public_objectif")
    apres.ecrire_plan(tmp_path / "p.json", plan)
    assert apres.lire_plan(tmp_path / "p.json") == plan


def test_verdict_recu_un_seul_fichier_ordinaire(tmp_path):
    (tmp_path / "verdict.json").write_text("{}")
    assert apres.verdict_recu(tmp_path) == tmp_path / "verdict.json"


@pytest.mark.parametrize("contenu", [{}, {"autre.json": "{}"}, {"verdict.json": "{}", "x": ""},
                                     {"verdict.json/": None}])
def test_verdict_recu_refuse_le_reste(tmp_path, contenu):
    for nom, texte in contenu.items():
        if texte is None:
            (tmp_path / nom.rstrip("/")).mkdir()
        else:
            (tmp_path / nom).write_text(texte)
    with pytest.raises(ValueError):
        apres.verdict_recu(tmp_path)


def test_verdict_recu_refuse_un_lien(tmp_path):
    (tmp_path / "ailleurs.json").write_text("{}")
    dossier = tmp_path / "d"
    dossier.mkdir()
    (dossier / "verdict.json").symlink_to(tmp_path / "ailleurs.json")
    with pytest.raises(ValueError):
        apres.verdict_recu(dossier)
    with pytest.raises(ValueError):
        apres.verdict_recu(tmp_path / "absent")


def test_fraicheur_du_verdict(reels):
    from datetime import datetime, timedelta
    verdict = reels["public_objectif"]
    quand = datetime.fromisoformat(verdict["quand"])
    assert apres.frais(verdict, quand + timedelta(seconds=apres.tolerance_fraicheur()))
    assert not apres.frais(verdict, quand + timedelta(seconds=apres.tolerance_fraicheur() + 1))
    assert not apres.frais(verdict, quand - timedelta(seconds=apres.AVANCE_MAX + 1))   # daté du futur
    from controle import duree
    assert apres.tolerance_fraicheur() >= duree.DUREE_JUGEMENT + apres.ATTENTE_ECRITURE_MAX > apres.AVANCE_MAX


def test_inscription_relancee_n_inscrit_pas_deux_fois(reels, tmp_path):
    for cas in ("promue", "public_objectif"):
        plan = plan_de(reels, cas) if cas == "promue" else plan_ecart(reels, cas)
        for _ in range(2):
            apres.inscrire(tmp_path, plan, reels[cas], SOURCES[cas])
    registre = Registre(tmp_path / "resultats" / "jouet" / "registre.jsonl")
    assert [e["statut"] for e in registre.entrees()] == ["promue", "rejetée"]
