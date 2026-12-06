"""Échéance commune d'une vérification, tenue par chaque bac (macOS et conteneur) et par le rejeu.

Le bac borne chaque attente par min(délai du jour, délai du scénario, échéance) ; l'échéance passée, il
tue la règle et lève `TempsEpuise` (jamais `Rejet`, dont la raison dirait le jour ou le scénario).
"""

import selectors
import sys
import time
import types
from pathlib import Path

import pytest

from moteur import bac_dialogue, rejeu as module_rejeu
from moteur.bac import Rejet, TempsEpuise
from moteur.defi import charger
from moteur.rejeu import rejouer

RACINE = Path(__file__).resolve().parent.parent
JOUET = RACINE / "tests" / "defis" / "jouet"
TEMOIN_JOUET = JOUET / "temoin.py"
SUR_MACOS = pytest.mark.skipif(sys.platform != "darwin", reason="bac macOS : éprouvé sur macOS seulement")


def dormeuse(dossier: Path, somme: float) -> Path:
    chemin = dossier / "dort.py"
    chemin.write_text(f"import time\n\n\ndef decider(etat):\n    time.sleep({somme})\n    return 1\n",
                      encoding="utf-8")
    return chemin


def _classes():
    from moteur.bac_conteneur import BacConteneur
    from moteur.bac_macos import Bac
    return {"macos": Bac, "conteneur": BacConteneur}


BACS = [pytest.param("macos", marks=SUR_MACOS), pytest.param("conteneur", marks=pytest.mark.conteneur)]


@pytest.mark.parametrize("nom", BACS)
def test_echeance_coupe_la_reponse(tmp_path, nom):
    classe = _classes()[nom]
    with classe(dormeuse(tmp_path, 1.5), echeance=time.monotonic() + 3.0) as bac:
        processus = bac._processus
        debut = time.monotonic()
        bac._fin_scenario = min(bac._fin_scenario, debut + 0.6)  # l'échéance tombe avant le délai du jour
        bac._echeance = debut + 0.6
        with pytest.raises(TempsEpuise):
            bac.decider({"jour": 1})
        assert time.monotonic() - debut < 1.4
        assert processus.returncode is not None   # la règle est tuée tout de suite


@pytest.mark.parametrize("nom", BACS)
def test_echeance_bornee_par_le_lancement(tmp_path, nom):
    classe = _classes()[nom]
    echeance = time.monotonic() + 0.8
    with classe(dormeuse(tmp_path, 1.5), echeance=echeance) as bac:
        assert bac._fin_scenario <= echeance
        with pytest.raises(TempsEpuise):
            bac.decider({"jour": 1})
    assert time.monotonic() < echeance + 1.0


@pytest.mark.parametrize("nom", BACS)
def test_echeance_passee_refuse_la_question(tmp_path, nom):
    classe = _classes()[nom]
    with classe(TEMOIN_JOUET, echeance=time.monotonic() + 30) as bac:
        bac._echeance = time.monotonic() - 1
        with pytest.raises(TempsEpuise):
            bac.decider({"jour": 1})


@pytest.mark.parametrize("nom", BACS)
def test_sans_echeance_le_delai_du_jour_reste_un_rejet(tmp_path, nom):
    classe = _classes()[nom]
    with classe(dormeuse(tmp_path, 3.0)) as bac:
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1})
    assert info.value.raison == "délai dépassé : la règle a mis trop de temps à répondre"


@pytest.mark.parametrize("nom", BACS)
def test_echeance_lointaine_sans_effet(tmp_path, nom):
    classe = _classes()[nom]
    with classe(TEMOIN_JOUET, echeance=time.monotonic() + 600) as bac:
        assert bac.decider({"jour": 1}) == 2


def test_rejeu_ne_lance_plus_de_bac_apres_l_echeance(monkeypatch):
    lances = []

    class BacEspion:
        def __init__(self, *args, **options):
            lances.append(options)
            raise AssertionError("aucun bac ne doit être lancé")

    monkeypatch.setattr(module_rejeu, "Bac", BacEspion)
    defi = charger(JOUET)
    with pytest.raises(TempsEpuise):
        rejouer(defi, TEMOIN_JOUET, defi.scenarios.publics(), (), echeance=time.monotonic() - 0.01)
    assert lances == []


def test_rejeu_transmet_l_echeance_et_rien_sans_elle(monkeypatch):
    recus = []
    vrai = module_rejeu.Bac

    class BacEspion(vrai):
        def __init__(self, regle, **options):
            recus.append(options)
            super().__init__(regle, **options)

    monkeypatch.setattr(module_rejeu, "Bac", BacEspion)
    defi = charger(JOUET)
    suite = defi.scenarios.publics()[:1]
    echeance = time.monotonic() + 120
    assert rejouer(defi, TEMOIN_JOUET, suite, ()) == rejouer(defi, TEMOIN_JOUET, suite, (), echeance=echeance)
    assert recus == [{"interdits": ()}, {"interdits": (), "echeance": echeance}]


class _SelecteurPresse:
    """Comme `selectors.DefaultSelector`, mais une attente bornée rend la main tout de suite, sans rien :
    un `select` qui se réveille un peu avant l'heure."""

    def __init__(self):
        self._vrai = selectors.DefaultSelector()

    def register(self, *arguments):
        return self._vrai.register(*arguments)

    def select(self, timeout=None):
        return [] if timeout is not None and timeout > 0 else self._vrai.select(timeout)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._vrai.close()


def _presser(monkeypatch):
    monkeypatch.setattr(bac_dialogue, "selectors", types.SimpleNamespace(
        DefaultSelector=_SelecteurPresse, EVENT_READ=selectors.EVENT_READ, EVENT_WRITE=selectors.EVENT_WRITE))


@pytest.mark.parametrize("nom", BACS)
def test_reveil_precoce_sur_l_echeance_reste_temps_epuise(tmp_path, monkeypatch, nom):
    """L'attente bornée par l'échéance commune se réveille avant l'heure : `TempsEpuise`, jamais le
    `Rejet` « délai dépassé », qui ferait sortir le verdict détaillé par étage."""
    classe = _classes()[nom]
    with classe(dormeuse(tmp_path, 1.5), echeance=time.monotonic() + 1.0) as bac:
        _presser(monkeypatch)
        assert time.monotonic() < bac._echeance
        with pytest.raises(TempsEpuise):
            bac.decider({"jour": 1})


@pytest.mark.parametrize("nom", BACS)
def test_reveil_precoce_sur_le_delai_du_jour_reste_un_rejet(tmp_path, monkeypatch, nom):
    """Échéance lointaine : l'attente était bornée par le délai du jour, le réveil reste un `Rejet`."""
    classe = _classes()[nom]
    with classe(dormeuse(tmp_path, 1.5), echeance=time.monotonic() + 600) as bac:
        _presser(monkeypatch)
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1})
    assert info.value.raison.startswith("délai dépassé : la règle ")
