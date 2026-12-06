"""Verdict en fichier, silence, durée constante (`--sortie`, `--silence`, `--duree-min`) et schéma fermé du
verdict (`controle.verdict_schema`) : un verdict forgé ou tronqué remis à la tâche d'écriture est refusé."""

import copy
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from controle import verdict_schema
from controle.verdict_schema import charger, valider
from moteur import __main__ as point_d_entree, registre, verifier
from tests.test_bout_en_bout import RACINE_DEPOT, REGLES, lignes_du_registre, preparer

DUREE = 1.0
TOLERANCE = 0.05  # horloges du parent et de l'enfant : l'enfant démarre après la mesure du parent


# --- les verdicts réels, produits par le moteur ---------------------------------------------------

def _juger(racine, regle, auteur):
    return verifier.verifier(racine, "jouet", regle, auteur, "complet")


def _forme(dossier: Path) -> Path:
    mauvaise = dossier / "mauvaise.py"
    mauvaise.write_text("import os\n\ndef decider(etat):\n    return 2\n", encoding="utf-8")
    return mauvaise


@pytest.fixture(scope="module")
def reels(tmp_path_factory) -> dict:
    base = tmp_path_factory.mktemp("reels")
    racine = preparer(base / "a")
    copie = base / "copie.py"
    copie.write_bytes((REGLES / "toujours_3.py").read_bytes() + b"\n# commentaire\n")
    v = {"promue": _juger(racine, REGLES / "toujours_3.py", "ada"),
         "doublon": _juger(racine, copie, "bob"),
         "public_objectif": _juger(racine, REGLES / "toujours_1.py", "carol"),
         "public_execution": _juger(racine, REGLES / "plante.py", "dan"),
         "forme": _juger(racine, _forme(base), "eve")}
    _juger(racine, REGLES / "toujours_0.py", "carol")
    _juger(racine, REGLES / "alerte_zerodivision.py", "carol")
    v["quota"] = _juger(racine, REGLES / "toujours_4.py", "carol")
    v["cache_garde_fou"] = _juger(preparer(base / "b", cachee=([4, 4, None], [None, 4, 4])),
                                  REGLES / "toujours_4.py", "ada")
    v["reserve"] = _juger(preparer(base / "c", reserve=([4, None, None],)), REGLES / "toujours_4.py", "ada")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(verifier, "_reproductible", lambda *args: False)
        v["non_reproductible"] = _juger(preparer(base / "d"), REGLES / "toujours_3.py", "ada")
    return v


def test_les_verdicts_reels_couvrent_chaque_forme(reels):
    statuts = {nom: verdict["statut"] for nom, verdict in reels.items()}
    assert set(statuts.values()) == set(registre.STATUTS_DES_VERDICTS)
    assert reels["non_reproductible"]["reproductible"] is False
    assert reels["reserve"]["reserve"] == {"admis": False, "motif": "non confirmée"}
    assert reels["public_execution"]["public"]["motif"] == "rejet à l'exécution"


def test_valider_accepte_chaque_verdict_reel_et_rend_une_copie(reels):
    for nom, verdict in reels.items():
        avant = copy.deepcopy(verdict)
        rendu = valider(verdict)
        assert rendu == verdict, nom
        assert rendu is not verdict and verdict == avant
        rendu["statut"] = "promue"
        assert verdict == avant


def test_statuts_du_schema_sont_ceux_du_registre():
    assert set(verdict_schema.FORMES_PAR_STATUT) == set(registre.STATUTS_DES_VERDICTS)
    assert set(registre.STATUTS) == set(registre.STATUTS_DES_VERDICTS) | {registre.STATUT_ECARTEE}


@pytest.mark.parametrize("cas", ["promue", "public_objectif"])
def test_un_verdict_ne_porte_jamais_le_statut_ecartee(reels, cas):
    """« écartée » n'existe qu'au registre, écrit par le contrôle d'écriture : un verdict qui le porte est faux."""
    copie = copy.deepcopy(reels[cas])
    copie["statut"] = registre.STATUT_ECARTEE
    with pytest.raises(ValueError):
        valider(copie)


# --- verdicts forgés -----------------------------------------------------------------------------

def _change(verdict: dict, chemin: tuple, valeur) -> dict:
    copie = copy.deepcopy(verdict)
    cible = copie
    for cle in chemin[:-1]:
        cible = cible[cle]
    cible[chemin[-1]] = valeur
    return copie


def _retire(verdict: dict, chemin: tuple) -> dict:
    copie = copy.deepcopy(verdict)
    cible = copie
    for cle in chemin[:-1]:
        cible = cible[cle]
    del cible[chemin[-1]]
    return copie


CONFIRMEE = {"admis": True, "motif": "confirmée"}
NON_CONFIRMEE = {"admis": False, "motif": "non confirmée"}

FORGES = {
    # forme
    "pas un objet": ("promue", lambda v: [v]),
    "statut inconnu": ("promue", lambda v: _change(v, ("statut",), "admise")),
    "statut de l'étage public seul": ("promue", lambda v: _change(v, ("statut",), verifier.STATUT_PUBLIC)),
    "champ inconnu en tête": ("promue", lambda v: _change(v, ("fusionner",), True)),
    "champ inconnu dans la référence": ("promue", lambda v: _change(v, ("reference", "x"), 1)),
    "champ inconnu dans le public": ("promue", lambda v: _change(v, ("public", "note"), "x")),
    "champ inconnu dans un bilan": ("promue", lambda v: _change(v, ("public", "bilans", "x"), None)),
    "champ inconnu dans la réserve": ("promue", lambda v: _change(v, ("reserve", "cedes"), [])),
    "chiffre dans le caché": ("cache_garde_fou", lambda v: _change(v, ("cache", "objectif_candidat"), 2)),
    "scénario dans le caché": ("cache_garde_fou",
                               lambda v: _change(v, ("cache", "cedes", 0, "scenario"), "graine-1")),
    "champ manquant": ("promue", lambda v: _retire(v, ("quand",))),
    "corps manquant": ("forme", lambda v: _retire(v, ("cache",))),
    # types exacts
    "booléen pour un entier": ("public_execution", lambda v: _change(v, ("public", "jour"), True)),
    "entier pour un booléen": ("promue", lambda v: _change(v, ("public", "admis"), 1)),
    "flottant dans un bilan": ("promue",
                               lambda v: _change(v, ("public", "bilans", "reference", "calme-1", "perte", "Z"),
                                                 12.0)),
    "entier démesuré": ("promue", lambda v: _change(v, ("public", "objectif_reference"), 10 ** 30)),
    "liste au lieu d'objet": ("promue", lambda v: _change(v, ("reference",), [])),
    # textes
    "empreinte non hexadécimale": ("promue", lambda v: _change(v, ("empreinte",), "z" * 64)),
    "auteur invalide": ("promue", lambda v: _change(v, ("auteur",), "ada\n@tous")),
    "date libre": ("promue", lambda v: _change(v, ("quand",), "hier")),
    "origine inconnue": ("promue", lambda v: _change(v, ("reference", "origine"), "magie")),
    "défi invalide": ("promue", lambda v: _change(v, ("defi",), "../jouet")),
    "version libre": ("promue", lambda v: _change(v, ("version_charte",), "1 <script>")),
    "message trop long": ("forme", lambda v: _change(v, ("message",), "a" * 5000)),
    "message multiligne": ("forme", lambda v: _change(v, ("message",), "ligne\n## titre")),
    "message de doublon forgé": ("doublon", lambda v: _change(v, ("message",), "Fusionnée !")),
    "message de quota forgé": ("quota", lambda v: _change(v, ("message",), "Fusionnée !")),
    "raison libre": ("public_execution", lambda v: _change(v, ("public", "raison"), "x\n" * 3)),
    "raison masquée libre": ("reserve", lambda v: _change(
        v, ("cache",), {"admis": False, "motif": "rejet à l'exécution", "raison": "ZeroDivisionError"})),
    "zone hors alphabet": ("cache_garde_fou", lambda v: _change(v, ("cache", "cedes", 0, "zone"), "Z‮")),
    "garde-fou trop long": ("cache_garde_fou",
                            lambda v: _change(v, ("cache", "cedes", 0, "garde_fou"), "c" * 41)),
    "mesure hors alphabet": ("promue", lambda v: _change(
        v, ("public", "bilans", "reference", "calme-1", "<b>"), {"Z": 1})),
    # bornes
    "trop de cédés cachés": ("cache_garde_fou", lambda v: _change(
        v, ("cache", "cedes"), [{"garde_fou": f"g{i:03d}", "zone": "Z"} for i in range(200)])),
    "bilan vide": ("promue", lambda v: _change(v, ("public", "bilans", "reference"), {})),
    # cohérence
    "promue sans réserve confirmée": ("promue", lambda v: _change(v, ("reserve",), NON_CONFIRMEE)),
    "promue sans réserve": ("promue", lambda v: _change(v, ("reserve",), None)),
    "promue sans caché": ("promue", lambda v: _change(_change(v, ("cache",), None), ("reserve",), None)),
    "promue non reproductible": ("promue", lambda v: _change(v, ("reproductible",), False)),
    "promue avec message": ("promue", lambda v: _change(v, ("message",), "ok")),
    "promue rejetée au caché": ("cache_garde_fou", lambda v: _change(_change(v, ("statut",), "promue"),
                                                                     ("reserve",), CONFIRMEE)),
    "promue de la référence elle-même": ("promue", lambda v: _change(
        v, ("empreinte",), v["reference"]["empreinte"])),
    "rejetée sans aucun refus": ("non_reproductible", lambda v: _retire(v, ("reproductible",))),
    "reproductible vrai": ("non_reproductible", lambda v: _change(v, ("reproductible",), True)),
    "réserve sans caché": ("public_objectif", lambda v: _change(v, ("reserve",), CONFIRMEE)),
    "caché après un rejet public": ("public_objectif", lambda v: _change(
        v, ("cache",), {"admis": True, "motif": "admis", "cedes": []})),
    "rejetée au public sans suite jouée": ("reserve", lambda v: _change(
        _change(v, ("cache",), None), ("reserve",), None)),
    "admis contredit le motif": ("cache_garde_fou", lambda v: _change(v, ("cache", "admis"), True)),
    "garde-fou sans cédé": ("cache_garde_fou", lambda v: _change(v, ("cache", "cedes"), [])),
    "réserve admise non confirmée": ("reserve", lambda v: _change(v, ("reserve", "admis"), True)),
    "objectif admis mais pire": ("promue", lambda v: _change(v, ("public", "objectif_candidat"), 99)),
    "cédé qui n'empire pas": ("public_objectif", lambda v: _change(
        _change(v, ("public", "motif"), "garde-fou"), ("public", "cedes"),
        [{"garde_fou": "casse", "zone": "Z", "scenario": "calme-1", "avant": 2, "apres": 2}])),
    "scénarios différents": ("promue", lambda v: _retire(v, ("public", "bilans", "candidat", "calme-1"))),
    "refus de forme avec étage joué": ("forme", lambda v: _change(v, ("reserve",), CONFIRMEE)),
    "refus de forme sans message": ("forme", lambda v: _retire(v, ("message",))),
}


@pytest.mark.parametrize("cas", sorted(FORGES))
def test_valider_refuse_un_verdict_forge(reels, cas):
    source, forger = FORGES[cas]
    with pytest.raises(ValueError):
        valider(forger(reels[source]))


# --- charger : fichier borné, JSON strict ---------------------------------------------------------

def _fichier(tmp_path, octets: bytes) -> Path:
    chemin = tmp_path / "verdict.json"
    chemin.write_bytes(octets)
    return chemin


def test_charger_lit_un_verdict_reel(tmp_path, reels):
    texte = json.dumps(reels["promue"], indent=2, ensure_ascii=False) + "\n"
    assert charger(_fichier(tmp_path, texte.encode("utf-8")), 1_000_000) == reels["promue"]


@pytest.mark.parametrize("octets", [
    b"", b"{", b'{"statut": "promue"', b"\xff\xfe", b"[]", b"null", b"{} {}",
    b'{"statut": NaN}', b'{"statut": Infinity}', b'{"statut": -Infinity}',
    b'{"statut": "promue", "statut": "forme"}', b"[" * 100_000 + b"]" * 100_000,
])
def test_charger_refuse_le_json_tronque_ou_non_standard(tmp_path, octets):
    with pytest.raises(ValueError):
        charger(_fichier(tmp_path, octets), 1_000_000)


def test_charger_refuse_une_cle_dupliquee_dans_un_verdict_valide(tmp_path, reels):
    texte = json.dumps(reels["promue"], ensure_ascii=False)
    double = texte.replace('"statut": "promue"', '"statut": "rejetée", "statut": "promue"', 1)
    with pytest.raises(ValueError):
        charger(_fichier(tmp_path, double.encode("utf-8")), 1_000_000)


def test_charger_refuse_un_fichier_trop_gros_ou_absent(tmp_path, reels):
    octets = json.dumps(reels["promue"]).encode("utf-8")
    with pytest.raises(ValueError):
        charger(_fichier(tmp_path, octets), len(octets) - 1)
    assert charger(_fichier(tmp_path, octets), len(octets)) == reels["promue"]
    with pytest.raises(ValueError):
        charger(tmp_path / "absent.json", 1_000)
    with pytest.raises(ValueError):
        charger(tmp_path, 1_000)


# --- la commande : fichier, silence, durée -------------------------------------------------------

MESSAGE_FIXE = point_d_entree.MESSAGE_SILENCE + "\n"


def lancer(racine: Path, regle: Path, *options, auteur="ada", defi="jouet"):
    commande = [sys.executable, "-m", "moteur", "verifier", defi, str(regle), "--auteur", auteur,
                "--racine", str(racine), *options]
    debut = time.monotonic()
    sortie = subprocess.run(commande, cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=300)
    return sortie, time.monotonic() - debut


def _silencieux(cible: Path, duree=DUREE) -> tuple:
    return ("--sortie", str(cible), "--silence", "--duree-min", str(duree))


def _verdict_ecrit(cible: Path) -> dict:
    assert stat.S_IMODE(cible.stat().st_mode) == 0o600
    assert [f.name for f in cible.parent.iterdir()] == [cible.name]  # aucun fichier temporaire laissé
    return charger(cible, 1_000_000)


@pytest.mark.parametrize("regle, statut, code", [
    ("toujours_3.py", "promue", 0),
    ("toujours_1.py", "rejetée", 1),   # rejetée au public
    (None, "forme", 1),
])
def test_verdict_en_fichier_silencieux_et_duree_minimale(tmp_path, regle, statut, code):
    racine, cible = preparer(tmp_path), tmp_path / "sortie" / "verdict.json"
    cible.parent.mkdir()
    chemin = REGLES / regle if regle else _forme(tmp_path)
    sortie, duree = lancer(racine, chemin, *_silencieux(cible, 1.5))
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (code, "", "")
    assert duree >= 1.5 - TOLERANCE
    verdict = _verdict_ecrit(cible)
    assert verdict["statut"] == statut
    assert lignes_du_registre(racine)[-1]["empreinte"] == verdict["empreinte"]


def test_sortie_sans_silence_n_ecrit_rien_sur_la_sortie_standard(tmp_path):
    cible = tmp_path / "verdict.json"
    sortie, _ = lancer(preparer(tmp_path), REGLES / "toujours_3.py", "--sortie", str(cible))
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (0, "", "")
    assert stat.S_IMODE(cible.stat().st_mode) == 0o600
    assert json.loads(cible.read_text(encoding="utf-8"))["statut"] == "promue"


def _defi_ferme(tmp_path) -> Path:
    racine = preparer(tmp_path)
    charte = racine / "defis" / "jouet" / "charte.json"
    charte.write_text(charte.read_text(encoding="utf-8").replace('"ouvert": true', '"ouvert": false'),
                      encoding="utf-8")
    return racine


PANNES = {
    "défi fermé": lambda tmp_path, cible: (_defi_ferme(tmp_path), "ada", _silencieux(cible)),
    "graines illisibles": lambda tmp_path, cible: (preparer(tmp_path, graines=False), "ada",
                                                    _silencieux(cible)),
    "auteur invalide": lambda tmp_path, cible: (preparer(tmp_path), "a b", _silencieux(cible)),
    "sortie dans un dossier absent": lambda tmp_path, cible: (
        preparer(tmp_path), "ada", _silencieux(cible.parent / "absent" / "v.json")),
    "silence sans sortie": lambda tmp_path, cible: (preparer(tmp_path), "ada",
                                                     ("--silence", "--duree-min", str(DUREE))),
}


@pytest.mark.parametrize("cas", sorted(PANNES))
def test_panne_silencieuse_message_fixe_duree_tenue_aucun_fichier(tmp_path, cas):
    dossier = tmp_path / "sortie"
    dossier.mkdir()
    racine, auteur, options = PANNES[cas](tmp_path, dossier / "verdict.json")
    sortie, duree = lancer(racine, REGLES / "toujours_3.py", *options, auteur=auteur)
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (2, "", MESSAGE_FIXE)
    assert duree >= DUREE - TOLERANCE
    assert list(dossier.iterdir()) == []
    assert lignes_du_registre(racine) == []


def test_cible_dossier_refusee(tmp_path):
    racine, cible = preparer(tmp_path), tmp_path / "verdict.json"
    cible.mkdir()
    sortie, duree = lancer(racine, REGLES / "toujours_3.py", *_silencieux(cible))
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (2, "", MESSAGE_FIXE)
    assert duree >= DUREE - TOLERANCE
    assert list(cible.iterdir()) == [] and lignes_du_registre(racine) == []


def test_panne_sans_silence_garde_son_message(tmp_path):
    sortie, duree = lancer(_defi_ferme(tmp_path), REGLES / "toujours_3.py", "--sortie",
                           str(tmp_path / "v.json"), "--duree-min", str(DUREE))
    assert sortie.returncode == 2 and sortie.stdout == ""
    assert "fermé aux soumissions" in sortie.stderr and "Traceback" not in sortie.stderr
    assert duree >= DUREE - TOLERANCE


@pytest.mark.parametrize("valeur", ["-1", "nan", "inf", "3601", "abc", ""])
def test_duree_min_bornee(tmp_path, valeur):
    sortie, duree = lancer(preparer(tmp_path), REGLES / "toujours_3.py", "--duree-min", valeur)
    assert sortie.returncode == 2 and sortie.stdout == "" and "durée invalide" in sortie.stderr
    assert duree < 2 * DUREE  # refusée sans attendre ni juger (3601 s, l'infini…)


def test_attente_sur_l_horloge_monotone_et_aucune_si_le_travail_a_depasse():
    avant = time.monotonic()
    assert point_d_entree._attendre(avant - 5, DUREE, 7) == 7
    assert time.monotonic() - avant < 0.05
    avant = time.monotonic()
    point_d_entree._attendre(avant, 0.3, 0)
    assert 0.3 <= time.monotonic() - avant < 0.3 + 0.2


@pytest.mark.parametrize("panne, code", [(KeyboardInterrupt, 130), (RuntimeError, 2)])
def test_panne_hors_des_sorties_closes_sans_trace(monkeypatch, capsys, panne, code):
    def main(arguments):
        raise panne()

    codes = []
    monkeypatch.setattr(point_d_entree, "main", main)
    monkeypatch.setattr(point_d_entree.os, "_exit", codes.append)
    point_d_entree._quitter_en_silence(["verifier", "--silence"])
    assert codes == [code] and capsys.readouterr() == ("", MESSAGE_FIXE)


def test_silence_couvre_les_ecritures_indirectes(tmp_path):
    """Un simulateur bavard (print, os.write sur 1 et 2, avertissement, sous-processus) ne passe rien."""
    racine = preparer(tmp_path)
    simulateur = racine / "defis" / "jouet" / "simulateur.py"
    simulateur.write_text(simulateur.read_text(encoding="utf-8") + (
        "\nimport os as _os, subprocess as _sp, sys as _sys, warnings as _w\n"
        "print('BAVARD-1'); print('BAVARD-2', file=_sys.stderr)\n"
        "_os.write(1, b'BAVARD-3\\n'); _os.write(2, b'BAVARD-4\\n')\n"
        "_w.warn('BAVARD-5')\n"
        "_sp.run([_sys.executable, '-c', 'import sys; print(\"BAVARD-6\"); "
        "print(\"BAVARD-7\", file=sys.stderr)'])\n"), encoding="utf-8")
    bavard, _ = lancer(racine, REGLES / "toujours_3.py", "--etage", "public")
    assert "BAVARD-4" in bavard.stderr and "BAVARD-6" in bavard.stdout  # le piège parle bien
    cible = tmp_path / "sortie" / "verdict.json"
    cible.parent.mkdir()
    sortie, _ = lancer(racine, REGLES / "toujours_1.py", *_silencieux(cible, 0))
    assert (sortie.returncode, sortie.stdout, sortie.stderr) == (1, "", "")
    assert _verdict_ecrit(cible)["statut"] == "rejetée"


def test_ecriture_atomique_sans_fichier_partiel(tmp_path, monkeypatch):
    cible = tmp_path / "verdict.json"

    def disque_plein(descripteur):
        raise OSError("disque plein")

    monkeypatch.setattr(os, "fsync", disque_plein)
    with pytest.raises(OSError):
        point_d_entree.ecrire_atomiquement(cible, {"statut": "promue"})
    assert list(tmp_path.iterdir()) == []
    monkeypatch.undo()
    cible.write_text("ancien", encoding="utf-8")
    point_d_entree.ecrire_atomiquement(cible, {"statut": "promue"})
    assert json.loads(cible.read_text(encoding="utf-8")) == {"statut": "promue"}
    assert stat.S_IMODE(cible.stat().st_mode) == 0o600
    assert [f.name for f in tmp_path.iterdir()] == ["verdict.json"]


def test_sans_les_nouvelles_options_rien_ne_change(tmp_path, capsys):
    code = point_d_entree.main(["verifier", "jouet", str(REGLES / "toujours_3.py"), "--auteur", "ada",
                                "--racine", str(preparer(tmp_path))])
    assert code == 0 and json.loads(capsys.readouterr().out)["statut"] == "promue"
