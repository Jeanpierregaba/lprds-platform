"""Le nom de fichier calculé par le serveur doit ARRIVER au navigateur.

Deux défauts se tenaient l'un derrière l'autre, et le second ne devenait
atteignable qu'en corrigeant le premier :

1. **`Content-Disposition` n'était pas exposé au CORS.** Un navigateur ne lit
   d'une réponse cross-origin que sept en-têtes ; celui-là n'en fait pas
   partie. Les quatre chemins de téléchargement retombaient donc TOUS sur leur
   nom de repli local, en silence, quoi que `filenameFromDisposition()` ait
   pris soin d'aller chercher.
2. **Un en-tête HTTP n'est pas de l'UTF-8.** Starlette les encode en latin-1 :
   le bulletin annuel, qui nomme son fichier d'après le NOM DE FAMILLE de
   l'enfant, rendait un nom illisible sur un accent et levait un
   `UnicodeEncodeError` — donc une **500** — sur un caractère hors latin-1. Un
   parent dont le nom sort du latin-1 n'aurait jamais pu télécharger le
   bulletin de son enfant.

Le premier rendait le second invisible : un nom de fichier que personne ne lit
ne se fait jamais démentir.
"""
from datetime import date

from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard

#: Nom de famille hors latin-1 (« Ọ » = U+1ECC, yoruba). Pas une curiosité :
#: c'est l'aire linguistique de l'établissement. Sur l'ancien code, le seul
#: fait de le porter rendait le bulletin de cet enfant intéléchargeable.
NON_LATIN1_NAME = "Ọlábòdé"

FULL_ANNUEL = {
    k: {"rating": "acquis", "observation": "Observation de l'éducatrice."}
    for k in ("oral_written_language", "physical_activities", "artistic_activities",
              "math_foundations", "world_exploration", "english")
}


def test_the_server_filename_is_readable_cross_origin(client):
    """Sans `expose_headers`, le navigateur ne voit pas l'en-tête — et aucun
    test n'aurait pu s'en apercevoir côté serveur : la réponse le PORTE, c'est
    le navigateur qui refuse de le lire. On contrôle donc la permission CORS
    elle-même, c'est-à-dire ce que le serveur AUTORISE à lire."""
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm = onboard(c, su, "DL", "admin@dl.fr")

    today = date.today().isoformat()
    r = c.get(f"/attendance/export?format=pdf&person_type=both"
              f"&date_from={today}&date_to={today}",
              headers={**adm, "Origin": "http://localhost:3000"})
    ck("Export → 200", r.status_code, 200)

    exposed = r.headers.get("access-control-expose-headers", "")
    ck("CORS expose Content-Disposition",
       "content-disposition" in exposed.lower(), True)
    ck("  et la réponse le porte",
       "attachment" in r.headers.get("content-disposition", ""), True)


def test_a_non_latin1_name_does_not_break_the_bulletin(client):
    """Le bulletin d'un enfant au nom hors latin-1 : 200, et le nom transporté
    en `filename*=utf-8''…` (RFC 6266) au lieu d'une 500."""
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm = onboard(c, su, "DL2", "admin@dl2.fr")

    dep = c.post("/departments", json={"name": "Maternelle"}, headers=adm).json()
    sec = c.post("/sections", json={"department_id": dep["id"], "name": "GS"},
                 headers=adm).json()
    c.post(f"/reports/settings/departments/{dep['id']}/types/annuel", headers=adm)

    child = c.post("/children", json={
        "last_name": NON_LATIN1_NAME, "first_names": "Ayọ̀",
        "birth_date": "2021-01-01", "admission_date": "2025-01-01",
        "residence_address": "x", "department_id": dep["id"], "section_id": sec["id"],
        "guardians": [{"last_name": NON_LATIN1_NAME, "first_names": "P",
                       "phone": "+229"}],
    }, headers=adm).json()

    rp = c.post("/parents", json={
        "first_name": "Adé", "last_name": NON_LATIN1_NAME, "nickname": "Papa Ayọ̀",
        "phone": "+229 97", "email": "parent@dl2.fr", "password": "Parent2026",
        "child_ids": [child["id"]]}, headers=adm)
    ck("Parent créé", rp.status_code, 201)
    par = login(c, "parent@dl2.fr", "Parent2026")

    # L'admin rédige et soumet : sa soumission vaut validation (cf. claude.md).
    rep = c.post("/reports", json={
        "child_id": child["id"], "report_type": "annuel",
        "reference_date": f"{date.today().year}-01-15", "content": FULL_ANNUEL,
    }, headers=adm)
    ck("Bulletin créé", rep.status_code, 201)
    rid = rep.json()["id"]
    ck("  soumis par l'admin → validé", c.post(
        f"/reports/{rid}/submit", headers=adm).json()["status"], "validated")

    r = c.get(f"/reports/mine/{rid}/pdf", headers=par)
    ck("Téléchargement → 200 (et non la 500 d'avant)", r.status_code, 200)
    ck("  signature PDF", r.content[:5], b"%PDF-")

    disposition = r.headers.get("content-disposition", "")
    ck("  forme étendue RFC 6266", "filename*=utf-8''" in disposition, True)
    # ⚠️ Pas de `filename="…"` en plus : un nom non-ASCII n'a aucune forme
    # valide entre guillemets, et deux paramètres contradictoires feraient
    # retomber une partie des navigateurs sur le nom tronqué.
    ck("  pas de filename nu à côté", 'filename="' in disposition, False)

    from urllib.parse import unquote
    decoded = unquote(disposition.split("filename*=utf-8''", 1)[1])
    ck("  le nom de l'enfant est transporté intact",
       NON_LATIN1_NAME in decoded, True)
    ck("  en-tête purement ASCII sur le fil",
       disposition.isascii(), True)
