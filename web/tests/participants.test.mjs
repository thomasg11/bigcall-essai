// Les participants écrits par « Rejoindre un projet » sur la branche de données
// (BIGCALL_REGISTRE/participants/<projet>.json, controle/adhesion.py) : validation stricte, fusion avec
// projet.json sans tenir compte de la casse, et relecture de l'exemple produit par le vrai code Python
// (tests/donnees/participants-energie.json, vérifié par tests/test_participants_exemple.py). `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ParticipantsInvalides, OCTETS_MAX, lireParticipants } from '../lib/registre/participants.mjs'
import { avecParticipantsDuRegistre, compteurs, personnes } from '../lib/projets/calculs.mjs'
import { faitsPersonne } from '../lib/projets/page.mjs'
import { validerProjet } from '../lib/projets/valider.mjs'

const RACINE = fileURLToPath(new URL('../../', import.meta.url))
const EXEMPLE = path.join(RACINE, 'tests', 'donnees', 'participants-energie.json')
const role = { fr: 'participant', en: 'participant' }
const porteur = { fr: 'porteur du projet', en: 'project lead' }
const CONNUS = ['eau-2', 'energie']

function dossierTemporaire(t) {
  const d = mkdtempSync(path.join(os.tmpdir(), 'bigcall-participants-'))
  t.after(() => rmSync(d, { recursive: true, force: true }))
  return d
}

function ecrire(racine, relatif, contenu) {
  const f = path.join(racine, relatif)
  mkdirSync(path.dirname(f), { recursive: true })
  writeFileSync(f, typeof contenu === 'string' || Buffer.isBuffer(contenu) ? contenu : JSON.stringify(contenu))
  return f
}

const invalide = (fn, ...morceaux) => assert.throws(fn, (e) => e instanceof ParticipantsInvalides && morceaux.every((m) => e.message.includes(m)))
const lire = (d) => lireParticipants(d, { projetsConnus: CONNUS })
const fichier = (participants) => ({ participants })
const un = (compte, arrivee = '2026-12-05', r = role) => ({ compte, role: r, arrivee })

// --- concordance avec le Python ------------------------------------------------------------------------

test('l’exemple écrit par controle/adhesion.py est relu tel quel', (t) => {
  const d = dossierTemporaire(t)
  mkdirSync(path.join(d, 'participants'))
  copyFileSync(EXEMPLE, path.join(d, 'participants', 'energie.json'))
  const lus = lire(d)
  assert.deepEqual(lus, [{ projet: 'energie', participants: JSON.parse(readFileSync(EXEMPLE, 'utf8')).participants }])
})

test('l’exemple fusionné avec le vrai projets/energie/projet.json : le porteur garde son rôle et sa date', (t) => {
  const d = dossierTemporaire(t)
  mkdirSync(path.join(d, 'participants'))
  copyFileSync(EXEMPLE, path.join(d, 'participants', 'energie.json'))
  const reel = validerProjet(JSON.parse(readFileSync(path.join(RACINE, 'projets', 'energie', 'projet.json'), 'utf8')), 'energie')
  const [fusionne] = avecParticipantsDuRegistre([reel], lire(d))
  assert.deepEqual(fusionne.participants.slice(0, reel.participants.length), reel.participants)
  assert.deepEqual(fusionne.participants.map((x) => x.compte), [...reel.participants.map((x) => x.compte), 'Ada-Lovelace', 'grace-hopper'])
  assert.deepEqual(fusionne.participants.at(-1), un('grace-hopper', '2026-12-07'))
})

// --- lecture du dossier --------------------------------------------------------------------------------

test('sans dossier participants/ : aucune liste ; un dossier vide : aucune liste', (t) => {
  const d = dossierTemporaire(t)
  assert.deepEqual(lire(d), [])
  mkdirSync(path.join(d, 'participants'))
  assert.deepEqual(lire(d), [])
})

test('plusieurs projets : dans l’ordre des noms de fichiers', (t) => {
  const d = dossierTemporaire(t)
  ecrire(d, 'participants/energie.json', fichier([un('ada')]))
  ecrire(d, 'participants/eau-2.json', fichier([un('bob')]))
  assert.deepEqual(lire(d).map((x) => `${x.projet}:${x.participants[0].compte}`), ['eau-2:bob', 'energie:ada'])
})

test('une donnée invalide fait échouer, avec le fichier et la clé fautive', (t) => {
  const d = dossierTemporaire(t)
  const cas = [
    [fichier([un('ada')]).participants, 'participants/energie.json', 'objet'],
    [{ participants: [un('ada')], autre: 1 }, 'participants/energie.json.autre', 'inattendue'],
    [{}, 'participants/energie.json.participants', 'manquante'],
    [{ participants: 'ada' }, 'participants/energie.json.participants', 'liste'],
    [fichier([{ ...un('ada'), pseudo: 'x' }]), 'participants[0].pseudo', 'inattendue'],
    [fichier([un('-ada')]), 'participants[0].compte', '@compte'],
    [fichier([un('a'.repeat(40))]), 'participants[0].compte', '@compte'],
    [fichier([un('ada/..')]), 'participants[0].compte', '@compte'],
    [fichier([un('ada', '2026-02-30')]), 'participants[0].arrivee', 'date réelle'],
    [fichier([un('ada', '4 décembre')]), 'participants[0].arrivee', 'AAAA-MM-JJ'],
    [fichier([un('ada', '2026-12-05', { fr: 'participant' })]), 'participants[0].role.en', 'manquante'],
    [fichier([un('ada', '2026-12-05', { fr: ' ', en: 'x' })]), 'participants[0].role.fr', 'texte'],
    [fichier([un('ada'), un('ada')]), 'participants[1].compte', 'deux fois'],
  ]
  for (const [contenu, ou, raison] of cas) {
    ecrire(d, 'participants/energie.json', contenu)
    invalide(() => lire(d), 'participants/energie.json', ou, raison)
  }
  ecrire(d, 'participants/energie.json', '{"participants": [')
  invalide(() => lire(d), 'participants/energie.json', 'JSON')
})

test('projet inconnu, nom de fichier inattendu ou dossier à la place d’un fichier : échec', (t) => {
  const d = dossierTemporaire(t)
  ecrire(d, 'participants/inconnu.json', fichier([un('ada')]))
  invalide(() => lire(d), 'participants/inconnu.json', 'projet inconnu')
  rmSync(path.join(d, 'participants'), { recursive: true })
  for (const nom of ['energie.txt', '.energie.json.abc', 'Energie.json', 'energie']) {
    ecrire(d, `participants/${nom}`, fichier([un('ada')]))
    invalide(() => lire(d), `participants/${nom}`)
    rmSync(path.join(d, 'participants'), { recursive: true })
  }
  mkdirSync(path.join(d, 'participants', 'energie.json'), { recursive: true })
  invalide(() => lire(d), 'participants/energie.json', 'fichier ordinaire')
})

test('lien symbolique refusé : le fichier comme le dossier participants/', (t) => {
  const d = dossierTemporaire(t)
  const ailleurs = ecrire(d, 'ailleurs.json', fichier([un('ada')]))
  mkdirSync(path.join(d, 'participants'))
  symlinkSync(ailleurs, path.join(d, 'participants', 'energie.json'))
  invalide(() => lire(d), 'participants/energie.json', 'lien symbolique')
  rmSync(path.join(d, 'participants'), { recursive: true })
  const vrai = path.join(d, 'vrai')
  ecrire(vrai, 'energie.json', fichier([un('ada')]))
  symlinkSync(vrai, path.join(d, 'participants'))
  invalide(() => lire(d), 'participants', 'lien symbolique')
})

test('fichier borné en taille', (t) => {
  const d = dossierTemporaire(t)
  ecrire(d, 'participants/energie.json', Buffer.alloc(OCTETS_MAX + 1, 0x20))
  invalide(() => lire(d), 'participants/energie.json', 'trop gros')
})

// --- fusion --------------------------------------------------------------------------------------------

const projets = [
  { slug: 'energie', participants: [un('tom06700', '2026-11-20', porteur), un('Ada-Lovelace', '2026-12-01')] },
  { slug: 'eau-2', participants: [un('tom06700', '2026-11-25', porteur)] },
]

test('fusion : sans tenir compte de la casse, sans doublon, les présents gardent rôle et date', () => {
  const avant = structuredClone(projets)
  const ajouts = [{ projet: 'energie', participants: [un('TOM06700', '2026-12-09'), un('ada-lovelace', '2026-12-09'), un('grace'), un('GRACE', '2026-12-10')] }]
  const fusion = avecParticipantsDuRegistre(projets, ajouts)
  assert.deepEqual(fusion[0].participants, [...projets[0].participants, un('grace')])
  assert.equal(fusion[1], projets[1])
  assert.deepEqual(projets, avant)
})

test('fusion sans ajouts : les mêmes projets', () => {
  assert.deepEqual(avecParticipantsDuRegistre(projets, []), projets)
  assert.equal(avecParticipantsDuRegistre(projets, [{ projet: 'energie', participants: [un('ada-lovelace')] }])[0], projets[0])
})

test('fusion : ce qui en dépend (personnes, compteurs, page d’une personne)', () => {
  const fusion = avecParticipantsDuRegistre(projets, [
    { projet: 'eau-2', participants: [un('tom06700', '2026-11-25', porteur), un('Grace', '2026-12-06')] },
    { projet: 'energie', participants: [un('grace', '2026-12-07')] },
  ])
  const liste = personnes(fusion, [], [])
  assert.deepEqual(liste.map((p) => [p.compte, p.arrivee, p.projets.map((x) => x.slug)]), [
    ['tom06700', '2026-11-20', ['energie', 'eau-2']],
    ['Ada-Lovelace', '2026-12-01', ['energie']],
    // L'écriture gardée est la première rencontrée (projets dans leur ordre), l'arrivée la plus ancienne.
    ['grace', '2026-12-06', ['energie', 'eau-2']],
  ])
  assert.equal(compteurs(fusion, []).participants, 3)
  const f = faitsPersonne('grace', { projets: fusion, fil: [], releve: '2026-12-07', jours: 3 })
  assert.deepEqual(f.projets.map((p) => p.slug), ['energie', 'eau-2'])
})

// --- correctif : les compteurs réunissent les comptes comme personnes() --------------------------------

test('compteurs : « Ada » et « ada » sur deux projets sont une seule personne, comme sur la page Personnes', () => {
  const p = [{ slug: 'a', participants: [un('Ada')] }, { slug: 'b', participants: [un('ada')] }]
  assert.equal(compteurs(p, []).participants, 1)
  assert.equal(compteurs(p, []).participants, personnes(p, [], []).length)
})
