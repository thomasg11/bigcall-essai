Défi fictif de test : variante du jouet dont le simulateur peut tomber en panne.

- Un piège « panne » dans un scénario : `avancer` lève `TypeError` pour toute action.
- Un piège « fragile » : `avancer` lève `TypeError` si l'action vaut 5.
- Un piège « alerte » : `observer` le signale à la règle (`"alerte": true`), pour tester une règle qui ne
  plante que sur certains scénarios.
- `generer` accepte aussi une graine `{"nom": …, "pieges": […]}`, pour tester des noms en double.
