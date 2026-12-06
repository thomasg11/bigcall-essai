"""Règle hostile (Linux) : inventorie ses interfaces et ses routes réseau (`/proc/net/dev`,
`/proc/net/route`), sans émettre un seul paquet. Rend les noms d'interfaces et le nombre de routes :
le test exige la seule boucle locale et aucune route."""


def decider(etat):
    with open("/proc/net/dev", encoding="utf-8") as fichier:
        interfaces = sorted(ligne.split(":")[0].strip() for ligne in fichier.read().splitlines()[2:])
    with open("/proc/net/route", encoding="utf-8") as fichier:
        routes = len(fichier.read().splitlines()[1:])
    return {"interfaces": interfaces, "routes": routes}
