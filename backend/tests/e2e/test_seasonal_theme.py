"""E2E : thèmes de personnalisation saisonnière (Noël, Pâques, fin d'année, vacances).

Demandé par l'établissement : décorer la plateforme aux grandes occasions —
logo, en-têtes, barre latérale, boutons — avec un interrupteur dans les
réglages de l'admin.

Ce que ce fichier verrouille, et qui ne se devine pas en relisant le code :

1. **Le décor est une décision d'ÉTABLISSEMENT, pas un goût personnel.** Le
   thème choisi par l'admin doit se voir chez le personnel ET chez les
   parents : c'est tout l'intérêt. Un réglage par compte aurait donné une
   crèche où la moitié des écrans sont à Noël et l'autre non.

2. **Aucune permission RBAC ne le délègue.** `require_roles(ADMIN)`, comme
   les paramètres de la bibliothèque : ce réglage change l'apparence pour
   TOUT LE MONDE, jusque sur le site vitrine public. Un porteur de
   `children:write` ou même de toutes les permissions du catalogue n'y touche
   pas.

3. **Le site vitrine le lit SANS aucun compte**, par le CODE de
   l'établissement — un visiteur qui découvre la crèche n'a pas de session.
   C'est la seconde route publique du projet, après le blog.

4. **Rien ne casse sur une donnée décorative.** Code inconnu, établissement
   désactivé, thème retiré du catalogue depuis : la réponse est « aucun
   thème », jamais une erreur. Une page vitrine ne doit pas tomber parce
   qu'une guirlande manque — et une 404 sur un code inconnu dirait au passage
   quels codes existent.

5. **Les quatre thèmes sont les MÊMES des deux côtés.** Le frontend tient sa
   propre liste (il lui faut les libellés et les décors) : deux listes qui
   divergent donnent un thème choisissable que l'API refuse, ou l'inverse.
   Comparé à la source réelle, pas à une copie.
"""
import re
from pathlib import Path

import pytest

from app.modules.establishments.models import SeasonalTheme
from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard

#: `backend/tests/e2e/` → remonter de trois pour atteindre la racine du dépôt.
MIROIR_FRONTEND = (
    Path(__file__).resolve().parents[3] / "frontend/src/types/theming.ts"
)


def _monde(c, code="THEM"):
    return onboard(
        c, login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD), code,
        f"admin.{code.lower()}@a.fr",
    )


def _poser(c, headers, theme):
    return c.put("/theming/current", json={"theme": theme}, headers=headers)


def _lire(c, headers):
    r = c.get("/theming/current", headers=headers)
    assert r.status_code == 200, r.text[:200]
    return r.json()["theme"]


# ── L'interrupteur ──────────────────────────────────────────────
def test_par_defaut_aucun_theme(client):
    """Un établissement neuf n'est pas décoré — et c'est l'état de l'année."""
    c = client
    adm = _monde(c)
    ck("aucun thème à la création", _lire(c, adm), None)


def test_l_admin_allume_puis_eteint(client):
    """Éteindre doit être aussi simple qu'allumer : c'est le geste du 4 janvier."""
    c = client
    adm = _monde(c)

    r = _poser(c, adm, "noel")
    ck("Noël accepté", r.status_code, 200)
    ck("Noël renvoyé", r.json()["theme"], "noel")
    ck("Noël persisté", _lire(c, adm), "noel")

    r = _poser(c, adm, None)
    ck("extinction acceptée", r.status_code, 200)
    ck("plus de thème", _lire(c, adm), None)


def test_les_quatre_themes_sont_acceptes(client):
    """Les quatre, pas seulement celui qu'on a sous les yeux en décembre."""
    c = client
    adm = _monde(c)
    for theme in ("noel", "paques", "fin_annee", "vacances"):
        ck(f"{theme} accepté", _poser(c, adm, theme).status_code, 200)
        ck(f"{theme} persisté", _lire(c, adm), theme)


def test_un_theme_inconnu_est_refuse(client):
    """`halloween` n'a ni décor ni libellé : l'accepter stockerait une valeur
    que l'écran ne saurait ni nommer ni dessiner."""
    c = client
    adm = _monde(c)
    ck("thème hors catalogue", _poser(c, adm, "halloween").status_code, 422)


# ── La portée : tout l'établissement ────────────────────────────
def test_le_decor_s_applique_au_personnel_et_aux_parents(client):
    """LE contrôle de ce fichier : le choix de l'admin se voit chez les autres.

    Sans lui, on aurait pu livrer un réglage par compte sans que rien ne
    tombe — et l'établissement aurait découvert que décorer « la plateforme »
    ne décorait que l'écran de celui qui avait cliqué.
    """
    c = client
    adm = _monde(c)
    _poser(c, adm, "noel")

    enfant = c.post("/children", json={
        "last_name": "Kodjo", "first_names": "Awa", "birth_date": "2022-04-04",
        "admission_date": "2026-09-01", "residence_address": "Lomé",
        "guardians": [],
    }, headers=adm)
    assert enfant.status_code == 201, enfant.text[:300]

    c.post("/staff", json={
        "first_name": "S", "last_name": "T", "nickname": "Tata S",
        "phone": "+229", "email": "staff@them.fr", "password": "Staff2026",
        "staff_type": "educateur"}, headers=adm)
    ck("le personnel voit le décor",
       _lire(c, login(c, "staff@them.fr", "Staff2026")), "noel")

    c.post("/parents", json={
        "first_name": "P", "last_name": "A", "nickname": "Papa Awa",
        "phone": "+229", "email": "parent@them.fr", "password": "Parent2026",
        "child_ids": [enfant.json()["id"]]}, headers=adm)
    ck("les parents voient le décor",
       _lire(c, login(c, "parent@them.fr", "Parent2026")), "noel")


def test_aucune_permission_rbac_ne_delegue_le_theme(client):
    """Même un rôle qui porte TOUT ne change pas l'apparence de la crèche.

    ⚠️ Le rôle est vérifié dans les deux sens : qu'il porte réellement ses
    codes, et que `/rbac/me` les rapporte. Un décor de test mal monté ferait
    passer ce contrôle sur du code cassé — le piège déjà rencontré en écrivant
    `test_guardian_invitation`, où la clé du corps était fausse et le rôle
    n'avait en fait aucune permission.
    """
    c = client
    adm = _monde(c)

    codes = sorted(p["code"] for p in c.get("/rbac/permissions", headers=adm).json())
    assert len(codes) > 15, f"catalogue suspect : {len(codes)} permissions"

    role = c.post("/rbac/roles", json={"name": "Tout", "permissions": codes},
                  headers=adm)
    assert role.status_code == 201, role.text[:300]
    role = role.json()
    ck("le rôle porte bien tout le catalogue",
       sorted(p["code"] for p in role["permissions"]), codes)

    u = c.post("/staff", json={
        "first_name": "S", "last_name": "T", "nickname": "Tata Tout",
        "phone": "+229", "email": "tout@them.fr", "password": "Staff2026",
        "staff_type": "directrice"}, headers=adm).json()
    lien = c.post(f"/rbac/staff/{u['id']}/roles/{role['id']}", headers=adm)
    assert lien.status_code in (200, 201, 204), lien.text[:300]

    h = login(c, "tout@them.fr", "Staff2026")
    ck("il détient bien tout le catalogue",
       set(codes) <= set(c.get("/rbac/me", headers=h).json()["permissions"]), True)

    ck("et pourtant : pas de thème", _poser(c, h, "noel").status_code, 403)
    ck("il le LIT quand même", _lire(c, h), None)


def test_le_superadmin_est_exclu(client):
    """Il gère le SaaS, pas la décoration d'une crèche."""
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    _monde(c)
    ck("refus du superadmin", _poser(c, su, "noel").status_code, 403)
    ck("et aucun thème à lire (il n'a pas d'établissement)", _lire(c, su), None)


def test_isolation_entre_etablissements(client):
    """Noël chez l'un ne décore pas l'autre."""
    c = client
    a = _monde(c, "THMA")
    b = _monde(c, "THMB")
    _poser(c, a, "noel")
    ck("A décoré", _lire(c, a), "noel")
    ck("B intact", _lire(c, b), None)


# ── Le site vitrine, sans aucun compte ──────────────────────────
def test_le_site_vitrine_lit_le_theme_sans_compte(client):
    """Un visiteur qui découvre la crèche n'a pas de session."""
    c = client
    adm = _monde(c, "VITR")
    _poser(c, adm, "vacances")

    r = c.get("/public/theming/VITR")
    ck("accessible sans en-tête d'authentification", r.status_code, 200)
    ck("et c'est bien le thème posé", r.json()["theme"], "vacances")


def test_la_casse_du_code_ne_decide_de_rien(client):
    """`/public/theming/vitr` est le même établissement que `VITR`.

    Le code est normalisé en MAJUSCULES à la création, mais il voyage ici dans
    une URL tapée ou recopiée. Comparer strictement rendrait la vitrine nue
    pour un lien parfaitement valide — et personne ne saurait pourquoi.
    """
    c = client
    adm = _monde(c, "CASS")
    _poser(c, adm, "paques")
    ck("minuscules", c.get("/public/theming/cass").json()["theme"], "paques")
    ck("casse mélangée", c.get("/public/theming/CaSs").json()["theme"], "paques")


def test_un_code_inconnu_ne_casse_pas_la_vitrine(client):
    """Ni erreur, ni révélation de l'existence d'un code."""
    c = client
    r = c.get("/public/theming/INEXISTANT")
    ck("réponse normale", r.status_code, 200)
    ck("aucun thème", r.json()["theme"], None)


def test_un_etablissement_desactive_n_a_plus_de_decor(client):
    """Désactivé = plus de site vitrine (comme pour le blog), donc plus de décor."""
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm = _monde(c, "DESA")
    _poser(c, adm, "noel")
    ck("décoré tant qu'il est actif",
       c.get("/public/theming/DESA").json()["theme"], "noel")

    etab = c.get("/establishments", params={"search": "DESA"}, headers=su).json()
    ident = etab["items"][0]["id"]
    ck("désactivation", c.delete(f"/establishments/{ident}", headers=su).status_code, 204)

    r = c.get("/public/theming/DESA")
    ck("toujours une réponse", r.status_code, 200)
    ck("mais plus de décor", r.json()["theme"], None)


# ── Le miroir frontend ──────────────────────────────────────────
@pytest.mark.skipif(
    not MIROIR_FRONTEND.is_file(),
    reason="frontend absent (backend déployé seul) — rien à comparer",
)
def test_les_quatre_themes_sont_les_memes_des_deux_cotes():
    """Comparé à la source RÉELLE du frontend, jamais à une liste recopiée.

    Une liste recopiée serait exactement le miroir qui diverge sans qu'on le
    voie : un thème ajouté d'un seul côté donne soit une case que l'API
    refuse en 422, soit un thème stockable que l'écran ne sait pas dessiner.
    """
    source = MIROIR_FRONTEND.read_text(encoding="utf-8")
    bloc = re.search(r"SEASONAL_THEMES = \[(.*?)\] as const", source, re.S)
    assert bloc, "SEASONAL_THEMES introuvable dans le frontend"
    cote_ecran = sorted(re.findall(r"'([^']+)'", bloc.group(1)))
    ck("mêmes thèmes des deux côtés",
       cote_ecran, sorted(t.value for t in SeasonalTheme))
