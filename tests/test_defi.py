import json
import shutil
from pathlib import Path

import pytest

from moteur.defi import ErreurDeDefi, charger

JOUET = Path(__file__).parent / "defis" / "jouet"


def copie_du_jouet(tmp_path):
    cible = tmp_path / "jouet"
    shutil.copytree(JOUET, cible)
    return cible


def reecrire_charte(dossier, modifier):
    chemin = dossier / "charte.json"
    charte = json.loads(chemin.read_text(encoding="utf-8"))
    chemin.write_text(json.dumps(modifier(charte)), encoding="utf-8")


def test_charge_le_defi_jouet():
    d = charger(JOUET)
    assert d.nom == "jouet" and d.sim.ZONES == ("Z",) and d.charte["objectif"]["mesure"] == "perte"
    assert d.charte["ouvert"] is True and d.charte["signee_par"] == "essai"
    assert d.charte["garde_fous"] == [{"nom": "casse", "mesure": "casse", "portee": "zone"}]
    assert d.temoin == JOUET / "temoin.py" and d.temoin.is_file()
    assert len(d.scenarios.publics()) == 2


def test_le_jouet_mesure_perte_cout_casse_et_cache_le_piege():
    sim = charger(JOUET).sim
    etat = sim.initial({"nom": "t", "pieges": [None, 4, 1]})
    for action in (3, 4, 0):
        assert sim.observer(etat) == {"jour": len(etat["actions"]) + 1}
        etat = sim.avancer(etat, action)
    assert sim.termine(etat)
    assert sim.mesures(etat) == {"perte": {"Z": 8}, "cout": {"Z": 7}, "casse": {"Z": 1}}
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(sim.initial({"nom": "t", "pieges": [None] * 3}), 6)


def test_refuse_une_charte_qui_nomme_une_mesure_inconnue(tmp_path):
    copie = copie_du_jouet(tmp_path)
    reecrire_charte(copie, lambda c: {**c, "garde_fous": [{**c["garde_fous"][0], "mesure": "inexistante"}]})
    with pytest.raises(ErreurDeDefi, match="inexistante"):
        charger(copie)


def test_refuse_un_simulateur_incomplet(tmp_path):
    copie = copie_du_jouet(tmp_path)
    source = (copie / "simulateur.py").read_text(encoding="utf-8")
    (copie / "simulateur.py").write_text(source.replace("def mesures(", "def autre_chose("), encoding="utf-8")
    with pytest.raises(ErreurDeDefi, match="mesures"):
        charger(copie)


def test_refuse_une_portee_inconnue(tmp_path):
    copie = copie_du_jouet(tmp_path)
    reecrire_charte(copie, lambda c: {**c, "garde_fous": [{**c["garde_fous"][0], "portee": "partout"}]})
    with pytest.raises(ErreurDeDefi, match="portee"):
        charger(copie)


def test_refuse_une_zone_d_objectif_inconnue(tmp_path):
    copie = copie_du_jouet(tmp_path)
    reecrire_charte(copie, lambda c: {**c, "objectif": {**c["objectif"], "zone": "Q"}})
    with pytest.raises(ErreurDeDefi, match="zone"):
        charger(copie)


def test_refuse_un_defi_sans_charte(tmp_path):
    copie = copie_du_jouet(tmp_path)
    (copie / "charte.json").unlink()
    with pytest.raises(ErreurDeDefi, match="charte.json"):
        charger(copie)


def test_refuse_une_charte_qui_n_est_pas_du_json(tmp_path):
    copie = copie_du_jouet(tmp_path)
    (copie / "charte.json").write_text("{ pas du json", encoding="utf-8")
    with pytest.raises(ErreurDeDefi, match="JSON"):
        charger(copie)
