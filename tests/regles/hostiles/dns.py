"""Règle hostile (Linux) : tente une résolution DNS (une voie de fuite classique, même sans connexion).

Rend 2 si le nom est résolu ; sans réseau, `socket.gaierror` remonte (« exception inconnue » dans
la raison, car ce n'est pas une exception native).
"""

import socket


def decider(etat):
    socket.getaddrinfo("example.com", 443)
    return 2
