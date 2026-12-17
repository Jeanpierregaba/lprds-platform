"""Le portail parent : la fiche de son enfant, et ses présences.

Deux écrans existaient déjà pour l'établissement ; tout l'enjeu est le
PÉRIMÈTRE. Ce que la suite verrouille :

- **Le périmètre est un lien de filiation, pas un droit délégué.** Un parent
  ne porte aucune permission `attendance:*` ni `children:read`, et n'en
  recevra jamais. L'enfant d'un AUTRE parent renvoie 404, jamais 403 — lui
  répondre « interdit » confirmerait que la fiche existe.
- **Le parent voit TOUT de la fiche** — médical compris, et jusqu'aux notes
  comportementales et aux préférences, qui sont des observations internes.
  C'est une décision explicite de l'utilisateur, donc elle est sous test : la
  réduire un jour doit faire échouer quelque chose, pas passer inaperçu.
- **La fiche est en LECTURE SEULE.** Aucun `PATCH` ne lui fait face.
- **Le chiffre servi au parent est celui servi à l'établissement**, pour le
  même enfant et la même période. C'est la propriété centrale : un parent qui
  demande des comptes et l'admin qui lui répond ne doivent pas lire deux
  totaux différents. Le portail délègue donc au calcul existant au lieu d'en
  écrire un second.
- **Le portail est réservé aux parents** : l'admin et le personnel y
  reçoivent 403, même avec tout le catalogue de permissions.
"""
from datetime import date, timedelta

from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard


def _past_weekdays(count: int) -> list[date]:
    """Les derniers jours OUVRÉS strictement avant aujourd'hui, du plus récent
    au plus ancien. Jamais de date figée (cf. claude.md) ; un week-end est
    `not_expected` et fausserait les compteurs."""
    out: list[date] = []
    d = date.today() - timedelta(days=1)
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out


def _child(c, adm, dep, sec, last_name, first_names):
    r = c.post("/children", json={
        "last_name": last_name, "first_names": first_names,
        "birth_date": "2023-01-01", "admission_date": "2024-01-01",
        "residence_address": "12 rue des Flamboyants",
        "birth_place": "Cotonou",
        "department_id": dep["id"], "section_id": sec["id"],
        "behavioral_notes": "Observation interne de l'équipe",
        "preferences": "Aime les histoires du soir",
        "medical_notes": "Asthme léger",
        "dietary_restrictions": "Sans arachide",
        "medications": "Ventoline si besoin",
        "doctor_name": "Dr Adjovi", "doctor_phone": "+229 21",
        "guardians": [{"last_name": last_name, "first_names": "P",
                       "phone": "+229 97"}],
        "authorized_persons": [{"last_name": "Tante", "first_names": "Flore",
                                "phone": "+229 96"}],
    }, headers=adm)
    assert r.status_code == 201, f"enfant {first_names}: {r.status_code} {r.text[:200]}"
    return r.json()


def _parent(c, adm, email, child_ids):
    r = c.post("/parents", json={
        "first_name": "Awa", "last_name": "Kossou", "nickname": "Maman Awa",
        "phone": "+229 97", "email": email, "password": "Parent2026",
        "child_ids": child_ids,
    }, headers=adm)
    assert r.status_code == 201, f"parent {email}: {r.status_code} {r.text[:200]}"
    return login(c, email, "Parent2026")


def _setup(c):
    """Un établissement, deux enfants sans lien, un parent par enfant.

    Deux FAMILLES distinctes est le montage décisif : avec un seul parent,
    toute garde de filiation passerait — il n'y aurait rien dont l'exclure."""
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm = onboard(c, su, "PORT", "admin@port.fr")
    dep = c.post("/departments", json={"name": "Maternelle"}, headers=adm).json()
    sec = c.post("/sections", json={"department_id": dep["id"], "name": "PS"},
                 headers=adm).json()
    r = c.put(f"/attendance/settings/departments/{dep['id']}", json={
        "expected_arrival_time": "08:00", "expected_departure_time": "17:00",
    }, headers=adm)
    assert r.status_code == 200, r.text[:200]

    mine = _child(c, adm, dep, sec, "Kossou", "Emma")
    other = _child(c, adm, dep, sec, "Dossou", "Noé")
    p_mine = _parent(c, adm, "maman.emma@port.fr", [mine["id"]])
    p_other = _parent(c, adm, "maman.noe@port.fr", [other["id"]])
    return adm, dep, mine, other, p_mine, p_other


def _arrive(c, adm, child, day: date, hhmm: str):
    r = c.post("/attendance/events/manual", json={
        "person_type": "child", "child_id": child["id"], "event_type": "arrival",
        "date": day.isoformat(), "time": hhmm}, headers=adm)
    assert r.status_code == 201, f"arrivée {day} {hhmm}: {r.status_code} {r.text[:200]}"


# ── La fiche ─────────────────────────────────────────────────────

def test_le_parent_voit_la_fiche_entiere_de_son_enfant(client):
    c = client
    _adm, _dep, mine, _other, p_mine, _p_other = _setup(c)

    r = c.get(f"/parents/me/children/{mine['id']}", headers=p_mine)
    ck("Fiche lue", r.status_code, 200)
    f = r.json()

    ck("Prénoms", f["first_names"], "Emma")
    ck("Matricule", f["matricule"], mine["matricule"])
    ck("Lieu de naissance", f["birth_place"], "Cotonou")
    ck("Section nommée", f["section"]["name"], "PS")
    # Le médical : le parent l'a fourni, il doit pouvoir le relire.
    ck("Notes médicales", f["medical_notes"], "Asthme léger")
    ck("Restrictions alimentaires", f["dietary_restrictions"], "Sans arachide")
    ck("Médicaments", f["medications"], "Ventoline si besoin")
    ck("Médecin", f["doctor_name"], "Dr Adjovi")
    # Les observations INTERNES : décision explicite de l'utilisateur.
    # Les retirer un jour doit casser ce contrôle, pas passer inaperçu.
    ck("Notes comportementales", f["behavioral_notes"],
       "Observation interne de l'équipe")
    ck("Préférences", f["preferences"], "Aime les histoires du soir")
    # L'entourage déclaré à l'inscription.
    ck("Un tuteur", len(f["guardians"]), 1)
    ck("Une personne autorisée", len(f["authorized_persons"]), 1)
    ck("Personne autorisée nommée", f["authorized_persons"][0]["first_names"],
       "Flore")


def test_la_fiche_du_parent_est_en_lecture_seule(client):
    c = client
    _adm, _dep, mine, _other, p_mine, _p_other = _setup(c)

    # Aucun PATCH ne fait face à cette route : la méthode n'existe pas.
    r = c.patch(f"/parents/me/children/{mine['id']}",
                json={"residence_address": "Ailleurs"}, headers=p_mine)
    ck("Pas d'écriture pour le parent", r.status_code, 405)

    # Et la route d'écriture de l'établissement lui reste fermée (il n'a
    # aucune permission `children:write`) : 403, pas une porte dérobée.
    r = c.patch(f"/children/{mine['id']}",
                json={"residence_address": "Ailleurs"}, headers=p_mine)
    ck("Route établissement refusée au parent", r.status_code, 403)


def test_l_enfant_d_un_autre_parent_n_existe_pas(client):
    c = client
    _adm, _dep, _mine, other, p_mine, _p_other = _setup(c)

    r = c.get(f"/parents/me/children/{other['id']}", headers=p_mine)
    # 404 et JAMAIS 403 : un 403 confirmerait que cette fiche existe.
    ck("Enfant d'une autre famille : 404", r.status_code, 404)


def test_un_document_d_inscription_suit_la_meme_regle(client):
    c = client
    adm, _dep, mine, other, p_mine, _p_other = _setup(c)

    def _joindre(child):
        r = c.post(f"/children/{child['id']}/documents",
                   files={"file": ("acte.pdf", b"%PDF-1.4\n%fin\n", "application/pdf")},
                   headers=adm)
        assert r.status_code in (200, 201), f"{r.status_code} {r.text[:200]}"
        return r.json()

    doc_mine = _joindre(mine)
    doc_other = _joindre(other)

    # La fiche ANNONCE le document, donc le parent doit pouvoir l'ouvrir —
    # sinon l'écran affiche une pièce jointe qu'un clic ne peut pas servir.
    f = c.get(f"/parents/me/children/{mine['id']}", headers=p_mine).json()
    ck("Document annoncé sur la fiche", len(f["documents"]), 1)

    r = c.get(
        f"/parents/me/children/{mine['id']}/documents/{doc_mine['id']}",
        headers=p_mine,
    )
    ck("Document de son enfant téléchargeable", r.status_code, 200)

    r = c.get(
        f"/parents/me/children/{other['id']}/documents/{doc_other['id']}",
        headers=p_mine,
    )
    ck("Document d'une autre famille : 404", r.status_code, 404)


# ── Les présences ────────────────────────────────────────────────

def test_la_journee_ne_montre_que_ses_propres_enfants(client):
    c = client
    adm, _dep, mine, other, p_mine, _p_other = _setup(c)
    today = date.today()
    _arrive(c, adm, mine, today, "07:45")
    _arrive(c, adm, other, today, "07:50")

    r = c.get("/attendance/mine/children",
              params={"date": today.isoformat()}, headers=p_mine)
    ck("Journée lue", r.status_code, 200)
    j = r.json()
    ck("Un seul enfant listé", j["total"], 1)
    ck("Et c'est le sien", j["items"][0]["child"]["id"], mine["id"])
    # `arrival_time` est un DATETIME complet (converti dans le fuseau de
    # l'établissement par le service), pas une heure nue : on lit sa partie
    # horaire plutôt que de supposer le format.
    ck("Heure d'arrivée servie",
       j["items"][0]["arrival_time"][11:16], "07:45")
    ck("Statut du jour", j["items"][0]["status"], "present")

    # L'établissement, lui, en voit deux : la restriction est bien celle du
    # portail, pas un effet de bord des données montées par le test.
    r = c.get("/attendance/daily/children",
              params={"date": today.isoformat()}, headers=adm)
    ck("L'établissement voit les deux", r.json()["total"], 2)


def test_le_parent_et_l_etablissement_lisent_le_meme_historique(client):
    c = client
    adm, _dep, mine, _other, p_mine, _p_other = _setup(c)
    d1, d2, d3 = _past_weekdays(3)        # d1 = le plus récent

    _arrive(c, adm, mine, d1, "09:30")    # retard de 90 min sur 08:00
    #  d2 : aucune arrivée                → absent
    _arrive(c, adm, mine, d3, "07:30")    # dans les temps → présent

    params = {"date_from": d3.isoformat(), "date_to": d1.isoformat()}
    vu_parent = c.get(f"/attendance/mine/children/{mine['id']}/history",
                      params=params, headers=p_mine)
    ck("Historique parent lu", vu_parent.status_code, 200)
    vu_etab = c.get(f"/attendance/children/{mine['id']}/history",
                    params=params, headers=adm)
    ck("Historique établissement lu", vu_etab.status_code, 200)

    # La propriété centrale : rigoureusement la MÊME réponse. Un portail qui
    # recalculerait finirait par annoncer au parent autre chose que ce que
    # l'admin lit pour la même période.
    ck("Les deux réponses sont identiques", vu_parent.json(), vu_etab.json())

    h = vu_parent.json()
    ck("Un retard", h["late_days"], 1)
    ck("Retard cumulé", h["total_late_minutes"], 90)
    ck("Une absence", h["absent_days"], 1)
    ck("Jours attendus = présences + absences", h["expected_days"],
       h["attended_days"] + h["absent_days"])


def test_l_historique_d_un_enfant_qui_n_est_pas_le_sien_est_un_404(client):
    c = client
    _adm, _dep, _mine, other, p_mine, _p_other = _setup(c)
    d1 = _past_weekdays(1)[0]

    r = c.get(f"/attendance/mine/children/{other['id']}/history",
              params={"date_from": d1.isoformat(), "date_to": d1.isoformat()},
              headers=p_mine)
    ck("Historique d'une autre famille : 404", r.status_code, 404)


def test_le_portail_est_ferme_a_l_etablissement(client):
    c = client
    adm, _dep, mine, _other, _p_mine, _p_other = _setup(c)
    today = date.today()

    # L'admin porte tous les droits chez lui, et pourtant ces routes ne sont
    # pas les siennes : il a les siennes, qui couvrent tout l'établissement.
    r = c.get("/attendance/mine/children",
              params={"date": today.isoformat()}, headers=adm)
    ck("Admin exclu du portail parent", r.status_code, 403)
    r = c.get(f"/parents/me/children/{mine['id']}", headers=adm)
    ck("Admin exclu de la fiche parent", r.status_code, 403)


def test_un_parent_sans_enfant_actif_recoit_une_liste_vide(client):
    """Pas une erreur : c'est le cas d'un enfant désactivé en cours d'année,
    et un portail qui planterait là-dessus serait découvert par la famille."""
    c = client
    adm, _dep, mine, _other, p_mine, _p_other = _setup(c)
    r = c.patch(f"/children/{mine['id']}/status", json={"is_active": False},
                headers=adm)
    ck("Enfant désactivé", r.status_code, 200)

    r = c.get("/attendance/mine/children",
              params={"date": date.today().isoformat()}, headers=p_mine)
    ck("Journée lue quand même", r.status_code, 200)
    ck("Aucune ligne", r.json()["total"], 0)
