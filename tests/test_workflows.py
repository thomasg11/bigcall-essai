"""Invariants des fichiers de contrôle GitHub (`.github/workflows/*.yml`).

Les fichiers sont chargés en structure par Ruby (`ruby -ryaml -rjson`, lecture seule ; la bibliothèque
standard de Python n'a pas de lecteur YAML), puis chaque invariant est une fonction `fautes_…` qui rend la
liste des fautes trouvées. Chaque fonction est éprouvée deux fois : vide sur les vrais fichiers, non vide sur
une copie fautive écrite dans `tmp_path` (les fichiers du dépôt ne sont jamais modifiés). Ce qui ne survit
pas au chargement YAML (les commentaires « À ÉPINGLER ») est vérifié sur le texte.
"""

from __future__ import annotations

import json
import posixpath
import re
import shutil

import pytest

from controle import adhesion, duree, filet, juge
from tests.invariants_workflows import (DOSSIER, RACINE, charger, etapes, index_de, tache_de_l_environnement,
                                        taches, texte, toutes_les_fautes)

NOMS = ("forme.yml", "jugement.yml", "rejoindre.yml", "site.yml")
MARQUEUR = "À ÉPINGLER"
EPINGLE = re.compile(r"^\s*(?:-\s+)?uses:\s+(actions/[A-Za-z0-9._-]+)@([0-9a-f]{40}|v[0-9][0-9.]*)\s*(#.*)?$")

pytestmark = pytest.mark.skipif(shutil.which("ruby") is None,
                                reason="ruby absent : invariants structurels non éprouvés")


# --- les vrais fichiers ----------------------------------------------------------------------------

def test_les_quatre_controles_existent():
    assert sorted(p.name for p in DOSSIER.glob("*.yml")) == sorted(NOMS)


@pytest.mark.parametrize("nom", NOMS)
def test_aucune_faute_dans_les_vrais_fichiers(nom):
    assert toutes_les_fautes(nom, DOSSIER / nom) == []


@pytest.mark.parametrize("nom", NOMS)
def test_actions_de_github_seulement_epinglees_ou_marquees(nom):
    for ligne in texte(nom).splitlines():
        if re.match(r"^\s*(?:-\s+)?uses:", ligne):
            m = EPINGLE.match(ligne)
            assert m, ligne
            assert len(m.group(2)) == 40 or MARQUEUR in (m.group(3) or ""), ligne


@pytest.mark.parametrize("nom", NOMS)
def test_fichier_d_environnement_n_est_ecrit_qu_avec_des_valeurs_fixes(nom):
    for ligne in texte(nom).splitlines():
        if ">> \"$GITHUB_ENV\"" in ligne:
            assert re.fullmatch(r'\s*(?:run: )?echo "[A-Z]+=[a-z_]+" >> "\$GITHUB_ENV"', ligne), ligne


@pytest.mark.parametrize("nom", NOMS)
def test_une_seule_machine_epinglee_et_un_delai(nom):
    for tache in taches(charger(DOSSIER / nom)).values():
        assert tache["runs-on"] == "ubuntu-24.04" and type(tache["timeout-minutes"]) is int


@pytest.mark.parametrize("nom", ["rejoindre.yml", "site.yml", "jugement.yml"])
def test_avertissement_contre_le_cache_en_tete(nom):
    assert "Jamais de `cache:`" in texte(nom)


def test_un_secret_par_defi_ouvert_aux_soumissions():
    _, juger = tache_de_l_environnement(charger(DOSSIER / "jugement.yml"))
    etape = etapes(juger)[index_de(etapes(juger), "controle graines")]
    defis = {json.loads(p.read_text(encoding="utf-8"))["defi"] for p in (RACINE / "projets").glob("*/projet.json")}
    defis.discard(None)
    for defi in defis:
        variable = juge.variable_des_graines(defi)
        assert etape["env"][variable] == f"${{{{ secrets.{variable} }}}}", defi


def test_refus_avant_graines_rendu_sans_attente():
    _, juger = tache_de_l_environnement(charger(DOSSIER / "jugement.yml"))
    run = etapes(juger)[index_de(etapes(juger), "moteur verifier")]["run"]
    avec, sans = run.split('if [ "$GRAINES" = "oui" ]; then', 1)[1].split("\nelse\n", 1)
    assert "--duree-min" in avec and "--budget" in avec
    sans = sans.split("\nfi\n", 1)[0]
    assert "moteur verifier" in sans and "--duree-min" not in sans and "--budget" not in sans


def test_duree_du_jugement():
    d = charger(DOSSIER / "jugement.yml")
    assert d["env"] == {"BUDGET_JUGEMENT": str(duree.BUDGET_JUGEMENT), "DUREE_JUGEMENT": str(duree.DUREE_JUGEMENT)}
    assert (duree.BUDGET_JUGEMENT, duree.DUREE_JUGEMENT) == (600, 1500)
    _, juger = tache_de_l_environnement(d)
    assert juger["timeout-minutes"] == duree.minutes_de_la_tache() == 40
    assert duree.minutes_de_la_tache() * 60 >= duree.DUREE_JUGEMENT + duree.MARGE_TACHE
    assert duree.minutes_de_la_tache() <= 360        # limite d'une tâche sur une machine de GitHub


def test_jugement_seulement_apres_le_controle_forme():
    d = charger(DOSSIER / "jugement.yml")
    assert d["on"] == {"workflow_run": {"workflows": ["forme"], "types": ["completed"]}}
    assert charger(DOSSIER / "forme.yml")["name"] == "forme"


def test_variables_du_site_en_un_seul_endroit_marque():
    contenu = texte("site.yml")
    debut, fin = contenu.index("À ALIGNER AVEC web/README-construction.md"), contenu.index("fin des variables")
    for variable in ("BASE_PATH:", "BIGCALL_DEPOT:", "BIGCALL_REGISTRE:"):
        assert contenu.count(variable) == 1 and debut < contenu.index(variable) < fin


def test_le_site_lit_les_participants_ecrits_par_rejoindre():
    """`rejoindre` écrit `participants/` à la racine de la branche de données ; `site` les copie dans
    `resultats/participants/`, le dossier que `BIGCALL_REGISTRE` (relatif à `web/`) désigne."""
    rejoindre = json.dumps(charger(DOSSIER / "rejoindre.yml"))
    assert f"git add {adhesion.DOSSIER}" in rejoindre and '--donnees \\"$GITHUB_WORKSPACE/donnees\\"' in rejoindre
    construire = charger(DOSSIER / "site.yml")["jobs"]["construire"]
    registre = posixpath.normpath(posixpath.join("web", construire["env"]["BIGCALL_REGISTRE"]))
    run = etapes(construire)[index_de(etapes(construire), "controle participants")]["run"]
    assert "--branch registre" in run and '--donnees "$RUNNER_TEMP/donnees"' in run
    assert f'--cible "$GITHUB_WORKSPACE/{registre}"' in run
    assert index_de(etapes(construire), "controle participants") < index_de(etapes(construire), "npm run build")


def test_codeowners_garde_tout_sauf_les_soumissions():
    lignes = [l.split() for l in (RACINE / ".github" / "CODEOWNERS").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    motifs = {l[0]: l[1:] for l in lignes}
    assert motifs["*"] and motifs["/soumissions/"] == []
    for dossier in ("/moteur/", "/controle/", "/defis/", "/.github/", "/web/"):
        assert motifs[dossier], dossier
    assert all(proprietaires == ["@PROPRIETAIRE_A_REMPLACER"] for proprietaires in motifs.values() if proprietaires)


def test_filet_lit_comme_le_code():
    """La boucle du contrôle lit les conclusions de `filet.CONCLUSIONS`, au plus `filet.PAGES_MAX` pages
    de `filet.PAR_PAGE` exécutions par tranche (la limite de 1 000 résultats de l'API)."""
    run = json.dumps(charger(DOSSIER / "jugement.yml"))
    assert f"for conclusion in {' '.join(filet.CONCLUSIONS)}; do" in run
    assert f"seq 1 {filet.PAGES_MAX})" in run and f"per_page={filet.PAR_PAGE}&page=$page" in run
    assert filet.PAGES_MAX * filet.PAR_PAGE == filet.RESULTATS_MAX == 1000
