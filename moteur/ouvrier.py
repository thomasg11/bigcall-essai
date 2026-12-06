"""Ouvrier du bac à sable : programme lancé seul dans le processus isolé.

    sandbox-exec -p <profil> python3 -I -S -B ouvrier.py regle.py

Le bac copie ce fichier et la règle dans un dossier de travail neuf et l'y lance.

Les limites (processeur, descripteurs, mémoire) sont posées par le bac avant `exec`, pour que le
module natif `resource` reste hors du bac (bac en conteneur : par `docker run` et par l'amorce,
qui abaisse les descripteurs avant de charger cet ouvrier). L'ouvrier charge la règle par son chemin, puis répond
jour après jour : une ligne JSON lue sur l'entrée (`{"etat": …}`), une ligne écrite sur un descripteur privé (`{"action": …}` ou
`{"erreur": "TypeDeLException"}`). Seul le nom du type d'exception sort, jamais son message.
Ce fichier n'importe rien du paquet `moteur` : il tourne en mode isolé, hors de tout chemin de projet.
"""

import importlib.util
import io
import json
import os
import sys


def ouvrir_canal():
    """Garde la sortie standard pour soi et rend la sortie brute (fd 1) inoffensive.

    Le fd 1 reçoit une copie du fd 2, que le bac a branché sur /dev/null ; les objets
    `sys.stdout` et `sys.stderr` de la règle deviennent des tampons jetés.
    """
    canal = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = io.StringIO()
    sys.stderr = io.StringIO()
    return canal


def charger_regle(chemin: str):
    spec = importlib.util.spec_from_file_location("regle", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.decider


def repondre(decider, ligne: str) -> str:
    try:
        action = decider(json.loads(ligne)["etat"])
    except BaseException as exc:  # noqa: BLE001 — tout échec de la règle devient un nom de type
        return json.dumps({"erreur": type(exc).__name__})
    try:
        return json.dumps({"action": action}, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        return json.dumps({"erreur": type(exc).__name__})


def main() -> None:
    regle = sys.argv[1]
    canal = ouvrir_canal()
    try:
        decider = charger_regle(regle)
    except BaseException as exc:  # noqa: BLE001
        decider, echec = None, type(exc).__name__
    for ligne in sys.stdin:
        if decider is None:
            canal.write(json.dumps({"erreur": echec}) + "\n")
            canal.flush()
            return
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        canal.write(repondre(decider, ligne) + "\n")
        canal.flush()


if __name__ == "__main__":
    main()
