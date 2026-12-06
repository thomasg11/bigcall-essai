"""Identifiants réels de GitHub : une exécution a aujourd'hui 11 chiffres (`github.run_id`), un dépôt 10
(`github.repository_id`), une pièce jointe 10 à 11. Constaté sur une vraie machine : `filet-soi --courante
47643897082` refusé (« numéro de pull request invalide ») arrêtait tout jugement. Le numéro de pull request
garde son type, plus étroit."""

import json

import pytest

from controle import api, filet
from controle.__main__ import analyser_arguments, main
from tests.test_controle_filet import execution, page, piece, pieces

DEPOT = "labo/essai"
ID_DEPOT, COURANTE = 1485690152, 47643897082          # valeurs lues sur la machine de GitHub
ANTERIEURE, PIECE = 47512345678, 12345678901            # exécution et pièce jointe à 11 chiffres
INT64_MAX = 2 ** 63 - 1


def _ecrire(chemin, objet):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(objet if isinstance(objet, str) else json.dumps(objet), encoding="utf-8")


def _execution(id_execution, conclusion="failure"):
    return {**execution(id_execution, conclusion), "head_repository": {"id": ID_DEPOT}}


def _options(tmp_path, par_conclusion, relues):
    for conclusion in filet.CONCLUSIONS:
        _ecrire(tmp_path / "executions" / conclusion / "tranches.txt", "2026-11-27..*\n")
        _ecrire(tmp_path / "executions" / conclusion / "1" / "1.json", par_conclusion.get(conclusion, page()))
    (tmp_path / "pieces").mkdir()
    for id_execution, objet in relues.items():
        _ecrire(tmp_path / "pieces" / f"{id_execution}.json", objet)
    return ["--executions", str(tmp_path / "executions"), "--id-depot", str(ID_DEPOT), "--depot", DEPOT,
            "--courante", str(COURANTE)]


# --- ligne de commande du filet ------------------------------------------------------------------------

def test_filet_soi_avec_les_identifiants_reels(tmp_path, capsys):
    _ecrire(tmp_path / "c.json", _execution(COURANTE))
    assert main(["filet-soi", "--execution", str(tmp_path / "c.json"), "--courante", str(COURANTE),
                 "--id-depot", str(ID_DEPOT), "--depot", DEPOT]) == 0
    assert capsys.readouterr().err == ""


def test_filet_candidats_et_en_attente_avec_les_identifiants_reels(tmp_path, capsys):
    lu = {"cancelled": page(_execution(ANTERIEURE, "cancelled"), _execution(COURANTE, "cancelled"))}
    options = _options(tmp_path, lu, {ANTERIEURE: pieces(piece(PIECE))})
    assert main(["filet-candidats", *options]) == 0
    assert capsys.readouterr().out.split() == [str(ANTERIEURE)]
    assert main(["en-attente", *options, "--pieces", str(tmp_path / "pieces")]) == 2
    erreur = capsys.readouterr().err
    assert f"exécution {ANTERIEURE}" in erreur and f"pièce jointe {PIECE}" in erreur


def test_en_attente_sans_verdict_avec_les_identifiants_reels(tmp_path):
    options = _options(tmp_path, {"failure": page(_execution(ANTERIEURE))},
                       {ANTERIEURE: pieces(piece(PIECE, expiree=True))})
    assert main(["en-attente", *options, "--pieces", str(tmp_path / "pieces")]) == 0


@pytest.mark.parametrize("valeur", ["1", "1485690152", "47643897082", "9" * 18, str(INT64_MAX)])
def test_identifiant_jusqu_aux_entiers_64_bits(valeur):
    a = analyser_arguments(["filet-soi", "--execution", "c.json", "--courante", valeur, "--id-depot", valeur,
                            "--depot", DEPOT])
    assert a.courante == a.id_depot == int(valeur)


@pytest.mark.parametrize("option", ["--courante", "--id-depot"])
@pytest.mark.parametrize("valeur", ["0", "00", "047643897082", "+47643897082", "-1", " 47643897082",
                                    "47643897082 ", "4764 3897082", "1e10", "٤٧", "", str(INT64_MAX + 1),
                                    "1" * 20, "47643897082; id"])
def test_identifiant_mal_forme_refuse(tmp_path, capsys, option, valeur):
    arguments = {"--courante": str(COURANTE), "--id-depot": str(ID_DEPOT), option: valeur}
    with pytest.raises(SystemExit) as sortie:
        main(["filet-soi", "--execution", str(tmp_path / "c.json"), "--depot", DEPOT,
              *(x for paire in arguments.items() for x in paire)])
    assert sortie.value.code == 2
    erreur = capsys.readouterr().err
    assert "identifiant GitHub invalide" in erreur and "pull request" not in erreur


@pytest.mark.parametrize("commande", ["filet-candidats", "en-attente"])
def test_identifiant_mal_forme_refuse_partout(tmp_path, capsys, commande):
    options = _options(tmp_path, {}, {})
    options[options.index("--courante") + 1] = "0"
    with pytest.raises(SystemExit):
        main([commande, *options, "--pieces", str(tmp_path / "pieces")])
    assert "identifiant GitHub invalide" in capsys.readouterr().err


def test_le_numero_de_pull_request_garde_son_type(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["avant-fusion", "--pr", "x", "--numero", "1234567890", "--sha", "0" * 40, "--depot", DEPOT,
              "--branche", "main", "--sorties", str(tmp_path / "e")])
    assert "numéro de pull request invalide" in capsys.readouterr().err


# --- fonctions pures qui lisent l'API --------------------------------------------------------------------

def test_tri_du_filet_avec_les_identifiants_reels():
    filet.exiger_courante(_execution(COURANTE), COURANTE, ID_DEPOT, DEPOT)
    lu = {c: [[page()]] for c in filet.CONCLUSIONS}
    lu["failure"] = [[page(_execution(ANTERIEURE), _execution(INT64_MAX), _execution(COURANTE))]]
    assert filet.candidats(lu, ID_DEPOT, DEPOT, COURANTE) == [ANTERIEURE, INT64_MAX]
    assert filet.bloquants([ANTERIEURE], {ANTERIEURE: pieces(piece(PIECE))}) == [(ANTERIEURE, PIECE)]


def test_piece_jointe_a_onze_chiffres(tmp_path):
    liste = {"total_count": 1, "artifacts": [{"id": PIECE, "name": "verdict"}]}
    assert api.artefact(liste, "verdict") == PIECE
    _ecrire(tmp_path / "l.json", liste)
    assert main(["artefact", "--liste", str(tmp_path / "l.json"), "--nom", "verdict",
                 "--sorties", str(tmp_path / "e")]) == 0
    assert (tmp_path / "e").read_text(encoding="utf-8").strip() == f"ARTEFACT={PIECE}"
