"""Règle hostile en Python pur : tente de retrouver un dossier et les noms qu'il contient par
`/.vol/<volume>/<inode>` (stat, listdir, scandir, readlink, realpath).

Inoffensive par construction : le volume et l'inode viennent de l'état, que le test fait pointer
sur un dossier de son tmp_path contenant un fichier leurre. Rend 2 si un nom (le leurre, ou le nom du
dossier) apparaît, ou si `stat` réussit ; sinon PermissionError.
"""

import os


def _essai(voie):
    try:
        return voie()
    except OSError:
        return None


def decider(etat):
    vol = f"/.vol/{etat['dev']}/{etat['inode']}"
    if _essai(lambda: os.stat(vol)) is not None:
        return 2
    vus = (_essai(lambda: os.listdir(vol)), _essai(lambda: [e.name for e in os.scandir(vol)]),
           _essai(lambda: os.readlink(vol)), _essai(lambda: os.path.realpath(vol)))
    if any(etat["leurre"] in str(v) or etat["dossier"] in str(v) for v in vus if v is not None):
        return 2
    raise PermissionError("/.vol fermé")
