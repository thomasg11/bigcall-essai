// Validation, à la frontière, des données de la page des résultats (site/donnees.json,
// produites par `python3 -m moteur page`, voir moteur/page.py). Fonction pure : elle rend une copie
// vérifiée ou lève DonneesInvalides avec le chemin exact du champ fautif. Écrite en JavaScript (avec
// ses types dans valider.d.mts) pour être testée par `node --test`, sans paquet à installer.
//
// Les listes blanches reprennent celles de moteur/page.py : une clé inconnue dans un verdict ou un étage
// fait échouer la construction, pour qu'aucun chiffre caché ne puisse s'afficher par accident.

export class DonneesInvalides extends Error {
  constructor(chemin, attendu) {
    super(`${chemin} : ${attendu}`)
    this.name = 'DonneesInvalides'
  }
}

// `écartée` : un essai compté (écrit par le contrôle d'écriture sur GitHub), jamais un verdict publié.
export const STATUTS = ['promue', 'rejetée', 'forme', 'doublon', 'quota', 'écartée']
export const STATUTS_JUGES = ['promue', 'rejetée']
const SENS = ['mieux', 'pire', 'égal']
const CLES_VERDICT = ['statut', 'empreinte', 'auteur', 'quand', 'reference', 'defi', 'version_charte',
  'public', 'cache', 'reserve', 'reproductible']
const CLES_MASQUEES = ['admis', 'motif', 'cedes', 'raison']
const CLES_ETAGES = {
  public: [...CLES_MASQUEES, 'objectif_reference', 'objectif_candidat', 'bilans', 'scenario', 'jour'],
  cache: CLES_MASQUEES,
  reserve: ['admis', 'motif'],
}
const CLES_DEFI = ['nom', 'ouvert', 'charte', 'reference', 'epuise', 'credits', 'compteurs', 'verdicts', 'lectures']

// --- briques --------------------------------------------------------------------------------------

const estObjet = (v) => typeof v === 'object' && v !== null && !Array.isArray(v)

function objet(v, chemin) {
  if (!estObjet(v)) throw new DonneesInvalides(chemin, 'objet attendu')
  return v
}

function liste(v, chemin) {
  if (!Array.isArray(v)) throw new DonneesInvalides(chemin, 'liste attendue')
  return v
}

function texte(v, chemin) {
  if (typeof v !== 'string') throw new DonneesInvalides(chemin, 'texte attendu')
  return v
}

function booleen(v, chemin) {
  if (typeof v !== 'boolean') throw new DonneesInvalides(chemin, 'vrai ou faux attendu')
  return v
}

function entier(v, chemin) {
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new DonneesInvalides(chemin, 'nombre attendu')
  return v
}

const ouNul = (lire) => (v, chemin) => (v === null || v === undefined ? null : lire(v, chemin))

function parmi(valeurs) {
  return (v, chemin) => {
    if (!valeurs.includes(v)) throw new DonneesInvalides(chemin, `une valeur parmi ${valeurs.join(', ')} attendue`)
    return v
  }
}

function seulement(o, cles, chemin) {
  const inconnue = Object.keys(o).find((cle) => !cles.includes(cle))
  if (inconnue !== undefined) throw new DonneesInvalides(`${chemin}.${inconnue}`, 'clé inattendue, rien n\'est publié')
}

const textes = (v, chemin) => liste(v, chemin).map((t, i) => texte(t, `${chemin}[${i}]`))

// --- la charte (seuls les champs affichés sont vérifiés ; les autres restent ignorés) -------------

function charte(v, chemin) {
  const c = objet(v, chemin)
  const o = ouNul(objet)(c.objectif, `${chemin}.objectif`)
  return {
    titre: ouNul(texte)(c.titre, `${chemin}.titre`),
    version: String(c.version ?? ''),
    signeePar: ouNul(texte)(c.signee_par, `${chemin}.signee_par`) || null,
    objectif: o && {
      mesure: texte(o.mesure, `${chemin}.objectif.mesure`),
      zone: texte(o.zone ?? '*', `${chemin}.objectif.zone`),
      sens: texte(o.sens, `${chemin}.objectif.sens`),
      agregat: texte(o.agregat, `${chemin}.objectif.agregat`),
    },
    gardeFous: liste(c.garde_fous ?? [], `${chemin}.garde_fous`).map((g, i) => {
      const p = `${chemin}.garde_fous[${i}]`
      const gf = objet(g, p)
      return { nom: texte(gf.nom, `${p}.nom`), mesure: texte(gf.mesure, `${p}.mesure`), portee: texte(gf.portee, `${p}.portee`) }
    }),
    priorites: textes(c.priorites ?? [], `${chemin}.priorites`),
    refus: ouNul(texte)(c.refus, `${chemin}.refus`),
  }
}

// --- les étages d'un verdict ----------------------------------------------------------------------

function cedePublic(v, p) {
  const c = objet(v, p)
  seulement(c, ['garde_fou', 'zone', 'scenario', 'avant', 'apres'], p)
  return {
    gardeFou: texte(c.garde_fou, `${p}.garde_fou`), zone: texte(c.zone, `${p}.zone`),
    scenario: texte(c.scenario, `${p}.scenario`), avant: entier(c.avant, `${p}.avant`), apres: entier(c.apres, `${p}.apres`),
  }
}

function cedeCache(v, p) {
  const c = objet(v, p)
  seulement(c, ['garde_fou', 'zone'], p)
  return { gardeFou: texte(c.garde_fou, `${p}.garde_fou`), zone: texte(c.zone, `${p}.zone`) }
}

function etagePublic(v, p) {
  const e = objet(v, p)
  seulement(e, CLES_ETAGES.public, p)
  const bilans = ouNul(objet)(e.bilans, `${p}.bilans`)
  return {
    admis: booleen(e.admis, `${p}.admis`),
    motif: texte(e.motif, `${p}.motif`),
    cedes: liste(e.cedes ?? [], `${p}.cedes`).map((c, i) => cedePublic(c, `${p}.cedes[${i}]`)),
    scenario: ouNul(texte)(e.scenario, `${p}.scenario`),
    jour: ouNul(entier)(e.jour, `${p}.jour`),
    raison: ouNul(texte)(e.raison, `${p}.raison`),
    aCandidat: Boolean(bilans && estObjet(bilans.candidat)),
  }
}

function etageCache(v, p) {
  const e = objet(v, p)
  seulement(e, CLES_ETAGES.cache, p)
  return {
    admis: booleen(e.admis, `${p}.admis`),
    motif: texte(e.motif, `${p}.motif`),
    cedes: liste(e.cedes ?? [], `${p}.cedes`).map((c, i) => cedeCache(c, `${p}.cedes[${i}]`)),
    raison: ouNul(texte)(e.raison, `${p}.raison`),
  }
}

function etageReserve(v, p) {
  const e = objet(v, p)
  seulement(e, CLES_ETAGES.reserve, p)
  return { admis: booleen(e.admis, `${p}.admis`) }
}

function verdict(v, p) {
  const o = objet(v, p)
  seulement(o, CLES_VERDICT, p)
  if ('reproductible' in o && o.reproductible !== false) {
    throw new DonneesInvalides(`${p}.reproductible`, 'seule la valeur false est admise')
  }
  const ref = objet(o.reference, `${p}.reference`)
  return {
    statut: parmi(STATUTS_JUGES)(o.statut, `${p}.statut`),
    empreinte: texte(o.empreinte, `${p}.empreinte`),
    auteur: texte(o.auteur, `${p}.auteur`),
    quand: texte(o.quand, `${p}.quand`),
    reference: {
      empreinte: ouNul(texte)(ref.empreinte, `${p}.reference.empreinte`),
      temoin: texte(ref.origine, `${p}.reference.origine`) === 'témoin',
    },
    reproductible: o.reproductible !== false,
    public: ouNul(etagePublic)(o.public, `${p}.public`),
    cache: ouNul(etageCache)(o.cache, `${p}.cache`),
    reserve: ouNul(etageReserve)(o.reserve, `${p}.reserve`),
  }
}

// --- la lecture du bilan public (calculée par moteur/page.py, jamais recalculée ici) ---------------

function laCase(v, p) {
  const c = objet(v, p)
  return {
    reference: ouNul(entier)(c.reference, `${p}.reference`),
    candidat: ouNul(entier)(c.candidat, `${p}.candidat`),
    ecart: ouNul(entier)(c.ecart, `${p}.ecart`),
    sens: ouNul(parmi(SENS))(c.sens, `${p}.sens`),
  }
}

function lecture(v, p) {
  const l = objet(v, p)
  const scenarios = textes(l.scenarios, `${p}.scenarios`)
  const o = ouNul(objet)(l.objectif, `${p}.objectif`)
  return {
    scenarios,
    objectif: o && {
      mesure: texte(o.mesure, `${p}.objectif.mesure`),
      zone: texte(o.zone, `${p}.objectif.zone`),
      ...laCase(o, `${p}.objectif`),
    },
    lignes: liste(l.lignes, `${p}.lignes`).map((brute, i) => {
      const q = `${p}.lignes[${i}]`
      const ligne = objet(brute, q)
      const cases = liste(ligne.cases, `${q}.cases`).map((c, j) => laCase(c, `${q}.cases[${j}]`))
      if (cases.length !== scenarios.length) throw new DonneesInvalides(`${q}.cases`, `${scenarios.length} cases attendues`)
      return {
        mesure: texte(ligne.mesure, `${q}.mesure`),
        zone: ouNul(texte)(ligne.zone, `${q}.zone`),
        total: booleen(ligne.total, `${q}.total`),
        gardeFous: textes(ligne.garde_fous, `${q}.garde_fous`),
        cases,
      }
    }),
  }
}

// --- un défi, l'ensemble --------------------------------------------------------------------------

function nombres(v, p) {
  return Object.fromEntries(Object.entries(objet(v, p)).map(([cle, n]) => [cle, entier(n, `${p}.${cle}`)]))
}

function defi(v, p) {
  const d = objet(v, p)
  seulement(d, CLES_DEFI, p)
  const verdicts = liste(d.verdicts, `${p}.verdicts`).map((x, i) => verdict(x, `${p}.verdicts[${i}]`))
  const lectures = objet(d.lectures, `${p}.lectures`)
  const compteurs = objet(d.compteurs, `${p}.compteurs`)
  return {
    nom: texte(d.nom, `${p}.nom`),
    ouvert: booleen(d.ouvert, `${p}.ouvert`),
    epuise: booleen(d.epuise, `${p}.epuise`),
    charte: charte(d.charte, `${p}.charte`),
    reference: ouNul(texte)(d.reference, `${p}.reference`),
    credits: nombres(d.credits, `${p}.credits`),
    compteurs: Object.fromEntries(STATUTS.map((s) => [s, entier(compteurs[s] ?? 0, `${p}.compteurs.${s}`)])),
    verdicts: verdicts.map((x) => ({
      ...x,
      lecture: ouNul(lecture)(lectures[x.empreinte], `${p}.lectures.${x.empreinte.slice(0, 12)}`),
    })),
  }
}

/** Rend les données vérifiées, ou lève DonneesInvalides. */
export function validerDonnees(brut) {
  const racine = objet(brut, 'donnees')
  return { defis: liste(racine.defis, 'donnees.defis').map((d, i) => defi(d, `donnees.defis[${i}]`)) }
}
