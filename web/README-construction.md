# Construire le site : les variables

Le site se construit dans `web/` avec `npm run build` (export statique dans `web/out/`). Trois variables
facultatives le préparent à GitHub Pages et au registre des essais. **Sans aucune d'elles, le site se
construit comme avant** : aucun sous-chemin, aucune adresse de dépôt, aucun essai.

Une valeur de forme inattendue arrête la construction avec un message qui nomme la variable : rien n'est
publié à moitié.

| Variable | Valeur attendue | Effet |
| --- | --- | --- |
| `BASE_PATH` | `/<nom-du-dépôt>` : un seul segment, avec la barre initiale, sans barre finale | Toutes les adresses du site (pages, ancres, icônes, `moi.js`, manifeste, flux Atom) passent sous ce chemin. GitHub Pages sert un site de projet sous `https://<compte>.github.io/<nom-du-dépôt>/`. |
| `BIGCALL_DEPOT` | `https://github.com/<compte>/<dépôt>`, rien d'autre (ni `.git`, ni `/` final) | Le site connaît le dépôt public : ligne « à copier pour ton agent », formulaire « Rejoindre » (si le défi est ouvert), mode d'emploi des soumissions, lien vers le profil GitHub d'une personne. |
| `BIGCALL_REGISTRE` | Chemin d'un dossier (relatif à `web/` ou absolu), disposé comme `resultats/` : un sous-dossier par défi avec son `registre.jsonl`, et, s'il existe, `participants/<projet>.json` | Les auteurs des essais apparaissent parmi les personnes, avec leurs essais ; les personnes qui ont rejoint un projet par le formulaire s'ajoutent à ses participants ; la page des résultats est vérifiée contre ce registre. |

`SITE_URL` (origine publique, par exemple `https://<compte>.github.io`) existait déjà : elle rend absolus
les liens `hreflang`, l'image de partage et les liens des flux.

## Le registre des essais

Le registre est écrit par le moteur (`moteur/registre.py`). Chaque ligne est validée strictement avant
d'être montrée : champs connus seulement, auteur en forme de @compte GitHub, empreintes de 64 caractères
hexadécimaux, date ISO 8601 avec fuseau, statut connu, une empreinte jugée une seule fois, 1 024 caractères
par ligne et 5 Mio par fichier au plus, aucun lien symbolique, défi présent dans `defis/`. Une seule ligne
douteuse arrête la construction. Le site ne garde que la date, l'auteur, l'empreinte, le statut et la
version de la charte.

Dossier vide : registre vide, le site est celui d'avant. Dossier introuvable, ou lien symbolique à la place
du dossier : la construction échoue (la variable le nomme exprès).

## Les participants venus du formulaire « Rejoindre »

Le contrôle « rejoindre » (`controle/adhesion.py`) écrit `participants/<projet>.json` sur la branche de
données, jamais dans `projets/` : `{"participants": [...]}`, chaque participant de la forme de `projet.json`
(`compte`, `role` en `fr` et `en`, `arrivee` AAAA-MM-JJ), la liste partant de celle de `projet.json` au
premier ajout. Le site lit `BIGCALL_REGISTRE/participants/` : un fichier ordinaire `<projet>.json` par projet
de `projets/` (aucun autre nom, aucun lien symbolique), 1 Mio au plus, clés connues seulement, compte en
forme de @compte GitHub. Une seule donnée douteuse arrête la construction, le message nomme le fichier.

Ces personnes s'ajoutent en fin de liste aux participants du projet, sans tenir compte de la casse : celles
de `projet.json` (porteur compris) gardent leur rôle et leur date. Elles apparaissent partout où les
participants comptent (cartes, page du projet, personnes, compteurs, arrivées, « C'est mon compte »). Sans
dossier `participants/`, rien ne change. Les auteurs des journaux restent vérifiés contre `projet.json` seul.

Le dossier `participants/` est à la racine de la branche de données, à côté de `resultats/` : pour que le
site le lise, il doit être copié dans le dossier donné à `BIGCALL_REGISTRE`.

La page des résultats lit toujours `site/donnees.json`, rassemblé depuis le registre par
`python3 -m moteur page`. Avec `BIGCALL_REGISTRE`, la construction vérifie que ce fichier dit la même chose
que le registre (compteurs, verdicts, crédits) et échoue sinon. L'ordre est donc : copier le registre dans
`resultats/` à la racine du dépôt, lancer `python3 -m moteur page`, puis construire.

## Exemple

Depuis la racine du dépôt, la branche de données copiée dans `resultats/` :

```sh
python3 -m moteur page
cd web
BASE_PATH=/<nom-du-dépôt> \
BIGCALL_DEPOT=https://github.com/<compte>/<nom-du-dépôt> \
BIGCALL_REGISTRE=../resultats \
npm run build
```

À regarder dans `web/out/` : les adresses commencent par `/<nom-du-dépôt>/` (`index.html`, `fr/index.html`,
`404.html`, `manifest.webmanifest`, `flux/fr/atom.xml`) ; les liens du pied de page ne portent pas deux
fois ce chemin.
