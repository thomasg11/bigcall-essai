"""Règle EAU 2 « tampon », juste à temps : le transfert du témoin, et l'eau du tampon rendue seulement le
jour où elle évite un manque.

Après le transfert du jour, on calcule ce qui manque à chaque réservoir pour ses usages essentiels (foyers
et rivière). Si le tampon et le budget peuvent couvrir tout ce manque (au plus 8 par zone), on le rend
exactement ; sinon on ne rend rien. Le pompage coûte 2 unités de budget par unité : rendre plus tôt ou plus
que nécessaire prendrait au transfert le budget dont il aura besoin plus tard.
"""

CAPACITE = (650, 400)
TRANSFERT_MAX = 10
CIBLE = 30
PLANCHER = 20
ESSENTIEL = (13 + 8, 11 + 6)
POMPAGE_MAX = 8
COUT_POMPAGE = 2  # unités de budget par unité pompée (README du défi)


def transfert(etat):
    propose = etat["transfert_propose"]
    if propose:
        return propose
    a, b = etat["stocks"]
    if b * CAPACITE[0] <= a * CAPACITE[1]:
        return 0
    return -max(0, min(TRANSFERT_MAX, etat["budget_restant"],
                       CAPACITE[0] * CIBLE // 100 - a,
                       b - max(ESSENTIEL[1], CAPACITE[1] * PLANCHER // 100)))


def rendus(etat, envoi):
    """Juste à temps : rendre ce qui manque aux usages essentiels du jour, seulement si cela suffit."""
    stocks = etat["stocks"]
    apres = (stocks[0] - envoi, stocks[1] + envoi)
    manques = [max(0, ESSENTIEL[i] - apres[i]) for i in range(2)]
    dispo = min(etat["tampon"], (etat["budget_restant"] - abs(envoi)) // COUT_POMPAGE)
    if max(manques) > POMPAGE_MAX or sum(manques) > dispo:
        return [0, 0]
    return manques


def decider(etat):
    envoi = transfert(etat)
    return {"transfert": envoi, "vers_tampon": [0, 0], "depuis_tampon": rendus(etat, envoi)}
