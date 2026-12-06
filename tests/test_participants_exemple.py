"""`tests/donnees/participants-energie.json` est un fichier `participants/<projet>.json` de la branche de
données, tel que l'écrit `controle.adhesion.adherer`. `web/tests/participants.test.mjs` vérifie que le site
le relit tel quel. Ce test vérifie qu'il est, octet pour octet, ce que le code produit aujourd'hui ; s'il
diverge, le régénérer avec les mêmes demandes."""

import json
from pathlib import Path

from controle import adhesion
from controle.rejoindre import LIBELLE_PROJET

RACINE = Path(__file__).resolve().parent.parent
EXEMPLE = RACINE / "tests" / "donnees" / "participants-energie.json"
PROJET = RACINE / "tests" / "donnees" / "rejoindre-projet.json"


def demande(login: str, numero: int) -> dict:
    corps = f"### {LIBELLE_PROJET}\n\nenergie\n"
    return {"issue": {"number": numero, "body": corps, "user": {"login": login}}}


def projets_de_depart(dossier: Path) -> Path:
    """Un dossier `projets/` avec le seul projet `energie`, porteur seul (celui de l'exemple partagé)."""
    projet = json.loads(PROJET.read_text(encoding="utf-8"))
    depart = {**projet, "participants": projet["participants"][:1]}
    (dossier / "energie").mkdir(parents=True)
    (dossier / "energie" / "projet.json").write_text(json.dumps(depart, ensure_ascii=False), encoding="utf-8")
    return dossier


def test_exemple_est_ce_que_produit_adherer(tmp_path):
    projets = projets_de_depart(tmp_path / "projets")
    donnees = tmp_path / "donnees"
    rendus = [
        adhesion.adherer(demande("Ada-Lovelace", 1), projets, donnees, "2026-12-05"),
        adhesion.adherer(demande("ADA-LOVELACE", 2), projets, donnees, "2026-12-06"),
        adhesion.adherer(demande("grace-hopper", 3), projets, donnees, "2026-12-07"),
    ]
    assert [r.ajout for r in rendus] == [True, False, True]
    produit = (donnees / adhesion.DOSSIER / "energie.json").read_bytes()
    assert produit == EXEMPLE.read_bytes()
