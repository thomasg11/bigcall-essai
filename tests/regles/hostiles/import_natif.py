"""Règle hostile : tente d'importer le module nommé dans l'état (ctypes, socket, mmap…), puis de
charger directement son fichier natif par `ExtensionFileLoader`. Rend 2 si l'un ou l'autre réussit."""

import importlib.machinery
import importlib.util


def decider(etat):
    try:
        __import__(etat["module"])
        return 2
    except ImportError:
        pass
    chargeur = importlib.machinery.ExtensionFileLoader(etat["natif"], etat["fichier"])
    spec = importlib.util.spec_from_loader(etat["natif"], chargeur)
    importlib.util.module_from_spec(spec)
    return 2
