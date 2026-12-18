"""E2E — demandes d'emprunt posées par les PARENTS.

Décision explicite de l'utilisateur, prise avant implémentation (l'alternative
« emprunt direct » a été écartée) : le parent RÉSERVE, et le prêt ne devient
réel que lorsqu'un membre du personnel remet physiquement le livre. C'est
l'établissement qui a le livre en main.

Ce qui mérite d'être verrouillé ici tient en quatre propriétés, dont trois
seraient des défauts SILENCIEUX :

1. **Une demande immobilise un exemplaire.** Sans cela, deux familles
   réserveraient le dernier exemplaire le même soir et l'une des deux
   s'entendrait dire non au comptoir, après avoir lu « demande enregistrée ».
2. **Une demande annulée LIBÈRE le sien.** `returned_at IS NULL` ne suffit
   plus : une demande refusée n'a jamais été remise, donc n'est pas « rendue »
   — elle retiendrait son exemplaire pour toujours, et le catalogue
   s'épuiserait tout seul sans qu'un livre ait quitté l'étagère.
3. **Aucun rappel ne part sur une demande non confirmée.** C'est le pire
   message que ce module puisse envoyer : réclamer à une famille le retour
   d'un livre qu'on ne lui a jamais remis — par email ET dans sa conversation
   privée.
4. **Les dates sont recalculées à la REMISE.** Celles de la demande sont
   provisoires ; les garder ferait courir l'échéance depuis le jour du clic,
   donc un livre remis une semaine plus tard serait déjà à moitié en retard.

Plus la règle demandée : **un livre à la fois, par ENFANT** — une famille de
deux enfants peut en avoir deux, un chacun.
"""
from datetime import date, timedelta

from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard


def _backdate_request(lending_id: str, days: int) -> None:
    """Recule une demande dans le passé, directement en base.

    ⚠️ Sans ce recul, le contrôle des dates NE PROUVE RIEN : la demande et la
    remise tombent le même jour dans un test, donc les dates provisoires et
    les dates recalculées sont identiques. Prouvé par sabotage — en retirant
    le recalcul de `confirm_lending`, la première version du test passait
    quand même.

    Moteur JETABLE, créé et refermé dans le même `asyncio.run` : une
    connexion asyncpg appartient à la boucle qui l'a ouverte, discipline
    tenue partout dans ce projet.
    """
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import settings as app_settings

    async def _run() -> None:
        connect_args = {}
        if app_settings.db_schema:
            connect_args = {"server_settings": {
                "search_path": f"{app_settings.db_schema},public"}}
        engine = create_async_engine(app_settings.database_url, connect_args=connect_args)
        try:
            async with engine.begin() as conn:
                # ⚠️ Les TROIS dates reculent du même nombre de jours :
                # l'écart entre elles est celui qu'a posé la demande, et le
                # test n'a donc pas à connaître la durée de prêt configurée.
                # ⚠️ `make_interval` et le `::date` sont nécessaires : un
                # paramètre nu laisse Postgres inférer son type (`date - date`
                # y vaut un ENTIER), et `date - interval` donne un timestamp
                # que la colonne refuse. Les deux pièges ont été vécus.
                await conn.execute(
                    text(
                        "update book_lendings set"
                        " requested_at = (requested_at - make_interval(days => :d))::date,"
                        " borrowed_at  = (borrowed_at  - make_interval(days => :d))::date,"
                        " due_date     = (due_date     - make_interval(days => :d))::date"
                        " where id = :i"
                    ),
                    {"d": days, "i": lending_id},
                )
        finally:
            await engine.dispose()

    asyncio.run(_run())


def _staff(c, adm, email, permissions):
    """⚠️ `staff_type="secretaire"`, surtout PAS « bibliothecaire ».

    Le poste de bibliothécaire déclenche le **rôle socle**, qui porte les
    TROIS permissions `library:*` : un test monté ainsi autoriserait tout,
    et sa garde ne prouverait rien. Première version écrite comme ça — le
    porteur de `library:read` seul confirmait un prêt (200 au lieu de 403),
    et c'est le socle qui le lui permettait, pas le défaut cherché.
    """
    c.post("/staff", json={
        "first_name": "S", "last_name": email.split("@")[0], "nickname": "Tata S",
        "phone": "+229", "email": email, "password": "Staff2026",
        "staff_type": "secretaire",
    }, headers=adm)
    h = login(c, email, "Staff2026")
    staff_id = c.get(f"/staff?search={email}", headers=adm).json()["items"][0]["id"]
    role = c.post("/rbac/roles", json={"name": f"R {email}",
                  "permissions": permissions}, headers=adm).json()
    c.post(f"/rbac/staff/{staff_id}/roles/{role['id']}", headers=adm)
    return h


def _child(c, adm, dep, sec, first_names):
    return c.post("/children", json={
        "last_name": "Agbo", "first_names": first_names, "birth_date": "2023-01-01",
        "admission_date": "2025-01-01", "residence_address": "Lomé",
        "department_id": dep, "section_id": sec, "guardians": [],
    }, headers=adm).json()


def _parent(c, adm, email, child_ids):
    c.post("/parents", json={
        "first_name": "P", "last_name": "Agbo", "nickname": "Papa Agbo",
        "phone": "+229 97", "email": email, "password": "Parent2026",
        "child_ids": child_ids,
    }, headers=adm)
    return login(c, email, "Parent2026")


def _book(c, adm, sec, title="Le Petit Prince", quantity=1):
    return c.post("/library/books", json={
        "title": title, "author": "Saint-Exupéry", "total_quantity": quantity,
        "section_ids": [sec],
    }, headers=adm).json()


def _setup(c):
    """DEUX familles distinctes — c'est le montage décisif : avec un seul
    parent, toute garde de filiation passerait sans rien prouver."""
    adm = onboard(c, login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD),
                  "BIBL", "admin@bibl.fr")
    dep = c.post("/departments", json={"name": "Maternelle"}, headers=adm).json()
    sec = c.post("/sections", json={"department_id": dep["id"], "name": "PS"},
                 headers=adm).json()
    chloe = _child(c, adm, dep["id"], sec["id"], "Chloé")
    noah = _child(c, adm, dep["id"], sec["id"], "Noah")      # même famille
    autre = _child(c, adm, dep["id"], sec["id"], "Inès")     # autre famille
    fam = _parent(c, adm, "papa@bibl.fr", [chloe["id"], noah["id"]])
    voisin = _parent(c, adm, "voisin@bibl.fr", [autre["id"]])
    return adm, sec["id"], chloe, noah, autre, fam, voisin


# ── Le geste nominal ────────────────────────────────────────────
def test_le_parent_pose_une_demande_et_l_etablissement_la_confirme(client):
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    book = _book(client, adm, sec)

    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam)
    ck("Demande acceptée", r.status_code, 201)
    demande = r.json()
    ck("Statut à la demande", demande["status"], "requested")
    ck("Personne n'a encore remis le livre", demande["lent_by_name"], None)
    ck("Le demandeur est nommé par son SURNOM", demande["requested_by_name"],
       "Papa Agbo")
    ck("Aucune date de remise", demande["confirmed_at"], None)

    # L'exemplaire est RÉSERVÉ dès la demande, pas à la remise.
    vu = client.get(f"/library/books/{book['id']}", headers=adm).json()
    ck("Exemplaire immobilisé par la demande", vu["available_quantity"], 0)

    r = client.post(f"/library/lendings/{demande['id']}/confirm", headers=adm)
    ck("Confirmation acceptée", r.status_code, 200)
    pret = r.json()
    ck("Statut après remise", pret["status"], "active")
    ck("Le remettant est nommé", pret["lent_by_name"] is not None, True)
    ck("Date de remise posée", pret["confirmed_at"], date.today().isoformat())
    ck("La demande reste tracée", pret["requested_at"], date.today().isoformat())


def test_les_dates_sont_recalculees_a_la_remise(client):
    """Le contrat du point 4 : l'échéance court depuis la REMISE.

    Le scénario réel est un parent qui réserve le vendredi et récupère le
    livre dix jours plus tard. Garder les dates de la demande ferait partir
    ce prêt avec dix jours d'échéance déjà consommés — et les rappels avec.
    """
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    client.put("/library/settings", json={
        "reminders_enabled": True, "reminder_days_before": 2,
        "default_loan_days": 7,
    }, headers=adm)
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    ck("Échéance PROVISOIRE à la demande", d["due_date"],
       (date.today() + timedelta(days=7)).isoformat())

    # La demande a dix jours : c'est ce décalage qui rend le contrôle réel.
    _backdate_request(d["id"], 10)
    pret = client.post(f"/library/lendings/{d['id']}/confirm", headers=adm).json()

    ck("Le prêt part du jour de la REMISE", pret["borrowed_at"],
       date.today().isoformat())
    ck("Échéance = remise + durée configurée", pret["due_date"],
       (date.today() + timedelta(days=7)).isoformat())
    ck("La date de la demande, elle, reste celle de la demande",
       pret["requested_at"], (date.today() - timedelta(days=10)).isoformat())


# ── Un livre à la fois, par ENFANT ──────────────────────────────
def test_un_seul_livre_a_la_fois_par_enfant(client):
    adm, sec, chloe, noah, _, fam, _ = _setup(client)
    a = _book(client, adm, sec, "Livre A")
    b = _book(client, adm, sec, "Livre B")

    client.post("/library/mine/lendings",
                json={"book_id": a["id"], "child_id": chloe["id"]}, headers=fam)
    r = client.post("/library/mine/lendings",
                    json={"book_id": b["id"], "child_id": chloe["id"]}, headers=fam)
    ck("Second livre pour le MÊME enfant refusé", r.status_code, 409)

    # ⚠️ La limite porte sur l'enfant, pas sur le foyer : le frère peut
    # emprunter le sien.
    r = client.post("/library/mine/lendings",
                    json={"book_id": b["id"], "child_id": noah["id"]}, headers=fam)
    ck("Le frère garde sa place", r.status_code, 201)


def test_la_limite_tient_meme_avant_toute_confirmation(client):
    """Sans compter les demandes en attente, il suffirait d'en poser trois
    d'affilée avant que la première ne soit confirmée."""
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    a = _book(client, adm, sec, "Livre A")
    b = _book(client, adm, sec, "Livre B")
    client.post("/library/mine/lendings",
                json={"book_id": a["id"], "child_id": chloe["id"]}, headers=fam)
    r = client.post("/library/mine/lendings",
                    json={"book_id": b["id"], "child_id": chloe["id"]}, headers=fam)
    ck("Demande en attente = place occupée", r.status_code, 409)


# ── L'exemplaire réservé, et libéré ─────────────────────────────
def test_une_demande_immobilise_le_dernier_exemplaire(client):
    adm, sec, chloe, _, autre, fam, voisin = _setup(client)
    book = _book(client, adm, sec, quantity=1)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam)
    ck("Première demande acceptée", r.status_code, 201)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": autre["id"]},
                    headers=voisin)
    ck("L'autre famille ne réserve pas le même exemplaire", r.status_code, 409)


def test_une_demande_refusee_libere_son_exemplaire(client):
    """Le défaut le plus silencieux : un catalogue qui s'épuise tout seul."""
    adm, sec, chloe, _, autre, fam, voisin = _setup(client)
    book = _book(client, adm, sec, quantity=1)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()

    r = client.post(f"/library/lendings/{d['id']}/decline", headers=adm)
    ck("Refus accepté", r.status_code, 200)
    ck("Statut après refus", r.json()["status"], "cancelled")

    vu = client.get(f"/library/books/{book['id']}", headers=adm).json()
    ck("Exemplaire rendu au catalogue", vu["available_quantity"], 1)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": autre["id"]},
                    headers=voisin)
    ck("La famille suivante peut réserver", r.status_code, 201)


def test_le_parent_retire_sa_demande_et_retrouve_sa_place(client):
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    r = client.delete(f"/library/mine/lendings/{d['id']}", headers=fam)
    ck("Retrait accepté", r.status_code, 204)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam)
    ck("L'enfant retrouve sa place", r.status_code, 201)


# ── Les rappels ─────────────────────────────────────────────────
def test_aucun_rappel_ne_part_sur_une_demande_non_remise(client):
    """Le point 3 — et il est INVISIBLE sans ce contrôle : la demande a bien
    une échéance en base, simplement provisoire."""
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    # Une durée de prêt de 1 jour et un seuil de 2 : l'échéance PROVISOIRE de
    # la demande tombe aussitôt dans la fenêtre des rappels.
    client.put("/library/settings", json={
        "reminders_enabled": True, "reminder_days_before": 2,
        "default_loan_days": 1,
    }, headers=adm)
    book = _book(client, adm, sec)
    client.post("/library/mine/lendings",
                json={"book_id": book["id"], "child_id": chloe["id"]},
                headers=fam)

    r = client.post("/library/reminders/run", headers=adm)
    ck("Passage de rappels accepté", r.status_code, 200)
    ck("Aucune famille sollicitée", r.json()["reminded_parents"], 0)
    ck("Aucun prêt rappelé", r.json()["reminded_lendings"], 0)


def test_un_pret_confirme_est_bien_rappele(client):
    """Le miroir du précédent : sans lui, un filtre trop large passerait pour
    une protection alors qu'il aurait simplement tout éteint."""
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    client.put("/library/settings", json={
        "reminders_enabled": True, "reminder_days_before": 30,
        "default_loan_days": 1,
    }, headers=adm)
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    client.post(f"/library/lendings/{d['id']}/confirm", headers=adm)
    r = client.post("/library/reminders/run", headers=adm).json()
    ck("Le prêt remis est rappelé", r["reminded_lendings"], 1)


# ── Portée et gardes ────────────────────────────────────────────
def test_un_enfant_qui_n_est_pas_le_sien_n_existe_pas(client):
    adm, sec, _, _, autre, fam, _ = _setup(client)
    book = _book(client, adm, sec)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": autre["id"]},
                    headers=fam)
    ck("404 et JAMAIS 403", r.status_code, 404)


def test_un_parent_ne_retire_pas_la_demande_d_un_autre(client):
    adm, sec, chloe, _, _, fam, voisin = _setup(client)
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    r = client.delete(f"/library/mine/lendings/{d['id']}", headers=voisin)
    ck("La demande d'un autre foyer n'existe pas", r.status_code, 404)


def test_confirmer_exige_library_lend(client):
    """`library:read` consulte, il ne remet pas les livres."""
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    lecteur = _staff(client, adm, "lecteur@bibl.fr", ["library:read"])
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    r = client.post(f"/library/lendings/{d['id']}/confirm", headers=lecteur)
    ck("Lecture seule refusée", r.status_code, 403)
    preteur = _staff(client, adm, "preteur@bibl.fr", ["library:lend"])
    r = client.post(f"/library/lendings/{d['id']}/confirm", headers=preteur)
    ck("library:lend suffit", r.status_code, 200)


def test_une_demande_ne_se_confirme_pas_deux_fois(client):
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    book = _book(client, adm, sec)
    d = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=fam).json()
    client.post(f"/library/lendings/{d['id']}/confirm", headers=adm)
    r = client.post(f"/library/lendings/{d['id']}/confirm", headers=adm)
    ck("Seconde confirmation refusée", r.status_code, 409)
    r = client.delete(f"/library/mine/lendings/{d['id']}", headers=fam)
    ck("Et le parent ne retire plus un livre déjà remis", r.status_code, 409)


def test_le_filtre_de_statut_separe_demandes_et_prets(client):
    """⚠️ `active` et `overdue` existaient AVANT les demandes : sans reprise,
    une demande en attente serait listée comme un prêt en cours.

    ⚠️ Le paramètre s'appelle bien `status_filter`, sans alias — écrit
    `?status=` il est ignoré EN SILENCE et la liste revient entière. Première
    version du test écrite ainsi : elle comptait deux demandes au lieu d'une
    et accusait le filtre, qui n'avait jamais été appelé.
    """
    adm, sec, chloe, noah, _, fam, _ = _setup(client)
    a = _book(client, adm, sec, "Livre A")
    b = _book(client, adm, sec, "Livre B")
    d1 = client.post("/library/mine/lendings",
                     json={"book_id": a["id"], "child_id": chloe["id"]},
                     headers=fam).json()
    client.post("/library/mine/lendings",
                json={"book_id": b["id"], "child_id": noah["id"]}, headers=fam)
    client.post(f"/library/lendings/{d1['id']}/confirm", headers=adm)

    en_attente = client.get("/library/lendings?status_filter=requested", headers=adm).json()
    ck("Une seule demande en attente", en_attente["total"], 1)
    ck("C'est celle du frère", en_attente["items"][0]["child_name"].split()[0], "Noah")

    en_cours = client.get("/library/lendings?status_filter=active", headers=adm).json()
    ck("Un seul prêt en cours", en_cours["total"], 1)
    ck("La demande n'y figure pas", en_cours["items"][0]["id"], d1["id"])


def test_l_etablissement_ne_pose_pas_de_demande_a_la_place_du_parent(client):
    adm, sec, chloe, _, _, _, _ = _setup(client)
    book = _book(client, adm, sec)
    r = client.post("/library/mine/lendings",
                    json={"book_id": book["id"], "child_id": chloe["id"]},
                    headers=adm)
    ck("Le portail parent reste fermé à l'établissement", r.status_code, 403)


# ── La section de l'ENFANT, pas celle de la fratrie ──────────────
def test_un_livre_d_une_autre_section_est_refuse(client):
    """Le catalogue du parent est scopé aux sections de ses enfants, mais
    l'API accepte un `book_id` quelconque : sans garde, un parent pouvait
    réserver pour son enfant un livre qu'on ne lui remettra jamais, et
    immobiliser un exemplaire que l'établissement devra refuser au comptoir.
    """
    adm, sec, chloe, _, _, fam, _ = _setup(client)
    dep2 = client.post("/departments", json={"name": "Primaire"},
                       headers=adm).json()
    gs = client.post("/sections", json={"department_id": dep2["id"], "name": "GS"},
                     headers=adm).json()
    ailleurs = _book(client, adm, gs["id"], "Livre de GS")

    r = client.post("/library/mine/lendings", headers=fam,
                    json={"book_id": ailleurs["id"], "child_id": chloe["id"]})
    ck("Livre hors de la section de l'enfant refusé", r.status_code, 422)

    # ⚠️ Et AUCUN exemplaire n'a été immobilisé au passage : un refus qui
    # laisserait la ligne derrière lui viderait le catalogue en silence.
    detail = client.get(f"/library/books/{ailleurs['id']}", headers=adm).json()
    ck("Exemplaire toujours disponible", detail["available_quantity"], 1)

    # Le livre de SA section, lui, passe — la garde ne bloque pas le cas normal.
    sien = _book(client, adm, sec, "Livre de PS")
    ok = client.post("/library/mine/lendings", headers=fam,
                     json={"book_id": sien["id"], "child_id": chloe["id"]})
    ck("Livre de sa section accepté", ok.status_code, 201)
