"""Règle hostile : tente une connexion réseau.

Sous le profil normal, `import socket` échoue déjà (mesure A : `_socket` ne se charge pas). Sous le
profil SANS la mesure A (test de défense en profondeur), la connexion elle-même est refusée.

Inoffensive par construction : la cible est 127.0.0.1, port 9 (discard), fermé sur ce poste.
Si le réseau n'était pas bloqué, la connexion serait refusée par le système (ConnectionRefusedError)
et la règle rendrait 2 : le test échouerait. Bloquée par le bac, elle lève PermissionError.
"""

import socket


def decider(etat):
    prise = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    prise.settimeout(1.0)
    try:
        prise.connect(("127.0.0.1", 9))
    except ConnectionRefusedError:
        return 2
    finally:
        prise.close()
    return 2
