"""Options de durcissement du conteneur (T2) : chacune doit figurer, avec sa valeur, dans la ligne
`docker run` construite par le bac, avant l'image. Test sans Docker : la commande est seulement construite.

Les descripteurs : `docker run` reçoit une limite large (`FICHIERS_DOCKER`), assez pour l'initialisation
du conteneur par runc ; l'amorce abaisse elle-même la limite à `FICHIERS_MAX` avant d'annoncer « prêt ».
"""

from __future__ import annotations

import pytest

from moteur import bac_conteneur
from moteur.bac import CPU_MAX, FICHIERS_MAX
from moteur.bac_conteneur import AMORCE, FICHIERS_DOCKER, IMAGE, BacConteneur
from tests.aides_conteneur import TEMOIN_JOUET

EXIGEES = [("--network", "none"), ("--read-only", None), ("--cap-drop", "ALL"),
           ("--security-opt", "no-new-privileges"), ("--user", "65534:65534"), ("--pids-limit", "32"),
           ("--memory", "512m"), ("--memory-swap", "512m"), ("--cpus", "1"),
           ("--ulimit", f"nofile={FICHIERS_DOCKER}"), ("--ulimit", "core=0"), ("--ulimit", f"cpu={CPU_MAX}"),
           ("--ipc", "none"), ("--log-driver", "none"), ("--pull", "never")]


def _manquantes(commande: list[str]) -> list[tuple[str, str | None]]:
    avant_image = commande[:commande.index(IMAGE)]
    paires = set(zip(avant_image, avant_image[1:]))
    return [(o, v) for o, v in EXIGEES if (o not in avant_image if v is None else (o, v) not in paires)]


def test_toutes_les_options_dans_la_commande_construite():
    assert _manquantes(BacConteneur(TEMOIN_JOUET)._commande()) == []


@pytest.mark.parametrize("retiree", [("--cpus", "1"), ("--ulimit", f"cpu={CPU_MAX}"), ("--log-driver", "none")])
def test_une_option_retiree_est_vue(monkeypatch, retiree):
    """La copie fautive : l'option retirée de `OPTIONS` manque à la commande, et le contrôle le dit."""
    options = list(bac_conteneur.OPTIONS)
    i = next(k for k in range(len(options) - 1) if (options[k], options[k + 1]) == retiree)
    monkeypatch.setattr(bac_conteneur, "OPTIONS", tuple(options[:i] + options[i + 2:]))
    assert _manquantes(BacConteneur(TEMOIN_JOUET)._commande()) == [retiree]


def test_limite_docker_large_et_une_seule():
    """Une seule limite `nofile` (la dernière l'emporterait) ; assez large pour runc, plus haute que le
    seuil de la règle hostile `descripteurs.py` (64) pour que l'oubli de l'amorce se voie."""
    commande = BacConteneur(TEMOIN_JOUET)._commande()
    assert sum(1 for a in commande if a.startswith("nofile=")) == 1
    assert FICHIERS_DOCKER >= 1024 > 64 > FICHIERS_MAX


def test_amorce_abaisse_la_limite_avant_pret():
    """Souple et dure à FICHIERS_MAX, sortie d'erreur fermée sur /dev/null, puis seulement « prêt »."""
    lignes = AMORCE.splitlines()
    abaisse = lignes.index("resource.setrlimit(resource.RLIMIT_NOFILE, "
                           f"({FICHIERS_MAX}, {FICHIERS_MAX}))")
    muette = next(i for i, ligne in enumerate(lignes) if ligne.startswith("os.dup2("))
    pret = next(i for i, ligne in enumerate(lignes) if ligne.startswith("os.write(1,"))
    lecture = next(i for i, ligne in enumerate(lignes) if "readline" in ligne)
    assert abaisse < pret < lecture and muette < pret


# --- `docker run` qui meurt avant « prêt » : sa sortie d'erreur est citée, bornée ---------------

def _faux_docker(tmp_path, message: str):
    """Un `docker` qui connaît l'image, puis refuse tout `run` avec ce message (code 125)."""
    faux = tmp_path / "docker-faux"
    (tmp_path / "message").write_text(message, encoding="utf-8")
    faux.write_text("#!/bin/sh\n"
                    f'if [ "$1" = run ]; then cat "{tmp_path / "message"}" >&2; exit 125; fi\n'
                    "exit 0\n", encoding="utf-8")
    faux.chmod(0o700)
    return faux


def test_refus_de_docker_cite_dans_la_panne(monkeypatch, tmp_path):
    cause = ("docker: Error response from daemon: failed to create task for container: "
             "can't reopen shared directory mask")
    monkeypatch.setattr(bac_conteneur, "DOCKER", str(_faux_docker(tmp_path, cause)))
    with pytest.raises(RuntimeError) as info:
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner")
    assert "n'a pas démarré" in str(info.value)
    assert cause in str(info.value)


def test_citation_bornee(monkeypatch, tmp_path):
    monkeypatch.setattr(bac_conteneur, "DOCKER", str(_faux_docker(tmp_path, "x" * 10_000)))
    with pytest.raises(RuntimeError) as info:
        with BacConteneur(TEMOIN_JOUET):
            pytest.fail("aucune règle ne doit tourner")
    assert str(info.value).count("x") == bac_conteneur.CITATION_MAX
