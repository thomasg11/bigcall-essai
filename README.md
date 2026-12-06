# Laboratoire ouvert

Moteur de vérification de règles de décision soumises à des **défis fictifs** : chaque défi est un petit
simulateur (bassin d'eau, réseau d'énergie…) inventé pour l'exercice, qui ne décrit aucune situation réelle.
Le moteur charge un défi par son chemin, valide sa charte, rejoue une règle sur des scénarios publics et cachés,
puis rend un verdict.

Bibliothèque standard Python seulement (3.12). Les contrôles GitHub (`.github/workflows/`, `controle/`) sont
écrits et testés sur un poste, mais n'ont encore jamais tourné sur GitHub : voir
`docs/mise-en-place-github.md`.

## Lancer les tests

Depuis la racine du dépôt :

```sh
python3 -m pytest
```

## Deux conséquences du règlement des défis

**Défi épuisé, référence au plancher.** L'objectif se juge sur le pire épisode, et la règle promue devient
la référence. Quand la référence atteint le plancher de l'objectif (0 pour un objectif à réduire) sur la
suite cachée ou sur la réserve, plus aucune règle ne peut être promue. Le moteur le constate avant de juger
le candidat : il rejoue la référence sur ces deux suites et, si elle y est au plancher, répond « défi
épuisé » (code 2, message sur la sortie d'erreur comme tout refus du moteur), sans compter l'essai, sans
ligne au registre ni verdict, sans brûler l'empreinte. Ce constat ne dépend pas du candidat ; il révèle
seulement que l'objectif de la référence vaut 0 sur une suite masquée, sans dire laquelle ni aucun chiffre.
En local, le marqueur `resultats/<defi>/epuise.json` (référence et version de charte, rien d'autre) le
fait savoir à la page locale (`site/`), qui ne rejoue rien. Il est posé au constat, et au mieux dès qu'une
promotion met la référence au plancher ; il n'est retiré qu'à la vérification complète suivante qui ne
constate plus l'épuisement. La page locale l'ignore s'il ne nomme plus la référence et la version de charte
courantes. Si les graines sont renouvelées sans changer de version, elle peut donc afficher « épuisé » à
tort jusqu'à la prochaine soumission. La vérification `--etage public` ne lit pas les graines et ne fait pas
ce constat. **Sur GitHub, ce marqueur n'atteint jamais la branche `registre`** : le refus « défi épuisé »
arrête la tâche `juger` en rouge, sans verdict, donc sans commentaire ni inscription, et le site publié ne
change pas (voir `docs/mise-en-place-github.md`, « Défi épuisé sur GitHub »).
La suite est une décision humaine : une nouvelle version de la charte. Le plancher est 0 de la mesure de
l'objectif, quelle qu'elle soit (compte de jours ou quantité) ; pour un objectif « toutes zones » sur une
mesure par zone, dont la valeur par scénario est la somme des zones, il faut que cette somme soit nulle dans
chaque scénario de la suite : plus aucun manque nulle part. Le plancher au-dessus de 0 (le
minimum que le scénario le plus dur impose) reste indétectable : seule une série de rejets pour « objectif
non réduit » le laisse deviner.

**Second rejeu avant promotion.** Une règle admise partout est rejouée une seconde fois sur chaque suite ; si
les bilans diffèrent, elle est rejetée avec `"reproductible": false` dans le verdict, sans chiffre ni étage.

**L'empreinte suit le code.** L'empreinte est celle du code normalisé : espaces et commentaires n'y comptent
pas, tout le reste si (une docstring, un nom de variable, une instruction sans effet). Une règle retouchée
ainsi n'est pas un doublon. Ce n'est donc pas l'empreinte qui limite les resoumissions, c'est le quota de
trois essais jugés par jour et par auteur.

## Bac à sable des règles

**Avertissement.** Ce bac offre une isolation de niveau « bonne volonté renforcée », sur macOS, avec
un outil qu'Apple déclare obsolète (`sandbox-exec`). Il ne doit pas recevoir la règle d'un inconnu
sur un poste personnel tant qu'une relecture de sécurité indépendante ne l'a pas validé ; l'étape
GitHub fera tourner les règles sur une machine jetable. Il convient aux règles du propriétaire et des
agents du projet, passées d'abord par le contrôle de forme (`moteur/forme.py`).

Chaque règle tourne dans un processus enfant lancé par `/usr/bin/sandbox-exec`, avec un
environnement vidé, 2 s par jour (écriture de l'état comprise), 60 s par scénario et 30 s de
processeur. Le bac copie la règle et l'ouvrier dans un dossier de travail neuf et les lance depuis
là. Le profil part de `(deny default)`. Sans `sandbox-exec`, ou si le profil ne laisse pas tourner
une règle triviale, le bac refuse de démarrer (`RuntimeError`). Ce qui suit ne dit que ce que les
tests de `tests/test_bac.py` et `tests/test_bac_natif.py` prouvent sur ce Mac.

### Refusé, prouvé par un test

Les tests « en profondeur » rejouent l'attaque avec un profil privé de la mesure sur le code natif
(`ctypes` disponible), pour montrer que la couche suivante tient seule.

- Code natif hors liste blanche (`ctypes`, `_ctypes`, `socket`, `select`, `mmap`, `resource`,
  `fcntl`, `_posixsubprocess`, `_sqlite3`…), par import ou par chargement direct du fichier :
  `test_code_natif_refuse` ; hors liste noire aussi (`_testcapi`, `_testinternalcapi`,
  `_xxsubinterpreters`, `array`, `_struct`, `_json`, `_pickle`), par import et par
  `_imp.create_dynamic` : `test_extension_hors_liste_noire_refusee`. Seules `math`, `_random`,
  `_sha2` et `_contextvars` se chargent : `test_extensions_chargeables_exactement_la_liste_blanche`
  tente chaque `.so` de `lib-dynload` dans le bac et compare les réussites à la liste blanche.
- Paquets tiers (`site-packages`) : `test_paquets_tiers_illisibles`.
- Réseau : `test_connexion_bloquee`, `test_connexion_bloquee_en_profondeur`.
- Création de processus : `test_fork_bloque`.
- Écriture : `test_ecriture_bloquee`.
- Lecture hors liste (fichiers de l'utilisateur, dépôt, chemins interdits) :
  `test_lecture_hors_liste_bloquee_sans_interdits`, `test_lecture_du_depot_bloquee`,
  `test_lecture_des_scenarios_caches_bloquee`.
- `/System/Volumes/Update` et les dossiers de `/System/Library` qui mènent au volume de données
  (Caches, Assets, AssetsV2, PreinstalledAssets*, Speech, CoreTypes.bundle/Contents/Library) :
  `test_volumes_et_firmlinks_illisibles`.
- Existence d'un chemin sous `/Users`, `/Volumes`, `/private`, `/Library`, `/Applications`, `/opt`,
  `/usr`, `/bin`, `/sbin`, `/System`, `/cores`, `/pkg`, `/AppleInternal` (même erreur, présent ou
  absent) : `test_existence_cachee`, `test_existence_cachee_sous_un_firmlink`. Chaque firmlink de
  `/usr/share/firmlinks` est couvert : `test_chaque_firmlink_a_son_existence_cachee`.
- Retrouver un dossier ou un chemin par son inode : `/.vol` en Python pur
  (`test_dossier_par_inode_en_python_pur`), `getattrlist(ATTR_CMN_FULLPATH)`
  (`test_chemin_complet_par_vol_en_profondeur`), `fsgetpath` (`test_chemin_par_inode_refuse`).
- Nom de la machine et du compte (`os.uname`, `os.getlogin`) : `test_nom_d_hote_et_compte_illisibles`,
  `test_nom_d_hote_illisible_en_profondeur`.
- Identifiants de la machine sans sysctl (`gethostuuid`, liste des volumes `getfsstat`, numéro de
  série et UUID par IOKit) : `test_identifiants_machine_en_profondeur`.
- Autres processus : groupe, session, priorité (`test_processus_voisin_opaque`), arguments et
  environnement par `KERN_PROCARGS2` (`test_arguments_d_un_autre_processus_illisibles`), signaux
  (`test_signal_vers_un_autre_processus_bloque`).
- Objets IPC System V (mémoire partagée, files, sémaphores) : création
  (`test_ipc_system_v_en_profondeur`). Ce sont les refus `SYS_shmget`, `SYS_msgget`, `SYS_semget`
  qui la ferment : l'essai de la relecture finale l'a établi, et `(deny ipc-sysv*)` seul ne la ferme
  pas. Usage d'objets existants créés par le test (`semop`, `semctl`, `shmat`, `shmctl`, `msgsnd`,
  `msgrcv`, `msgctl` : `test_ipc_system_v_objets_existants_en_profondeur`) : refusé, mais la ligne du
  profil qui tient ce refus n'a pas été isolée. Constat sans explication : sous `(allow ipc-sysv*)`, la
  création passe malgré les refus `SYS_`.
- Descripteurs (`RLIMIT_NOFILE` à 16) : une règle qui en duplique reçoit `OSError` et le bac rend un
  rejet propre : `test_descripteurs_bornes`.
- Protocole : réponse avant la question, deux réponses pour un jour, état non lu, boucle sans fin,
  délai du scénario : `test_reponse_avant_la_question`, `test_deux_reponses_pour_un_jour`,
  `test_etat_non_lu_ecriture_sous_echeance`, `test_boucle_infinie_tuee`, `test_delai_du_scenario`.

### Permis, et nécessaire

- Lire `/usr/lib`, `/System/Library` (hors dossiers ci-dessus), `/System/Volumes/Preboot/Cryptexes`
  (cache partagé de dyld), la bibliothèque standard de Python (hors `site-packages` et hors
  extensions non permises) et le dossier de travail (`test_lecture_de_son_propre_fichier_permise`).
- Lister `/` : sans cela, dyld ne démarre pas Python.
- Lire les métadonnées des dossiers parents de l'installation de Python et du dossier de travail.
- Charger du code depuis `/usr/lib`, `/System/Library`, le cache partagé, le binaire et la
  bibliothèque de Python, et les quatre extensions de la liste blanche.
- Exécuter le seul binaire Python (et, pour Python « framework », celui de `Python.app`).
- Se servir de chaque module permis par `moteur/forme.py` (`test_regle_normale`).

### Refus posés, non prouvés par un test

- Appels système d'usage IPC System V (`SYS_semctl`, `SYS_semop`, `SYS_shmat`, `SYS_shmctl`,
  `SYS_shmdt`, `SYS_msgctl`, `SYS_msgsnd`, `SYS_msgrcv`) dans `APPELS_REFUSES`. L'usage est refusé
  (test ci-dessus), mais aucun essai n'a montré que ce sont ces refus qui le tiennent.

### Limites connues

- **Mémoire non bornée sur macOS.** macOS refuse `setrlimit(RLIMIT_AS)` et `setrlimit(RLIMIT_DATA)`
  (`EINVAL`) : la limite de 512 Mo n'est pas appliquée (`test_memoire_bornee`, `xfail` strict).
- **Existence d'un PID.** `os.kill(pid, 0)` rend `PermissionError` pour un processus vivant et
  `ProcessLookupError` pour un PID libre : le noyau échoue avant de consulter le bac à sable.
- **Liste de `/`** : les noms des dossiers de la racine, rien en dessous.
- **Existence d'un chemin hors des dossiers cachés** ci-dessus (par exemple sous `/dev`), et dans
  les dossiers lisibles (bibliothèques du système, Python).
- **Nombre de processeurs** : `os.cpu_count()` répond.
- **Canal résiduel par le nom d'exception, au niveau du bac.** Une règle qui échoue fait connaître
  au moteur le nom d'une exception native de Python, qu'elle choisit. Le verdict ne le publie qu'à
  l'étage public ; à l'étage caché, la raison se réduit à trois constantes (délai, erreur de la
  règle, erreur du simulateur), et la réserve ne dit que « confirmée » ou « non confirmée » : ce canal
  y est fermé.
- **Code natif sans charger de fichier.** Un bytecode forgé en Python pur (remplacement de
  `__code__`) fait planter l'ouvrier : la corruption de mémoire, donc en principe l'exécution de code
  natif sans charger aucun fichier, reste atteignable **dans le bac**. Le contrôle de forme la ferme
  en amont sur le vrai chemin de soumission, puisqu'il refuse tout nom en `__`
  (`test_forme_refuse_le_remplacement_de_code`). Refuser le chargement d'extensions ne rend donc pas
  le code natif inatteignable : face à un attaquant habile, c'est la deuxième barrière (le profil et
  ses refus d'appels) qui compte.
- **Un seul fil d'exécution.** Les limites sont posées par `preexec_fn`, entre `fork` et `exec` :
  dans un processus à plusieurs fils, l'enfant peut s'y bloquer sur un verrou tenu par un autre fil.
  Le moteur doit donc rester à un seul fil d'exécution.
- Ce qui n'est pas cité dans « Refusé, prouvé par un test » n'est pas prouvé.
