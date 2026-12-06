// Page des résultats : lit donnees.json et montre, défi par défi, la charte, la référence et les verdicts.
// Tout texte venu des données (auteurs, zones, raisons, chartes) est inséré par textContent, jamais
// interprété comme du HTML. Aucune dépendance, aucun appel réseau hors donnees.json.
"use strict";

const ZONE_GLOBALE = "*";
const STATUTS = {
  promue: { titre: "Conforme à la charte — à soumettre au vote", classe: "conforme" },
  "rejetée": { titre: "Non conforme à la charte", classe: "non-conforme" },
};
const COMPTEURS = [
  ["promue", "conformes à la charte"],
  ["rejetée", "non conformes"],
  ["forme", "refusées à la forme"],
  ["doublon", "déjà jugées (doublons)"],
  ["quota", "au-delà du quota du jour"],
];
const MOTIFS = {
  admis: "admise",
  "objectif non réduit": "objectif non réduit : la règle ne fait pas mieux que la référence",
  "garde-fou": "un garde-fou a cédé",
  "rejet à l'exécution": "rejet à l'exécution",
};
const SECRET = "Les scénarios de cet étage restent secrets, pour qu'aucune règle ne puisse être taillée sur " +
  "mesure pour eux : le verdict ne publie que l'admission, le motif et les garde-fous cédés, sans aucun chiffre.";
const MUETTE = "La réserve ne fait que confirmer : elle dit seulement si la règle y tient, sans motif, sans " +
  "garde-fou ni zone, sans aucun chiffre. Si elle en disait plus, chaque essai renseignerait sur ses scénarios, " +
  "et la réserve deviendrait une seconde suite cachée à apprendre au lieu d'une confirmation.";
const EPUISE = "Défi épuisé : la référence a atteint le plancher de l'objectif ; la suite est une décision " +
  "humaine, par une nouvelle version de la charte.";
const NON_REPRODUCTIBLE = "Deux rejeux de la même règle ont donné des résultats différents";
const NON_REPRODUCTIBLE_NOTE = "Avant toute promotion, la règle est rejouée une seconde fois sur chaque suite ; " +
  "les deux rejeux doivent rendre exactement les mêmes bilans. L'écart peut venir de n'importe quel étage : " +
  "les étages ci-dessous gardent ce qu'ils avaient dit.";
const DATES = new Intl.DateTimeFormat("fr-FR", { dateStyle: "long", timeStyle: "short" });

// --- construction sûre du DOM -----------------------------------------------------------------

function el(balise, attributs, ...enfants) {
  const noeud = document.createElement(balise);
  for (const [nom, valeur] of Object.entries(attributs || {})) {
    if (valeur !== null && valeur !== undefined && valeur !== false) noeud.setAttribute(nom, String(valeur));
  }
  for (const enfant of enfants.flat()) {
    if (enfant === null || enfant === undefined || enfant === false) continue;
    noeud.append(enfant instanceof Node ? enfant : document.createTextNode(String(enfant)));
  }
  return noeud;
}

// `texte` sert aux identifiants (mesures, zones, scénarios) ; `brut` à ce qui est déjà rédigé (titre, phrase, nom).
const texte = (valeur) => String(valeur ?? "").replaceAll("_", " ");
const brut = (valeur) => String(valeur ?? "");
const zone = (nom) => (nom === ZONE_GLOBALE ? "toutes zones" : texte(nom));
const lieuCede = (z) => (z === ZONE_GLOBALE ? "total des zones" : zone(z));
const motif = (nom) => MOTIFS[nom] || texte(nom);
const cite = (valeur) => `«\u00a0${texte(valeur)}\u00a0»`;
const signe = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

function dateLisible(iso) {
  const instant = new Date(iso);
  return Number.isNaN(instant.getTime()) ? texte(iso) : DATES.format(instant);
}

function empreinteCourte(empreinte) {
  return el("code", { class: "empreinte", title: empreinte }, String(empreinte).slice(0, 12));
}

// --- la charte --------------------------------------------------------------------------------

function objectifEnClair(objectif) {
  const sens = objectif.sens === "moins" ? "Réduire" : `Sens ${cite(objectif.sens)}`;
  const agregat = objectif.agregat === "pire_episode"
    ? "le pire épisode (la valeur la plus haute sur l'ensemble des scénarios)" : texte(objectif.agregat);
  return `${sens} ${agregat} de ${cite(objectif.mesure)}, ${zone(objectif.zone)}.`;
}

function gardeFou(gf) {
  const portee = gf.portee === "total"
    ? "sur le total des zones : ce total ne doit augmenter dans aucun scénario"
    : "zone par zone : aucune zone ne doit reculer, dans aucun scénario";
  return el("li", {}, el("strong", {}, texte(gf.nom)), ` — mesure ${cite(gf.mesure)}, ${portee}.`);
}

function charte(c) {
  const lignes = [
    ["Objectif", el("p", {}, c.objectif ? objectifEnClair(c.objectif) : "non précisé")],
    ["Ordre de priorité", el("ol", { class: "priorites" }, (c.priorites || []).map((p) => el("li", {}, texte(p))))],
    ["Garde-fous", el("ul", { class: "garde-fous" }, (c.garde_fous || []).map(gardeFou))],
    ["Ce qu'on refuse", el("blockquote", {}, brut(c.refus))],
  ];
  return el("section", { class: "bloc charte", "aria-label": "La charte" },
    el("h3", {}, "La charte"),
    el("p", { class: "note" }, `Version ${brut(c.version)}. `,
      c.signee_par ? ["Signée par ", el("strong", {}, brut(c.signee_par)), "."] : "Pas encore signée."),
    el("dl", {}, lignes.map(([titre, contenu]) => el("div", {}, el("dt", {}, titre), el("dd", {}, contenu)))));
}

// --- référence, crédits, compteurs ------------------------------------------------------------

function reference(defi) {
  const contenu = defi.reference
    ? ["La dernière règle conforme à la charte, empreinte ", empreinteCourte(defi.reference), "."]
    : ["Le témoin : la règle de départ du défi, tant qu'aucune règle n'a été jugée conforme."];
  return el("section", { class: "bloc" }, el("h3", {}, "La référence à battre"), el("p", {}, contenu));
}

function credits(defi) {
  const auteurs = Object.entries(defi.credits || {}).sort(([a], [b]) => a.localeCompare(b, "fr"));
  const liste = auteurs.length
    ? el("ul", { class: "credits" }, auteurs.map(([auteur, n]) =>
      el("li", {}, el("span", { class: "auteur" }, auteur), `, ${n} règle${n > 1 ? "s" : ""} conforme${n > 1 ? "s" : ""}`)))
    : el("p", { class: "note" }, "Aucun crédit pour l'instant.");
  return el("section", { class: "bloc" }, el("h3", {}, "Crédits"), liste);
}

function compteurs(defi) {
  const c = defi.compteurs || {};
  return el("section", { class: "bloc" }, el("h3", {}, "Essais inscrits au registre"),
    el("dl", { class: "compteurs" }, COMPTEURS.map(([cle, libelle]) =>
      el("div", {}, el("dt", {}, libelle), el("dd", {}, String(c[cle] ?? 0))))));
}

// --- bilan public par zone --------------------------------------------------------------------
// La lecture vient de moteur/page.py : seules les cases que l'admission juge portent un « sens ».

const LEGENDE = "Chaque case : référence → candidat, puis l'écart. L'objectif est jugé sur le pire épisode, " +
  "donné plus haut, et non case par case. Dans le tableau, «\u00a0mieux\u00a0» ou «\u00a0pire\u00a0» n'apparaît que là " +
  "où un garde-fou juge : par zone pour un garde-fou de zone, sur la ligne «\u00a0total des zones\u00a0» pour un " +
  "garde-fou de total. Les autres écarts sont donnés sans jugement.";

const nombre = (n) => (n === null || n === undefined ? "—" : String(n));

function ecart(e, sens) {
  if (e === null || e === undefined) return null;
  const mot = { mieux: " mieux", pire: " pire", "égal": " égal" }[sens] || "";
  return el("span", { class: "ecart" }, signe(e), mot);
}

function cellule(c) {
  const classe = c.sens === "mieux" || c.sens === "pire" ? `ecart-${c.sens}` : null;
  return el("td", { class: classe },
    el("span", { class: "valeurs" }, `${nombre(c.reference)} → ${nombre(c.candidat)}`), ecart(c.ecart, c.sens));
}

function enteteDeLigne(l) {
  const lieu = l.total ? "total des zones" : zone(l.zone);
  const juge = l.garde_fous.length ? `garde-fou ${l.garde_fous.map(cite).join(", ")}` : null;
  return el("th", { scope: "row", class: l.total ? "total" : null },
    el("span", { class: "mesure" }, texte(l.mesure)), el("span", { class: "zone" }, lieu),
    juge ? el("span", { class: "juge" }, juge) : null);
}

function objectifLu(o) {
  if (!o) return null;
  const classe = o.sens === "mieux" || o.sens === "pire" ? `ecart-${o.sens}` : null;
  return el("p", { class: "objectif" }, `Objectif, pire épisode de ${cite(o.mesure)} (${zone(o.zone)}) : `,
    el("span", { class: `pastille ${classe || ""}` }, `référence ${nombre(o.reference)} → candidat ${nombre(o.candidat)}`,
      o.ecart === null ? null : [" (", ecart(o.ecart, o.sens), ")"]));
}

function tableauDuBilan(lecture, aCandidat) {
  return el("figure", { class: "bilan" },
    el("figcaption", {}, el("strong", {}, "Bilan public par zone. "),
      aCandidat ? LEGENDE : "La règle n'a pas terminé ses scénarios : seule la référence a un bilan."),
    el("p", { class: "indice", "aria-hidden": "true" }, "Faire défiler le tableau →"),
    el("div", { class: "defile", tabindex: "0", role: "region", "aria-label": "Bilan public par zone, défile horizontalement" },
      el("table", {},
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Mesure et zone"),
          lecture.scenarios.map((s) => el("th", { scope: "col" }, texte(s))))),
        el("tbody", {}, lecture.lignes.map((l) => el("tr", {}, enteteDeLigne(l), l.cases.map(cellule)))))));
}

function cedesPublics(cedes) {
  if (!cedes || !cedes.length) return null;
  return el("ul", { class: "cedes" }, cedes.map((cd) => el("li", {},
    el("strong", {}, `Garde-fou ${cite(cd.garde_fou)} cédé`),
    ` — ${lieuCede(cd.zone)}, scénario ${texte(cd.scenario)} : ${cd.avant} → ${cd.apres} (${signe(cd.apres - cd.avant)} pire)`)));
}

function etagePublic(p, lecture) {
  if (!p) return null;
  const aCandidat = Boolean(p.bilans && p.bilans.candidat);
  const rejet = p.motif === "rejet à l'exécution"
    ? el("p", { class: "rejet" }, "Rejet à l'exécution",
      p.scenario ? `, scénario ${texte(p.scenario)}` : "", p.jour !== undefined && p.jour !== null ? `, jour ${p.jour}` : "",
      " : ", el("span", { class: "raison" }, String(p.raison ?? "")))
    : null;
  return el("section", { class: "etage" },
    el("h5", {}, "Étage public ", resultat(p)),
    el("p", { class: "note" }, "Scénarios publics : tous les chiffres sont montrés."),
    rejet, lecture ? objectifLu(lecture.objectif) : null, cedesPublics(p.cedes),
    lecture ? tableauDuBilan(lecture, aCandidat) : null);
}

function resultat(etage) {
  return el("span", { class: `resultat ${etage.admis ? "oui" : "non"}` },
    etage.admis ? "admise" : `non admise — ${motif(etage.motif)}`);
}

function etageSecret(nom, etage) {
  const titre = el("h5", {}, nom, " ", etage ? resultat(etage) : el("span", { class: "resultat neutre" }, "non joué"));
  if (!etage) {
    return el("section", { class: "etage" }, titre,
      el("p", { class: "note" }, "La vérification s'est arrêtée avant cet étage."));
  }
  const cedes = etage.cedes && etage.cedes.length
    ? el("ul", { class: "cedes" }, etage.cedes.map((cd) => el("li", {},
      el("strong", {}, `Garde-fou ${cite(cd.garde_fou)} cédé`), ` — ${lieuCede(cd.zone)}`)))
    : null;
  const raison = etage.raison ? el("p", { class: "rejet" }, "Raison : ", el("span", { class: "raison" }, String(etage.raison))) : null;
  return el("section", { class: "etage" }, titre, raison, cedes, el("p", { class: "note" }, SECRET));
}

function etageReserve(etage) {
  const verdictReserve = etage
    ? el("span", { class: `resultat ${etage.admis ? "oui" : "non"}` }, etage.admis ? "confirmée" : "non confirmée")
    : el("span", { class: "resultat neutre" }, "non joué");
  const note = etage ? MUETTE : "La vérification s'est arrêtée avant cet étage.";
  return el("section", { class: "etage" }, el("h5", {}, "Étage de réserve ", verdictReserve),
    el("p", { class: "note" }, note));
}

// --- un verdict, un défi ----------------------------------------------------------------------

function verdict(v, lecture) {
  const statut = STATUTS[v.statut] || { titre: texte(v.statut), classe: "non-conforme" };
  const ref = v.reference || {};
  const face = ref.origine === "témoin" ? ["au témoin"] : ["à la règle ", empreinteCourte(ref.empreinte)];
  return el("article", { class: `verdict ${statut.classe}` },
    el("h4", {}, statut.titre),
    el("p", { class: "meta" }, "Par ", el("span", { class: "auteur" }, String(v.auteur ?? "")),
      ", le ", el("time", { datetime: v.quand }, dateLisible(v.quand)),
      ". Règle ", empreinteCourte(v.empreinte), ", face ", face, "."),
    v.reproductible === false
      ? el("div", { class: "non-reproductible" },
        el("p", { class: "rejet" }, "Motif du rejet : ", el("strong", {}, `${NON_REPRODUCTIBLE}.`)),
        el("p", { class: "note" }, NON_REPRODUCTIBLE_NOTE))
      : null,
    etagePublic(v.public, lecture),
    etageSecret("Étage caché", v.cache),
    etageReserve(v.reserve));
}

function etatDuDefi(defi) {
  const c = defi.charte || {};
  return el("p", { class: "etiquettes" },
    el("span", { class: `tag ${defi.ouvert ? "open" : ""}` }, defi.ouvert ? "Ouvert aux soumissions" : "Fermé aux soumissions"),
    c.signee_par ? null : el("span", { class: "tag warn" }, "Charte non signée"),
    defi.epuise ? el("span", { class: "tag warn" }, "Défi épuisé") : null);
}

// Le titre de la charte est déjà rédigé : il s'affiche tel quel. À défaut, le nom du dossier, lisible.
const titreDuDefi = (d) => (d.charte && d.charte.titre ? brut(d.charte.titre) : texte(d.nom));

// Pourquoi un défi n'a encore aucun verdict. Le moteur n'accepte une règle que si la charte est signée et le
// défi ouvert ; `ouvert` dans les données vaut déjà les deux (moteur/page.py).
function sansVerdict(d) {
  const signee = Boolean(d.charte && d.charte.signee_par);
  const pourquoi = d.epuise
    ? "Le défi est épuisé : aucune règle ne sera plus jugée sans une nouvelle version de la charte."
    : d.ouvert
    ? "Le défi est ouvert aux soumissions : la première règle jugée apparaîtra ici."
    : signee
      ? "Le défi est fermé aux soumissions : aucune règle ne peut être jugée tant qu'il n'est pas ouvert."
      : "Le défi est fermé aux soumissions et sa charte n'est pas encore signée. Une règle ne peut être " +
        "jugée qu'une fois la charte signée et le défi ouvert.";
  return el("div", { class: "vide" }, el("p", {}, "Aucun verdict pour l'instant."), el("p", {}, pourquoi));
}

function defi(d) {
  const c = d.charte || {};
  const id = `defi-${d.nom}`;
  const verdicts = d.verdicts || [];
  return el("section", { class: "section defi", id, "aria-labelledby": `${id}-titre` },
    el("h2", { id: `${id}-titre` }, titreDuDefi(d)),
    etatDuDefi(d),
    d.epuise ? el("p", { class: "epuise", role: "status" }, el("strong", {}, EPUISE)) : null,
    el("div", { class: "colonnes" }, charte(c),
      el("div", { class: "cote" }, reference(d), credits(d), compteurs(d))),
    el("h3", { class: "titre-verdicts" }, `Verdicts (${verdicts.length})`,
      verdicts.length > 1 ? el("span", { class: "note" }, ", du plus récent au plus ancien") : null),
    verdicts.length
      ? verdicts.map((v) => verdict(v, (d.lectures || {})[v.empreinte]))
      : sansVerdict(d));
}

function sommaire(defis) {
  const nav = document.getElementById("sommaire");
  nav.replaceChildren(el("ul", {}, defis.map((d) => el("li", {}, el("a", { href: `#defi-${d.nom}` }, titreDuDefi(d))))));
  nav.hidden = defis.length === 0;
}

function afficher(donnees) {
  const defis = Array.isArray(donnees.defis) ? donnees.defis : [];
  const cadre = document.querySelector("#contenu .wrap");
  sommaire(defis);
  cadre.replaceChildren(...(defis.length ? defis.map(defi)
    : [el("p", { class: "etat" }, "Aucun défi à montrer.")]));
}

function echec(raison) {
  const cadre = document.querySelector("#contenu .wrap");
  cadre.replaceChildren(el("div", { class: "etat erreur", role: "alert" },
    el("p", {}, el("strong", {}, "Les résultats n'ont pas pu être chargés.")),
    el("p", {}, "Le fichier donnees.json manque ou est illisible. Il se produit avec ",
      el("code", {}, "python3 -m moteur page"), ", puis la page se recharge."),
    el("p", { class: "note" }, `Détail : ${raison}`)));
}

fetch("donnees.json", { cache: "no-store" })
  .then((reponse) => {
    if (!reponse.ok) throw new Error(`réponse ${reponse.status}`);
    return reponse.json();
  })
  .then(afficher)
  .catch((erreur) => echec(erreur.message));
