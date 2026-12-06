import json
import multiprocessing
import threading
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from moteur.registre import ESSAIS_PAR_JOUR, Registre, RegistreCorrompu

SOURCE = b"def decider(etat):\n    return 3\n"


def empreinte(n: int) -> str:
    return f"{n:064x}"


def entree(n: int = 1, statut: str = "rejetée", auteur: str = "ada",
           quand: str = "2026-12-04T10:00:00+00:00") -> dict:
    return {"quand": quand, "auteur": auteur, "empreinte": empreinte(n),
            "parent": empreinte(0), "statut": statut, "version_charte": "1",
            "regle": None}


@pytest.fixture
def registre(tmp_path: Path) -> Registre:
    return Registre(tmp_path / "defi" / "registre.jsonl")


@pytest.fixture
def temoin(tmp_path: Path) -> Path:
    chemin = tmp_path / "temoin.py"
    chemin.write_text("def decider(etat):\n    return 2\n", encoding="utf-8")
    return chemin


def test_constante():
    assert ESSAIS_PAR_JOUR == 3


def test_registre_corrompu_est_une_exception():
    assert issubclass(RegistreCorrompu, Exception)
    assert RegistreCorrompu(7, "illisible").ligne == 7


def test_registre_vide(registre, temoin):
    assert registre.reference(temoin) == temoin
    assert registre.credits() == {}
    assert not registre.deja_vue(empreinte(1))
    assert registre.essais_du_jour("ada", date(2026, 12, 4)) == 0


def test_reference_apres_promue(registre, temoin, tmp_path):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    copie = registre.reference(temoin)
    assert copie == tmp_path / "defi" / "regles" / f"{empreinte(1)}.py"
    assert copie.read_bytes() == SOURCE


def test_reference_est_la_derniere_promue(registre, temoin):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    registre.inscrire(entree(2, "promue"), source=b"def decider(etat):\n    return 4\n")
    registre.inscrire(entree(3, "rejetée"))
    assert registre.reference(temoin).name == f"{empreinte(2)}.py"


def test_source_jamais_dans_la_ligne(registre):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    ligne = registre.fichier.read_text(encoding="utf-8")
    assert "decider" not in ligne
    assert json.loads(ligne)["regle"] == f"regles/{empreinte(1)}.py"


def test_promue_exige_la_source(registre):
    with pytest.raises(ValueError):
        registre.inscrire(entree(1, "promue"))
    assert not registre.fichier.exists()


def test_copie_manquante_est_une_corruption(registre, temoin):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    registre.reference(temoin).unlink()
    with pytest.raises(RegistreCorrompu) as erreur:
        registre.reference(temoin)
    assert erreur.value.ligne == 1


def test_deja_vue(registre):
    registre.inscrire(entree(1, "rejetée"))
    registre.inscrire(entree(2, "promue"), source=SOURCE)
    registre.inscrire(entree(3, "forme"))
    registre.inscrire(entree(4, "quota"))
    assert registre.deja_vue(empreinte(1))
    assert registre.deja_vue(empreinte(2))
    assert not registre.deja_vue(empreinte(3))
    assert not registre.deja_vue(empreinte(4))
    assert not registre.deja_vue(empreinte(5))


def test_essais_du_jour(registre):
    for n in range(1, 4):
        registre.inscrire(entree(n, "rejetée"))
    registre.inscrire(entree(9, "rejetée", auteur="bob"))
    assert registre.essais_du_jour("ada", date(2026, 12, 4)) == 3
    assert registre.essais_du_jour("ada", date(2026, 12, 5)) == 0
    assert registre.essais_du_jour("bob", date(2026, 12, 4)) == 1


def test_essais_du_jour_en_utc(registre):
    registre.inscrire(entree(1, quand="2026-12-05T00:30:00+01:00"))
    assert registre.essais_du_jour("ada", date(2026, 12, 4)) == 1
    assert registre.essais_du_jour("ada", date(2026, 12, 5)) == 0


def test_forme_doublon_quota_hors_quota(registre):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    registre.inscrire(entree(2, "forme"))
    registre.inscrire(entree(3, "doublon"))
    registre.inscrire(entree(4, "quota"))
    assert registre.essais_du_jour("ada", date(2026, 12, 4)) == 1


def test_credits_identiques_apres_relecture(registre):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    registre.inscrire(entree(2, "promue", auteur="bob"), source=SOURCE)
    registre.inscrire(entree(3, "promue"), source=SOURCE)
    registre.inscrire(entree(4, "rejetée", auteur="eve"))
    attendus = {"ada": 2, "bob": 1}
    assert registre.credits() == attendus
    assert Registre(registre.fichier).credits() == attendus


def test_ajout_seul(registre):
    registre.inscrire(entree(1))
    avant = registre.fichier.read_bytes()
    registre.inscrire(entree(2))
    apres = registre.fichier.read_bytes()
    assert apres.startswith(avant)
    assert len(apres.splitlines()) == 2


def test_ligne_corrompue(registre):
    registre.inscrire(entree(1))
    with registre.fichier.open("a", encoding="utf-8") as flux:
        flux.write("{pas du json\n")
    registre_relu = Registre(registre.fichier)
    with pytest.raises(RegistreCorrompu) as erreur:
        registre_relu.credits()
    assert erreur.value.ligne == 2
    assert "2" in str(erreur.value)
    with pytest.raises(RegistreCorrompu):
        registre_relu.inscrire(entree(3))


def test_ligne_invalide_est_une_corruption(registre):
    registre.fichier.parent.mkdir(parents=True)
    ligne = json.dumps({**entree(1), "statut": "inconnu"})
    registre.fichier.write_text(ligne + "\n", encoding="utf-8")
    with pytest.raises(RegistreCorrompu) as erreur:
        registre.deja_vue(empreinte(1))
    assert erreur.value.ligne == 1


@pytest.mark.parametrize("modif", [
    {"statut": "acceptée"},
    {"empreinte": "abc"},
    {"empreinte": "Z" * 64},
    {"quand": "2026-12-04T10:00:00"},
    {"quand": "hier"},
])
def test_entree_invalide(registre, modif):
    with pytest.raises(ValueError):
        registre.inscrire({**entree(1), **modif})
    assert not registre.fichier.exists()


@pytest.mark.parametrize("champ", ["quand", "auteur", "empreinte", "parent",
                                   "statut", "version_charte"])
def test_champ_manquant(registre, champ):
    incomplete = {k: v for k, v in entree(1).items() if k != champ}
    with pytest.raises(ValueError):
        registre.inscrire(incomplete)


def test_inscrire_ne_mute_pas_l_entree(registre):
    originale = entree(1, "promue")
    copie = dict(originale)
    registre.inscrire(originale, source=SOURCE)
    assert originale == copie


def test_inscriptions_simultanees(registre):
    depart = threading.Barrier(2)
    erreurs = []

    def inscrire(n: int) -> None:
        try:
            depart.wait()
            registre.inscrire(entree(n, "promue"), source=SOURCE)
        except Exception as exc:  # remonté au fil principal
            erreurs.append(exc)

    fils = [threading.Thread(target=inscrire, args=(n,)) for n in (1, 2)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    assert erreurs == []
    lignes = registre.fichier.read_text(encoding="utf-8").splitlines()
    assert sorted(json.loads(l)["empreinte"] for l in lignes) == [empreinte(1), empreinte(2)]
    assert Registre(registre.fichier).credits() == {"ada": 2}


def test_derniere_ligne_inachevee(registre):
    registre.inscrire(entree(1))
    with registre.fichier.open("a", encoding="utf-8") as flux:
        flux.write(json.dumps(entree(2)))
    with pytest.raises(RegistreCorrompu) as erreur:
        registre.inscrire(entree(3))
    assert erreur.value.ligne == 2


# --- Correctifs, tour 1 ----------------------------------------------------------------------------

@pytest.mark.parametrize("caractere", [" ", "\u0085", "\n"])
def test_separateur_de_ligne_refuse(registre, caractere):
    registre.inscrire(entree(1))
    avant = registre.fichier.read_bytes()
    with pytest.raises(ValueError):
        registre.inscrire({**entree(2), "auteur": f"a{caractere}b"})
    assert registre.fichier.read_bytes() == avant


def test_separateur_echappe_se_relit(registre):
    registre.fichier.parent.mkdir(parents=True)
    ligne = json.dumps({**entree(1), "version_charte": "1 b"}, ensure_ascii=True)
    assert "\\u2028" in ligne
    registre.fichier.write_text(ligne + "\n", encoding="utf-8")
    assert registre.deja_vue(empreinte(1))
    registre.inscrire(entree(2))
    assert registre.deja_vue(empreinte(2))


def test_ecriture_en_ascii(registre):
    registre.inscrire(entree(1, "rejetée", auteur="Élodie"))
    assert registre.fichier.read_bytes().isascii()
    assert registre.essais_du_jour("Élodie", date(2026, 12, 4)) == 1


def test_seconde_promue_refusee(registre, temoin):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    with pytest.raises(ValueError, match=empreinte(1)):
        registre.inscrire(entree(1, "promue", auteur="bob"), source=b"def decider(etat):\n    return 5\n")
    assert registre.reference(temoin).read_bytes() == SOURCE
    assert registre.credits() == {"ada": 1}


def test_promue_apres_rejetee_refusee(registre):
    registre.inscrire(entree(1, "rejetée"))
    with pytest.raises(ValueError, match=empreinte(1)):
        registre.inscrire(entree(1, "promue"), source=SOURCE)
    assert registre.credits() == {}
    assert not (registre.dossier / "regles" / f"{empreinte(1)}.py").exists()


def test_forme_deux_fois_acceptee(registre):
    registre.inscrire(entree(1, "forme"))
    registre.inscrire(entree(1, "forme"))
    registre.inscrire(entree(1, "doublon"))
    assert len(registre.fichier.read_bytes().split(b"\n")) == 4


def test_copie_orpheline_identique(registre, temoin):
    copie = registre.dossier / "regles" / f"{empreinte(1)}.py"
    copie.parent.mkdir(parents=True)
    copie.write_bytes(SOURCE)
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    assert registre.reference(temoin) == copie
    assert registre.credits() == {"ada": 1}


def test_copie_orpheline_differente(registre):
    copie = registre.dossier / "regles" / f"{empreinte(1)}.py"
    copie.parent.mkdir(parents=True)
    copie.write_bytes(b"autre\n")
    with pytest.raises(RegistreCorrompu):
        registre.inscrire(entree(1, "promue"), source=SOURCE)
    assert copie.read_bytes() == b"autre\n"
    assert not registre.fichier.exists()


def _inscrire_vingt(fichier: str, debut: int) -> None:
    registre = Registre(Path(fichier))
    for n in range(debut, debut + 20):
        registre.inscrire(entree(n, "rejetée"))


def test_deux_processus(registre):
    contexte = multiprocessing.get_context("spawn")
    processus = [contexte.Process(target=_inscrire_vingt, args=(str(registre.fichier), debut))
                 for debut in (1, 101)]
    for p in processus:
        p.start()
    for p in processus:
        p.join(timeout=60)
    assert [p.exitcode for p in processus] == [0, 0]
    lignes = registre.fichier.read_text(encoding="utf-8").split("\n")
    assert lignes[-1] == ""
    vues = sorted(json.loads(l)["empreinte"] for l in lignes[:-1])
    assert vues == sorted(empreinte(n) for n in [*range(1, 21), *range(101, 121)])


def test_essais_du_jour_refuse_un_datetime(registre):
    registre.inscrire(entree(1))
    with pytest.raises(TypeError):
        registre.essais_du_jour("ada", datetime(2026, 12, 4, tzinfo=timezone.utc))


def test_entrees_copie_en_lecture_seule(registre, temoin):
    assert registre.entrees() == []
    registre.inscrire(entree(1, "forme"))
    registre.inscrire(entree(2, "promue"), source=SOURCE)
    lues = registre.entrees()
    assert [e["statut"] for e in lues] == ["forme", "promue"]
    assert lues[1]["regle"] == f"regles/{empreinte(2)}.py"
    lues[0]["statut"] = "quota"
    assert registre.entrees()[0]["statut"] == "forme"


# --- statut « écartée » (écrit seulement par le contrôle d'écriture sur GitHub) ---------------------

def test_ecartee_n_est_jamais_la_reference_ni_un_credit(registre, temoin):
    registre.inscrire(entree(1, "promue"), source=SOURCE)
    registre.inscrire(entree(2, "écartée", auteur="bob"))
    assert registre.reference(temoin).name == f"{empreinte(1)}.py"
    assert registre.credits() == {"ada": 1}
    assert not (registre.dossier / "regles" / f"{empreinte(2)}.py").exists()


def test_ecartee_seule_laisse_le_temoin(registre, temoin):
    registre.inscrire(entree(1, "écartée"))
    assert registre.reference(temoin) == temoin and registre.credits() == {}


def test_ecartee_compte_au_quota_sans_faire_doublon(registre):
    for n in range(1, ESSAIS_PAR_JOUR + 1):
        registre.inscrire(entree(n, "écartée"))
    assert registre.essais_du_jour("ada", date(2026, 12, 4)) == ESSAIS_PAR_JOUR
    assert not registre.deja_vue(empreinte(1))


def test_regle_copiee_puis_ecartee_ne_bloque_pas_son_auteur(registre, temoin):
    """Un tiers copie la règle d'ada, la soumet et provoque un écart : ada peut toujours la faire juger."""
    registre.inscrire(entree(1, "écartée", auteur="eve"))
    registre.inscrire(entree(1, "promue", auteur="ada"), source=SOURCE)
    assert registre.credits() == {"ada": 1}
    assert registre.reference(temoin).name == f"{empreinte(1)}.py"
    with pytest.raises(ValueError):
        registre.inscrire(entree(1, "rejetée", auteur="bob"))


def test_ecartee_ne_porte_pas_de_copie(registre):
    with pytest.raises(ValueError):
        registre.inscrire(entree(1, "écartée"), source=SOURCE)


def test_une_empreinte_deja_jugee_peut_encore_etre_ecartee(registre):
    registre.inscrire(entree(1, "rejetée"))
    registre.inscrire(entree(1, "écartée", auteur="eve"))
    assert [e["statut"] for e in registre.entrees()] == ["rejetée", "écartée"]


def test_le_moteur_n_ecrit_jamais_ecartee():
    from moteur import conclusion, registre as module
    racine = Path(__file__).resolve().parent.parent / "moteur"
    assert all("écartée" not in f.read_text(encoding="utf-8") for f in racine.glob("*.py") if f.name not in ("registre.py", "page.py"))
    assert "écartée" not in conclusion.STATUTS_JUGES and module.STATUT_ECARTEE not in module.STATUTS_DES_VERDICTS
