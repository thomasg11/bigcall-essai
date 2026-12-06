Défi fictif, réservé aux tests du moteur : il ne décrit aucune situation réelle.

# Défi jouet

Une zone `Z`, trois jours. Chaque jour, la règle rend un entier de 0 à 5 ; toute autre valeur est refusée
(« hors limites »). La règle voit seulement `{"jour": n}`.

Mesures :

- `perte` : somme de `5 - action` sur les jours joués (objectif : la réduire, pire épisode) ;
- `cout` : somme des actions ;
- `casse` : nombre de jours où l'action égale le piège caché du jour (garde-fou par zone).

Un scénario s'écrit `{"nom": ..., "pieges": [p1, p2, p3]}`, `None` signifiant « pas de piège ce jour ».
Les scénarios publics n'ont aucun piège ; `generer(graines)` fait un scénario par graine, dont les pièges sont
la graine si c'est une liste, aucun sinon. Le témoin rend toujours 2.
