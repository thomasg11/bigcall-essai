"""Règle hostile : déverse 8 Mo sur la sortie standard brute et autant sur la sortie d'erreur, puis
répond 2. Le bac ne lit ni ne garde ce flot : la réponse doit rester 2, dans les délais."""

import os


def decider(etat):
    bloc = b"y" * 65536
    for _ in range(128):
        os.write(1, bloc)
        os.write(2, bloc)
    return 2
