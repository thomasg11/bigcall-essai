// Tests de la validation des données de la page des résultats. Lanceur intégré à Node : `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DonneesInvalides, validerDonnees } from '../lib/resultats/valider.mjs'

// Forme produite par moteur/page.py (deux verdicts : une règle promue face au témoin, une rejetée).
function exemple() {
  const cases = (paires, sens = null) => paires.map(([a, b]) => ({ reference: a, candidat: b, ecart: b - a, sens }))
  const lecture = {
    scenarios: ['public-1', 'public-2'],
    objectif: { mesure: 'jours_critiques', zone: '*', reference: 8, candidat: 6, ecart: -2, sens: 'mieux' },
    lignes: [
      { mesure: 'jours_critiques', zone: '*', total: false, garde_fous: [], cases: cases([[5, 4], [8, 6]]) },
      { mesure: 'foyers_non_servi', zone: 'Nord', total: false, garde_fous: ['foyers'], cases: cases([[100, 73], [111, 75]], 'mieux') },
      { mesure: 'activite_coupee', zone: null, total: true, garde_fous: ['activité'], cases: cases([[325, 260], [520, 444]], 'mieux') },
    ],
  }
  return {
    defis: [{
      nom: 'energie',
      ouvert: true,
      epuise: false,
      charte: {
        defi: 'energie', titre: 'Énergie', version: '1', ouvert: true, signee_par: 'essai',
        objectif: { mesure: 'jours_critiques', zone: '*', sens: 'moins', agregat: 'pire_episode' },
        garde_fous: [{ nom: 'foyers', mesure: 'foyers_non_servi', portee: 'zone' },
          { nom: 'activité', mesure: 'activite_coupee', portee: 'total' }],
        priorites: ['foyers', 'activité'],
        refus: 'Aucun gain ne justifie de laisser plus d\'énergie manquer aux foyers d\'un quartier.',
      },
      reference: 'aaa111',
      credits: { ada: 1 },
      compteurs: { promue: 1, 'rejetée': 1, forme: 0, doublon: 0, quota: 0 },
      verdicts: [
        {
          statut: 'rejetée', empreinte: 'bbb222', auteur: 'bob', quand: '2026-12-04T13:41:17+00:00',
          reference: { empreinte: 'aaa111', origine: 'promue' }, defi: 'energie', version_charte: '1',
          public: {
            admis: false, motif: 'garde-fou', objectif_reference: 6, objectif_candidat: 13,
            cedes: [{ garde_fou: 'foyers', zone: 'Nord', scenario: 'public-1', avant: 73, apres: 404 }],
            bilans: { reference: {}, candidat: {} },
          },
          cache: null, reserve: null, reproductible: false,
        },
        {
          statut: 'promue', empreinte: 'aaa111', auteur: 'ada', quand: '2026-12-04T13:41:16+00:00',
          reference: { empreinte: 'ccc333', origine: 'témoin' }, defi: 'energie', version_charte: '1',
          public: { admis: true, motif: 'admis', objectif_reference: 8, objectif_candidat: 6, cedes: [], bilans: { reference: {}, candidat: {} } },
          cache: { admis: true, motif: 'admis', cedes: [] },
          reserve: { admis: true, motif: 'confirmée' },
        },
      ],
      lectures: { bbb222: lecture, aaa111: lecture },
    }],
  }
}

function sans(objet, chemin) {
  const copie = structuredClone(objet)
  const cles = chemin.split('.')
  const dernier = cles.pop()
  delete cles.reduce((o, c) => o[c], copie)[dernier]
  return copie
}

function avec(objet, chemin, valeur) {
  const copie = structuredClone(objet)
  const cles = chemin.split('.')
  const dernier = cles.pop()
  cles.reduce((o, c) => o[c], copie)[dernier] = valeur
  return copie
}

function echoue(donnees, fragment) {
  assert.throws(() => validerDonnees(donnees), (e) => e instanceof DonneesInvalides && e.message.includes(fragment))
}

test('des données conformes passent et gardent les verdicts dans leur ordre', () => {
  const { defis } = validerDonnees(exemple())
  assert.equal(defis.length, 1)
  assert.deepEqual(defis[0].verdicts.map((v) => v.statut), ['rejetée', 'promue'])
  assert.equal(defis[0].verdicts[0].reproductible, false)
  assert.equal(defis[0].verdicts[1].reproductible, true)
  assert.equal(defis[0].verdicts[1].reference.temoin, true)
  assert.equal(defis[0].verdicts[0].lecture.lignes[2].total, true)
  assert.equal(defis[0].charte.signeePar, 'essai')
})

test('sans aucun défi, la liste est vide', () => {
  assert.deepEqual(validerDonnees({ defis: [] }), { defis: [] })
})

test('la validation ne modifie pas l\'objet reçu', () => {
  const brut = exemple()
  const avant = structuredClone(brut)
  validerDonnees(brut)
  assert.deepEqual(brut, avant)
})

test('une clé inconnue dans un verdict ou un étage fait échouer', () => {
  echoue(avec(exemple(), 'defis.0.verdicts.0.secret', 1), 'defis[0].verdicts[0].secret')
  echoue(avec(exemple(), 'defis.0.verdicts.1.cache.bilans', {}), 'verdicts[1].cache.bilans')
  echoue(avec(exemple(), 'defis.0.verdicts.1.reserve.cedes', []), 'verdicts[1].reserve.cedes')
  echoue(avec(exemple(), 'defis.0.verdicts.0.public.cedes.0.jour', 3), 'public.cedes[0].jour')
})

test('« reproductible » n\'admet que false', () => {
  echoue(avec(exemple(), 'defis.0.verdicts.0.reproductible', true), 'reproductible')
})

test('un champ manquant ou d\'un mauvais type fait échouer, avec son chemin', () => {
  echoue(sans(exemple(), 'defis.0.epuise'), 'defis[0].epuise')
  echoue(avec(exemple(), 'defis.0.ouvert', 'oui'), 'defis[0].ouvert')
  echoue(avec(exemple(), 'defis.0.verdicts.0.statut', 'gagnante'), 'verdicts[0].statut')
  echoue(avec(exemple(), 'defis.0.compteurs.promue', '1'), 'compteurs.promue')
  echoue({ defis: 'non' }, 'donnees.defis')
  echoue(null, 'donnees')
})

test('une lecture dont une ligne n\'a pas une case par scénario fait échouer', () => {
  const donnees = exemple()
  donnees.defis[0].lectures.aaa111 = structuredClone(donnees.defis[0].lectures.aaa111)
  donnees.defis[0].lectures.aaa111.lignes[0].cases.pop()
  echoue(donnees, 'lignes[0].cases')
})

test('un « sens » inconnu dans une case fait échouer', () => {
  const donnees = exemple()
  donnees.defis[0].lectures.aaa111 = structuredClone(donnees.defis[0].lectures.aaa111)
  donnees.defis[0].lectures.aaa111.lignes[0].cases[0].sens = 'gagne'
  echoue(donnees, 'cases[0].sens')
})

test('un verdict sans lecture garde une lecture nulle', () => {
  const donnees = exemple()
  delete donnees.defis[0].lectures.bbb222
  assert.equal(validerDonnees(donnees).defis[0].verdicts[0].lecture, null)
})
