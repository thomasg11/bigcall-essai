"""Invariants des fichiers de contrôle GitHub, en fonctions `fautes_…` qui rendent la liste des fautes
trouvées (une phrase par faute, que les copies fautives de `tests/test_workflows_mutations.py` visent par son
nom). Les fichiers sont chargés en structure par Ruby (`ruby -ryaml -rjson`, lecture seule)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / ".github" / "workflows"
ENVIRONNEMENT = "scenarios-caches"
SHA_DE_L_EVENEMENT = "${{ github.event.workflow_run.head_sha }}"
FILET = ('controle filet-candidats', 'repos/$DEPOT/actions/runs/$execution/artifacts?name=verdict',
         '--pieces "$J/pieces"', '--id-depot "$ID_DEPOT"', '--courante "$COURANTE"')
DEPART_DU_FILET = "repos/$DEPOT/actions/workflows/jugement.yml/runs?event=workflow_run&status=$conclusion"
AUTO_CONTROLE = ('gh api "repos/$DEPOT/actions/runs/$COURANTE"', "python3 -m controle filet-soi")
RETENTION_VERDICT = 7   # jours : le temps qu'une personne relance une écriture en échec


# --- lecture ---------------------------------------------------------------------------------------

def charger(chemin: Path) -> dict:
    """Le fichier YAML en objets Python, par Ruby (YAML 1.1 : la clé `on` peut devenir `true`)."""
    script = "require 'yaml'; require 'json'; puts JSON.generate(YAML.safe_load(File.read(ARGV[0])))"
    sortie = subprocess.run(["ruby", "-e", script, str(chemin)], check=True, timeout=60, capture_output=True,
                            text=True).stdout
    objet = json.loads(sortie)
    assert type(objet) is dict
    if "true" in objet:
        objet["on"] = objet.pop("true")
    return objet


def texte(nom: str) -> str:
    return (DOSSIER / nom).read_text(encoding="utf-8")


def taches(d: dict) -> dict:
    return d.get("jobs") or {}


def etapes(tache: dict) -> list[dict]:
    return tache.get("steps") or []


def nom_ou_commande(etape: dict) -> str:
    return f"{etape.get('name', '')} {etape.get('uses', '')} {etape.get('run', '')}"


def index_de(liste: list[dict], fragment: str) -> int:
    for i, etape in enumerate(liste):
        if fragment in nom_ou_commande(etape):
            return i
    return -1


def ecrit(permissions: object) -> bool:
    if permissions in ("write-all",):
        return True
    return type(permissions) is dict and any(v == "write" for v in permissions.values())


DROITS_SUR_LE_DEPOT = ("contents", "pull-requests", "issues", "actions")


def ecrit_le_depot(permissions: object) -> bool:
    """Droit d'écrire dans le dépôt (code, registre, pull requests, demandes, contrôles). `pages` et
    `id-token` de la publication du site n'en sont pas."""
    if permissions == "write-all":
        return True
    return type(permissions) is dict and any(permissions.get(c) == "write" for c in DROITS_SUR_LE_DEPOT)


def tache_de_l_environnement(d: dict) -> tuple[str, dict] | None:
    for nom, tache in taches(d).items():
        environnement = tache.get("environment")
        nom_env = environnement.get("name") if type(environnement) is dict else environnement
        if nom_env == ENVIRONNEMENT:
            return nom, tache
    return None


# --- invariants ------------------------------------------------------------------------------------

def fautes_declencheurs(d: dict) -> list[str]:
    on = d.get("on")
    cles = set(on) if type(on) is dict else set(on if type(on) is list else [on])
    return ["déclencheur pull_request_target"] if "pull_request_target" in cles else []


def fautes_permissions(d: dict) -> list[str]:
    fautes = [] if type(d.get("permissions")) is dict else ["permissions du contrôle absentes ou globales"]
    for nom, tache in taches(d).items():
        if type(tache.get("permissions")) is not dict:
            fautes.append(f"{nom} : permissions absentes ou globales")
    return fautes


def fautes_forme(d: dict) -> list[str]:
    """Le contrôle de la pull request (code de l'inconnu) : lecture seule, aucun secret ni environnement."""
    fautes = ["forme : droit d'écriture"] if ecrit(d.get("permissions")) else []
    for nom, tache in taches(d).items():
        if ecrit(tache.get("permissions")) or "environment" in tache:
            fautes.append(f"{nom} : droit ou environnement")
    if "secrets." in json.dumps(d):
        fautes.append("forme : secret")
    return fautes


def fautes_run(d: dict) -> list[str]:
    fautes = []
    for nom, tache in taches(d).items():
        for etape in etapes(tache):
            run = etape.get("run") or ""
            if "${{" in run or "github.event" in run or "github.head_ref" in run:
                fautes.append(f"{nom} : expression dans run ({etape.get('name')})")
    return fautes


def fautes_cache(d: dict) -> list[str]:
    fautes = []
    for nom, tache in taches(d).items():
        for etape in etapes(tache):
            if str(etape.get("uses", "")).startswith("actions/cache") or "cache" in (etape.get("with") or {}):
                fautes.append(f"{nom} : cache ({etape.get('name')})")
    return fautes


def fautes_secrets_et_ecriture(d: dict) -> list[str]:
    """Secrets : seulement dans la tâche de l'environnement caché. Écriture : ni environnement ni secret
    (hors jeton du contrôle), aucune règle exécutée."""
    fautes, cachee = [], tache_de_l_environnement(d)
    for nom, tache in taches(d).items():
        a_secrets = "secrets." in json.dumps(tache)
        if a_secrets and (cachee is None or cachee[0] != nom):
            fautes.append(f"{nom} : secret hors de l'environnement caché")
        if ecrit_le_depot(tache.get("permissions")):
            commandes = " ".join(str(e.get("run", "")) for e in etapes(tache))
            if "environment" in tache or a_secrets:
                fautes.append(f"{nom} : écriture avec environnement ou secret")
            if "moteur verifier" in commandes or "docker" in commandes:
                fautes.append(f"{nom} : écriture et exécution d'une règle")
    return fautes


def fautes_juger(d: dict) -> list[str]:
    """La tâche aux graines : aucun droit, jamais le code de la pull request, graines après tous les refus
    et seulement hors quota et doublon, effacées quoi qu'il arrive."""
    trouvee = tache_de_l_environnement(d)
    if trouvee is None:
        return ["tâche de l'environnement caché introuvable"]
    nom, tache = trouvee
    fautes = [] if tache.get("permissions") == {} else [f"{nom} : permissions non vides"]
    si = str(tache.get("if", ""))
    if "github.event.workflow_run.event == 'pull_request'" not in si:
        fautes.append(f"{nom} : déclenchement non limité aux pull requests")
    liste = etapes(tache)
    for etape in liste:
        avec = etape.get("with") or {}
        if str(etape.get("uses", "")).startswith("actions/checkout"):
            if "ref" in avec or "repository" in avec or avec.get("persist-credentials") is not False:
                fautes.append(f"{nom} : checkout d'une autre référence ou avec jeton gardé")
    for interdit in ("refs/pull", "head.sha", "head_branch", "head_repository", "workflow_run.pull_requests"):
        if interdit in json.dumps(tache):
            fautes.append(f"{nom} : {interdit}")
    graines = index_de(liste, "controle graines")
    if graines < 0:
        return fautes + [f"{nom} : étape des graines introuvable"]
    etape_graines = liste[graines]
    if "env.GRAINES == 'oui'" not in str(etape_graines.get("if")) or "env.CIRCUIT == 'oui'" not in str(
            etape_graines.get("if")):
        fautes.append(f"{nom} : graines sans condition de quota, doublon ou circuit")
    secrets_ailleurs = [e for i, e in enumerate(liste) if i != graines and "secrets." in json.dumps(e)]
    if secrets_ailleurs or "secrets." in json.dumps(tache.get("env", {})):
        fautes.append(f"{nom} : secret hors de l'étape des graines")
    for refus in ("controle reperer", "controle soumission", "controle blob", "controle regle",
                  "controle racine"):
        if not 0 <= index_de(liste, refus) < graines:
            fautes.append(f"{nom} : {refus} pas avant les graines")
    effacer = index_de(liste, "Effacer les graines")
    if effacer < graines or liste[effacer].get("if") != "always()":
        fautes.append(f"{nom} : graines pas effacées quoi qu'il arrive")
    jugement = index_de(liste, "moteur verifier")
    joint = index_de(liste, "upload-artifact")
    if not graines < jugement < effacer < joint:
        fautes.append(f"{nom} : ordre graines, jugement, effacement, pièce jointe")
    run = str(liste[jugement].get("run", "")) if jugement >= 0 else ""
    if "--silence" not in run or '--budget "$BUDGET_JUGEMENT" --duree-min "$DUREE_JUGEMENT"' not in run:
        fautes.append(f"{nom} : jugement ni silencieux ni à durée fixe")
    if "controle verdict-juge" not in run:
        fautes.append(f"{nom} : verdict joint sans validation")
    if joint >= 0 and (liste[joint].get("with") or {}).get("retention-days") != RETENTION_VERDICT:
        fautes.append(f"{nom} : rétention de la pièce jointe")
    attente = index_de(liste, "controle en-attente")
    if not 0 <= attente < index_de(liste, "controle reperer") or "if" in liste[attente]:
        fautes.append(f"{nom} : filet absent (verdict antérieur non inscrit)")
    else:
        script = str(liste[attente].get("run"))
        if not all(f in script for f in FILET):
            fautes.append(f"{nom} : filet sur le nom seul (pièces non relues par exécution)")
        if DEPART_DU_FILET not in script or "actions/artifacts" in script:
            fautes.append(f"{nom} : filet ne part pas des exécutions du contrôle")
        if not all(f in script for f in AUTO_CONTROLE) or script.find(AUTO_CONTROLE[1]) > script.find(
                "controle filet-candidats"):
            fautes.append(f"{nom} : auto-contrôle du filet absent")
    if (tache.get("env") or {}).get("ID_DEPOT") != "${{ github.repository_id }}":
        fautes.append(f"{nom} : filet : dépôt qui ne vient pas du contexte")
    image = index_de(liste, "controle image")
    if image >= 0 and liste[image].get("if") != "env.CIRCUIT == 'oui' && env.GRAINES == 'oui'":
        fautes.append(f"{nom} : image tirée sans graines")
    if jugement != graines + 1:
        fautes.append(f"{nom} : étape entre les graines et le jugement")
    if 'refus=oui' not in run.split("\nelse\n", 1)[-1] or '--refus "$refus"' not in run:
        fautes.append(f"{nom} : chemin rapide sans contrôle du statut")
    return fautes


def tache_qui_ecrit(d: dict) -> tuple[str, dict] | None:
    ecrivantes = [(n, t) for n, t in taches(d).items() if ecrit_le_depot(t.get("permissions"))]
    return ecrivantes[0] if len(ecrivantes) == 1 else None


def fautes_ecrire(d: dict) -> list[str]:
    """La tâche qui écrit : commit jugé tiré de l'événement, rien d'autre de `juger` que le verdict ;
    ordre registre, effacement de la pièce jointe, relecture, fusion, commentaire."""
    trouvee = tache_qui_ecrit(d)
    if trouvee is None:
        return ["une seule tâche qui écrit attendue"]
    nom, tache = trouvee
    fautes = []
    if (tache.get("env") or {}).get("SHA") != SHA_DE_L_EVENEMENT:
        fautes.append(f"{nom} : commit jugé qui ne vient pas de l'événement")
    sans_si = {k: v for k, v in tache.items() if k != "if"}
    if "needs.juger.outputs" in json.dumps(sans_si):
        fautes.append(f"{nom} : valeur de juger utilisée hors de la condition de départ")
    liste = etapes(tache)
    ordre = ["actions/download-artifact", "controle recu", "controle rattacher", "controle reperer",
             "controle soumission", "controle ecriture", "controle ecart", "controle inscrire", "git push",
             "Effacer la pièce jointe", "controle avant-fusion", "pulls/$NUMERO/merge", "controle commentaire",
             "dispatches"]
    positions = [index_de(liste, e) for e in ordre]
    if min(positions) < 0 or positions != sorted(positions):
        fautes.append(f"{nom} : ordre des étapes")
    fusion = index_de(liste, "pulls/$NUMERO/merge")
    if fusion >= 0 and '[ "$FUSION" = "oui" ]' not in str(liste[fusion].get("run")):
        fautes.append(f"{nom} : fusion sans relecture de la pull request")
    if "git/trees/$BRANCHE" in json.dumps(tache) or "recursive" in json.dumps(tache):
        fautes.append(f"{nom} : arbre entier d'une branche")
    return fautes


def _garde(liste: list[dict], drapeau: str) -> int:
    """Indice de l'étape qui arrête le contrôle (exit 1) quand `env.<drapeau> != 'oui'`, ou -1."""
    for i, etape in enumerate(liste):
        if etape.get("if") == f"env.{drapeau} != 'oui'" and "exit 1" in str(etape.get("run")):
            return i
    return -1


def fautes_aucune_issue_non_comptee(d: dict) -> list[str]:
    """Après un jugement, l'essai est inscrit ou le contrôle s'arrête en erreur (pièce jointe gardée) :
    fraîcheur et écart n'empêchent que la fusion ; un verdict non rattaché arrête tout."""
    trouvee = tache_qui_ecrit(d)
    if trouvee is None:
        return ["une seule tâche qui écrit attendue"]
    liste, fautes = etapes(trouvee[1]), []
    recu, rattacher = index_de(liste, "controle recu"), index_de(liste, "controle rattacher")
    if recu < 0 or "if" in liste[recu] or rattacher < 0 or "if" in liste[rattacher]:
        fautes.append("recu ou rattacher conditionnel")
    garde_rattache, garde_plan = _garde(liste, "RATTACHE"), _garde(liste, "PLAN")
    inscrire, ecart = index_de(liste, "controle inscrire"), index_de(liste, "controle ecart")
    if not rattacher < garde_rattache < ecart < garde_plan < inscrire:
        fautes.append("garde d'arrêt absente avant l'inscription")
    if inscrire >= 0 and "if" in liste[inscrire]:
        fautes.append("inscription conditionnelle")
    if ecart >= 0 and liste[ecart].get("if") != "env.CIRCUIT != 'oui' || env.FRAIS != 'oui'":
        fautes.append("condition de l'écart")
    ecriture = index_de(liste, "controle ecriture")
    if ecriture >= 0 and liste[ecriture].get("if") != "env.CIRCUIT == 'oui' && env.FRAIS == 'oui'":
        fautes.append("condition de l'écriture normale")
    for i in (index_de(liste, "Effacer la pièce jointe"), index_de(liste, "Pièce jointe à effacer")):
        if i >= 0 and (liste[i].get("continue-on-error") or "if" in liste[i]):
            fautes.append("effacement de la pièce jointe facultatif")
    return fautes


def fautes_files_d_attente(d: dict) -> list[str]:
    """Une seule file pour tout le circuit (jugement puis écriture) ; aucune autre file dans les tâches."""
    fautes = []
    if d.get("concurrency") != {"group": "jugement", "queue": "max"}:
        fautes.append("file unique du circuit")
    if any("concurrency" in t for t in taches(d).values()):
        fautes.append("file propre à une tâche")
    return fautes


GROUPES_PERMIS = {"forme-${{ github.event.pull_request.number }}"}   # entier attribué par GitHub


def fautes_groupes(d: dict) -> list[str]:
    """Aucun nom de groupe construit à partir d'une valeur de l'événement (sauf le numéro de pull request)."""
    groupes = [d.get("concurrency")] + [t.get("concurrency") for t in taches(d).values()]
    noms = [g.get("group") if type(g) is dict else g for g in groupes if g]
    return [f"groupe construit sur l'événement : {n}" for n in noms if "${{" in str(n) and n not in GROUPES_PERMIS]


VERIFICATIONS = {
    "forme.yml": (fautes_declencheurs, fautes_permissions, fautes_forme, fautes_run, fautes_cache,
                  fautes_secrets_et_ecriture, fautes_groupes),
    "jugement.yml": (fautes_declencheurs, fautes_permissions, fautes_run, fautes_cache,
                     fautes_secrets_et_ecriture, fautes_juger, fautes_ecrire, fautes_files_d_attente,
                     fautes_aucune_issue_non_comptee, fautes_groupes),
    "rejoindre.yml": (fautes_declencheurs, fautes_permissions, fautes_run, fautes_cache,
                      fautes_secrets_et_ecriture, fautes_groupes),
    "site.yml": (fautes_declencheurs, fautes_permissions, fautes_run, fautes_cache, fautes_secrets_et_ecriture,
                 fautes_groupes),
}


def toutes_les_fautes(nom: str, chemin: Path) -> list[str]:
    d = charger(chemin)
    return [faute for verifier in VERIFICATIONS[nom] for faute in verifier(d)]


