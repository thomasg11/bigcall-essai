// Un participant ajouté par « Rejoindre un projet » (controle/rejoindre.py, côté Python) passe le schéma du
// site. Le fichier d'exemple est produit par `ajouter` ; tests/test_controle_rejoindre.py vérifie qu'il l'est
// encore. Lanceur intégré à Node : `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { validerProjet } from '../lib/projets/valider.mjs'

const exemple = () => JSON.parse(readFileSync(fileURLToPath(new URL('../../tests/donnees/rejoindre-projet.json', import.meta.url)), 'utf8'))

test('un projet rejoint par formulaire passe le schéma des projets', () => {
  const projet = validerProjet(exemple(), 'energie')
  const dernier = projet.participants.at(-1)
  assert.deepEqual(dernier, { compte: 'Ada-Lovelace', role: { fr: 'participant', en: 'participant' }, arrivee: '2026-12-05' })
  assert.equal(projet.participants.length, 2)
})
