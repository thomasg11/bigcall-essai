"""Tâche d'écriture, en fonctions pures : du verdict et de la soumission, le commentaire public de la pull
request, l'entrée du registre et la décision de fusionner ou de fermer. Aucun appel à GitHub.

La tâche d'écriture ne voit ni la règle ni les graines : elle ne reçoit que le fichier de verdict, produit dans
un environnement réputé hostile. Tout texte du verdict est donc traité comme hostile, même après
`verdict_schema.valider` (défense en profondeur) : il n'entre dans le commentaire que par `bloc_litteral`
(bloc de code clôturé) ou `code_en_ligne` (span de code), après retrait des caractères de contrôle, de format
(dont les caractères de direction) et des séparateurs de ligne, et sous une longueur bornée. Dans un bloc ou
un span de code, Markdown ne crée ni mise en forme, ni lien, ni image, ni mention, ni référence, ni balise ;
la barrière est plus longue que toute suite de backticks du contenu, qui tient sur une ligne : il ne peut
pas la fermer. Un nombre du verdict n'y entre que par `nombre` (entier exact et borné). Le compte affiché et
inscrit est celui de la soumission, jamais un champ du verdict. Le commentaire ne dit que ce que le moteur a
constaté ; ce que l'appelant fait ensuite (fusion, fermeture, écart) s'annonce par `suite(langue, issue)`.

Décision de fermer (sans fusionner) la pull request, par statut :
- promue : non, l'appelant la fusionne (la fusion la ferme) ;
- rejetée : non, la règle a été jugée : son bilan et sa discussion restent un résultat public ouvert ;
- forme, doublon, quota : oui, rien n'a été jugé ; le commentaire dit quoi faire (nouvelle pull request).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from controle.soumission import Soumission, compte_github
from controle.verdict_schema import valider
from moteur.admission import MOTIF_ADMIS, MOTIF_GARDE_FOU, MOTIF_OBJECTIF
from moteur.registre import CHAMPS
from moteur.registre import valider as registre_valider
from moteur.verdict import (MOTIF_CONFIRMEE, MOTIF_NON_CONFIRMEE, MOTIF_REJET, RAISON_BUDGET, RAISON_DELAI,
                            RAISON_REGLE, RAISON_SIMULATEUR)

COMMENTAIRE_MAX = 30_000   # GitHub accepte 65 536 caractères
TEXTE_MAX = 1000           # texte libre affiché dans un bloc
NOM_MAX = 64               # nom ou empreinte affichés dans un span de code
LIGNES_MAX = 60            # lignes du bilan public affichées
CEDES_MAX = 20             # garde-fous cédés affichés, par suite
LANGUES = ("fr", "en")
ENTIER_MAX = 10 ** 12      # borne des entiers du verdict (comme `verdict_schema`)
FERMER = {"promue": False, "rejetée": False, "forme": True, "doublon": True, "quota": True}
_EMPREINTE = re.compile(r"[0-9a-f]{64}")

TEXTES = {
    "fr": {
        "statut": {"promue": "**Statut : promue** — conforme à la charte, à soumettre au vote.",
                   "rejetée": "**Statut : rejetée** — la règle n'est pas admise.",
                   "forme": "**Statut : refusée à la forme** — la règle n'a pas été jugée.",
                   "doublon": "**Statut : doublon** — la règle n'a pas été jugée de nouveau.",
                   "quota": "**Statut : quota atteint** — la règle n'a pas été jugée."},
        "infos": "Défi {defi} · compte {compte} · empreinte {empreinte} · référence {reference} ({origine}).",
        "origine": {"témoin": "témoin du défi", "promue": "dernière règle promue"},
        "suite": {"promue": "La règle a réduit l'objectif sans qu'aucun garde-fou cède, sur la suite "
                            "publique comme sur la suite cachée, et la contre-épreuve l'a confirmé. Le vote "
                            "n'est pas encore ouvert.",
                  "rejetée": "Tu peux soumettre une autre règle dans une nouvelle pull request.",
                  "forme": "Corrige ta règle d'après ce message, puis soumets-la dans une nouvelle pull "
                           "request.",
                  "doublon": "Une règle au code identique (espaces et commentaires mis à part) a déjà été "
                             "jugée : change vraiment la règle avant de la soumettre de nouveau.",
                  "quota": "Ton nombre d'essais pour aujourd'hui est atteint : soumets de nouveau demain, "
                           "dans une nouvelle pull request."},
        "message": "Message du moteur :",
        "public": "### Suite publique",
        "motif": {MOTIF_ADMIS: "Admise : objectif réduit, aucun garde-fou n'a cédé.",
                  MOTIF_OBJECTIF: "Non admise : objectif non réduit.",
                  MOTIF_GARDE_FOU: "Non admise : un garde-fou a cédé.",
                  MOTIF_REJET: "Non admise : rejet à l'exécution."},
        "objectif": "Objectif (pire épisode) : référence {ref}, candidate {cand}.",
        "rejet": "Scénario {scenario}, jour {jour}. Raison :",
        "raison": "Raison :",
        "cedes_public": "| Garde-fou | Zone | Scénario | Avant | Après |",
        "bilan": "| Scénario | Mesure | Zone | Référence | Candidate |",
        "tronque": "Lignes affichées : {affiche} sur {total}.",
        "cache": "### Suite cachée",
        "cache_etat": {None: "Non jouée : la suite publique n'a pas admis la règle.",
                       MOTIF_ADMIS: "Admise.", MOTIF_OBJECTIF: "Non admise : objectif non réduit.",
                       MOTIF_GARDE_FOU: "Non admise : garde-fou cédé, sans autre détail :"},
        "cache_rejet": {RAISON_DELAI: "Non admise : délai dépassé.",
                        RAISON_REGLE: "Non admise : erreur de la règle.",
                        RAISON_SIMULATEUR: "Non admise : erreur du simulateur."},
        "cede_cache": "- {garde_fou}, zone {zone}",
        "reserve": {None: "Réserve : non jouée", True: "Réserve : confirmée", False: "Réserve : non confirmée"},
        "reproductible": ("Nouvelle exécution : le résultat n'a pas été reproduit à l'identique ; "
                          "la règle est rejetée."),
        "epuise": ("Non admise : la règle a épuisé le temps total accordé à une vérification. Aucune suite "
                   "n'est détaillée."),
    },
    "en": {
        "statut": {"promue": "**Status: promoted** — complies with the charter, to be submitted to the vote.",
                   "rejetée": "**Status: rejected** — the rule is not admitted.",
                   "forme": "**Status: refused on form** — the rule was not judged.",
                   "doublon": "**Status: duplicate** — the rule was not judged again.",
                   "quota": "**Status: quota reached** — the rule was not judged."},
        "infos": "Challenge {defi} · account {compte} · fingerprint {empreinte} · reference {reference} "
                 "({origine}).",
        "origine": {"témoin": "baseline of the challenge", "promue": "last promoted rule"},
        "suite": {"promue": "The rule reduced the objective without any safeguard giving way, on the "
                            "public suite as on the hidden suite, and the counter-check confirmed it. The "
                            "vote is not open yet.",
                  "rejetée": "You can submit another rule in a new pull request.",
                  "forme": "Fix your rule according to this message, then submit it in a new pull request.",
                  "doublon": "A rule with identical code (spaces and comments aside) has already been "
                             "judged: really change the rule before submitting it again.",
                  "quota": "Your number of attempts for today is reached: submit again tomorrow, in a new "
                           "pull request."},
        "message": "Message from the engine (in French):",
        "public": "### Public suite",
        "motif": {MOTIF_ADMIS: "Admitted: objective reduced, no safeguard gave way.",
                  MOTIF_OBJECTIF: "Not admitted: objective not reduced.",
                  MOTIF_GARDE_FOU: "Not admitted: a safeguard gave way.",
                  MOTIF_REJET: "Not admitted: rejected at run time."},
        "objectif": "Objective (worst episode): reference {ref}, candidate {cand}.",
        "rejet": "Scenario {scenario}, day {jour}. Reason (in French):",
        "raison": "Reason (in French):",
        "cedes_public": "| Safeguard | Zone | Scenario | Before | After |",
        "bilan": "| Scenario | Measure | Zone | Reference | Candidate |",
        "tronque": "Rows shown: {affiche} of {total}.",
        "cache": "### Hidden suite",
        "cache_etat": {None: "Not played: the public suite did not admit the rule.",
                       MOTIF_ADMIS: "Admitted.", MOTIF_OBJECTIF: "Not admitted: objective not reduced.",
                       MOTIF_GARDE_FOU: "Not admitted: safeguard gave way, without further detail:"},
        "cache_rejet": {RAISON_DELAI: "Not admitted: time limit exceeded.",
                        RAISON_REGLE: "Not admitted: error in the rule.",
                        RAISON_SIMULATEUR: "Not admitted: simulator error."},
        "cede_cache": "- {garde_fou}, zone {zone}",
        "reserve": {None: "Reserve: not played", True: "Reserve: confirmed", False: "Reserve: not confirmed"},
        "reproductible": "Second run: the result was not reproduced identically; the rule is rejected.",
        "epuise": ("Not admitted: the rule used up the total time allowed for a verification. No suite is "
                   "detailed."),
    },
}


SUITES = {
    "fr": {"fusionnee": "Cette pull request a été fusionnée.",
           "fusion_echouee": "La fusion automatique de cette pull request n'a pas pu se faire ; elle reste "
                             "ouverte, sans fusion.",
           "fermee": "Cette pull request est fermée.",
           "ecart": ("La pull request a changé pendant le jugement : rien n'a été fusionné. L'essai est "
                     "tout de même compté dans les essais du jour ; tu peux soumettre à nouveau.")},
    "en": {"fusionnee": "This pull request has been merged.",
           "fusion_echouee": "The automatic merge of this pull request could not be done; it stays open, "
                             "unmerged.",
           "fermee": "This pull request is closed.",
           "ecart": ("The pull request changed during the verification: nothing was merged. The attempt "
                     "still counts toward today's attempts; you can submit again.")},
}


def suite(langue: str, issue: str) -> str:
    """Phrase fixe, sans aucun texte du verdict, que l'appelant ajoute après avoir agi (`issue` parmi
    `fusionnee`, `fusion_echouee`, `fermee`, `ecart` — essai inscrit et compté, sans fusion)."""
    if langue not in SUITES or issue not in SUITES[langue]:
        raise ValueError("langue ou issue inconnue")
    return SUITES[langue][issue]


@dataclass(frozen=True)
class Ecriture:
    commentaire: str
    entree_registre: dict
    fusionner: bool
    fermer: bool


# --- échappement ---------------------------------------------------------------------------------

def _nettoyer(texte: object, borne: int) -> str:
    """Texte sur une ligne, sans contrôle, format (direction), séparateur de ligne ; tronqué à `borne`."""
    propre = "".join(c for c in str(texte) if unicodedata.category(c)[0] != "C"
                     and unicodedata.category(c) not in ("Zl", "Zp"))
    return propre if len(propre) <= borne else propre[:borne] + "…"


def nombre(valeur: object) -> str:
    """Seule voie d'un nombre du verdict vers le commentaire : un entier exact et borné, sinon ValueError."""
    if type(valeur) is not int or not -ENTIER_MAX <= valeur <= ENTIER_MAX:
        raise ValueError("verdict refusé : entier borné attendu")
    return str(valeur)


def _choisir(table: dict, cle: object) -> str:
    """Texte fixe choisi par une valeur du verdict ; valeur inconnue : ValueError."""
    if not (cle is None or type(cle) in (str, bool)) or cle not in table:
        raise ValueError("verdict refusé : valeur inconnue")
    return table[cle]


def _plus_longue_suite(texte: str) -> int:
    return max((len(s) for s in re.findall(r"`+", texte)), default=0)


def bloc_litteral(texte: object) -> str:
    """Bloc de code clôturé de trois lignes, que le contenu (une seule ligne) ne peut pas fermer."""
    contenu = _nettoyer(texte, TEXTE_MAX)
    barriere = "`" * max(3, _plus_longue_suite(contenu) + 1)
    return f"{barriere}text\n{contenu}\n{barriere}"


def code_en_ligne(texte: object) -> str:
    """Span de code sur une ligne, sans `|` (il couperait une cellule de tableau)."""
    contenu = _nettoyer(texte, NOM_MAX).replace("|", "¦")
    if not contenu.strip():
        return "`—`"
    if "`" not in contenu:
        return f"`{contenu}`"
    barriere = "`" * (_plus_longue_suite(contenu) + 1)
    return f"{barriere} {contenu} {barriere}"


# --- liaison du verdict à la soumission ----------------------------------------------------------

def _empreinte(valeur: object, ou: str) -> str:
    if type(valeur) is not str or not _EMPREINTE.fullmatch(valeur):
        raise ValueError(f"empreinte invalide ({ou}) : 64 caractères hexadécimaux minuscules attendus")
    return valeur


def meme_empreinte(verdict: dict, empreinte_du_fichier: str) -> bool:
    """Vrai si le verdict porte l'empreinte de la règle lue par l'appelant (`moteur.forme.empreinte` des
    octets lus par l'API ; SHA-256 brut si la source ne s'analyse pas, comme le moteur)."""
    if type(verdict) is not dict:
        raise ValueError("verdict invalide : objet attendu")
    return _empreinte(verdict.get("empreinte"), "verdict") == _empreinte(empreinte_du_fichier, "fichier")


def meme_reference(verdict: dict, empreinte_reference_courante: str) -> bool:
    """Vrai si le verdict a été rendu contre la référence courante du défi, fournie par l'appelant."""
    reference = verdict.get("reference") if type(verdict) is dict else None
    if type(reference) is not dict:
        raise ValueError("verdict invalide : référence attendue")
    return (_empreinte(reference.get("empreinte"), "référence du verdict")
            == _empreinte(empreinte_reference_courante, "référence courante"))


def _lier(verdict: dict, soumission: Soumission) -> None:
    if type(verdict) is not dict or verdict.get("auteur") != soumission.compte \
            or verdict.get("defi") != soumission.defi:
        raise ValueError("verdict refusé : il n'est pas celui de cette soumission (auteur ou défi)")


def _soumission(soumission: object) -> Soumission:
    if type(soumission) is not Soumission or type(soumission.defi) is not str:
        raise ValueError("soumission invalide")
    compte_github(soumission.compte)
    return soumission


# --- commentaire ---------------------------------------------------------------------------------

def _tableau(entete: str, lignes: list[str], total: int, t: dict) -> list[str]:
    separateur = "|" + "---|" * (entete.count("|") - 1)
    pied = [] if total <= len(lignes) else ["", t["tronque"].format(affiche=len(lignes), total=total)]
    return ["", entete, separateur, *lignes, *pied]


def _lignes_bilan(bilans: dict) -> tuple[list[str], int]:
    reference, candidat = bilans["reference"], bilans["candidat"]
    lignes, total = [], 0
    for scenario, mesures in reference.items():
        for mesure, zones in mesures.items():
            for zone, valeur in zones.items():
                total += 1
                if len(lignes) < LIGNES_MAX:
                    cand = "—" if candidat is None else nombre(candidat[scenario][mesure][zone])
                    lignes.append(f"| {code_en_ligne(scenario)} | {code_en_ligne(mesure)} | "
                                  f"{code_en_ligne(zone)} | {nombre(valeur)} | {cand} |")
    return lignes, total


def _public(bloc: dict, t: dict) -> list[str]:
    sortie = ["", t["public"], "", _choisir(t["motif"], bloc["motif"])]
    if "objectif_reference" in bloc:
        sortie += ["", t["objectif"].format(ref=nombre(bloc["objectif_reference"]),
                                            cand=nombre(bloc["objectif_candidat"]))]
    elif "scenario" in bloc:
        scenario = "—" if bloc["scenario"] is None else code_en_ligne(bloc["scenario"])
        sortie += ["", t["rejet"].format(scenario=scenario, jour=nombre(bloc["jour"])), "",
                   bloc_litteral(bloc["raison"])]
    else:
        sortie += ["", t["raison"], "", bloc_litteral(bloc["raison"])]
    cedes = bloc.get("cedes", [])
    if cedes:
        lignes = [f"| {code_en_ligne(c['garde_fou'])} | {code_en_ligne(c['zone'])} | "
                  f"{code_en_ligne(c['scenario'])} | {nombre(c['avant'])} | {nombre(c['apres'])} |"
                  for c in cedes[:CEDES_MAX]]
        sortie += _tableau(t["cedes_public"], lignes, len(cedes), t)
    lignes, total = _lignes_bilan(bloc["bilans"])
    return sortie + _tableau(t["bilan"], lignes, total, t)


def _cache(bloc: dict | None, t: dict) -> list[str]:
    """Ce que le verdict dit de la suite cachée : quel garde-fou a cédé, jamais un chiffre."""
    if bloc is not None and bloc["motif"] == MOTIF_REJET:
        return ["", t["cache"], "", _choisir(t["cache_rejet"], bloc["raison"])]
    sortie = ["", t["cache"], "", _choisir(t["cache_etat"], None if bloc is None else bloc["motif"])]
    if bloc is not None and bloc["cedes"]:
        sortie += [""] + [t["cede_cache"].format(garde_fou=code_en_ligne(c["garde_fou"]),
                                                 zone=code_en_ligne(c["zone"]))
                          for c in bloc["cedes"][:CEDES_MAX]]
    return sortie


def _reserve(bloc: object) -> bool | None:
    """Réserve non jouée (None), confirmée (True) ou non confirmée (False) ; toute autre forme : ValueError."""
    formes = {True: {"admis": True, "motif": MOTIF_CONFIRMEE},
              False: {"admis": False, "motif": MOTIF_NON_CONFIRMEE}}
    if bloc is None:
        return None
    for confirmee, forme in formes.items():
        if bloc == forme and type(bloc["admis"]) is bool:
            return confirmee
    raise ValueError("verdict refusé : réserve inattendue")


def _jugement(verdict: dict, t: dict) -> list[str]:
    if verdict["public"].get("raison") == RAISON_BUDGET:  # même texte, où que le budget ait cédé
        return ["", t["epuise"]]
    reserve = _reserve(verdict["reserve"])
    sortie = [*_public(verdict["public"], t), *_cache(verdict["cache"], t),
              "", _choisir(t["reserve"], reserve)]
    if verdict.get("reproductible") is False:
        sortie += ["", t["reproductible"]]
    return sortie


def _commentaire(verdict: dict, soumission: Soumission, t: dict) -> str:
    statut, reference = verdict["statut"], verdict["reference"]
    infos = t["infos"].format(defi=code_en_ligne(soumission.defi), compte=code_en_ligne(soumission.compte),
                              empreinte=code_en_ligne(verdict["empreinte"]),
                              reference=code_en_ligne(reference["empreinte"]),
                              origine=_choisir(t["origine"], reference["origine"]))
    corps = [_choisir(t["statut"], statut), "", infos]
    if statut in ("promue", "rejetée"):
        corps += _jugement(verdict, t) + ["", t["suite"][statut]]
    else:
        corps += ["", t["message"], "", bloc_litteral(verdict["message"]), "", t["suite"][statut]]
    texte = "\n".join(corps) + "\n"
    if len(texte) > COMMENTAIRE_MAX:
        raise ValueError("commentaire trop long")
    return texte


# --- point d'entrée ------------------------------------------------------------------------------

def preparer(verdict: dict, soumission: Soumission, langue: str = "fr") -> Ecriture:
    """Prépare le commentaire, l'entrée du registre et les décisions de fusionner et de fermer.

    Le verdict passe d'abord `verdict_schema.valider` (forme exacte et cohérence interne), puis doit porter
    l'auteur (`soumission.compte`, casse comprise) et le défi de la soumission ; sinon `ValueError` et rien
    n'est préparé. Les entrées ne sont pas modifiées.

    `valider` prouve la cohérence du verdict, pas son authenticité, et cette tâche ne voit pas la règle.
    Avant d'écrire, et surtout avant de fusionner, l'appelant DOIT encore vérifier :
    - `meme_empreinte(verdict, e)`, où `e` est l'empreinte du fichier de la pull request lu par l'API au
      commit jugé (et que ce commit est toujours la tête de la pull request) ;
    - `meme_reference(verdict, r)`, où `r` est l'empreinte de la référence courante du défi au registre
      (dernière promue, sinon témoin) : une promotion jugée contre une ancienne référence ne fusionne pas ;
    - que l'empreinte n'est pas déjà `promue` ou `rejetée` au registre (`Registre.inscrire` le refuse) ;
    - que la pull request ne touche toujours que `soumission.chemin` (`controle.soumission.analyser`).
    """
    if langue not in LANGUES:
        raise ValueError("langue inconnue : fr ou en")
    soumission = _soumission(soumission)
    v = valider(verdict)
    try:
        return _ecriture(v, soumission, TEXTES[langue])
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError):
        raise ValueError("verdict refusé : forme inattendue") from None


def _fusionner(v: dict) -> bool:
    """Promue, admise aux trois étages, réserve confirmée, reproduite : vérifié sans dépendre du schéma."""
    def admis(bloc: object) -> bool:
        return type(bloc) is dict and bloc.get("admis") is True

    return (v["statut"] == "promue" and admis(v["public"]) and admis(v["cache"])
            and _reserve(v["reserve"]) is True and "reproductible" not in v)


def _ecriture(v: dict, soumission: Soumission, t: dict) -> Ecriture:
    _lier(v, soumission)
    entree = {"quand": v["quand"], "auteur": soumission.compte, "empreinte": v["empreinte"],
              "parent": v["reference"]["empreinte"], "statut": v["statut"], "version_charte": v["version_charte"]}
    registre_valider(entree)
    return Ecriture(commentaire=_commentaire(v, soumission, t),
                    entree_registre={champ: entree[champ] for champ in CHAMPS},
                    fusionner=_fusionner(v), fermer=_choisir(FERMER, v["statut"]))
