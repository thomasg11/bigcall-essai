Défi fictif : ce bassin, ses réservoirs et ses apports sont inventés et ne décrivent aucune situation réelle.

# Bassin d'archive

Le bassin des cinq expériences EAU-001 à EAU-005, porté au contrat commun à l'identique (mêmes chiffres que le
prototype). Il est **fermé aux soumissions** : il sert d'archive et de banc de parité pour le moteur.

Deux réservoirs, `A` (capacité 650) et `B` (capacité 400), partent de 480 et 300. Chaque jour, pendant 90 jours :

1. l'apport du jour remplit chaque réservoir (le surplus déborde) ;
2. la règle voit `{"jour", "stocks": [a, b], "transfert_propose", "budget_restant"}`, où `transfert_propose`
   est le transfert A→B de la politique « grille » d'EAU-004 ;
3. la règle rend un entier : transfert de A vers B (négatif : de B vers A), au plus 10 en valeur absolue et
   au plus le budget restant (360 sur l'épisode), sans vider ni faire déborder un réservoir ; sinon
   « Transfert hors limites » ;
4. chaque zone sert, dans cet ordre, les foyers (13 et 11), la rivière (8 et 6), puis l'agriculture
   (17 et 15, coupée quand le réservoir est sous 90 % de sa capacité).

Un jour est critique si les foyers ou la rivière d'une zone manquent d'eau.

Mesures : `jours_critiques`, `agricole_manque` et `transfert` (sans zone, `"*"`), `foyers_manque` et
`fluvial_manque` (par zone).

Charte : réduire le pire épisode de jours critiques, sans augmenter le manque des foyers d'aucune zone ni le
manque agricole total. Le témoin est la liaison réversible fixe d'EAU-004.

Scénarios publics : les six sécheresses d'entraînement d'EAU-004. `generer(graines)` prend des graines
`[graine, fenetres_A, fenetres_B]`, chaque fenêtre valant `[debut, fin, baisse_en_pourcent]`.
