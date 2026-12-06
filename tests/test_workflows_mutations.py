"""Chaque invariant de `tests/invariants_workflows.py` éprouvé par une copie fautive d'un contrôle, écrite
dans `tmp_path` (les fichiers du dépôt ne sont jamais modifiés). Chaque copie doit faire tomber la faute
qu'elle vise, nommée : pas seulement « une faute est signalée »."""

import shutil

import pytest

from tests.invariants_workflows import SHA_DE_L_EVENEMENT, texte, toutes_les_fautes

pytestmark = pytest.mark.skipif(shutil.which("ruby") is None,
                                reason="ruby absent : invariants structurels non éprouvés")

PR_ET = "github.event.workflow_run.event == 'pull_request' &&\n      "

# nom : (fichier, texte remplacé, remplaçant, faute attendue — un fragment de son message)
MUTATIONS = {
    "graines_sans_condition_de_quota": ("jugement.yml", "        if: env.CIRCUIT == 'oui' && env.GRAINES == 'oui'\n        env:",
                                        "        if: env.CIRCUIT == 'oui'\n        env:", "graines sans condition"),
    "filet_sur_le_nom_seul": ("jugement.yml", 'gh api "repos/$DEPOT/actions/runs/$execution/artifacts?name=verdict&per_page=100"',
                              "true", "filet sur le nom seul"),
    "filet_sur_la_liste_des_pieces_du_depot": ("jugement.yml",
                                               "repos/$DEPOT/actions/workflows/jugement.yml/runs?event=workflow_run&status=$conclusion&created=$tranche",
                                               "repos/$DEPOT/actions/artifacts?name=verdict&created=$tranche",
                                               "filet ne part pas des exécutions du contrôle"),
    "auto_controle_retire": ("jugement.yml", "          python3 -m controle filet-soi", "          true",
                             "auto-contrôle du filet absent"),
    "filet_sur_le_depot_de_tete": ("jugement.yml", "ID_DEPOT: ${{ github.repository_id }}",
                                   "ID_DEPOT: ${{ github.event.workflow_run.head_repository.id }}",
                                   "filet : dépôt"),
    "image_tiree_pour_un_refus": ("jugement.yml", "      - name: Image du bac (empreinte lue dans moteur/bac_conteneur.py)\n        if: env.CIRCUIT == 'oui' && env.GRAINES == 'oui'",
                                  "      - name: Image du bac (empreinte lue dans moteur/bac_conteneur.py)\n        if: env.CIRCUIT == 'oui'",
                                  "image tirée sans graines"),
    # Le filet ignore les exécutions plus courtes que DUREE_JUGEMENT (F1) : sûr seulement si tout jugement
    # avec graines garde sa durée fixe.
    "jugement_avec_graines_sans_duree_fixe": ("jugement.yml", ' --budget "$BUDGET_JUGEMENT" --duree-min "$DUREE_JUGEMENT"',
                                              ' --budget "$BUDGET_JUGEMENT"', "ni à durée fixe"),
    "chemin_rapide_sans_controle_du_statut": ("jugement.yml", "            refus=oui\n", "", "chemin rapide sans contrôle"),
    "etape_entre_graines_et_jugement": ("jugement.yml", "      # Forme, quota ou doublon (GRAINES=non",
                                        "      - name: Intercalée\n        run: echo x\n\n      # Forme, quota ou doublon (GRAINES=non",
                                        "étape entre les graines et le jugement"),
    "graines_effacees_seulement_si_succes": ("jugement.yml", "        if: always()\n        run: rm -rf",
                                             "        run: rm -rf", "graines pas effacées"),
    "forme_en_ecriture_globale": ("forme.yml", "permissions:\n  contents: read\n  pull-requests: read\n",
                                  "permissions: write-all\n", "permissions du contrôle"),
    "jugement_sans_limite_aux_pull_requests": ("jugement.yml", PR_ET, "", "non limité aux pull requests"),
    "commit_juge_tire_de_juger": ("jugement.yml", f"SHA: {SHA_DE_L_EVENEMENT}\n      DEPOT_TETE",
                                  "SHA: ${{ needs.juger.outputs.verdict }}\n      DEPOT_TETE",
                                  "ne vient pas de l'événement"),
    "cache_dans_le_site": ("site.yml", 'node-version: "22"', 'node-version: "22"\n          cache: npm', "cache"),
    "expression_dans_run": ("rejoindre.yml", "run: |\n", 'run: |\n          echo "${{ github.event.issue.title }}"\n',
                            "expression dans run"),
    "checkout_de_la_pull_request": ("jugement.yml", "        with:\n          persist-credentials: false\n",
                                    "        with:\n          ref: refs/pull/1/head\n"
                                    "          persist-credentials: false\n", "checkout d'une autre référence"),
    "secret_dans_l_ecriture": ("jugement.yml", "      CONTROLE: ${{ github.run_id }}\n",
                               "      CONTROLE: ${{ github.run_id }}\n      X: ${{ secrets.GRAINES_ENERGIE }}\n",
                               "écriture avec environnement ou secret"),
    "pull_request_target": ("forme.yml", "  pull_request:\n", "  pull_request_target:\n", "pull_request_target"),
    "file_par_proprietaire_de_copie": ("jugement.yml", "  group: jugement\n  queue: max\n",
                                       "  group: jugement-${{ github.event.workflow_run.head_repository.owner.login }}\n",
                                       "file unique du circuit"),
    "groupe_sur_l_evenement": ("rejoindre.yml", "  group: rejoindre\n",
                               "  group: rejoindre-${{ github.event.issue.user.login }}\n", "groupe construit"),
    "file_propre_a_l_ecriture": ("jugement.yml", "    timeout-minutes: 20\n",
                                 "    timeout-minutes: 20\n    concurrency:\n      group: registre-ecriture\n",
                                 "file propre à une tâche"),
    "juger_avec_droit_d_ecrire": ("jugement.yml", "    environment: scenarios-caches\n    permissions: {}\n",
                                  "    environment: scenarios-caches\n    permissions:\n      contents: write\n",
                                  "permissions non vides"),
    "fusion_sans_relecture": ("jugement.yml", 'if [ "$FUSION" = "oui" ] && gh api', "if gh api",
                              "fusion sans relecture"),
    "verdict_joint_sans_validation": ("jugement.yml", "            python3 -m controle verdict-juge",
                                      "            true", "verdict joint sans validation"),
    "piece_jointe_expiree_trop_tot": ("jugement.yml", "retention-days: 7", "retention-days: 1", "rétention"),
    "filet_retire": ("jugement.yml", "          python3 -m controle en-attente", "          true", "filet absent"),
    "ecart_seulement_si_la_pull_request_change": ("jugement.yml",
                                                  "        if: env.CIRCUIT != 'oui' || env.FRAIS != 'oui'\n        run: python3 -m controle ecart",
                                                  "        if: env.CIRCUIT != 'oui'\n        run: python3 -m controle ecart",
                                                  "condition de l'écart"),
    "ecriture_normale_en_retard": ("jugement.yml", "        if: env.CIRCUIT == 'oui' && env.FRAIS == 'oui'\n        run: >-",
                                   "        if: env.CIRCUIT == 'oui'\n        run: >-", "condition de l'écriture normale"),
    "recu_conditionnel": ("jugement.yml", "      - name: Verdict reçu (un seul fichier, valide)\n        run:",
                          "      - name: Verdict reçu (un seul fichier, valide)\n        if: env.X == 'oui'\n        run:",
                          "recu ou rattacher conditionnel"),
    "garde_du_rattachement_retiree": ("jugement.yml", "        if: env.RATTACHE != 'oui'\n", "        if: false\n",
                                      "garde d'arrêt absente"),
    "garde_du_plan_retiree": ("jugement.yml", "        if: env.PLAN != 'oui'\n", "        if: false\n",
                              "garde d'arrêt absente"),
    "inscription_conditionnelle": ("jugement.yml", "      - name: Inscrire au registre (branche registre)\n        run:",
                                   "      - name: Inscrire au registre (branche registre)\n        if: env.FRAIS == 'oui'\n        run:",
                                   "inscription conditionnelle"),
    "piece_jointe_effacee_avant_l_inscription": ("jugement.yml", "      # L'essai établi à partir du commit",
                                                 "      - name: Effacer la pièce jointe\n"
                                                 "        run: gh api --method DELETE x\n\n"
                                                 "      # L'essai établi à partir du commit", "ordre des étapes"),
    "effacement_facultatif": ("jugement.yml", "      - name: Effacer la pièce jointe\n        run:",
                              "      - name: Effacer la pièce jointe\n        continue-on-error: true\n        run:",
                              "effacement de la pièce jointe facultatif"),
    "arbre_entier_de_la_branche": ("jugement.yml", 'gh api "repos/$DEPOT/git/trees/$racine"',
                                   'gh api "repos/$DEPOT/git/trees/$BRANCHE?recursive=1"', "arbre entier"),
}


@pytest.mark.parametrize("mutation", sorted(MUTATIONS))
def test_chaque_faute_connue_est_detectee_par_son_nom(tmp_path, mutation):
    nom, avant, apres, attendue = MUTATIONS[mutation]
    original = texte(nom)
    assert avant in original, f"ancre absente : {mutation}"
    copie = tmp_path / nom
    copie.write_text(original.replace(avant, apres, 1), encoding="utf-8")   # première occurrence
    fautes = toutes_les_fautes(nom, copie)
    assert any(attendue in faute for faute in fautes), (mutation, fautes)
