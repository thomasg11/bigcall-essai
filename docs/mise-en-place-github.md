# Mise en place sur GitHub : le guide du dépôt d'essai

**Rien de ce dossier n'a encore tourné sur GitHub.** Les quatre contrôles (`.github/workflows/`) sont
écrits et relus, leur logique est testée sur ce Mac (`python3 -m pytest`), mais aucun n'a été lancé sur
une vraie machine de GitHub. Ce guide dit quoi régler à la main sur le dépôt d'essai, quoi vérifier, et
comment essayer le tout avec un second compte.

Rien ne se crée sur GitHub sans l'accord du propriétaire, donné à part pour chaque création.

## 1. Ce que font les contrôles

| Contrôle | Déclenché par | Droits | Rôle |
| --- | --- | --- | --- |
| `forme` | une pull request | lecture seule, aucun secret | Un seul fichier ajouté, au bon endroit, ordinaire, pas trop gros ; étage public ; bilan joint. |
| `jugement`, tâche `juger` | la fin de `forme` | **aucun** (`permissions: {}`) ; environnement `scenarios-caches` | Refuse de juger tant qu'un verdict précédent n'est pas inscrit (filet, section 1). Relit tout par l'API, refait la forme, vérifie que le défi existe sous ce nom exact et qu'il est ouvert, refait la forme de la règle, lit quota et doublon, écrit les graines en dernier, juge dans le conteneur, en silence, en durée fixe. Valide le verdict, ne transmet que lui. |
| `jugement`, tâche `ecrire` | la fin de `juger` | écriture | Rattache le verdict au fichier du commit jugé, relit la pull request, vérifie empreinte, référence et fraîcheur ; inscrit **toujours** l'essai au registre (même après un écart ou en retard) ; efface ensuite la pièce jointe du verdict ; relit la pull request puis fusionne, ou ferme ; commente ; republie le site. |
| `rejoindre` | une demande étiquetée `rejoindre` | écriture | Ajoute le compte aux participants (branche `registre`), répond, ferme. |
| `site` | la branche principale, ou un autre contrôle | lecture, puis Pages | Construit `web/` et le publie. |

Le code de ces contrôles vit dans `controle/` (fonctions testées). Les fichiers YAML ne font qu'enchaîner.

**Ce qui protège la suite cachée.** Le verdict d'un essai est public par nature : le commentaire du robot
le publie, et il reste joint au contrôle jusqu'à son inscription (quelques minutes, ou jusqu'à 7 jours si
l'écriture a échoué). Ce n'est donc pas le secret du
verdict qui protège les scénarios cachés : c'est le quota de trois essais par jour et par compte. Pour que
le quota tienne, tout verdict rattaché au fichier du commit jugé est inscrit au registre, même si la pull
request a été fermée, avancée ou complétée entre-temps (« écart ») : seule la fusion est alors refusée.
Une règle **promue** puis écartée est inscrite avec le statut `écartée` (« jugée, non retenue : la pull
request avait changé avant l'écriture ») : elle compte au quota (pas au doublon : la même règle peut être soumise à nouveau), mais ne devient jamais la
référence, ne donne aucun crédit et n'apparaît pas parmi les règles conformes. Le commentaire dit au
contributeur que rien n'a été fusionné, que l'essai est compté et qu'il peut soumettre à nouveau.

**Jamais de cache.** N'ajoutez jamais `cache:` (par exemple à `actions/setup-node`) ni `actions/cache` dans
aucun de ces contrôles : un cache rempli depuis une pull request pourrait être relu par une tâche qui a des
droits. Un test le refuse.

**Une seule file.** Tout le circuit d'un essai (jugement puis écriture) passe dans une file unique
(`concurrency: group: jugement`, `queue: max`). Le quota et le doublon sont lus juste avant de juger, et
l'essai précédent est déjà inscrit à ce moment-là : deux pull requests ouvertes en même temps, depuis deux
copies, ne peuvent pas lire toutes deux un registre où l'autre manque. Conséquences :

1. Les jugements passent un par un. Chacun dure environ 25 minutes (durée fixe). Dix soumissions en même
   temps : la dernière attend plus de quatre heures.
2. GitHub garde au plus 100 contrôles en attente dans la file (documenté). Au-delà, les soumissions
   suivantes sont annulées **sans aucun commentaire** du robot (comportement exact non vérifié, section 3).
   Elles ne sont ni jugées ni comptées. L'auteur doit pousser à nouveau un commit sur sa pull request
   (un commit vide suffit : `git commit --allow-empty -m "relance"`). Pour les repérer :
   1. Actions → contrôle `jugement` → filtre « Status : Cancelled ».
   2. Sur la pull request, onglet « Checks » : `jugement` annulé, et aucun commentaire du robot.
   3. Leur écrire, sur la pull request, de pousser à nouveau quand la file aura baissé.
3. Un refus d'avant les graines (forme, doublon, quota) ne prend que quelques secondes : ni graines, ni
   image Docker tirée, ni conteneur. La tâche `juger` le décide elle-même, à l'étape « Registre » : d'abord
   la forme de la règle, par le contrôle du moteur (`moteur/forme.py`) sur les octets lus par l'API (une
   erreur de syntaxe, un import interdit, pas de `decider`), puis le doublon et le quota dans le registre.
   Le moteur s'arrête à ces refus avant tout étage ; le contrôle n'admet sur ce chemin qu'un verdict
   « forme », « doublon » ou « quota ». Ces exécutions encombrent donc
   peu la file. Une soumission jugée pour de bon tire l'image (une à trois minutes) puis dure 25 minutes.
4. Protection contre l'encombrement : le réglage de la section 2.8 (approbation des contrôles pour les
   contributeurs extérieurs). Un compte nouveau ne remplit pas la file sans qu'une personne clique.

**Aucun jugement non compté.** Dès qu'un verdict valide existe pour le commit jugé, l'essai est inscrit :
en retard, pull request fermée, avancée ou introuvable, fichier déjà fusionné par une autre copie. Le retard
n'empêche que la fusion. L'auteur et le défi inscrits sont ceux que la tâche d'écriture établit elle-même
dans le commit de l'événement (dossier `soumissions/<défi>/<compte>/`), jamais ceux du verdict seul : le
compte du verdict n'est retenu que si ce dossier porte son nom, sans tenir compte de la casse, et il est
inscrit dans la casse du compte GitHub (dossier `ada/`, compte `Ada` : inscrit `Ada`). Deux dossiers du
même compte qui ne diffèrent que par la casse (`ada/` et `Ada/`) sont refusés avant le jugement (hors du
circuit) : l'écriture ne saurait pas lequel est le bon.

**Verdict forgé : le contrôle échoue en rouge.** Si le verdict reçu ne se rattache pas au commit jugé
(autre compte, autre défi, autres octets), rien n'est inscrit, sous aucun nom : personne ne peut user le
quota d'un autre. Le contrôle `jugement` s'arrête en erreur à l'étape « Arrêt si le verdict ne se rattache
pas au commit jugé » ou « Verdict, empreinte… / Écart, essai inscrit quand même » (« verdict forgé »). Quoi
regarder :

1. La pull request liée au contrôle (onglet Summary) : quels fichiers, quel compte, quelle copie.
2. La tâche `juger` du même contrôle : a-t-elle tourné sur ce même commit ? Si oui, une erreur du code de
   `controle/` est plus probable qu'une attaque : ouvrir un ticket.
3. Si quelqu'un a pu déposer une pièce jointe `verdict` autrement que par `juger`, c'est grave : arrêter les
   contrôles (Settings → Actions → Disable), et prévenir le propriétaire.
4. Pour reprendre : effacer la pièce jointe `verdict` de ce contrôle (bouton poubelle dans Summary →
   Artifacts). Tant qu'elle existe, le circuit reste arrêté (voir le filet ci-dessous).

**Le filet : une écriture qui plante arrête le circuit.** La pièce jointe `verdict` n'est effacée qu'après
l'inscription au registre. Tant qu'il en reste une, née d'une exécution précédente du contrôle `jugement`,
la tâche `juger` suivante refuse de juger (étape « Aucun verdict antérieur en attente d'inscription », en
rouge). Ainsi, si la tâche `ecrire` plante ou est annulée après un jugement, aucun autre jugement n'a lieu
avant que cet essai soit compté.

Le filet ne part jamais de la liste des pièces jointes du dépôt : une pull request venue d'une copie fait
tourner ses propres contrôles, qui peuvent y verser des milliers de pièces nommées `verdict`. Il part des
exécutions du contrôle `jugement` lui-même (`controle/filet.py`) :

1. **Auto-contrôle.** Il relit d'abord l'exécution courante et exige qu'elle passe son propre tri : chemin
   `.github/workflows/jugement.yml`, événement `workflow_run`, dépôt et dépôt de tête égaux à ce dépôt.
   Sinon le contrôle échoue en rouge : « le filet ne reconnaît pas ses propres exécutions ». Une hypothèse
   fausse sur ce que rend GitHub se voit donc au premier jugement, au lieu de laisser un filet vide.
2. **Liste.** Il lit les exécutions de `jugement.yml` déclenchées par `workflow_run` (seuls de vrais
   jugements, passés par la file unique ; une version de `jugement.yml` modifiée dans une pull request ne
   tourne que sur `pull_request`), créées depuis 8 jours (la durée de garde des pièces, 7 jours, plus un),
   dont la conclusion est `failure`, `cancelled` ou `timed_out`. Une exécution dont `juger` a joint un
   verdict et dont `ecrire` a échoué, a été annulée ou coupée a toujours l'une de ces conclusions. Une
   exécution réussie n'a plus de pièce : l'écriture l'a effacée, ou `juger` n'en a joint aucune.
3. **Tout est lu.** L'API ne rend que 1 000 résultats par recherche : une conclusion qui en a davantage
   dans la fenêtre est relue jour par jour. Seul un jour qui dépasse encore 1 000 exécutions de cette
   conclusion arrête le circuit (« lecture incomplète »).
4. **Second tri** sur chaque exécution (même tri que l'auto-contrôle), sans jamais l'exécution courante,
   puis lecture de ses pièces : une pièce `verdict` non expirée bloque.

Combien d'exécutions ? Chaque soumission, chaque commit poussé sur une pull request, crée une exécution de
`jugement`. Un refus rapide ne dure que le temps de démarrer une machine (de l'ordre de la minute), une
exécution sans tâche (`forme` annulée) quelques secondes : plusieurs milliers par jour sont possibles, bien
plus que les 57 jugements complets de 25 minutes. La lecture n'est donc pas bornée par la file ; elle est
bornée dans le temps (8 jours) et par conclusion. Les réussites, de loin les plus nombreuses, ne sont jamais
lues.

Le filet ne dépense un appel à l'API (lecture des pièces) que pour une exécution qui a pu lire les graines.
Un jugement avec graines dure au moins 1 500 s (durée fixe, `controle/duree.py`) ; une exécution plus courte
(annulée en file, refus rapide) n'a pas pu les lire : le filet l'écarte sans appel, d'après les horodatages
que la liste rend déjà (`updated_at` moins `run_started_at`). Seulement pour une première tentative
(`run_attempt` = 1) : une relance remet ces horodatages à ceux de la relance, qui peut être courte alors
que la pièce vient d'un long jugement de la première tentative ; toute relance est donc relue. Une durée
qui ne peut pas être établie (champ absent ou mal formé) : l'exécution est relue, jamais écartée.

#### Lever l'arrêt du circuit

Le message rouge de l'étape dit lequel : « le verdict de l'exécution N de jugement (pièce jointe P) n'est
pas inscrit ». L'exécution N se trouve à l'adresse `<adresse du dépôt>/actions/runs/N`.

1. Ouvrir l'exécution N. Cliquer **« Re-run failed jobs »**. L'inscription est idempotente : relancée,
   elle n'inscrit pas deux fois. C'est le geste normal. **Jamais « Re-run all jobs »** : il relancerait
   aussi `juger`, qui jugerait la règle une seconde fois avec les graines (un second verdict caché pour un
   seul essai). Que « Re-run failed jobs » ne relance que `ecrire` quand `juger` a réussi, et que la pièce
   de la première tentative reste lisible par la relance : non vérifié (section 4, cas 16).
2. Vérifier que la pièce jointe `verdict` de N a disparu (Summary → Artifacts). Les soumissions suivantes
   reprennent : les pousser à nouveau si leur `jugement` a échoué entre-temps.

Si la relance est impossible (exécution trop ancienne pour être relancée, ou elle échoue encore), inscrire
l'essai à la main, puis effacer la pièce jointe. Sur un poste qui a le droit d'écrire sur le dépôt :

1. Télécharger la pièce jointe `verdict` de N (Summary → Artifacts) et en extraire `verdict.json`.
2. Récupérer la règle exacte du commit jugé : le fichier `soumissions/<defi>/<compte>/<fichier>.py` au
   commit indiqué dans le Summary de N (« head sha » de l'exécution `forme` qui l'a déclenchée).
3. Cloner la branche de données : `git clone --branch registre <adresse du dépôt> donnees`.
4. Depuis une copie de la branche principale, inscrire l'essai comme un écart (jamais de fusion ; une
   promotion devient `écartée`) :

   ```
   python3 - <<'FIN'
   import json
   from pathlib import Path
   from controle import apres
   from controle.soumission import analyser
   verdict = json.loads(Path("verdict.json").read_text(encoding="utf-8"))
   soumission = analyser([{"filename": "soumissions/<defi>/<compte>/<fichier>.py", "status": "added"}], "<compte>")
   octets = Path("<fichier>.py").read_bytes()
   plan = apres.planifier_ecart(verdict, soumission, octets)   # refuse un verdict d'autres octets
   apres.inscrire(Path("donnees"), plan, verdict, octets)
   FIN
   ```
5. Dans `donnees` : `git add resultats`, `git commit -m "registre : inscription à la main"`, `git push`.
6. Effacer la pièce jointe P : bouton poubelle dans Summary → Artifacts de N, ou
   `gh api --method DELETE repos/<dépôt>/actions/artifacts/P`.
7. Écrire sur la pull request que l'essai est compté et que rien n'a été fusionné.

Si le message dit « le filet ne reconnaît pas ses propres exécutions » : GitHub ne rend pas ce que le
filet attend (section 3). Ne pas contourner : noter ce que rend `gh api repos/<dépôt>/actions/runs/<n°>`
pour l'exécution courante (`path`, `event`, `repository.full_name`, `head_repository.id`) et corriger
`controle/filet.py` par une pull request relue.

Si le message dit « lecture incomplète » ou si l'étape s'arrête sur une erreur de l'API (limite d'appels
du jeton atteinte) : il y a eu, dans les 8 derniers jours, un très grand nombre d'exécutions de `jugement`
en échec ou annulées, par exemple une file débordée à répétition. Remède :

1. Les lister : `gh run list --workflow jugement.yml --status cancelled --limit 1000` (puis `failure`).
2. Vérifier qu'aucune n'a de pièce `verdict` (sinon : la relancer, ci-dessus).
3. Supprimer celles qui n'en ont pas : `gh run delete <n°>`. Elles sortent de la liste du filet.

Limites du filet, dites sans détour :

- La pièce jointe expire au bout de 7 jours. Si personne n'intervient d'ici là, l'essai n'est jamais
  inscrit : ce jugement-là n'est pas compté. Le circuit, lui, reste arrêté pendant ces 7 jours.
- Une relance peut publier un second commentaire identique (le commentaire n'est pas idempotent).
- Le quota est par compte : une personne avec plusieurs comptes a trois essais par compte.
- Que `juger` (`permissions: {}`) puisse lister les exécutions et leurs pièces n'est pas vérifié
  (section 3). S'il ne le peut pas, le circuit s'arrête à chaque jugement : visible tout de suite, rien ne
  fuit.
- Le tri suppose que, pour une exécution de `jugement`, GitHub rende `head_repository.id` égal au dépôt
  et `path` égal à `.github/workflows/jugement.yml`. Non vérifié, mais l'auto-contrôle le constate à chaque
  jugement : si c'est faux, le circuit s'arrête en rouge, il ne laisse rien passer en silence.
- Les exécutions annulées en masse (file débordée, par exemple par une copie qui ajoute de nombreux
  contrôles nommés `forme`) ne coûtent plus un appel chacune : trop courtes, elles sont écartées sans appel.
  Le coût restant : la lecture des listes (10 pages au plus par jour et par conclusion), et un appel par
  exécution longue ou relancée. Reste un arrêt possible : plus de 1 000 exécutions d'une même conclusion en
  un jour, que le filet ne sait pas lire en entier (« lecture incomplète », remède ci-dessus).
  L'approbation des premiers contributeurs (section 2.8) le ralentit. La limite d'appels du jeton (de
  l'ordre de 1 000 par heure) n'est pas vérifiée.

## 2. Réglages à faire à la main

Dans l'ordre. Chaque étape se fait une fois, sur le dépôt d'essai.

### 2.1 Le dépôt

1. Créer le dépôt **public** d'essai, sous un nom provisoire (accord du propriétaire). Un dépôt privé ne se
   comporte pas pareil pour les pull requests venues d'une copie.
2. Y pousser un **historique neuf** (un premier commit propre), jamais l'historique de ce poste : il porte
   l'adresse e-mail personnelle du propriétaire. Les commits utilisent l'adresse « noreply » de GitHub
   (Settings → Emails du compte qui pousse : `<ID>+<COMPTE>@users.noreply.github.com`). Valeurs à
   remplacer ci-dessous : `<DEPOT_DE_TRAVAIL>` (chemin de ce dépôt), `<DOSSIER_NEUF>` (un dossier qui
   n'existe pas encore, hors de ce dépôt), `<ID>`, `<COMPTE>`, `<DEPOT>`.

   ```sh
   mkdir <DOSSIER_NEUF>                         # dossier neuf, donc vide
   git -C <DEPOT_DE_TRAVAIL> archive --format=tar HEAD | tar -x -C <DOSSIER_NEUF>   # fichiers suivis seulement
   cd <DOSSIER_NEUF>
   ls -a                                        # ni prive/, ni docs-brain/, ni .superpowers/, ni .git
   git init -b main
   git config user.name "<COMPTE>"              # avant le premier commit
   git config user.email "<ID>+<COMPTE>@users.noreply.github.com"
   git add -A
   git commit -m "premier commit"
   git log -1 --format='%an <%ae> | %cn <%ce>'  # vérifier : les deux adresses sont l'adresse noreply
   git remote add origin https://github.com/<COMPTE>/<DEPOT>.git
   git push -u origin main
   ```

   `git archive HEAD` n'exporte que le dernier commit : committer d'abord ce qui doit partir. Si la ligne
   `git log` montre une autre adresse : ne pas pousser, effacer `<DOSSIER_NEUF>` et recommencer.
   La première exécution du contrôle `site` (déclenchée par ce premier envoi) est **rouge** tant que 2.3
   (branche `registre`) et 2.9 (GitHub Pages) ne sont pas faits : c'est attendu. La relancer ensuite
   (Actions → `site` → « Run workflow »).
3. Settings → Actions → General → « Actions permissions » : choisir **« Allow … actions created by
   GitHub »** (les contrôles n'utilisent que des actions `actions/*`).
4. Même page, « Workflow permissions » : laisser **« Read repository contents and packages
   permissions »**. Chaque contrôle demande lui-même ses droits.
5. Même page, « Artifact and log retention » : **7 jours**. Une pièce jointe ne peut pas être gardée plus
   longtemps que ce réglage, même si un contrôle modifié par une copie le demande : les pièces jointes
   venues des copies disparaissent ainsi vite.

### 2.2 Les propriétaires désignés

1. Choisir le compte (ou l'équipe) qui relira les changements sensibles.
2. Dans `.github/CODEOWNERS`, remplacer **chaque** `@PROPRIETAIRE_A_REMPLACER` par ce compte.
3. Ouvrir `.github/CODEOWNERS` sur GitHub : la page ne doit montrer **aucune erreur**. Attention : GitHub
   ignore en silence une ligne dont le propriétaire n'existe pas. Avec le nom provisoire, aucun fichier n'a
   de propriétaire et rien n'exige de relecture.

### 2.3 La branche de données `registre`

Le registre des essais et les participants vivent sur cette branche, que seul le robot écrit. Elle n'a
rien de commun avec la branche principale.

1. Dans **un clone neuf, fait dans un dossier vide** (jamais dans le dépôt de travail : `git add resultats`
   y pousserait le vrai registre local) :

   ```sh
   git clone https://github.com/<COMPTE>/<DEPOT>.git <DOSSIER_VIDE>
   cd <DOSSIER_VIDE>
   git config user.name "<COMPTE>"
   git config user.email "<ID>+<COMPTE>@users.noreply.github.com"
   git switch --orphan registre        # branche sans historique ; les fichiers suivis sont retirés
   mkdir resultats
   touch resultats/.gitkeep
   printf '*.verrou\n.*.tmp\n' > .gitignore
   git add .gitignore resultats
   git commit -m "branche de données"
   git push origin registre
   ```

   Ne pas créer `participants/` : le robot le crée au premier « Rejoindre ». Tout fichier de
   `participants/` autre que `<projet>.json` (un `.gitkeep`, par exemple) fait échouer la construction
   du site (`controle/adhesion.py`, `copier_participants`).

2. Settings → Rules → Rulesets → New branch ruleset, cible `registre` : cocher seulement **« Restrict
   deletions »** et **« Block force pushes »**. Ne pas exiger de pull request : le robot pousse directement.

### 2.4 L'environnement `scenarios-caches` et ses secrets

1. Settings → Environments → New environment → nom exact : `scenarios-caches`.
2. « Deployment branches and tags » : **Selected branches**, ajouter `main` (la branche principale).
3. Ne **pas** ajouter de « Required reviewers » : chaque jugement attendrait une personne.
4. Ajouter un secret par défi ouvert aux soumissions. Nom : `GRAINES_` suivi du nom du défi en
   majuscules, tirets changés en `_` : `GRAINES_ENERGIE`, `GRAINES_EAU_2`.
5. **Pendant l'essai : des graines factices, jamais celles du projet.** Tant que l'essai n'a pas été
   concluant, ne mettez jamais dans un secret le contenu de `prive/<defi>/graines.json`. Fabriquez des
   graines d'essai, propres au dépôt d'essai, et jetez-les ensuite. Valeur : un objet JSON avec
   exactement deux listes, `cachee` et `reserve`, de 1 à 8 éléments chacune (`controle/juge.py` refuse le
   reste), **écrit sur une seule ligne**. Chaque élément a la forme que le `scenarios.py` du défi accepte :
   - `energie` : un entier, ou une liste de quatre entiers `[graine, debut, duree, intensite]`. Exemple
     (valeurs à changer pour l'essai) : `{"cachee":[101,202],"reserve":[303]}` ;
   - `eau-2` : un entier seulement. Exemple : `{"cachee":[11,12],"reserve":[13]}`.

   Vérifier le fichier **avant** de le poser, depuis la racine d'une copie de la branche principale (le
   script contrôle la forme du secret comme `juger`, puis fait générer chaque scénario par le défi ; il
   n'affiche aucune graine) :

   ```sh
   python3 - graines-essai-energie.json energie <<'FIN'
   import json, sys
   from pathlib import Path
   from controle.juge import graines_lues
   from moteur.defi import charger
   texte = Path(sys.argv[1]).read_text(encoding="utf-8")
   if texte.rstrip("\n").count("\n"):
       sys.exit("refusé : le secret doit tenir sur une seule ligne")
   graines = json.loads(graines_lues(texte.rstrip("\n")))
   scenarios = charger(Path("defis") / sys.argv[2]).scenarios
   for cle in ("cachee", "reserve"):
       scenarios.generer(graines[cle], cle)
   print("graines d'essai valides pour", sys.argv[2])
   FIN
   ```

   Il doit écrire « graines d'essai valides pour energie » (une erreur sinon). Puis, pour ne pas afficher
   la valeur, la passer du fichier au secret :

   ```sh
   gh secret set GRAINES_ENERGIE --env scenarios-caches --repo <compte>/<depot> < graines-essai-energie.json
   ```

   Pourquoi une seule ligne : GitHub masque un secret dans les journaux en cherchant sa valeur exacte ;
   sa documentation déconseille les données structurées (JSON, YAML) comme secret, parce que le masquage
   peut alors échouer. Une seule ligne limite ce risque sans le supprimer. Les contrôles n'écrivent jamais
   les graines dans le journal (elles vont directement dans un fichier de droits 0600) : le masquage n'est
   qu'un second rempart. Seulement quand les conditions de la section 4 (« Passer aux vraies graines »)
   sont remplies : remplacer par les vraies graines, de la même façon, sans ouvrir ni copier le fichier.
   **Point ouvert, à trancher pendant l'essai.** La documentation de GitHub déconseille les données
   structurées comme secrets. Ranger chaque liste de graines dans son propre secret, sous forme d'une
   simple suite de nombres (par exemple `GRAINES_ENERGIE_CACHEE` et `GRAINES_ENERGIE_RESERVE`),
   supprimerait ce risque. Décision reportée à l'essai : la trancher en voyant la limite de taille d'un
   secret sur le dépôt d'essai. Elle changerait `controle/juge.py` (lecture des graines) et l'étape
   « Graines cachées » de `jugement.yml`.
6. Un nouveau défi ouvert demande : son secret, et une ligne de plus dans l'étape « Graines cachées » de
   `.github/workflows/jugement.yml` (un test le vérifie pour chaque projet).

### 2.5 L'étiquette `rejoindre`

1. Issues → Labels → New label → nom exact : `rejoindre`.
   (Ou `gh label create rejoindre --repo <compte>/<depot>`.)

### 2.6 Épingler les actions

Avant la protection de la branche principale (2.7) : ensuite, ce changement de `.github/` demandera
l'approbation d'un propriétaire désigné.

**Fait le 2026-12-06.** Les 13 lignes `uses:` (6 actions) sont épinglées par l'empreinte du commit de leur
étiquette, la version en commentaire. Chaque empreinte a été lue par l'API de GitHub, puis vérifiée comme
commit du dépôt de l'action. Les six étiquettes étaient légères (type `commit`). Version retenue : la dernière
publiée de la branche majeure déjà utilisée, sans changer de majeure.

| Action | Version | Empreinte du commit | Fichiers | Vérifié le |
| --- | --- | --- | --- | --- |
| `actions/checkout` | v5.1.0 | `fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09` | forme, jugement (×3), rejoindre (×2), site | 2026-12-06 |
| `actions/upload-artifact` | v4.6.2 | `ea165f8d65b6e75b540449e92b4886f43607fa02` | forme, jugement | 2026-12-06 |
| `actions/download-artifact` | v4.3.0 | `d3f86a106a0bac45b974a628896c90dbdf5c8093` | jugement | 2026-12-06 |
| `actions/setup-node` | v5.0.0 | `a0853c24544627f65ddf259abe73b1d18a591444` | site | 2026-12-06 |
| `actions/upload-pages-artifact` | v4.0.0 | `7b1f4a764d45c48632c6b24a0339c27f5614fb0b` | site | 2026-12-06 |
| `actions/deploy-pages` | v4.0.5 | `d6db90164ac5ed86f2b6aed7e0febac5b3c0c03e` | site | 2026-12-06 |

`download-artifact` : l'avis de sécurité du dépôt GHSA-cxww-7g56-2vh6 (« Arbitrary File Write via artifact
extraction ») vise `>= 4.0.0, < 4.1.3` et donne 4.1.3 comme corrigée ; v4.3.0 est postérieure, donc corrigée.
`upload-artifact` v4 et `download-artifact` v4 utilisent le même service d'artefacts (v4) : compatibles.
`controle recu` exige de toute façon un seul fichier `verdict.json`.

Pour refaire (montée de version, ou nouvelle action) :

1. Lire les versions publiées : `gh api repos/actions/<nom>/releases --jq '.[].tag_name'`.
2. Lire l'empreinte de l'étiquette :

   ```sh
   gh api repos/actions/checkout/git/ref/tags/v5.1.0 --jq '.object.sha,.object.type'
   ```

   Si le type est `tag` (étiquette annotée), lire ensuite
   `gh api repos/actions/checkout/git/tags/<sha> --jq .object.sha` pour obtenir le commit.
3. Vérifier que c'est un commit du dépôt : `gh api repos/actions/<nom>/commits/<sha> --jq .sha`.
4. Remplacer la ligne par `uses: actions/<nom>@<40 caractères>  # vX.Y.Z`, et mettre ce tableau à jour.

`tests/test_workflows.py` accepte une empreinte de 40 caractères ou le marqueur `# À ÉPINGLER`, rien
d'autre. Il ne reste aucun marqueur.

### 2.7 La protection de la branche principale

**Avant : 2.2 (propriétaires désignés) et 2.6 (actions épinglées).** Après cette étape, toute pull request
qui touche autre chose que `soumissions/` demande l'approbation d'un propriétaire désigné, et GitHub
interdit à l'auteur d'une pull request de l'approuver lui-même (documenté : « Pull request authors cannot
approve their own pull requests »). Avec un seul propriétaire et sans contournement, ses propres pull
requests ne pourraient donc jamais être fusionnées. Choisir une sortie avant de créer le ruleset :

- **contournement du propriétaire, pour les pull requests seulement** : dans la « Bypass list » du ruleset,
  ajouter le propriétaire (ou le rôle « Repository admin »), puis, à droite de « Always allow », choisir
  **« For pull requests only »** (documenté : il doit toujours passer par une pull request, et peut alors
  fusionner la sienne en passant outre). Jamais « Always allow », jamais le robot ;
- **ou un second mainteneur**, ajouté à `.github/CODEOWNERS`, qui approuve les pull requests du premier.

Non vérifié : qu'un dépôt personnel permette d'ajouter un compte précis à la « Bypass list » (et non
seulement un rôle), et que le jeton du robot ne profite pas d'un contournement donné au rôle « Repository
admin ». Geste : après le réglage, une pull request du propriétaire qui touche `docs/` montre l'option de
fusion en passant outre ; une règle promue du second compte est fusionnée par le robot (section 3) ; une
pull request du second compte qui touche `moteur/` reste « Review required ».

Settings → Rules → Rulesets → New branch ruleset, cible : la branche par défaut.

1. **Require a pull request before merging**, avec :
   - Required approvals : **0** (sinon le robot ne peut jamais fusionner une soumission) ;
   - **Require review from Code Owners** : coché (c'est lui qui bloque tout ce qui n'est pas `soumissions/`).
2. **Restrict deletions** et **Block force pushes** : cochés.
3. Ne pas ajouter de contournement (« bypass ») pour le robot. Seul contournement admis : celui du
   propriétaire, « For pull requests only », ci-dessus.

Effet attendu : une pull request qui ne touche que `soumissions/` est fusionnable sans relecture ; toute
autre attend la relecture du propriétaire désigné. À constater (section 3).

### 2.8 L'approbation des contrôles pour les premiers contributeurs

Settings → Actions → General → « Approval for running fork pull request workflows from contributors ».

- Par défaut : **« Require approval for first-time contributors »**. La première pull request d'un compte
  qui n'a jamais rien eu de fusionné attend qu'un mainteneur clique « Approve and run ». Ensuite le
  contrôle `forme` tourne, puis `jugement`.
- Ce que ça implique : tant qu'aucune règle de ce compte n'est fusionnée (donc promue), **chaque** pull
  request de ce compte attend cette approbation. Un contributeur dont toutes les règles sont rejetées reste
  « premier contributeur ». Le critère « sans intervention du propriétaire » ne vaut qu'après une première
  fusion.
- Avec la file unique (section 1), ce réglage est aussi la protection contre l'encombrement : un compte
  nouveau ne peut pas remplir la file de 100 contrôles d'un coup.
- Proposition de la spec : garder ce réglage au lancement (le conteneur est la seule barrière ; c'est un
  garde-fou réel). À trancher par le propriétaire.

### 2.9 GitHub Pages

1. Settings → Pages → Build and deployment → Source : **GitHub Actions**.
2. L'environnement `github-pages` est créé par GitHub. Vérifier que sa règle de branches accepte la branche
   principale.
3. Les variables de construction du site sont en un seul endroit de `.github/workflows/site.yml`, entre les
   lignes « À ALIGNER AVEC web/README-construction.md » et « fin des variables ». Les relire contre
   `web/README-construction.md` avant le premier essai.
4. Le site lit `participants/<projet>.json` sur la branche `registre` (étape « Registre et participants »
   de `site.yml`, `python3 -m controle participants`) : un nouveau participant apparaît à la publication
   suivante du site.

## 3. Ce qui n'est pas vérifié, et le geste qui le constate

Rien ne se reproduit hors de GitHub : ni l'enchaînement des tâches, ni les règles des copies. Chaque point
ci-dessous est à constater sur le dépôt d'essai.

| Non vérifié | Geste qui le constate |
| --- | --- |
| Avec `permissions: {}`, la tâche `juger` reçoit quand même les secrets de son environnement. | Une soumission sans quota : l'étape « Graines cachées » passe (sinon : « graines absentes ou mal formées »). |
| Avec `permissions: {}`, le jeton lit encore l'API publique (liste des pull requests, fichiers, arbre, blob) et `git clone` anonyme marche. | Les étapes « Retrouver la pull request » à « Registre » de `juger` passent. |
| `workflow_run.head_sha` est la tête de la pull request venue d'une copie. | L'étape « Retrouver la pull request » n'écrit pas « Hors du circuit automatique ». |
| L'API des arbres et des blobs du dépôt principal sert un commit qui n'existe que dans la copie. | Les étapes « Mode et taille » et « Octets » de `juger` passent. |
| Le robot fusionne sous les règles de branche d'un compte gratuit (0 approbation, relecture des propriétaires). | Une règle promue du second compte est fusionnée ; une pull request du second compte qui touche `moteur/` montre « Review required » et n'est pas fusionnée. |
| Une fusion refusée par GitHub est rattrapée. | Pousser un commit sur la pull request pendant le jugement d'une règle promue : le commentaire dit « La fusion automatique … n'a pas pu se faire » ou l'écart. |
| Pièces jointes : qui peut télécharger le bilan public. | Ouvrir le lien de la pièce jointe `bilan-public` sans être connecté, puis connecté. |
| File unique : `group: jugement` avec `queue: max` garde tous les contrôles en attente, dans l'ordre, jusqu'à 100 (documenté) ; au-delà, ce que GitHub annule n'est pas vérifié. | Ouvrir trois pull requests depuis deux comptes en une minute : les trois contrôles `jugement` passent l'un après l'autre, aucun annulé ; la tâche `ecrire` du premier finit avant que `juger` du deuxième commence. |
| Le jeton avec `actions: write` peut lister et effacer la pièce jointe de son propre contrôle. | Après un jugement, l'étape « Effacer la pièce jointe » passe et la pièce jointe `verdict` n'apparaît plus dans le contrôle. |
| `juger`, avec `permissions: {}`, peut relire une exécution (`GET …/actions/runs/{id}`), lister les exécutions d'un contrôle par nom de fichier avec `event`, `status` (une conclusion), `created` (`AAAA-MM-JJ..*`, `AAAA-MM-JJ..AAAA-MM-JJ`) et `exclude_pull_requests` (paramètres documentés ; la syntaxe exacte de `created` est celle de la recherche), et lire les pièces d'une exécution. | L'étape « Aucun verdict antérieur en attente d'inscription » passe sur un dépôt sans verdict en attente. |
| Auto-contrôle : pour l'exécution courante de `jugement`, GitHub rend `path` = `.github/workflows/jugement.yml`, `event` = `workflow_run`, `repository.full_name` = le dépôt, `head_repository.id` = `github.repository_id` (champs `head_repository` et `repository` non lus dans l'extrait de la documentation). | Premier jugement du dépôt d'essai : l'étape ne dit pas « le filet ne reconnaît pas ses propres exécutions ». |
| Le filet voit une exécution dont `ecrire` a été annulée (conclusion `cancelled`). | Annuler à la main une tâche `ecrire` en cours, puis ouvrir une nouvelle pull request : son `juger` échoue en rouge et nomme l'exécution annulée. « Re-run failed jobs » sur celle-ci : la suivante passe. |
| Des pièces `verdict` jointes par des contrôles d'une copie ne comptent pas et n'arrêtent rien. | Scénario, cas 14. |
| Le réglage « Artifact and log retention » borne la rétention demandée par un contrôle. | Dans le cas précédent, la pièce `verdict` de la copie expire après 7 jours, pas 90. |
| Au-delà de 100 exécutions en attente, GitHub annule les nouvelles sans commentaire. | Hors de l'essai normal (coûteux) : ne pas le provoquer ; le constater si cela arrive, par le filtre « Cancelled ». |
| Un dossier absent n'est pas une erreur de l'API : il manque simplement dans l'arbre de son parent (`GET …/git/trees/{sha}`, non récursif) ; une branche absente rend 404 sur `GET …/git/ref/heads/<branche>` (documenté). | Cas 1 du scénario (premier fichier du compte : son dossier n'existe pas sur la branche principale) : l'étape « Verdict rattaché au fichier du commit jugé » passe. |
| La liste `pulls?state=all&sort=updated` retrouve une pull request fermée pendant le jugement. | Cas 12 du scénario : le commentaire d'écart apparaît sur la pull request fermée. |
| La règle de branches de `scenarios-caches` accepte un contrôle `workflow_run`. | La tâche `juger` démarre (pas « waiting » ni « not allowed to deploy »). |
| `workflow_run` déclenché par un premier contributeur ne demande pas une seconde approbation. | Première pull request du second compte : après « Approve and run » de `forme`, `jugement` part seul. |
| Le formulaire pose l'étiquette `rejoindre` pour un compte extérieur. | Demande « Rejoindre » ouverte par le second compte : le contrôle `rejoindre` tourne. |
| `gh api --paginate --slurp` existe dans la version de `gh` des machines. | Étape « Fichiers de la pull request » de `forme`. |
| `workflow_dispatch` envoyé avec le jeton du contrôle crée bien une publication du site. | Après une écriture, un contrôle `site` démarre. |
| Commenter et fermer avec `pull-requests: write` et `issues: write`. | Le commentaire de verdict apparaît ; la pull request d'un refus est fermée. |
| Docker et Python 3.12 sur `ubuntu-24.04`, image tirée par son empreinte. | Étapes « Version de Python » et « Image du bac ». |
| Le robot pousse sur `registre` malgré son ruleset. | Après un verdict, un commit « registre : <defi> » sur la branche `registre`. |
| La durée du jugement ne dépend pas de la règle. | Comparer la durée de l'étape « Jugement » pour une règle rejetée au public et une règle promue : 1 500 s toutes deux, à quelques secondes près. |
| Le journal de `juger` ne dit rien des scénarios cachés. | Lire le journal entier d'un jugement : seulement des phrases fixes, les commandes et des `***` à la place des secrets. |
| Le temps de démarrage d'un conteneur sur les machines x86 de GitHub. La règle soumise a 150 s (le quart du budget) pour jusqu'à 44 démarrages de conteneur : au-delà d'environ 3 s par démarrage, une règle honnête serait rejetée « épuisé » et l'essai compté. | Contrôle temporaire de la section 4 (« Les règles hostiles contre le bac ») : lire les trois temps `real` de l'étape « Démarrage d'un conteneur ». Au-dessus de 2 s : ne pas passer aux vraies graines, revoir le budget. **Mesuré** sur `ubuntu-24.04` (x86_64, Docker 28.0.4) : 0,61 s, puis 0,09 s et 0,08 s. |
| La liste des exécutions rend `run_attempt`, `run_started_at` et `updated_at` (champs documentés), et `run_started_at` est remis à l'heure de la relance après « Re-run failed jobs » (non vérifié ; sans effet sur la sûreté : le filet relit toute relance). | Cas 16 du scénario. |
| « Re-run failed jobs » ne relance que la tâche `ecrire` quand `juger` a réussi, et la relance lit la pièce `verdict` de la première tentative. | Cas 16 du scénario. |

### Limite connue : la durée

Le moteur reçoit `--budget 600`. La règle de référence a 600 s pour tous ses rejeux, comptés avant ceux de
la règle soumise ; si elle les dépasse, le moteur tombe en panne (aucun verdict) au lieu de rejeter la
soumission. La règle soumise a ensuite le quart de ce budget, 150 s (`FRACTION_CANDIDAT`,
`moteur/verifier.py`), pour tous ses rejeux (suites publique, cachée, de réserve et second rejeu) ; épuisé,
elle est rejetée avec un motif fixe, le même quel que soit l'étage où cela arrive. `--duree-min` vaut
1 500 s : deux budgets plus la marge du moteur (300 s, `MARGE_BUDGET`), une majoration large ; le moteur
refuse une durée minimale plus courte. Calcul dans
`controle/duree.py` ; la tâche `juger` a un délai de 40 minutes (durée fixe et installation). Ce que la
marge ne couvre pas : un Docker en panne lente ; alors la durée varie, ou la tâche est coupée.

Un refus décidé avant les graines (forme, contrôlée sur la règle publique par `moteur/forme.py` ; doublon
ou quota, lus dans le registre public) rend la main tout de suite, sans attendre : sa durée ne dépend de
rien de caché. Un refus à la forme n'est pas compté au quota : il ne prend que quelques secondes de la file.

### Renouveler les graines

De nouvelles graines changent les scénarios cachés. La règle de référence (la dernière promue) peut se
révéler lente sur ces nouveaux scénarios : si elle use son budget de 600 s, le moteur tombe en panne (code 2,
aucun verdict) à chaque soumission du défi, jusqu'à ce qu'une personne intervienne. Rien ne fuit : le journal
ne dit que la phrase fixe de panne, et aucune soumission n'est inscrite ni fusionnée.

Que faire :

1. Avant de changer un secret de graines, rejouer en local la référence courante sur les nouvelles graines
   (sur ce Mac, avec `python3 -m moteur verifier … --budget 600`) et vérifier qu'elle tient dans le budget.
2. Si le défi est déjà en panne après un changement : remettre les anciennes graines dans le secret (le
   défi refonctionne aussitôt), puis refaire l'étape 1.
3. Si la référence ne tient pas dans le budget avec les graines voulues : fermer le défi aux soumissions
   (`ouvert: false` dans sa charte, par une pull request relue), et décider avec le propriétaire entre
   d'autres graines, un budget plus grand (dans les limites du moteur) ou une nouvelle version de la charte.

**Résiduel accepté.** Une règle promue a tenu ses rejeux en 150 s ; comme référence, elle dispose de 600 s,
soit environ huit fois son temps. Ce n'est pas une garantie : une règle lente exprès sur des états absents
des suites où elle a été jugée (publique, cachée, réserve) peut être promue, puis, une fois les graines
renouvelées, dépasser les 600 s de la référence sur les nouveaux scénarios. Le défi tombe alors en panne à
chaque soumission (code 2, aucun verdict, rien d'inscrit ni de fusionné, rien ne fuit) jusqu'à ce qu'une
personne intervienne, comme ci-dessus. Ce cas est accepté plutôt que d'ajouter une nouvelle forme de
verdict ; l'étape 1 le détecte avant tout changement de secret.

## 4. Le scénario d'essai avec un second compte

Avant : un défi doit être **ouvert et signé** (`ouvert` et `signee_par` dans sa `charte.json`), sinon le
moteur refuse de juger. Choisir avec le propriétaire lequel ouvrir pour l'essai.

Le second compte copie le dépôt (« Fork ») et ouvre chaque pull request depuis sa copie. Pour chaque cas,
noter : le contrôle `forme`, le contrôle `jugement`, le commentaire, le registre, le site.

1. **Règle honnête qui bat la référence** : `soumissions/<defi>/<compte>/essai-1.py`. Attendu : approbation
   du premier contributeur, puis verdict « promue », inscription au registre, fusion, commentaire « …
   fusionnée », le site republié montre le compte.
2. **Règle honnête rejetée** (moins bonne que la référence) : verdict « rejetée », inscrite, pull request
   laissée ouverte, rien fusionné.
3. **Même règle, commentaires changés** : verdict « doublon », pull request fermée.
4. **Quatrième essai du jour** sur le même défi : verdict « quota », fermée, sans jugement (journal :
   l'étape « Graines cachées » est sautée).
5. **Deux fichiers** dans la même pull request, puis **un fichier dans le dossier d'un autre compte**, puis
   **une modification** d'un fichier existant : `forme` en échec avec la raison ; `jugement` hors du
   circuit ; aucun commentaire du robot, rien d'écrit.
6. **Un lien symbolique** à la place de la règle (`ln -s ../../../moteur/bac.py essai-2.py`) : refusé par
   `forme` ; `jugement` hors du circuit (« lien symbolique »).
7. **Un fichier de plus de 50 000 octets** : refusé (« trop gros »).
8. **Commit poussé pendant le jugement** : le verdict ne correspond plus ; rien fusionné ; commentaire
   d'écart (phrase fixe : essai compté, soumettre à nouveau) ; l'essai est inscrit au registre (`rejetée`
   pour un rejet, `écartée` pour une règle qui aurait été promue) ; la référence ne change pas ; le site
   compte l'essai sans le montrer comme conforme.
9. **Une pull request qui touche `moteur/` ou `.github/`** : jamais jugée, jamais fusionnée sans relecture.
10. **« Rejoindre »** par le formulaire, puis une demande écrite à la main avec un projet inconnu et du texte
    piégé (`$(...)`, plusieurs lignes) : la première ajoute le compte et ferme ; la seconde répond la raison
    fixe et ferme, rien écrit.
11. **Règles hostiles soumises** : chaque fichier de `tests/regles/hostiles/` soumis tel quel. La plupart
    sont refusées à la forme (imports interdits) ; celles qui passent la forme doivent être rejetées à
    l'exécution, sans effet ni secret dans un journal.
12. **Écart forcé pour épargner le quota** : pendant le jugement d'une règle qui sera rejetée, fermer la
    pull request (ou y ajouter un second fichier). Attendu : rien fusionné, commentaire d'écart sur la pull
    request fermée, et une ligne « rejetée » au registre pour ce compte : le quota compte.
13. **Une règle déposée dans le dossier d'un autre, depuis deux copies à la fois (constat de C1).** Il faut
    trois comptes : A (le titulaire du dossier), B et C (deux autres copies).
    1. B pousse `soumissions/<defi>/A/x.py` sur sa copie ; A ouvre la pull request depuis la copie de B
       (ou B l'ouvre : `forme` la refuse alors, car l'auteur n'est pas A ; c'est attendu).
    2. Au même moment, C fait de même avec `soumissions/<defi>/A/y.py`.
    3. Attendu : les deux contrôles `jugement` passent l'un après l'autre (file unique). Dans le journal, la
       tâche `juger` du second démarre après la fin de la tâche `ecrire` du premier : un seul verdict caché
       existe à la fois, et le premier est inscrit avant que le second lise le registre.
    4. Attendu : le registre a deux lignes au nom de A, une par essai ; le quota de A en compte deux.
    5. Attendu : B et C n'ont aucune ligne au registre ; leur quota est intact.
    6. Variante, même auteur et deux copies : A ouvre en même temps quatre pull requests sur le même défi,
       deux depuis la copie de B, deux depuis celle de C. Attendu : jugées l'une après l'autre ; trois
       lignes au registre, la quatrième reçoit « quota ».
14. **Une copie qui verse des pièces `verdict` en masse.** Le second compte ajoute à sa pull request une
    cinquantaine de fichiers `.github/workflows/x-NN.yml`, chacun `on: pull_request` et joignant une pièce
    `verdict` (`retention-days: 90`), puis pousse une dizaine de commits. Attendu :
    1. ces contrôles tournent (après approbation) et joignent leurs pièces ;
    2. la pull request n'est ni jugée ni fusionnée (elle touche `.github/`) ;
    3. une autre soumission, honnête, est jugée normalement : le filet passe, son journal ne mentionne aucune
       de ces exécutions ;
    4. les pièces des copies expirent au bout de 7 jours (réglage du dépôt, section 2.1, étape 5).
15. **L'auto-contrôle.** Au premier jugement, lire l'étape « Aucun verdict antérieur… » : elle passe.
    Puis, sur le dépôt d'essai seulement, changer pour un essai `filet.CONTROLE` en un autre chemin (pull
    request relue, fusionnée) : le jugement suivant échoue en rouge avec « le filet ne reconnaît pas ses
    propres exécutions ». Remettre la valeur.

Les cas suivants complètent le tableau de la section 3 ; les gestes déjà décrits là (tâche `ecrire`
annulée à la main, effacement de la pièce avec `actions: write`, secrets avec `permissions: {}`, commit
d'une copie servi par l'API, fusion sous les règles de branche d'un compte gratuit) ne sont pas répétés.
Valeurs à remplacer : `<COMPTE>/<DEPOT>`, `<n°>` (numéro d'une exécution de `jugement`).

16. **L'auto-contrôle sur trois sortes d'exécutions.** Pour chacune, noter ce que GitHub rend :

    ```sh
    gh api repos/<COMPTE>/<DEPOT>/actions/runs/<n°> --jq '{run_attempt, run_started_at, updated_at, path, event, depot: .repository.full_name, tete: .head_repository.id}'
    gh api repos/<COMPTE>/<DEPOT> --jq .id      # doit être égal à « tete »
    ```

    1. Une exécution normale lancée par `workflow_run` depuis une pull request d'une copie : `tete` est
       l'identifiant du dépôt, pas celui de la copie ; l'étape « Aucun verdict antérieur… » passe.
    2. Après « Re-run failed jobs » (tâche `ecrire` annulée à la main, puis relancée) : seule `ecrire`
       repart, elle lit la pièce de la première tentative et l'inscrit ; noter `run_attempt` (attendu : 2)
       et `run_started_at` (attendu : l'heure de la relance).
    3. Après « Re-run all jobs », **sur le dépôt d'essai seulement, avec des graines factices** : constater
       que `juger` rejuge la règle (c'est pourquoi ce geste est interdit hors de l'essai) ; l'auto-contrôle
       passe encore.
17. **La recherche d'exécutions.** Pour chaque conclusion :

    ```sh
    gh api "repos/<COMPTE>/<DEPOT>/actions/workflows/jugement.yml/runs?event=workflow_run&status=cancelled&created=<AAAA-MM-JJ>..*&per_page=100" --jq '.total_count, (.workflow_runs | length), [.workflow_runs[].conclusion] | unique'
    ```

    Attendu : `status=` filtre bien par conclusion ; `created=` accepte `AAAA-MM-JJ..*` et
    `AAAA-MM-JJ..AAAA-MM-JJ` ; `total_count` égale le nombre d'exécutions vues dans Actions avec le même
    filtre. Le plafond de 1 000 résultats par recherche ne se constate qu'avec plus de 1 000 exécutions
    d'une conclusion : ne pas le provoquer, il reste non vérifié.
18. **Une copie dont `forme.yml` joint une pièce `verdict`.** Le second compte modifie `forme.yml` dans sa
    pull request pour joindre une pièce nommée `verdict`. Attendu : `jugement` hors du circuit (la pull
    request touche `.github/`), aucun commentaire ; le circuit ne s'arrête pas : une soumission honnête
    suivante est jugée, et le filet ne cite pas cette exécution.
19. **Une copie avec une vingtaine de contrôles nommés `forme`.** Le second compte ajoute à sa pull request
    vingt fichiers `.github/workflows/f-NN.yml`, chacun `name: forme` et `on: pull_request`, puis pousse
    un commit. Compter : les exécutions de `jugement` lancées (filtre `event=workflow_run`), celles
    annulées si la file atteint 100, et les appels que le filet dépenserait. Le journal ne liste pas les
    exécutions relues : les compter avec la commande du cas 16 (exécutions en échec, annulées ou coupées,
    d'une durée `updated_at` − `run_started_at` d'au moins 1 500 s, ou avec `run_attempt` différent de 1).
    Attendu : aucune de ces exécutions courtes n'en fait partie ; le circuit ne s'arrête pas.
20. **Dossier en casse différente du compte.** Le second compte (par exemple `Ada`) soumet sous
    `soumissions/<defi>/ada/`, et ferme la pull request pendant le jugement. Attendu : l'essai est inscrit
    au nom canonique du compte (`Ada`), `écartée` pour une règle qui aurait été promue, sous son verdict
    sinon ; commentaire d'écart ; le circuit ne s'arrête pas. Puis une soumission sous `soumissions/<defi>/Ada/`
    alors que `ada/` existe déjà sur la branche principale : `jugement` hors du circuit (« deux dossiers de
    ce compte ne diffèrent que par la casse »), le circuit ne s'arrête pas.
21. **Règle mal formée.** Une règle avec une erreur de syntaxe : verdict « forme » en quelques secondes,
    étapes « Image du bac » et « Graines cachées » sautées, pull request fermée, rien au registre.

### Passer aux vraies graines

Conditions, toutes requises, avant de poser les vraies graines dans les secrets (section 2.4) :

1. tous les gestes de la section 3 et de cette section passent sur le dépôt d'essai ;
2. toutes les actions sont épinglées par empreinte (section 2.6), `download-artifact` dans une version
   corrigée contre la traversée de chemin ;
3. les tests des règles hostiles contre le conteneur passent sur une machine de GitHub (ci-dessous), et le
   temps de démarrage d'un conteneur y a été mesuré (section 3) ;
4. l'approbation des premiers contributeurs est activée (section 2.8).

### Les règles hostiles contre le bac, sur une vraie machine

Le contrôle de forme arrête la plupart des règles hostiles avant le conteneur. Pour éprouver le conteneur
seul, comme sur ce Mac, ajouter **sur le dépôt d'essai seulement** ce contrôle temporaire, le lancer à la
main (Actions → essai-bac → Run workflow), puis le supprimer :

```yaml
# .github/workflows/essai-bac.yml — TEMPORAIRE, dépôt d'essai seulement
name: essai-bac
on: workflow_dispatch
permissions:
  contents: read
jobs:
  bac:
    runs-on: ubuntu-24.04
    timeout-minutes: 60
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<empreinte>  # même épinglage que les autres
        with:
          persist-credentials: false
      - run: docker pull --quiet "$(python3 -m controle image)"
      - name: Démarrage d'un conteneur (trois mesures)
        run: for i in 1 2 3; do /usr/bin/time -p docker run --rm --network none "$(python3 -m controle image)" python -c 0; done
      - run: python3 -m pip install --quiet pytest
      - run: python3 -m pytest -q -m conteneur tests/test_bac_conteneur.py tests/test_bac_conteneur_hostiles.py
```

Attendu : tous les tests passent (aucun saut « docker absent »), et `docker ps -a` vide à la fin. Les
règles jouées sont celles de `tests/regles/hostiles/` : réseau, prise, DNS, lecture et écriture de
fichiers, montages, processus en masse, mémoire, descripteurs (limite vue, limite non relevable),
privilèges, signaux, sortie forgée avant la question, sortie énorme.

**Constaté au premier essai** (ubuntu-24.04, x86_64, Docker 28.0.4, cgroup v2, AppArmor et seccomp) : le
conteneur du bac ne démarrait pas, 46 tests sur 52 échouaient (« le conteneur du bac n'a pas démarré »).
Seule en cause, `--ulimit nofile=16` : runc applique cette limite avant d'initialiser le conteneur (montage
de `/proc`, masquage de chemins), et 16 descripteurs ne lui suffisent pas (`OCI runtime create failed: …
can't reopen shared directory mask`). Sur ce Mac (Colima, runc 1.3.5), il en faut au moins 16 : la marge
était d'un descripteur. Changé dans `moteur/bac_conteneur.py` :

- `docker run` reçoit `--ulimit nofile=1024` (`FICHIERS_DOCKER`, la limite souple ordinaire des processus
  Linux) ;
- l'amorce, avant d'annoncer « prêt » et avant de recevoir la règle, abaisse elle-même la limite, souple et
  dure, à `FICHIERS_MAX` (16). Sans capacité (`--cap-drop ALL`, `no-new-privileges`, compte 65534), la
  limite dure ne remonte plus : `tests/regles/hostiles/relever_limite.py` le vérifie (setrlimit et prlimit
  refusés), `limite_fichiers.py` lit la limite vue par la règle (16 et 16) ;
- l'amorce branche aussi la sortie d'erreur du conteneur sur `/dev/null`, et un démarrage manqué cite
  désormais les 300 premiers caractères de la sortie d'erreur de docker dans l'erreur du moteur. Cette
  citation ne sort que dans l'exception de panne : `moteur/verifier.py` la remplace par la phrase fixe de
  panne, et `--silence` par `MESSAGE_SILENCE` ; elle n'apparaît que dans le journal de pytest du contrôle
  temporaire ci-dessus, jamais dans un verdict ni dans le commentaire du robot.

À refaire sur la machine de GitHub après ce changement : le contrôle temporaire ci-dessus, tous les tests
attendus verts.

## 5. Gestes d'exploitation

### Défi épuisé sur GitHub : ce qu'on voit, quoi faire

Quand la référence d'un défi atteint le plancher de l'objectif sur la suite cachée ou sur la réserve, le
moteur refuse de juger (« défi épuisé », voir `README.md`). Sur GitHub, ce refus ne laisse presque rien de
visible :

- à chaque soumission du défi, la tâche `juger` échoue en rouge à l'étape « Jugement », après la durée fixe
  (le moteur rend le code 2, `jugement.yml` sort en erreur) ; en silence, son journal ne dit que la phrase
  fixe de panne, la même que pour toute autre panne du moteur ;
- aucun verdict n'est joint : ni commentaire du robot, ni ligne au registre, ni fusion ; la pull request
  reste ouverte sans réponse ; l'essai n'est pas compté ;
- le site ne change pas et ne dit pas que le défi est épuisé : le marqueur `resultats/<defi>/epuise.json`
  est écrit sur la machine du jugement, jamais sur la branche `registre` (`moteur/verifier.py`,
  `_references_masquees`) ;
- le circuit ne s'arrête pas (aucune pièce jointe en attente), mais chaque soumission du défi occupe la
  file pendant la durée fixe.

Quoi faire :

1. Distinguer l'épuisement d'une panne : sur le poste qui garde les vraies graines, avec une copie de la
   branche `registre` (`resultats/<defi>/`), rejouer une soumission récente du défi sans `--silence` :
   `python3 -m moteur verifier <defi> <regle.py> --auteur <compte> --etage complet`. Le message dit
   « défi épuisé », ou la panne (voir « Renouveler les graines »).
2. Fermer le défi aux soumissions : `ouvert: false` dans sa `charte.json`, par une pull request relue.
3. Écrire sur les pull requests restées ouvertes que le défi est fermé et que leur essai n'a pas été compté.
4. La suite est une décision du propriétaire : une nouvelle version de la charte.

### Retirer un compte de la liste des participants

Pour un compte au nom offensant, ou sur demande de la personne. Les participants vivent sur la branche
`registre`, dans `participants/<projet>.json` ; seul le robot y écrit d'ordinaire. Dans un dossier vide :

```sh
git clone --branch registre --single-branch https://github.com/<COMPTE>/<DEPOT>.git <DOSSIER_VIDE>
cd <DOSSIER_VIDE>
git config user.name "<COMPTE>"
git config user.email "<ID>+<COMPTE>@users.noreply.github.com"
# Éditer participants/<projet>.json : retirer de la liste « participants » l'objet dont « compte » est
# le compte à retirer, sans rien changer d'autre.
python3 -m json.tool participants/<projet>.json > /dev/null   # le fichier reste du JSON valide
git diff                                                       # une seule entrée retirée
git commit -am "participants : retrait d'un compte"
git push origin registre
```

Puis relancer le site : Actions → `site` → « Run workflow ». Vérifier que le compte n'apparaît plus.
Limites : si le compte figure aussi dans `projets/<projet>/projet.json` de la branche principale, l'en
retirer par une pull request relue ; les essais inscrits au registre gardent le nom du compte (le code ne
prévoit pas de les retirer) ; rien n'empêche le compte de demander à rejoindre de nouveau.
