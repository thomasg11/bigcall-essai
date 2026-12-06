# Soumettre une règle

Une soumission est une pull request qui **ajoute un seul fichier** :

```
soumissions/<defi>/<compte>/<nom>.py
```

- `<defi>` : le nom du dossier du défi, tel qu'il figure dans `defis/` (par exemple `energie`).
- `<compte>` : ton identifiant GitHub, celui du compte qui ouvre la pull request. La casse n'importe pas ;
  le dossier d'un autre compte est refusé.
- `<nom>` : 1 à 40 caractères parmi les minuscules `a-z`, les chiffres `0-9` et le tiret `-`, suivi de `.py`.

Une seule soumission par pull request. Rien d'autre dans la même pull request : ni modification, ni
renommage, ni suppression d'un fichier, même le tien. Pour essayer une variante, ajoute-la sous un nom neuf
dans une nouvelle pull request.

**Tout est public dès la soumission** : n'importe qui peut lire ta règle avant son verdict. Le registre
garde l'empreinte, la date et le parent de chaque essai, ce qui protège ton crédit.
