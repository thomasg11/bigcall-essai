// Le registre des essais vu par le site : validation stricte, lecture d'un dossier, concordance avec les
// données de la page des résultats. `npm test`.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { LIMITES, RegistreInvalide, ecartsAvecResultats, inscrits, lireJournal, validerEntree } from '../lib/registre/registre.mjs'
import { lireDossier } from '../lib/registre/dossier.mjs'

const H = (c) => c.repeat(64)
const entree = (champs = {}) => ({
  quand: '2026-12-04T10:00:00+00:00', auteur: 'ada', empreinte: H('a'), parent: H('0'), statut: 'rejetée', version_charte: '1',
  ...champs,
})
const ligne = (e) => JSON.stringify(e)
const invalide = (fn, debut) => assert.throws(fn, (e) => e instanceof RegistreInvalide && e.message.includes(debut))

test('une entrée bien formée ne garde que ce que le site montre', () => {
  assert.deepEqual(validerEntree(entree(), 'x'), { quand: '2026-12-04T10:00:00+00:00', auteur: 'ada', empreinte: H('a'), statut: 'rejetée', versionCharte: '1' })
  const promue = validerEntree(entree({ statut: 'promue', regle: `regles/${H('a')}.py` }), 'x')
  assert.equal(promue.statut, 'promue')
  assert.ok(!('regle' in promue) && !('parent' in promue))
  assert.equal(validerEntree(entree({ quand: '2026-12-04T10:00:00.123456Z' }), 'x').quand, '2026-12-04T10:00:00.123456Z')
  assert.equal(validerEntree(entree({ version_charte: '' }), 'x').versionCharte, '')
})

test('une entrée douteuse est refusée, avec l’endroit et la raison', () => {
  invalide(() => validerEntree(null, 'f ligne 1'), 'f ligne 1')
  invalide(() => validerEntree([], 'x'), 'objet')
  invalide(() => validerEntree({ ...entree(), inconnu: 1 }, 'x'), 'inconnu')
  invalide(() => validerEntree({ ...entree(), source: 'print(1)' }, 'x'), 'source')
  const sansParent = Object.fromEntries(Object.entries(entree()).filter(([k]) => k !== 'parent'))
  invalide(() => validerEntree(sansParent, 'x'), 'parent')
  invalide(() => validerEntree(entree({ statut: 'inconnu' }), 'x'), 'statut')
  invalide(() => validerEntree(entree({ empreinte: 'abc' }), 'x'), 'empreinte')
  invalide(() => validerEntree(entree({ empreinte: H('A') }), 'x'), 'empreinte')
  invalide(() => validerEntree(entree({ parent: null }), 'x'), 'parent')
  invalide(() => validerEntree(entree({ auteur: '' }), 'x'), 'auteur')
  invalide(() => validerEntree(entree({ auteur: 'ada/..' }), 'x'), 'auteur')
  invalide(() => validerEntree(entree({ auteur: '<script>' }), 'x'), 'auteur')
  invalide(() => validerEntree(entree({ auteur: 'a'.repeat(40) }), 'x'), 'auteur')
  invalide(() => validerEntree(entree({ quand: '2026-12-04T10:00:00' }), 'x'), 'quand')
  invalide(() => validerEntree(entree({ quand: '2026-02-30T10:00:00Z' }), 'x'), 'quand')
  invalide(() => validerEntree(entree({ quand: 1733306400 }), 'x'), 'quand')
  invalide(() => validerEntree(entree({ version_charte: 1 }), 'x'), 'version_charte')
  invalide(() => validerEntree(entree({ version_charte: 'v1 signée' }), 'x'), 'version_charte')
  invalide(() => validerEntree(entree({ regle: `regles/${H('a')}.py` }), 'x'), 'regle')
  invalide(() => validerEntree(entree({ statut: 'promue', regle: '../../prive/x.py' }), 'x'), 'regle')
})

test('un journal se lit ligne à ligne ; une ligne vide, trop longue ou illisible arrête tout', () => {
  const texte = `${ligne(entree())}\n${ligne(entree({ auteur: 'bob', empreinte: H('b'), statut: 'forme' }))}\n`
  const lu = lireJournal(texte, 'energie', 'energie/registre.jsonl')
  assert.deepEqual(lu.entrees.map((e) => e.auteur), ['ada', 'bob'])
  assert.equal(lu.nom, 'energie')
  assert.deepEqual(lireJournal('', 'energie', 'f').entrees, [])
  invalide(() => lireJournal(`${ligne(entree())}\n\n`, 'energie', 'f'), 'f ligne 2')
  invalide(() => lireJournal('{pas du json\n', 'energie', 'f'), 'f ligne 1')
  invalide(() => lireJournal(`${ligne(entree({ auteur: 'x'.repeat(LIMITES.caracteresParLigne) }))}\n`, 'energie', 'f'), 'trop longue')
})

test('une empreinte jugée deux fois est refusée ; un doublon inscrit après jugement est accepté', () => {
  const juge = ligne(entree())
  invalide(() => lireJournal(`${juge}\n${ligne(entree({ statut: 'promue', regle: `regles/${H('a')}.py` }))}\n`, 'energie', 'f'), 'déjà jugée')
  assert.equal(lireJournal(`${juge}\n${ligne(entree({ statut: 'doublon' }))}\n`, 'energie', 'f').entrees.length, 2)
})

test('inscrits : tous les essais, avec leur défi, dans l’ordre des défis puis du journal', () => {
  const registre = { defis: [
    { nom: 'eau-2', entrees: [validerEntree(entree({ auteur: 'Bob' }), 'x')] },
    { nom: 'energie', entrees: [validerEntree(entree(), 'x'), validerEntree(entree({ statut: 'quota', empreinte: H('c') }), 'x')] },
  ] }
  assert.deepEqual(inscrits(registre).map((i) => `${i.defi}:${i.auteur}:${i.statut}`), ['eau-2:Bob:rejetée', 'energie:ada:rejetée', 'energie:ada:quota'])
  assert.deepEqual(inscrits(null), [])
})

// --- lecture d'un dossier ------------------------------------------------------------------------------

function dossierTemporaire(t) {
  const d = mkdtempSync(path.join(os.tmpdir(), 'bigcall-registre-'))
  t.after(() => rmSync(d, { recursive: true, force: true }))
  return d
}

function ecrire(racine, relatif, contenu) {
  const f = path.join(racine, relatif)
  mkdirSync(path.dirname(f), { recursive: true })
  writeFileSync(f, contenu)
}

test('dossier : chaque défi connu avec son journal ; le reste (verdicts, règles) est ignoré', (t) => {
  const d = dossierTemporaire(t)
  ecrire(d, 'energie/registre.jsonl', `${ligne(entree())}\n`)
  ecrire(d, `energie/${H('a')}.json`, '{}')
  ecrire(d, `energie/regles/${H('a')}.py`, 'x = 1\n')
  ecrire(d, 'eau-2/registre.jsonl', '')
  ecrire(d, 'LISEZMOI.md', 'texte')
  mkdirSync(path.join(d, 'vide'))
  const registre = lireDossier(d, { defisConnus: ['eau-2', 'energie'] })
  assert.deepEqual(registre.defis.map((x) => `${x.nom}:${x.entrees.length}`), ['eau-2:0', 'energie:1'])
})

test('dossier vide : un registre vide', (t) => {
  assert.deepEqual(lireDossier(dossierTemporaire(t), { defisConnus: ['energie'] }), { defis: [] })
})

test('dossier : absent, défi inconnu, lien symbolique ou fichier trop gros font échouer', (t) => {
  const d = dossierTemporaire(t)
  invalide(() => lireDossier(path.join(d, 'absent'), { defisConnus: [] }), 'introuvable')
  ecrire(d, 'inconnu/registre.jsonl', '')
  invalide(() => lireDossier(d, { defisConnus: ['energie'] }), 'inconnu')
  rmSync(path.join(d, 'inconnu'), { recursive: true })
  ecrire(d, 'ailleurs.jsonl', `${ligne(entree())}\n`)
  mkdirSync(path.join(d, 'energie'))
  symlinkSync(path.join(d, 'ailleurs.jsonl'), path.join(d, 'energie', 'registre.jsonl'))
  invalide(() => lireDossier(d, { defisConnus: ['energie'] }), 'fichier ordinaire')
  rmSync(path.join(d, 'energie', 'registre.jsonl'))
  ecrire(d, 'energie/registre.jsonl', Buffer.alloc(LIMITES.octetsParFichier + 1, 0x20))
  invalide(() => lireDossier(d, { defisConnus: ['energie'] }), 'trop gros')
})

// --- concordance avec les données de la page des résultats --------------------------------------------

const verdict = (e) => ({ statut: e.statut, empreinte: e.empreinte, auteur: e.auteur })
const compteurs = (n = {}) => ({ promue: 0, rejetée: 0, forme: 0, doublon: 0, quota: 0, écartée: 0, ...n })

test('concordance : un registre vide et des données sans verdict concordent', () => {
  assert.deepEqual(ecartsAvecResultats({ defis: [] }, [{ nom: 'energie', compteurs: compteurs(), verdicts: [], credits: {} }]), [])
  assert.deepEqual(ecartsAvecResultats({ defis: [] }, null), [])
})

test('concordance : mêmes compteurs, mêmes verdicts, mêmes crédits ; sinon les écarts sont nommés', () => {
  const r = validerEntree(entree(), 'x')
  const p = validerEntree(entree({ auteur: 'bob', empreinte: H('b'), statut: 'promue', regle: `regles/${H('b')}.py` }), 'x')
  const f = validerEntree(entree({ empreinte: H('c'), statut: 'forme' }), 'x')
  const registre = { defis: [{ nom: 'energie', entrees: [r, p, f] }] }
  const bon = { nom: 'energie', compteurs: compteurs({ promue: 1, rejetée: 1, forme: 1 }), verdicts: [verdict(p), verdict(r)], credits: { bob: 1 } }
  assert.deepEqual(ecartsAvecResultats(registre, [bon]), [])
  assert.match(ecartsAvecResultats(registre, [{ ...bon, compteurs: compteurs({ promue: 1, rejetée: 1 }) }]).join('\n'), /energie.*forme/)
  assert.match(ecartsAvecResultats(registre, [{ ...bon, verdicts: [verdict(p)] }]).join('\n'), /energie.*verdicts/)
  assert.match(ecartsAvecResultats(registre, [{ ...bon, credits: {} }]).join('\n'), /energie.*crédits/)
  assert.match(ecartsAvecResultats(registre, []).join('\n'), /energie.*absent/)
  assert.match(ecartsAvecResultats(registre, null).join('\n'), /energie.*absent/)
  assert.match(ecartsAvecResultats({ defis: [] }, [bon]).join('\n'), /energie.*registre/)
})

// --- statut « écartée » : un essai compté, jamais un verdict, un crédit ni une référence ----------------

test('écartée : un essai valide, sans copie de règle', () => {
  assert.equal(validerEntree(entree({ statut: 'écartée' }), 'x').statut, 'écartée')
  invalide(() => validerEntree(entree({ statut: 'écartée', regle: `regles/${H('a')}.py` }), 'x'), 'x')
})

test('écartée : ne fait pas doublon ; une empreinte n’est jugée (promue ou rejetée) qu’une fois', () => {
  const journal = (...es) => es.map(ligne).join('\n') + '\n'
  const promue = entree({ statut: 'promue', regle: `regles/${H('a')}.py` })
  assert.equal(lireJournal(journal(entree({ statut: 'écartée', auteur: 'eve' }), promue), 'energie', 'f').entrees.length, 2)
  assert.equal(lireJournal(journal(entree(), entree({ statut: 'écartée' })), 'energie', 'f').entrees.length, 2)
  invalide(() => lireJournal(journal(entree(), promue), 'energie', 'f'), 'déjà jugée')
})

test('écartée : comptée, mais ni parmi les verdicts ni parmi les crédits', () => {
  const p = validerEntree(entree({ auteur: 'bob', empreinte: H('b'), statut: 'promue', regle: `regles/${H('b')}.py` }), 'x')
  const e = validerEntree(entree({ empreinte: H('c'), statut: 'écartée' }), 'x')
  const registre = { defis: [{ nom: 'energie', entrees: [p, e] }] }
  const bon = { nom: 'energie', compteurs: compteurs({ promue: 1, écartée: 1 }), verdicts: [verdict(p)], credits: { bob: 1 } }
  assert.deepEqual(ecartsAvecResultats(registre, [bon]), [])
  assert.match(ecartsAvecResultats(registre, [{ ...bon, compteurs: compteurs({ promue: 1 }) }]).join('\n'), /écartée/)
  assert.match(ecartsAvecResultats(registre, [{ ...bon, verdicts: [verdict(p), verdict(e)] }]).join('\n'), /verdicts/)
  assert.match(ecartsAvecResultats(registre, [{ ...bon, credits: { bob: 1, ada: 1 } }]).join('\n'), /crédits/)
  assert.deepEqual(inscrits(registre).map((i) => i.statut), ['promue', 'écartée'])
})
