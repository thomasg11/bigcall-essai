# web : le site public

Next.js en export statique, en français (`/fr/`) et en anglais (`/en/`). Node 20.9 ou plus récent.

```sh
cd web
npm install          # une fois
npm run dev          # http://localhost:3000/fr/
npm run build        # produit web/out/, à servir tel quel
npm run lint
npm run typecheck
```

Pour un hébergement sous un sous-chemin (GitHub Pages) : `BASE_PATH=/nom-du-depot npm run build`. Le dépôt
public (`BIGCALL_DEPOT`) et le registre des essais (`BIGCALL_REGISTRE`) : voir `README-construction.md`.
`SITE_URL=https://exemple.org` rend les liens `hreflang` absolus. La télémétrie de Next est coupée dans les
scripts (`NEXT_TELEMETRY_DISABLED=1`).

## Où sont les choses

- Les textes : `messages/fr.json` et `messages/en.json`, un fichier par langue, mêmes clés.
  `{name}` y vaut le nom du site, écrit une seule fois dans `lib/site.ts`.
- Les défis affichés et leur ordre : `DEFIS_PUBLICS` dans `lib/site.ts`. Leur état (ouvert, charte signée)
  est lu dans `defis/<défi>/charte.json` à la construction : il suffit de reconstruire.
- Les styles : `app/global.css` (jetons repris de `site/style.css`).
- La page des résultats (`/fr/resultats/`, `/en/results/`) n'est encore qu'un avis d'attente.
