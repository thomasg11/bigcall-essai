"""Le filet part des exécutions du contrôle de jugement lui-même (jamais de la liste des pièces jointes du
dépôt) ; seule une pièce `verdict` non expirée d'une exécution du circuit arrête le circuit ; l'exécution
courante doit passer elle-même le tri (auto-contrôle)."""

import json
from datetime import date

import pytest

from controle import filet
from controle.__main__ import main

DEPOT, ID_DEPOT, ID_COPIE, COURANTE = "labo/essai", 1000, 2000, 99
AUJOURD_HUI = date(2026, 12, 5)


def execution(id_execution, conclusion="failure", path=filet.CONTROLE, event="workflow_run", depot=DEPOT,
              tete=ID_DEPOT):
    return {"id": id_execution, "path": path, "event": event, "conclusion": conclusion, "status": "completed",
            "repository": {"full_name": depot}, "head_repository": {"id": tete}}


def page(*executions, total=None):
    return {"total_count": len(executions) if total is None else total, "workflow_runs": list(executions)}


def pieces(*liste):
    return {"total_count": len(liste), "artifacts": list(liste)}


def piece(id_piece, nom="verdict", expiree=False):
    return {"id": id_piece, "name": nom, "expired": expiree}


def lectures(**par_conclusion):
    return {c: [[par_conclusion.get(c, page())]] for c in filet.CONCLUSIONS}


# --- auto-contrôle --------------------------------------------------------------------------------------

def test_l_execution_courante_doit_passer_le_tri():
    filet.exiger_courante(execution(COURANTE), COURANTE, ID_DEPOT, DEPOT)


@pytest.mark.parametrize("relue", [
    execution(COURANTE, tete=ID_COPIE),                 # GitHub rendrait la copie comme tête
    execution(COURANTE, path=".github/workflows/jugement.yml@refs/heads/main"),
    execution(COURANTE, event="pull_request"),
    execution(COURANTE, depot="autre/depot"),
    execution(12),                                      # une autre exécution
    {"id": COURANTE},
])
def test_auto_controle_bruyant(relue):
    with pytest.raises(filet.FiletIllisible):
        filet.exiger_courante(relue, COURANTE, ID_DEPOT, DEPOT)


# --- candidats ------------------------------------------------------------------------------------------

def test_seules_les_executions_du_circuit_sont_retenues():
    lu = lectures(failure=page(execution(15), execution(16, event="pull_request"),
                               execution(17, path=".github/workflows/forme.yml"), execution(COURANTE)),
                  cancelled=page(execution(18, "cancelled"), execution(19, "cancelled", tete=ID_COPIE)),
                  timed_out=page(execution(20, "timed_out", depot="autre/depot")))
    assert filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE) == [15, 18]


def test_les_trois_conclusions_sont_exigees():
    lu = lectures()
    del lu["cancelled"]
    with pytest.raises(filet.FiletIllisible):
        filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE)


def test_conclusion_inattendue_dans_une_liste():
    with pytest.raises(filet.FiletIllisible):
        filet.candidats(lectures(failure=page(execution(15, "success"))), ID_DEPOT, DEPOT, COURANTE)


def test_tranches_jour_par_jour_au_dela_de_la_limite_de_l_api():
    assert filet.tranches(page(total=1000), AUJOURD_HUI) == ["2026-11-27..*"]
    jours = filet.tranches(page(total=1001), AUJOURD_HUI)
    assert jours[0] == "2026-11-27..2026-11-27" and jours[-1] == "2026-12-05..2026-12-05" and len(jours) == 9


def test_lecture_complete_ou_arret():
    pleine = page(*(execution(i) for i in range(1, 101)), total=250)
    reste = page(*(execution(i) for i in range(101, 151)), total=250)
    lu = {c: [[page()]] for c in filet.CONCLUSIONS}
    lu["failure"] = [[pleine, pleine, reste]]
    assert len(filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE)) == 149     # la courante (99) exclue
    lu["failure"] = [[pleine, pleine]]                              # page manquante
    with pytest.raises(filet.FiletIllisible):
        filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE)
    lu["failure"] = [[page(total=1001)]]                            # un jour au-delà de la limite
    with pytest.raises(filet.FiletIllisible):
        filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE)


@pytest.mark.parametrize("mauvaise", [{}, {"workflow_runs": []}, {"total_count": 0, "workflow_runs": {}},
                                      {"total_count": 0, "workflow_runs": [execution(1)] * 101},
                                      page(dict(execution(15), head_repository=None))])
def test_reponse_de_forme_inattendue(mauvaise):
    with pytest.raises(filet.FiletIllisible):
        filet.candidats(lectures(failure=mauvaise), ID_DEPOT, DEPOT, COURANTE)


# --- pièces ---------------------------------------------------------------------------------------------

def test_seule_une_piece_verdict_non_expiree_bloque():
    relues = {15: pieces(piece(1, expiree=True), piece(2, "bilan-public")), 18: pieces(piece(3))}
    assert filet.bloquants([15, 18], relues) == [(18, 3)]
    assert filet.bloquants([], {}) == []
    with pytest.raises(filet.FiletIllisible):
        filet.bloquants([15], {})                                   # non relue
    with pytest.raises(filet.FiletIllisible):
        filet.bloquants([15], {15: {"artifacts": [{"name": "verdict"}]}})


# --- en ligne de commande -------------------------------------------------------------------------------

def _ecrire(chemin, objet):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(objet if isinstance(objet, str) else json.dumps(objet), encoding="utf-8")


def _dossiers(tmp_path, par_conclusion, relues):
    for conclusion in filet.CONCLUSIONS:
        _ecrire(tmp_path / "executions" / conclusion / "tranches.txt", "2026-11-27..*\n")
        _ecrire(tmp_path / "executions" / conclusion / "1" / "1.json", par_conclusion.get(conclusion, page()))
    (tmp_path / "pieces").mkdir()
    for id_execution, objet in relues.items():
        _ecrire(tmp_path / "pieces" / f"{id_execution}.json", objet)
    return ["--executions", str(tmp_path / "executions"), "--id-depot", str(ID_DEPOT), "--depot", DEPOT,
            "--courante", str(COURANTE)]


def test_ligne_de_commande_dit_quelle_execution_bloque(tmp_path, capsys):
    options = _dossiers(tmp_path, {"cancelled": page(execution(18, "cancelled"))}, {18: pieces(piece(3))})
    assert main(["filet-candidats", *options]) == 0 and capsys.readouterr().out.split() == ["18"]
    assert main(["en-attente", *options, "--pieces", str(tmp_path / "pieces")]) == 2
    erreur = capsys.readouterr().err
    assert "exécution 18" in erreur and "pièce jointe 3" in erreur and "Re-run failed jobs" in erreur


def test_ligne_de_commande_sans_verdict_en_attente(tmp_path):
    options = _dossiers(tmp_path, {"failure": page(execution(15))}, {15: pieces(piece(1, expiree=True))})
    assert main(["en-attente", *options, "--pieces", str(tmp_path / "pieces")]) == 0


def test_ligne_de_commande_pieces_non_relues(tmp_path):
    options = _dossiers(tmp_path, {"failure": page(execution(15))}, {})
    assert main(["en-attente", *options, "--pieces", str(tmp_path / "pieces")]) == 2


def test_ligne_de_commande_auto_controle(tmp_path, capsys):
    _ecrire(tmp_path / "c.json", execution(COURANTE))
    base = ["filet-soi", "--execution", str(tmp_path / "c.json"), "--courante", str(COURANTE), "--depot", DEPOT]
    assert main([*base, "--id-depot", str(ID_DEPOT)]) == 0
    assert main([*base, "--id-depot", str(ID_COPIE)]) == 2
    assert "ne reconnaît pas ses propres exécutions" in capsys.readouterr().err


def test_ligne_de_commande_tranches_et_pages(tmp_path, capsys):
    _ecrire(tmp_path / "s.json", page(total=5000))
    assert main(["filet-tranches", "--sonde", str(tmp_path / "s.json")]) == 0
    assert len(capsys.readouterr().out.split()) == filet.JOURS + 1
    _ecrire(tmp_path / "p.json", page(*(execution(i) for i in range(1, 101))))
    assert main(["filet-page", "--page", str(tmp_path / "p.json")]) == 0
    _ecrire(tmp_path / "p.json", page())
    assert main(["filet-page", "--page", str(tmp_path / "p.json")]) == 1
    _ecrire(tmp_path / "executions" / "failure" / "tranches.txt", "$(rm -rf /)\n")
    assert main(["filet-candidats", "--executions", str(tmp_path / "executions"), "--id-depot", "1",
                 "--depot", DEPOT, "--courante", "2"]) == 2


# --- exécutions trop courtes pour avoir lu les graines (F1) -----------------------------------------------

def datee(id_execution, secondes, conclusion="cancelled", tentative=1, debut="2026-12-04T10:00:00Z"):
    """Exécution du circuit dont la dernière mise à jour vient `secondes` après le début."""
    from datetime import datetime, timedelta
    fin = datetime.fromisoformat(debut) + timedelta(seconds=secondes)
    return {**execution(id_execution, conclusion), "run_attempt": tentative, "run_started_at": debut,
            "updated_at": fin.isoformat().replace("+00:00", "Z")}


def test_execution_trop_courte_pour_les_graines_n_est_pas_relue():
    """Une exécution annulée en file ou un refus rapide dure bien moins que `DUREE_JUGEMENT` : elle n'a pas
    pu lire les graines, sa pièce éventuelle ne dit rien de caché ; aucun appel n'est dépensé pour elle."""
    from controle.duree import DUREE_JUGEMENT
    lu = lectures(cancelled=page(datee(30, 5), datee(31, DUREE_JUGEMENT - 1), datee(32, DUREE_JUGEMENT),
                                 datee(33, DUREE_JUGEMENT + 600)),
                  failure=page(datee(34, 90, "failure"), datee(35, 1600, "failure")))
    assert filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE) == [32, 33, 35]


@pytest.mark.parametrize("champs", [
    {"run_attempt": 2},                                  # relance : les horodatages sont ceux de la relance
    {"run_attempt": 0}, {"run_attempt": "1"}, {"run_attempt": True}, {"run_attempt": None},
    {"run_started_at": None}, {"run_started_at": "hier"}, {"updated_at": 12},
    {"updated_at": "2026-12-04T09:00:00Z"},              # fin avant le début
    {"run_started_at": "2026-12-04T10:00:00"},           # sans fuseau
])
def test_duree_non_etablie_l_execution_est_relue(champs):
    """Fermé par défaut : une exécution dont la durée ne peut pas être établie est relue, jamais ignorée."""
    courte = {**datee(40, 5), **champs}
    sans = {k: v for k, v in courte.items() if v is not None}
    lu = lectures(cancelled=page(sans))
    assert filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE) == [40]


def test_relance_apres_un_long_jugement_reste_relue():
    """« Re-run failed jobs » sur une exécution dont `juger` a lu les graines : seule `ecrire` repart ; la
    tentative 2, courte, peut encore échouer avec la pièce de la tentative 1. Elle est relue."""
    assert filet.candidats(lectures(failure=page(datee(41, 60, "failure", tentative=2))),
                           ID_DEPOT, DEPOT, COURANTE) == [41]


def test_execution_sans_horodatages_est_relue():
    assert filet.candidats(lectures(cancelled=page(execution(42, "cancelled"))), ID_DEPOT, DEPOT, COURANTE) == [42]
