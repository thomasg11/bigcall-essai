"""Bac en conteneur : même protocole que le bac macOS, conteneur toujours tué et supprimé.

Ces tests appellent `BacConteneur` directement, sur macOS comme sous Linux (c'est le client `docker`
qui parle au serveur Linux), sans le contrôle de forme : le bac doit tenir seul. Les règles hostiles
propres à Linux sont éprouvées dans `tests/test_bac_conteneur_hostiles.py`.
"""

import sys
import time
from pathlib import Path

import pytest

from moteur import bac_conteneur
from moteur.bac import DELAI_PAR_JOUR, MOTEUR_D_ISOLATION, Rejet
from moteur.bac_conteneur import IMAGE, BacConteneur
from moteur.defi import charger
from tests.aides_conteneur import (HOSTILES, RACINE, TEMOIN_JOUET, action_de, conteneurs_du_bac,
                                   existe, rejet_de)

pytestmark = pytest.mark.conteneur
ENERGIE = RACINE / "defis" / "energie"
ANTICIPE = RACINE / "tests" / "regles" / "energie_anticipe.py"
ETAT = {"jour": 1, "niveau": 4242, "secret": "graine-cachee-7731"}


@pytest.fixture(autouse=True)
def aucun_conteneur_restant():
    """Avant et après chaque test, `docker ps -a` ne montre aucun conteneur du bac."""
    assert conteneurs_du_bac() == []
    yield
    assert conteneurs_du_bac() == []


def test_image_epinglee_par_empreinte():
    assert IMAGE.startswith("python@sha256:") and len(IMAGE) == len("python@sha256:") + 64


def test_aiguillage_linux():
    if sys.platform == "linux":
        from moteur.bac import Bac
        assert Bac is BacConteneur and MOTEUR_D_ISOLATION == "conteneur"


def test_regle_normale():
    with BacConteneur(TEMOIN_JOUET) as bac:
        nom = bac.nom
        assert existe(nom)
        assert bac.decider({"jour": 1}) == 2
    assert not existe(nom)


def test_aucun_fichier_cree_sur_l_hote(tmp_path, monkeypatch):
    """Rien n'est monté ni copié : le bac ne crée aucun fichier, ni dans le dossier courant ni dans
    un dossier temporaire de l'hôte (ouvrier et règle passent par l'entrée du conteneur)."""
    monkeypatch.chdir(tmp_path)
    assert "tempfile" not in vars(bac_conteneur)
    with BacConteneur(HOSTILES / "ecriture.py") as bac:
        assert bac.decider({"chemin": "trace"}) == 2  # écrit dans /bac, dans le conteneur
    assert list(tmp_path.iterdir()) == []


def test_memoire_entre_les_jours_et_conteneur_neuf():
    with BacConteneur(HOSTILES / "compteur.py") as bac:
        premier = bac.nom
        assert [bac.decider({"jour": j}) for j in (1, 2, 3)] == [1, 2, 3]
    with BacConteneur(HOSTILES / "compteur.py") as bac:
        assert bac.nom != premier
        assert bac.decider({"jour": 1}) == 1


def _actions(bac_classe, regle: Path, sim, scenario: dict) -> list:
    actions, etat = [], sim.initial(scenario)
    with bac_classe(regle) as bac:
        while not sim.termine(etat):
            actions.append(bac.decider(sim.observer(etat)))
            etat = sim.avancer(etat, actions[-1])
    return actions


def test_meme_actions_que_la_regle_directe_et_le_bac_macos():
    """Règle honnête, scénario public d'Énergie : mêmes actions qu'en direct (et que sous macOS)."""
    defi = charger(ENERGIE)
    scenario = defi.scenarios.publics()[0]
    en_conteneur = _actions(BacConteneur, ANTICIPE, defi.sim, scenario)
    assert len(en_conteneur) >= 30
    from tests.aides import _charger_regle
    regle = _charger_regle(ANTICIPE)
    etat, directes = defi.sim.initial(scenario), []
    while not defi.sim.termine(etat):
        directes.append(regle.decider(defi.sim.observer(etat)))
        etat = defi.sim.avancer(etat, directes[-1])
    assert en_conteneur == directes
    if sys.platform == "darwin":
        from moteur.bac_macos import Bac as BacMacos
        assert _actions(BacMacos, ANTICIPE, defi.sim, scenario) == en_conteneur


def test_exception_rejetee_sans_message():
    rejet = rejet_de(HOSTILES / "exception.py", ETAT)
    assert rejet.raison == "la règle a échoué : ValueError"
    for valeur in ("4242", "graine-cachee-7731", "jour", "niveau", "secret"):
        assert valeur not in rejet.raison


def test_sortie_standard_et_erreur_ignorees():
    with BacConteneur(HOSTILES / "bavarde.py") as bac:
        assert [bac.decider({"jour": j}) for j in (1, 2)] == [2, 2]


def test_sortie_enorme_ignoree_dans_les_delais():
    debut = time.monotonic()
    assert action_de(HOSTILES / "sortie_enorme.py", {"jour": 1}) == 2
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 2


def test_canal_enorme_reponse_trop_longue():
    assert rejet_de(HOSTILES / "canal_enorme.py", {"jour": 1}).raison == "réponse trop longue"


def test_boucle_infinie_tuee():
    debut = time.monotonic()
    rejet = rejet_de(HOSTILES / "boucle.py", {"jour": 1})
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 2
    assert rejet.raison == "délai dépassé : la règle a mis trop de temps à répondre"


def test_delai_du_scenario(monkeypatch):
    monkeypatch.setattr(bac_conteneur, "DELAI_PAR_SCENARIO", 0.5)
    debut = time.monotonic()
    rejet = rejet_de(HOSTILES / "boucle.py", {"jour": 1})
    assert time.monotonic() - debut < 2.5
    assert "délai" in rejet.raison


def test_demarrage_non_compte_dans_le_delai(monkeypatch):
    """Le délai du scénario part du conteneur prêt, pas du lancement de `docker run`."""
    monkeypatch.setattr(bac_conteneur, "DELAI_PAR_SCENARIO", 1.0)
    vrai_attendre = bac_conteneur.BacConteneur._attendre_pret

    def attendre_lentement(self, fin):
        time.sleep(1.5)
        return vrai_attendre(self, fin)

    monkeypatch.setattr(bac_conteneur.BacConteneur, "_attendre_pret", attendre_lentement)
    assert action_de(TEMOIN_JOUET, {"jour": 1}) == 2


def test_reponse_avant_la_question():
    with BacConteneur(HOSTILES / "avance.py") as bac:
        time.sleep(0.5)  # laisse l'ouvrier charger la règle et écrire sa réponse forgée
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1})
    assert info.value.raison == "réponse reçue avant la question"


def test_deux_reponses_pour_un_jour():
    assert "plusieurs réponses" in rejet_de(HOSTILES / "double.py", {"jour": 1}).raison


def test_reponses_forgees_d_avance():
    debut = time.monotonic()
    with BacConteneur(HOSTILES / "faussaire.py") as bac:
        with pytest.raises(Rejet) as info:
            for jour in range(1, 51):
                bac.decider({"jour": jour, "bourrage": "x" * 20_000})
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 3
    assert "OSError" not in info.value.raison


def test_etat_non_lu_ecriture_sous_echeance():
    """Le parent ne reste jamais bloqué. Le client `docker` lit l'entrée d'avance et la garde : selon
    la taille, le délai tombe à l'écriture ou à la lecture, avec l'une des deux raisons de délai."""
    debut = time.monotonic()
    with BacConteneur(HOSTILES / "dormeuse.py") as bac:
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1, "bourrage": "x" * 3_000_000})
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 3
    assert info.value.raison.startswith("délai dépassé : la règle ")


def test_reponse_non_json():
    assert "NonJson" not in rejet_de(HOSTILES / "non_json.py", {"jour": 1}).raison


def test_rejet_apres_mort():
    with BacConteneur(HOSTILES / "exception.py") as bac:
        for jour in (1, 2):
            with pytest.raises(Rejet):
                bac.decider({"jour": jour})


# --- nettoyage : le conteneur ne survit à aucune sortie du bloc ---------------------------------

def test_exception_dans_le_bloc():
    with pytest.raises(ZeroDivisionError):
        with BacConteneur(TEMOIN_JOUET) as bac:
            nom = bac.nom
            assert bac.decider({"jour": 1}) == 2
            1 / 0
    assert not existe(nom)


def test_interruption_clavier_dans_le_bloc():
    with pytest.raises(KeyboardInterrupt):
        with BacConteneur(HOSTILES / "boucle.py") as bac:
            nom = bac.nom
            raise KeyboardInterrupt
    assert not existe(nom)


def test_sortie_sans_question():
    with BacConteneur(HOSTILES / "dormeuse.py") as bac:
        nom = bac.nom
    assert not existe(nom)


# --- fautes du moteur : RuntimeError, jamais Rejet ----------------------------------------------

def test_docker_introuvable(monkeypatch, tmp_path):
    monkeypatch.setattr(bac_conteneur, "DOCKER", str(tmp_path / "docker-absent"))
    with pytest.raises(RuntimeError, match="docker"):
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner sans docker")


def test_docker_qui_ne_repond_pas(monkeypatch, tmp_path):
    muet = tmp_path / "docker-muet"
    muet.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    muet.chmod(0o700)
    monkeypatch.setattr(bac_conteneur, "DOCKER", str(muet))
    monkeypatch.setattr(bac_conteneur, "DELAI_DOCKER", 1.0)
    debut = time.monotonic()
    with pytest.raises(RuntimeError, match="docker"):
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner")
    assert time.monotonic() - debut < 5


def test_image_absente_faute_du_moteur():
    absente = "python@sha256:" + "0" * 64
    with pytest.raises(RuntimeError, match="image"):
        with BacConteneur(TEMOIN_JOUET, image=absente):
            pytest.fail("aucune règle ne doit tourner")


def test_options_refusees_par_docker_faute_du_moteur(monkeypatch):
    """Un `docker run` qui n'aboutit pas (ici, une option inconnue) n'est pas une faute de la règle ;
    la panne cite la sortie d'erreur de docker, qui dit pourquoi."""
    monkeypatch.setattr(bac_conteneur, "OPTIONS", (*bac_conteneur.OPTIONS, "--option-inconnue"))
    with pytest.raises(RuntimeError, match="conteneur") as info:
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner")
    assert "option-inconnue" in str(info.value)


def test_runc_refuse_la_limite_cite_dans_la_panne(monkeypatch):
    """Une limite de descripteurs trop basse pour l'initialisation du conteneur (le défaut vu sur les
    machines de GitHub, reproduit ici avec 3) : panne du moteur, avec la cause dite par docker."""
    options = tuple("nofile=3" if o == f"nofile={bac_conteneur.FICHIERS_DOCKER}" else o
                    for o in bac_conteneur.OPTIONS)
    monkeypatch.setattr(bac_conteneur, "OPTIONS", options)
    with pytest.raises(RuntimeError, match="n'a pas démarré") as info:
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner")
    assert "docker" in str(info.value).split("n'a pas démarré", 1)[1]
