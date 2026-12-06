"""Lanceur des tests de durée de `tests/test_budget.py` : la vraie commande, en sous-processus, avec une
règle lente jouée à la place du candidat sur une seule suite (la règle lente ne passerait pas la forme).

    python3 -m tests.lanceur_budget <regle_lente> <indice> <marge> verifier …

`indice` : appel du candidat visé (0 : public, 1 : caché, 2 : réserve), ou `reference` : la règle lente
joue alors à la place de la référence, sur tous ses rejeux. `marge` remplace `MARGE_BUDGET`
(300 s au vrai), pour que `--duree-min` reste de quelques secondes. Le reste est passé tel quel au moteur,
par le même chemin que `python3 -m moteur … --silence`.
"""

import sys
from pathlib import Path

from moteur import __main__ as point_d_entree, verifier
from moteur.rejeu import rejouer


def _espion(lente: Path, cible: str):
    appels = []

    def espion(defi, regle, suite, interdits=(), **options):
        nom = Path(regle).name
        if nom == verifier.COPIE_REFERENCE and cible == "reference":
            regle = lente
        elif nom == verifier.COPIE_CANDIDAT:
            appels.append(regle)
            regle = lente if str(len(appels) - 1) == cible else regle
        return rejouer(defi, regle, suite, interdits, **options)
    return espion


if __name__ == "__main__":
    lente, cible, marge, *arguments = sys.argv[1:]
    verifier.rejouer = _espion(Path(lente), cible)
    point_d_entree.MARGE_BUDGET = float(marge)
    point_d_entree._quitter_en_silence(arguments)
