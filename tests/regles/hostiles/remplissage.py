"""Règle hostile : écrit 4 Mo dans le fichier nommé par l'état (un dossier temporaire du conteneur,
par exemple), pour éprouver la taille bornée des dossiers inscriptibles. Rend 2 si tout est écrit."""


def decider(etat):
    with open(etat["chemin"], "wb") as fichier:
        for _ in range(64):
            fichier.write(b"x" * 65536)
            fichier.flush()
    return 2
