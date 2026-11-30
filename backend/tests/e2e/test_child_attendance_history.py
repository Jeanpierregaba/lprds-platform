"""Historique des absences et des retards d'UN enfant — l'onglet de sa fiche.

Ce que la suite verrouille, et pourquoi chacun compte :

- les journées NORMALES ne sont pas listées (sinon une année scolaire fait
  deux cents lignes « présent » qui noient les trois qui comptent), mais les
  COMPTEURS portent bien la période entière ;
- une journée à VENIR n'est pas une absence. `_compute_status` rend « absent »
  pour tout jour ouvré sans arrivée, sans regarder si ce jour est passé : sur
  un « mois en cours » demandé le 3, l'enfant serait porté absent pour les
  vingt jours ouvrés qui restent. C'est le contrôle décisif de ce module ;
- sans horaire d'arrivée au département, aucun retard n'est CALCULABLE, et la
  réponse le DIT (`schedule_configured`) — « 0 retard » sur un enfant qui
  arrive à onze heures se lit comme une panne ;
- `attendance:read`, pas `children:read` : ce sont des données de présence,
  affichées sur une fiche enfant.
"""
from datetime import date, timedelta

from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard


def _past_weekdays(count: int) -> list[date]:
    """Les `count` derniers jours OUVRÉS strictement avant aujourd'hui, du plus
    récent au plus ancien. Jamais de date figée : un test committé doit rester
    valide indéfiniment (cf. claude.md, « Dates dans les tests »), et un
    week-end est `not_expected`, donc il fausserait tous les compteurs."""
    out: list[date] = []
    d = date.today() - timedelta(days=1)
    while len(out) < count:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out


def _setup(c, *, with_schedule: bool = True):
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm = onboard(c, su, "HIST", "admin@hist.fr")
    dep = c.post("/departments", json={"name": "Maternelle"}, headers=adm).json()
    sec = c.post("/sections", json={"department_id": dep["id"], "name": "PS"},
                 headers=adm).json()
    if with_schedule:
        r = c.put(f"/attendance/settings/departments/{dep['id']}", json={
            "expected_arrival_time": "08:00", "expected_departure_time": "17:00",
        }, headers=adm)
        assert r.status_code == 200, r.text[:200]
    child = c.post("/children", json={
        "last_name": "Alpha", "first_names": "Emma", "birth_date": "2023-01-01",
        "admission_date": "2024-01-01", "residence_address": "x",
        "department_id": dep["id"], "section_id": sec["id"],
        "guardians": [{"last_name": "Alpha", "first_names": "P", "phone": "+229"}],
    }, headers=adm).json()
    return adm, dep, sec, child


def _arrive(c, adm, child, day: date, hhmm: str):
    r = c.post("/attendance/events/manual", json={
        "person_type": "child", "child_id": child["id"], "event_type": "arrival",
        "date": day.isoformat(), "time": hhmm}, headers=adm)
    assert r.status_code == 201, f"arrivée {day} {hhmm}: {r.status_code} {r.text[:200]}"


def _history(c, headers, child_id, date_from, date_to):
    return c.get(
        f"/attendance/children/{child_id}/history",
        params={"date_from": date_from.isoformat(), "date_to": date_to.isoformat()},
        headers=headers,
    )


def test_history_lists_only_notable_days_and_counts_the_whole_period(client):
    c = client
    adm, _dep, _sec, child = _setup(c)
    d1, d2, d3, d4 = _past_weekdays(4)   # d1 = le plus récent

    _arrive(c, adm, child, d1, "09:30")  # retard de 90 min sur 08:00
    #  d2 : aucune arrivée            → absent
    _arrive(c, adm, child, d3, "07:30")  # dans les temps → présent, NON listé
    #  d4 : dispensé (ci-dessous)     → exempt
    exo = c.post("/attendance/settings/exemptions", json={
        "scope": "child", "child_id": child["id"],
        "starts_on": d4.isoformat(), "ends_on": d4.isoformat(),
        "reason": "Sortie"}, headers=adm)
    ck("Dispense posée sur d4", exo.status_code, 201)

    r = _history(c, adm, child["id"], d4, d1)
    ck("Historique lu", r.status_code, 200)
    h = r.json()

    ck("Jours attendus = présences + absences", h["expected_days"],
       h["attended_days"] + h["absent_days"])
    ck("Deux présences (le retard en est une)", h["attended_days"], 2)
    ck("Un retard", h["late_days"], 1)
    ck("Retard cumulé en minutes", h["total_late_minutes"], 90)
    ck("Une absence", h["absent_days"], 1)
    ck("Une dispense", h["exempt_days"], 1)
    ck("Trois jours attendus", h["expected_days"], 3)
    ck("Horaire configuré", h["schedule_configured"], True)

    dates = [i["date"] for i in h["items"]]
    ck("Seuls les jours notables sont listés", len(dates), 3)
    ck("La journée NORMALE n'est pas listée", d3.isoformat() in dates, False)
    ck("Le plus récent d'abord", dates, [d1.isoformat(), d2.isoformat(), d4.isoformat()])

    by_date = {i["date"]: i for i in h["items"]}
    ck("d1 est un retard", by_date[d1.isoformat()]["status"], "late")
    ck("… de 90 minutes", by_date[d1.isoformat()]["late_minutes"], 90)
    ck("… avec son heure d'arrivée", by_date[d1.isoformat()]["arrival_time"] is not None, True)
    ck("d2 est une absence", by_date[d2.isoformat()]["status"], "absent")
    ck("… sans heure d'arrivée", by_date[d2.isoformat()]["arrival_time"], None)
    ck("d4 est une dispense", by_date[d4.isoformat()]["status"], "exempt")


def test_a_day_still_to_come_is_never_an_absence(client):
    """⚠️ LE contrôle de ce module. Sans le rabotage, une période qui s'étend
    dans le futur compte chaque jour ouvré à venir comme une absence — et
    l'écran l'annoncerait à l'établissement."""
    c = client
    adm, _dep, _sec, child = _setup(c)
    d1 = _past_weekdays(1)[0]
    _arrive(c, adm, child, d1, "07:45")

    today = date.today()
    far = today + timedelta(days=20)
    h = _history(c, adm, child["id"], d1, far).json()

    ck("La fenêtre annoncée s'arrête à aujourd'hui", h["date_to"], today.isoformat())
    ck("Aucun jour à venir dans la liste",
       [i["date"] for i in h["items"] if i["date"] > today.isoformat()], [])
    # Aujourd'hui peut légitimement compter comme absent (c'est ce qu'affiche
    # le tableau de bord du jour) : la borne haute est donc 1, jamais 20.
    ck("Pas vingt absences inventées", h["absent_days"] <= 1, True)

    # Période ENTIÈREMENT à venir : un résumé à zéro, surtout pas des absences.
    future = _history(c, adm, child["id"], today + timedelta(days=5), far).json()
    ck("Rien n'a eu lieu", future["expected_days"], 0)
    ck("… donc aucune absence", future["absent_days"], 0)
    ck("… et aucune ligne", future["items"], [])


def test_without_a_schedule_no_lateness_is_computable_and_it_is_said(client):
    c = client
    adm, _dep, _sec, child = _setup(c, with_schedule=False)
    d1 = _past_weekdays(1)[0]
    _arrive(c, adm, child, d1, "11:00")   # très en retard… si un horaire existait

    h = _history(c, adm, child["id"], d1, d1).json()
    ck("Le drapeau le dit", h["schedule_configured"], False)
    ck("Aucun retard calculé", h["late_days"], 0)
    ck("L'enfant est bien compté présent", h["attended_days"], 1)
    ck("Aucune ligne notable", h["items"], [])


def test_scope_permission_and_bounds(client):
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm, _dep, _sec, child = _setup(c)
    d1 = _past_weekdays(1)[0]

    # Bornes : période inversée, et plafond de 366 jours — partagées avec
    # l'export (`_ensure_range`), pas réimplémentées ici.
    ck("Période inversée refusée",
       _history(c, adm, child["id"], d1, d1 - timedelta(days=1)).status_code, 422)
    ck("Plus de 366 jours refusés",
       _history(c, adm, child["id"], d1 - timedelta(days=400), d1).status_code, 422)

    # Un enfant d'un AUTRE établissement n'existe pas : 404, jamais 403.
    other = onboard(c, su, "AUTRE", "admin@autre.fr")
    ck("Enfant d'un autre établissement : 404",
       _history(c, other, child["id"], d1, d1).status_code, 404)

    # ⚠️ `attendance:read`, et non `children:read` : un staff à qui on a confié
    # les fiches enfants ne reçoit pas pour autant l'historique de pointage.
    staff = c.post("/staff", json={
        "first_name": "Ana", "last_name": "Dir", "nickname": "Assistante",
        "phone": "+229", "email": "assist@hist.fr", "password": "Staff2026",
        "staff_type": "administrateur"}, headers=adm).json()
    role_read_children = c.post("/rbac/roles", json={
        "name": "Fiches enfants", "permissions": ["children:read"]}, headers=adm).json()
    c.post(f"/rbac/staff/{staff['id']}/roles/{role_read_children['id']}", headers=adm)
    sh = login(c, "assist@hist.fr", "Staff2026")
    ck("children:read ne donne PAS l'historique",
       _history(c, sh, child["id"], d1, d1).status_code, 403)

    role_attendance = c.post("/rbac/roles", json={
        "name": "Présences", "permissions": ["attendance:read"]}, headers=adm).json()
    c.post(f"/rbac/staff/{staff['id']}/roles/{role_attendance['id']}", headers=adm)
    sh = login(c, "assist@hist.fr", "Staff2026")
    ck("attendance:read l'ouvre",
       _history(c, sh, child["id"], d1, d1).status_code, 200)
