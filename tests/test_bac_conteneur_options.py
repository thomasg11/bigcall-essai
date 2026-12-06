"""Options de durcissement du conteneur (T2) : chacune doit figurer, avec sa valeur, dans la ligne
`docker run` construite par le bac, avant l'image. Test sans Docker : la commande est seulement construite."""

from __future__ import annotations

import pytest

from moteur import bac_conteneur
from moteur.bac import CPU_MAX, FICHIERS_MAX
from moteur.bac_conteneur import IMAGE, BacConteneur
from tests.aides_conteneur import TEMOIN_JOUET

EXIGEES = [("--network", "none"), ("--read-only", None), ("--cap-drop", "ALL"),
           ("--security-opt", "no-new-privileges"), ("--user", "65534:65534"), ("--pids-limit", "32"),
           ("--memory", "512m"), ("--memory-swap", "512m"), ("--cpus", "1"),
           ("--ulimit", f"nofile={FICHIERS_MAX}"), ("--ulimit", "core=0"), ("--ulimit", f"cpu={CPU_MAX}"),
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
