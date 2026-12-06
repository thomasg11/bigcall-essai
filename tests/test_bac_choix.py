"""Choix du bac selon la plateforme : `sandbox-exec` sur macOS, conteneur sous Linux, rien ailleurs.

`moteur.bac` n'expose que l'interface commune ; jamais d'exécution sans isolation.
"""

import sys
from pathlib import Path

import pytest

from moteur import bac as module_bac

RACINE = Path(__file__).resolve().parent.parent
TEMOIN_JOUET = RACINE / "tests" / "defis" / "jouet" / "temoin.py"
macos = pytest.mark.skipif(sys.platform != "darwin", reason="bac macOS seulement")


@macos
def test_sur_macos_bac_est_celui_de_bac_macos():
    from moteur import bac_macos
    assert module_bac.Bac is bac_macos.Bac
    assert module_bac.MOTEUR_D_ISOLATION == "sandbox-exec"


@macos
def test_rejet_est_le_meme_partout():
    from moteur import bac_macos
    from moteur.bac import Bac, Rejet
    assert Bac is bac_macos.Bac and Rejet is bac_macos.Rejet


@macos
def test_constantes_reexportees():
    from moteur import bac_macos
    for nom in ("DELAI_PAR_JOUR", "DELAI_PAR_SCENARIO", "CPU_MAX", "MEMOIRE_MAX", "FICHIERS_MAX",
                "REPONSE_MAX"):
        assert getattr(module_bac, nom) == getattr(bac_macos, nom)
    assert (module_bac.DELAI_PAR_JOUR, module_bac.DELAI_PAR_SCENARIO) == (2.0, 60.0)


def test_interface_commune_seulement():
    for nom in ("profil", "PROFIL", "SANDBOX_EXEC", "EXTENSIONS_PERMISES", "_verifier_profil"):
        assert not hasattr(module_bac, nom), nom


def test_moteur_d_isolation_par_plateforme():
    assert module_bac.moteur_d_isolation("darwin") == "sandbox-exec"
    assert module_bac.moteur_d_isolation("linux") == "conteneur"
    assert module_bac.moteur_d_isolation("win32") == "aucun"


def test_autre_plateforme_refuse_d_entrer(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    bac = module_bac.Bac(TEMOIN_JOUET)
    with pytest.raises(RuntimeError, match="isolation"):
        with bac:
            pytest.fail("aucune règle ne doit tourner sans isolation")


def test_linux_sans_bac_conteneur_erreur_claire(monkeypatch):
    monkeypatch.setitem(sys.modules, "moteur.bac_conteneur", None)  # import impossible
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(RuntimeError, match="conteneur"):
        module_bac.Bac
