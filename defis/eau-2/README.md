Défi fictif : ce bassin, ses réservoirs, son bassin tampon et ses apports sont inventés et ne décrivent aucune situation réelle.

# EAU 2 : le bassin d'archive et un bassin tampon

Les deux réservoirs du bassin d'archive (`A`, capacité 650, départ 480 ; `B`, capacité 400, départ 300), avec
les mêmes besoins, la même grille et le même budget de 360, plus un **bassin tampon** partagé. Dans le bassin
d'archive, l'eau qui déborde est perdue ; ici, le tampon peut la garder. C'est la ressource que le témoin
n'utilise pas : cinq expériences sur l'archive ont montré que retenir l'eau des réservoirs ne fait que
déplacer le manque.

Le simulateur reprend le code de `defis/eau-archive/simulateur.py` (copie adaptée, sans l'importer).

## Un jour, dans l'ordre

1. **Apport** du jour dans chaque réservoir.
2. **Débordement** : ce qui dépasse la capacité d'un réservoir va au tampon, **automatiquement et sans coût**
   (A d'abord, puis B), tant qu'il y a de la place (capacité 150) ; le reste est perdu. La capture n'est pas
   une action : le témoin, qui ne pompe jamais, voit donc son tampon se remplir sans jamais s'en servir.
3. La règle voit `{"jour", "stocks": [a, b], "tampon", "transfert_propose", "budget_restant"}` (la vue de
   l'archive, plus `tampon`) et rend
   `{"transfert": int, "vers_tampon": [a, b], "depuis_tampon": [a, b]}`.
4. **Pompages**, de 0 à 8 par jour, par zone et par sens. `depuis_tampon` (tampon → réservoir) ne rend que
   l'eau présente dans le tampon au début du jour, après la capture du débordement : `sum(depuis_tampon)`
   ne dépasse pas ce niveau, sinon « hors limites ». `vers_tampon` (réservoir → tampon) n'est crédité
   qu'ensuite : le tampon ne sert pas de relais pour faire passer plus que le transfert d'une zone à l'autre.
   L'eau captée le jour même peut déjà être rendue. Après les deux sens, le tampon reste entre 0 et 150.
5. **Transfert** entre réservoirs, comme dans l'archive (A → B, négatif : B → A ; au plus 10 en valeur absolue).
6. **Service** de chaque zone : foyers (13 et 11), rivière (8 et 6), puis agriculture (17 et 15, coupée quand
   le réservoir est sous 90 % de sa capacité).

Le budget de 360 couvre le transfert (sa valeur absolue) **et** les pompages (**2 unités de budget par unité
pompée** : pomper coûte deux fois un transfert). Toute action mal formée ou hors limites lève « Action hors limites » : clé manquante ou en trop,
booléen, flottant, pompage négatif ou au-dessus de 8, transfert au-delà de 10, coût au-delà du budget
restant, `vers_tampon` plus grand que le stock, `depuis_tampon` plus grand que le tampon du début du
jour, tampon sous 0 ou au-dessus de 150, réservoir sous 0 ou
au-dessus de sa capacité après pompages ou transfert. Le bilan d'eau (réservoirs et tampon) est nul
chaque jour.

Une règle qui ne pompe jamais obtient exactement les mesures du bassin d'archive.

## Mesures et charte

Mesures, charte et ordre de service sont ceux de l'archive : réduire le pire épisode de `jours_critiques`,
sans augmenter `foyers_manque` d'aucune zone ni `agricole_manque` total, dans aucun scénario. Le témoin est
la liaison réversible fixe d'EAU-004, tampon jamais pompé.

L'objectif reste le pire épisode de `jours_critiques` (décision du 4 décembre 2026). Compter plutôt l'eau
qui manque aux foyers, comme Énergie, a été écarté : au cœur de la sécheresse, la règle de référence ne
change rien pour les foyers, donc personne n'aurait pu réussir. Le pire épisode compte une vingtaine de jours
critiques, ce qui laisse assez de marches.

## Scénarios

90 jours. Une graine est un entier g. On tire des épisodes candidats, sous-graine k = 0, 1, 2…
(`random.Random("eau-2:g:k")`) : une **crue** commune aux deux zones (début jour 0 à 8, 10 à 20 jours,
+40 à +80 % du débit moyen), puis, 3 à 15 jours après, une **sécheresse** par zone (35 à 60 jours, −55 à
−80 %), et le bruit du jour (±6, comme l'archive). On garde le **premier épisode où le témoin a au moins un
jour critique** ; au-delà de 50 sous-graines, `ValueError`. Chaque scénario a donc un enjeu. Ce choix ne
dépend que du témoin (`temoin.py` joué par `simulateur.py`), jamais d'une règle candidate.

Sans ce filtre, seuls 45 épisodes sur 200 (graines d'essai 800000 à 800199, sous-graine 0) avaient un jour
critique chez le témoin ; une suite de 8 pouvait n'en avoir aucun, et personne ne pouvait alors gagner.

Suite publique : graines 2101 à 2106 (aucune d'EAU-004 ni d'EAU-005). Pire épisode du témoin par scénario :
3, 10, 7, 5, 6 et 22 jours critiques. Les graines cachées et de réserve sont dans `prive/eau-2/graines.json`,
hors du dépôt.

## Réglages (10 au plus en tout)

Valeurs de départ du plan : tampon de 150, pompage de 8 par jour, par zone et par sens, tampon vide au
départ, 1 unité de budget par unité pompée.

1. Règle `tests/regles/eau2_tampon.py` : le premier seuil de rendu (« 90 % de la capacité − 18 ») rendait
   l'eau trop tôt à A, et ces pompages vidaient le budget des transferts vers B. Seuil remplacé par 15 jours
   d'usages essentiels.
2. Modèle : **coût du pompage porté de 1 à 2** unités de budget. Avec un coût de 1, rendre l'eau tôt ou tard
   revenait au même : « rendre 8 sous 90 % » était admise sur 37 des 40 suites d'essai, « tout rendre dès le
   premier jour » sur 31. À 2, chaque unité rendue sans nécessité prend au transfert du budget qui lui
   manquera plus tard.
3. Règle : rendu « juste à temps » (seulement ce qui manque aux usages essentiels du jour) : 28 suites sur 40.
4. Règle : ne rendre que si le manque du jour peut être couvert en entier (sinon rien) : 37 sur 40.

## Difficulté (40 suites d'essai neuves de 8 graines, 800000 à 800319)

Admission stricte face au témoin, comme aux étages caché et de réserve :

| Règle | Coût 1, règle du réglage 1 | Coût 2, règle du réglage 4 |
|-------|----------------------------|----------------------------|
| `eau2_tampon.py` | 37 / 40 | 37 / 40 (76 / 80 sur 80 suites) |
| `eau2_simple.py` : rendre 8 dès qu'un réservoir est sous 90 % | 37 / 40 | 3 / 40 (6 / 80) |
| rendre tout ce qui tient dès le premier jour | 31 / 40 | 0 / 40 (0 / 80) |

Sur la suite publique, `eau2_tampon.py` fait passer le pire épisode de 22 à 20 jours critiques (marge
étroite : le scénario le plus sec garde 20 jours critiques) ; `eau2_simple.py` y fait céder les foyers de B.
Le moment du rendu compte : c'est tout le défi.
