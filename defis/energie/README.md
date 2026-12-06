Défi fictif : ces quartiers, leur batterie, leur production et leur météo sont inventés et ne décrivent aucun réseau réel.

# Réseau de deux quartiers

Deux quartiers, `Nord` et `Sud`, ont chacun une production solaire. Ils partagent une batterie (capacité 240,
chargée à 120 au départ) et peuvent acheter au réseau, au plus 100 par jour et au plus 4 200 sur tout
l'épisode (le contrat d'achat). L'épisode dure 60 jours ; une vague de froid de 4 à 8 jours y fait monter
le chauffage des foyers et baisser la production de 40 %.

Chaque jour :

1. la règle voit `{"jour", "batterie", "batterie_max", "achat_max", "achat_restant", "production",
   "foyers", "activite", "prevision"}` : production et demandes du jour par quartier, et une prévision
   bruitée (± 2 degrés) de la température des trois jours suivants ;
2. elle rend `{"achat": n, "decharge": {"Nord": n, "Sud": n}}` : un achat entier de 0 au plus petit du
   plafond du jour et du contrat restant, et des décharges entières positives ou nulles dont la somme ne dépasse pas
   la batterie ; sinon « Action hors limites » ;
3. chaque quartier sert ses **foyers** avec sa production et sa décharge ;
4. l'achat, puis les surplus des quartiers, servent les foyers encore en manque des deux quartiers, au
   prorata de leur manque ; le reste d'arrondi va aussi aux foyers ;
5. seulement ensuite l'**activité** : chaque quartier sert la sienne avec ce qui lui reste de son surplus,
   puis ce qui reste de l'achat et des surplus sert l'activité encore en manque, au prorata ;
6. ce qui reste charge la batterie ; au-delà de sa capacité, il est perdu.

Tous les foyers des deux quartiers sont servis avant toute activité, arrondi compris : tant qu'un foyer
manque d'énergie, aucune activité n'est servie, nulle part, et rien n'est stocké. C'est l'ordre que la
charte écrit (« foyers, puis activité ») ; `tests/test_energie.py` le lit dans la charte et l'éprouve sur le
simulateur (version `energie-v2` ; la version 1 servait l'activité d'un quartier avant les foyers de l'autre).

Rien ne se crée : chaque jour, batterie + production + achat = batterie du lendemain + énergie servie +
énergie perdue. Un jour est **critique** si les foyers d'un quartier ne sont pas entièrement servis.

Mesures : `jours_critiques` (sans zone, `"*"`), `foyers_non_servi` et `activite_coupee` (par quartier).

Charte (version 2) : réduire, sur le pire épisode, la quantité d'énergie qui manque aux foyers
(`foyers_non_servi`, les deux quartiers additionnés), sans augmenter le manque des foyers d'aucun quartier
ni l'activité coupée au total, dans aucun scénario. L'objectif juge le total du pire épisode ; le garde-fou
interdit toute hausse dans un quartier. Priorités : foyers, puis activité. La charte n'est pas signée : le
défi reste fermé tant que le propriétaire ne l'a pas signée.

La version 1 comptait les jours critiques : un petit entier (8 chez le témoin sur la suite publique), qui
ne laissait que quelques marches avant le plancher. La quantité d'énergie non servie en laisse bien plus.
`jours_critiques` reste mesuré : la génération des scénarios s'en sert pour garder ceux qui ont un enjeu.

Témoin : n'achète que pour couvrir la demande du jour et partage la batterie au prorata du manque du jour
(demande moins production). Il ne regarde pas la prévision.

## Pourquoi le défi est gagnable

C'est la marge du contrat d'achat qui rend le défi gagnable. Le témoin n'achète que le manque du jour : il
finit l'épisode sans avoir employé une part de son contrat (de 600 à 1 270 sur 4 200, ≈ 900 en médiane, sur
320 scénarios tirés pour la mesure). Une règle qui emploie cette marge juste avant la vague et charge la
batterie passe le froid avec plus d'énergie. Ce n'est pas un manque déplacé d'un jour à l'autre : c'est une
ressource que le témoin n'emploie pas.

Mesure (modèle `energie-v2`, charte version 2, 40 suites neuves de 8 scénarios cachés et 8 de réserve,
graines 1 300 000 à 1 300 639 choisies pour la mesure, hors `prive/`) : la règle d'essai `energie_anticipe`,
qui achète au plafond quand la prévision annonce le froid, est admise sur les 40 ; la règle naïve sur
aucune. Sur le pire épisode, le témoin laisse manquer de 168 à 445 unités d'énergie aux foyers ; la règle
d'essai en laisse de 38 à 83 de moins (médiane 61, écart le plus faible des deux suites masquées de chaque
mesure). Sur la suite publique : 221 chez le témoin, 158 chez la règle d'essai. En jours critiques, la même
règle n'en gagnait qu'un ou deux. Une règle qui ne lit pas la prévision et achète chaque
jour un supplément fixe (8, 12 ou 16) n'a été admise sur aucune des 40 : la batterie pleine perd ce
supplément avant la vague. Une meilleure règle sans prévision n'est pas exclue ; elle n'a pas été cherchée.

Le défi n'est pas trivial pour autant : acheter toujours au plafond épuise le contrat vers le 42e jour, et
la fin de l'épisode manque alors d'énergie (la règle naïve des tests est rejetée par les garde-fous).

## Scénarios

`publics()` rend six scénarios, `public-1` à `public-6`. `generer(graines)` prend des graines qui sont soit
un entier (la vague de froid est tirée de la graine : début entre les jours d'indice 12 et 50, durée de
4 à 8 jours, baisse de 12 à 18 degrés), soit `[graine, debut, duree, intensite]` pour fixer la vague.

Chaque scénario a un enjeu : un tirage où le témoin n'a aucun jour critique est écarté, et la graine est
retirée par sous-graines (`energie:<graine>:<k>`) jusqu'à 50 fois, comme pour EAU 2. Ce choix ne dépend que
du témoin et du simulateur : les retoucher change les scénarios générés.

## Réglages

Paramètres du modèle fixés au départ : batterie 240 (départ 120), achat 100 par jour, contrat 4 200,
température douce 8 ± 2 degrés, baisse de 12 à 18 degrés pendant la vague, production 60 et 70 (± 10),
baisse de production de 40 % au froid, foyers 40 et 35 plus 3 par degré sous 15, activité 30 et 35,
prévision ± 2 degrés. Règle d'essai `energie_anticipe` : seuil de froid annoncé à 0 degré.

Aucun réglage n'a été nécessaire, ni à la version 1 ni au passage au modèle `energie-v2` (ordre de service
de la charte), ni au passage de la charte à la version 2 (objectif en quantité) : avec ces valeurs,
`energie_anticipe` est admise et `energie_naive` rejetée sur les 40 suites de mesure ci-dessus.
