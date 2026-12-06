// Le câblage d'entrées-sorties de la construction, sur un dossier temporaire : la variable BIGCALL_REGISTRE
// mène au registre des essais et aux participants ; la page des résultats est vérifiée contre le registre.
// lib/registre/lire.ts et lib/resultats/lire.ts n'ajoutent que process.env, process.cwd() et un cache.
// `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { VARIABLE_REGISTRE, chargerParticipants, chargerRegistre, defisConnus, dossierRegistre } from '../lib/registre/charger.mjs'
import { RegistreInvalide } from '../lib/registre/registre.mjs'
import { verifierAvecRegistre } from '../lib/resultats/coherence.mjs'
import { validerDonnees } from '../lib/resultats/valider.mjs'

const H = (c) => c.repeat(64)
const ligne = (champs = {}) => JSON.stringify({
  quand: '2026-12-04T10:00:00+00:00', auteur: 'ada', empreinte: H('a'), parent: H('0'), statut: 'rejetée', version_charte: '1', ...champs,
})

function dossierTemporaire(t) {
  const d = mkdtempSync(path.join(os.tmpdir(), 'bigcall-charger-'))
  t.after(() => rmSync(d, { recursive: true, force: true }))
  return d
}

function ecrire(racine, relatif, contenu) {
  const f = path.join(racine, relatif)
  mkdirSync(path.dirname(f), { recursive: true })
  writeFileSync(f, contenu)
  return f
}

// Un dépôt factice : defis/<défi>/charte.json, et un dossier de registre « resultats/ » à côté de web/.
function depot(t) {
  const d = dossierTemporaire(t)
  ecrire(d, 'defis/energie/charte.json', '{}')
  ecrire(d, 'defis/eau-2/charte.json', '{}')
  mkdirSync(path.join(d, 'defis', 'sans-charte'))
  mkdirSync(path.join(d, 'web'))
  mkdirSync(path.join(d, 'resultats'))
  return { racine: d, web: path.join(d, 'web'), defis: path.join(d, 'defis'), registre: path.join(d, 'resultats') }
}

const env = (valeur) => (valeur === undefined ? {} : { [VARIABLE_REGISTRE]: valeur })

test('variable absente ou vide : pas de registre, pas de participants', (t) => {
  const r = depot(t)
  for (const e of [env(), env('')]) {
    assert.equal(dossierRegistre(e, r.web), null)
    assert.equal(chargerRegistre({ env: e, cwd: r.web, defisDir: r.defis }), null)
    assert.deepEqual(chargerParticipants({ env: e, cwd: r.web, projetsConnus: ['energie'] }), [])
  }
})

test('chemin relatif à web/ ou absolu ; défis connus = ceux qui ont une charte', (t) => {
  const r = depot(t)
  assert.equal(dossierRegistre(env('../resultats'), r.web), r.registre)
  assert.equal(dossierRegistre(env(r.registre), '/ailleurs'), r.registre)
  assert.deepEqual(defisConnus(r.defis), ['eau-2', 'energie'])
  assert.deepEqual(defisConnus(path.join(r.racine, 'absent')), [])
})

test('registre et participants lus depuis le dossier de la variable', (t) => {
  const r = depot(t)
  ecrire(r.registre, 'energie/registre.jsonl', `${ligne()}\n`)
  ecrire(r.registre, 'participants/energie.json', JSON.stringify({ participants: [{ compte: 'ada', role: { fr: 'participant', en: 'participant' }, arrivee: '2026-12-05' }] }))
  const registre = chargerRegistre({ env: env('../resultats'), cwd: r.web, defisDir: r.defis })
  assert.deepEqual(registre.defis.map((d) => `${d.nom}:${d.entrees.length}`), ['energie:1'])
  const participants = chargerParticipants({ env: env('../resultats'), cwd: r.web, projetsConnus: ['energie'] })
  assert.deepEqual(participants.map((p) => `${p.projet}:${p.participants.map((x) => x.compte)}`), ['energie:ada'])
})

test('un défi au registre sans charte dans defis/ fait échouer', (t) => {
  const r = depot(t)
  ecrire(r.registre, 'sans-charte/registre.jsonl', '')
  assert.throws(() => chargerRegistre({ env: env('../resultats'), cwd: r.web, defisDir: r.defis }), RegistreInvalide)
})

test('dossier introuvable, fichier ou lien symbolique à la place du dossier : messages exacts', (t) => {
  const r = depot(t)
  const charger = (valeur) => () => chargerRegistre({ env: env(valeur), cwd: r.web, defisDir: r.defis })
  assert.throws(charger('../absent'), (e) => e instanceof RegistreInvalide && /introuvable/.test(e.message))
  ecrire(r.racine, 'fichier', 'x')
  assert.throws(charger('../fichier'), (e) => e instanceof RegistreInvalide && /un dossier est attendu/.test(e.message) && !/introuvable/.test(e.message))
  symlinkSync(r.registre, path.join(r.racine, 'lien'))
  assert.throws(charger('../lien'), (e) => e instanceof RegistreInvalide && /lien symbolique/.test(e.message) && !/introuvable/.test(e.message))
})

// --- page des résultats contre le registre ------------------------------------------------------------

const donneesReelles = () => JSON.parse(readFileSync(new URL('../../site/donnees.json', import.meta.url), 'utf8'))

test('verifierAvecRegistre : sans registre, rien n’est vérifié', () => {
  assert.doesNotThrow(() => verifierAvecRegistre({ etat: 'absent', fichier: 'x' }, null))
})

test('verifierAvecRegistre : un registre vide concorde avec les vraies données du dépôt', (t) => {
  const r = depot(t)
  const registre = chargerRegistre({ env: env('../resultats'), cwd: r.web, defisDir: r.defis })
  const lecture = { etat: 'present', fichier: 'site/donnees.json', donnees: validerDonnees(donneesReelles()) }
  assert.doesNotThrow(() => verifierAvecRegistre(lecture, registre))
  assert.doesNotThrow(() => verifierAvecRegistre({ etat: 'absent', fichier: 'site/donnees.json' }, registre))
})

test('verifierAvecRegistre : un essai inscrit après coup fait échouer, avec la variable et la commande', (t) => {
  const r = depot(t)
  ecrire(r.registre, 'energie/registre.jsonl', `${ligne()}\n`)
  const registre = chargerRegistre({ env: env('../resultats'), cwd: r.web, defisDir: r.defis })
  const lecture = { etat: 'present', fichier: 'site/donnees.json', donnees: validerDonnees(donneesReelles()) }
  assert.throws(() => verifierAvecRegistre(lecture, registre), (e) =>
    e.message.includes('site/donnees.json') && e.message.includes(VARIABLE_REGISTRE) && e.message.includes('energie') && e.message.includes('python3 -m moteur page'))
  assert.throws(() => verifierAvecRegistre({ etat: 'absent', fichier: 'site/donnees.json' }, registre), /energie.*absent/)
})
