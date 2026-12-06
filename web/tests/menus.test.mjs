// Flux Atom, soutiens, état du projet, règles admises, textes des pages. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { construireAtom, echapperXml, horodatage, idStable } from '../lib/flux/atom.mjs'
import { decompte, etatDuProjet } from '../lib/projets/etat.mjs'
import { personnes } from '../lib/projets/calculs.mjs'

test('echapperXml échappe les cinq caractères et retire les contrôles interdits', () => {
  assert.equal(echapperXml(`a<b>&"c"'d'\u0001`), 'a&lt;b&gt;&amp;&quot;c&quot;&apos;d&apos;')
  assert.equal(echapperXml('« Énergie »'), '« Énergie »')
})

test('idStable : même clé, même urn:uuid ; clés différentes, identifiants différents', () => {
  const a = idStable('entree|fr|energie|2026-12-04|3')
  assert.equal(a, idStable('entree|fr|energie|2026-12-04|3'))
  assert.notEqual(a, idStable('entree|en|energie|2026-12-04|3'))
  assert.match(a, /^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
})

test('horodatage refuse une date impossible', () => {
  assert.equal(horodatage('2026-12-04'), '2026-12-04T00:00:00Z')
  assert.throws(() => horodatage('2026-02-30'), /date invalide/)
})

const flux = (entrees) => ({
  id: idStable('flux|fr|site'), langue: 'fr', titre: 'Big Call : nouvelles', sousTitre: 'Ce qui a été décidé',
  lien: '/fr/nouvelles/', lienSelf: '/flux/fr/atom.xml', auteur: 'Big Call', jourParDefaut: '2026-12-05', entrees,
})

test('construireAtom : Atom 1.0, updated = entrée la plus récente, tout est échappé', () => {
  const xml = construireAtom(flux([
    { id: idStable('x'), titre: 'Décidé : <b>A</b> & B', resume: null, lien: '/fr/projets/energie/', jour: '2026-12-04', auteur: '@tom06700' },
    { id: idStable('y'), titre: 'Plus ancien', resume: 'Détail "cité"', lien: '/fr/nouvelles/?a=1&b=2', jour: '2026-12-01', auteur: null },
  ]))
  assert.match(xml, /^<\?xml version="1\.0" encoding="utf-8"\?>\n<feed xmlns="http:\/\/www\.w3\.org\/2005\/Atom" xml:lang="fr">/)
  assert.match(xml, /<feed[^>]*>\n {2}<id>urn:uuid:/)
  assert.ok(xml.includes('<updated>2026-12-04T00:00:00Z</updated>\n  <link rel="alternate"'))
  assert.ok(xml.includes('Décidé : &lt;b&gt;A&lt;/b&gt; &amp; B'))
  assert.ok(xml.includes('href="/fr/nouvelles/?a=1&amp;b=2"'))
  assert.ok(xml.includes('<summary type="text">Détail &quot;cité&quot;</summary>'))
  assert.equal(xml.match(/<entry>/g).length, 2)
})

test('construireAtom sans entrée : flux valide daté du relevé', () => {
  const xml = construireAtom(flux([]))
  assert.ok(xml.includes('<updated>2026-12-05T00:00:00Z</updated>'))
  assert.ok(!xml.includes('<entry>'))
})


test('etatDuProjet : trois états, lus dans les entrées, jamais inventés', () => {
  const pieces = etatDuProjet({
    moteur: true,
    depot: null,
    projets: [
      { slug: 'energie', enSuspens: false, charte: { version: '2', signee: false, ouvert: false } },
      { slug: 'eau-2', enSuspens: true, charte: { version: '1', signee: false, ouvert: false } },
      { slug: 'neuf', enSuspens: false, charte: null },
      { slug: 'ouvert', enSuspens: false, charte: { version: '3', signee: true, ouvert: true } },
    ],
  })
  assert.deepEqual(pieces.map((p) => `${p.cle}:${p.projet ?? ''}:${p.statut}:${p.manque ?? ''}`), [
    'moteur::fait:',
    'defi:energie:en_cours:signature',
    'defi:eau-2:en_cours:suspens',
    'defi:neuf:pas_encore:charte',
    'defi:ouvert:fait:',
    'soumission::pas_encore:',
    'decisions::en_cours:',
    'vote::pas_encore:',
    'enquete::pas_encore:',
  ])
  assert.deepEqual(decompte(pieces), { fait: 2, en_cours: 3, pas_encore: 4 })
  assert.equal(etatDuProjet({ moteur: false, depot: 'a/b', projets: [] }).find((p) => p.cle === 'soumission').statut, 'fait')
})

test('personnes : règles admises comptées par auteur, 0 par défaut', () => {
  const p = { slug: 'energie', participants: [{ compte: 'tom06700', role: { fr: 'r', en: 'r' }, arrivee: '2026-12-04' }] }
  assert.equal(personnes([p], [])[0].reglesAdmises, 0)
  assert.equal(personnes([p], [], ['tom06700', 'ada', 'tom06700'])[0].reglesAdmises, 2)
})

for (const groupe of ['pages', 'projet']) {
  test(`${groupe}.fr.json et ${groupe}.en.json ont exactement les mêmes clés`, () => {
    const cles = (o, p = '') => Object.entries(o).flatMap(([k, v]) =>
      v && typeof v === 'object' && !Array.isArray(v) ? cles(v, `${p}${k}.`) : [`${p}${k}`])
    const lire = (l) => JSON.parse(readFileSync(fileURLToPath(new URL(`../messages/${groupe}.${l}.json`, import.meta.url)), 'utf8'))
    assert.deepEqual(cles(lire('fr')).sort(), cles(lire('en')).sort())
  })
}

test('relevé d’une personne : « 1 fait daté », jamais « 1 faits datés » (FR et EN)', () => {
  const lire = (l) => JSON.parse(readFileSync(fileURLToPath(new URL(`../messages/projet.${l}.json`, import.meta.url)), 'utf8'))
  const formes = (l) => lire(l).personnePage.releveTexte
  const dire = (f, n) => (n === 0 ? f.zero : n === 1 ? f.un : f.plusieurs).replace('{n}', String(n))
  assert.equal(dire(formes('fr'), 1), '1 fait daté à son nom en 90 jours.')
  assert.equal(dire(formes('fr'), 0), '0 fait daté à son nom en 90 jours.')
  assert.equal(dire(formes('fr'), 4), '4 faits datés à son nom en 90 jours.')
  assert.equal(dire(formes('en'), 1), '1 dated fact under their name in 90 days.')
  assert.equal(dire(formes('en'), 0), '0 dated facts under their name in 90 days.')
  assert.equal(dire(formes('en'), 4), '4 dated facts under their name in 90 days.')
  const source = readFileSync(fileURLToPath(new URL('../components/pages/personne/Releve.tsx', import.meta.url)), 'utf8')
  assert.ok(source.includes('pluriel(t.releveTexte, total)'))
})
