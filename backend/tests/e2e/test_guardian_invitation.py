"""E2E : ouvrir un compte parent à un TUTEUR déjà saisi sur une fiche enfant.

Demandé par l'établissement. Les parents sont saisis à l'inscription de
l'enfant, en fiches de contact (`guardians`) ; leur ouvrir un compte obligeait
ensuite à rouvrir l'écran des parents et à RETAPER les mêmes informations —
nom, prénoms, téléphone, email. Deux saisies de la même personne, donc deux
occasions de ne pas écrire la même chose, et en pratique un geste que personne
ne faisait.

Ce que ce fichier verrouille, et qui ne se devine pas :

1. **Le rattachement est MÉMORISÉ** (`guardians.user_id`, colonne qui existait
   déjà, réservée à cet usage et jamais écrite jusqu'ici). Sans cette trace,
   rien ne distingue un tuteur déjà invité d'un tuteur qui ne l'a jamais été,
   et on lui refabriquerait un second compte à la visite suivante.

2. **Le second enfant d'une famille n'est PAS un conflit.** C'est le cas le
   plus courant d'une crèche : les mêmes parents reviennent, donc l'email est
   déjà celui d'un compte. Un 409 « email déjà utilisé » serait exact et
   inutilisable — l'admin n'aurait plus qu'à aller rattacher l'enfant à la main
   sur un autre écran, sans que rien ne le lui dise. Le compte existant est
   donc rattaché, sans email ni changement de mot de passe : il FONCTIONNE
   déjà, et lui en renvoyer un périmerait celui que le parent utilise.

3. **La casse de l'email ne décide de rien.** « Papa@ex.fr » sur la fiche et
   « papa@ex.fr » sur le compte sont la même boîte : en comparant strictement,
   la branche « rattacher » serait manquée et la création buterait ensuite sur
   l'unicité de l'email — un 409 pour le cas qui devait précisément en être
   dispensé.

4. **La permission est `parents:write`, pas `children:write`.** Le geste crée
   un compte de CONNEXION. Un porteur de `children:write` seul saisit bien le
   tuteur mais ne lui ouvre pas un accès à la plateforme.

5. **Un compte désactivé n'est jamais réactivé en passant** : une
   désactivation est une décision, elle ne se défait pas par un geste sans
   rapport.
"""
import uuid

from tests.helpers import SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD, ck, login, onboard

MDP = "Tuteur2026"


def _monde(c, code="TUTR"):
    """Un établissement, et un enfant dont le tuteur porte un email."""
    adm = onboard(c, login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD), code,
                  f"admin.{code.lower()}@a.fr")
    enfant = _enfant(c, adm, "Awa", email=f"papa.awa.{code.lower()}@fam.fr")
    return adm, enfant


def _enfant(c, adm, prenom, *, email, nom="Kodjo"):
    r = c.post("/children", json={
        "last_name": nom, "first_names": prenom, "birth_date": "2022-04-04",
        "admission_date": "2026-09-01", "residence_address": "Lomé",
        "guardians": [{
            "last_name": nom, "first_names": "Jean Pierre",
            "phone": "+22990000001", **({"email": email} if email else {}),
        }],
    }, headers=adm)
    assert r.status_code == 201, r.text[:300]
    return r.json()


def _invite(c, adm, guardian_id, *, nickname="Papa Awa", password=MDP):
    return c.post("/parents/from-guardian", json={
        "guardian_id": guardian_id, "nickname": nickname, "password": password,
    }, headers=adm)


# ── Le chemin nominal ───────────────────────────────────────────
def test_le_tuteur_est_la_source_du_compte(client):
    """Rien de l'état civil n'est retapé : tout vient de la fiche."""
    c = client
    adm, enfant = _monde(c)
    tuteur = enfant["guardians"][0]
    ck("pas de compte au départ", tuteur["has_account"], False)

    r = _invite(c, adm, tuteur["id"])
    ck("invitation", r.status_code, 201)
    corps = r.json()
    ck("compte NEUF", corps["created"], True)

    parent = corps["parent"]
    # ⚠️ Le compte reprend la fiche, champ par champ. `first_names` du tuteur
    # est au PLURIEL et `first_name` du compte au singulier : c'est bien la
    # même donnée, la fiche enfant en autorise seulement plusieurs.
    ck("email de la fiche", parent["email"], tuteur["email"])
    ck("prénoms de la fiche", parent["first_name"], "Jean Pierre")
    ck("nom de la fiche", parent["last_name"], "Kodjo")
    ck("téléphone de la fiche", parent["phone"], "+22990000001")
    # Le surnom, lui, n'existe sur aucune fiche de tuteur : c'est la seule
    # chose que l'écran demande, et c'est le nom AFFICHÉ partout.
    ck("surnom saisi", parent["nickname"], "Papa Awa")
    ck("enfant rattaché", [e["id"] for e in parent["assigned_children"]], [enfant["id"]])

    # Le compte MARCHE : c'est le seul contrôle qui prouve que l'invitation
    # sert à quelque chose.
    pa = login(c, tuteur["email"], MDP)
    mes = c.get("/parents/me/children", headers=pa).json()
    ck("le parent voit son enfant", [e["id"] for e in mes], [enfant["id"]])


def test_le_rattachement_est_memorise_sur_la_fiche(client):
    """`has_account` passe à vrai — sans quoi on referait un compte."""
    c = client
    adm, enfant = _monde(c)
    _invite(c, adm, enfant["guardians"][0]["id"])

    fiche = c.get(f"/children/{enfant['id']}", headers=adm).json()
    ck("compte signalé sur la fiche", fiche["guardians"][0]["has_account"], True)
    # ⚠️ Un booléen, et pas l'identifiant du compte : l'écran n'a qu'une
    # question à poser, et un identifiant interne de plus dans une réponse est
    # une donnée que personne ne sait utiliser.
    ck("aucun identifiant de compte exposé", "user_id" in fiche["guardians"][0], False)


def test_corriger_la_fiche_ne_rompt_pas_le_rattachement(client):
    """Trouvé à l'ÉCRAN, pas par relecture, et invisible autrement.

    `PATCH /children/{id}` avec une liste de tuteurs REMPLACE l'ensemble : les
    lignes sont détruites et recréées, donc le rattachement au compte partait
    avec elles. Corriger un numéro de téléphone faisait repasser le tuteur de
    « Compte ouvert » à « Ouvrir un compte », et l'écran proposait alors
    d'ouvrir un SECOND compte à quelqu'un qui en avait déjà un.

    Rien ne cassait : le compte existait toujours, la fiche avait seulement
    oublié qu'elle le connaissait.
    """
    c = client
    adm, enfant = _monde(c)
    tuteur = enfant["guardians"][0]
    _invite(c, adm, tuteur["id"])

    r = c.patch(f"/children/{enfant['id']}", json={"guardians": [{
        "last_name": tuteur["last_name"], "first_names": tuteur["first_names"],
        # Le geste quotidien : on corrige UN champ, et on repose toute la liste.
        "phone": "+22999999999", "email": tuteur["email"],
    }]}, headers=adm)
    ck("correction enregistrée", r.status_code, 200)
    ck("le numéro est bien changé", r.json()["guardians"][0]["phone"], "+22999999999")
    ck("le compte est toujours rattaché", r.json()["guardians"][0]["has_account"], True)

    # Et la conséquence : on ne propose pas d'en ouvrir un second.
    ck("second compte refusé",
       _invite(c, adm, r.json()["guardians"][0]["id"]).status_code, 409)


def test_changer_l_email_rompt_le_rattachement(client):
    """Conséquence ASSUMÉE du report par email, et elle est juste.

    Un compte est son adresse : si l'admin la change sur la fiche, l'ancien
    compte reste celui de l'ancienne adresse. Reporter le lien quand même
    ferait porter au tuteur un compte qu'il ne peut plus utiliser pour
    recevoir quoi que ce soit.
    """
    c = client
    adm, enfant = _monde(c)
    tuteur = enfant["guardians"][0]
    _invite(c, adm, tuteur["id"])

    r = c.patch(f"/children/{enfant['id']}", json={"guardians": [{
        "last_name": tuteur["last_name"], "first_names": tuteur["first_names"],
        "phone": tuteur["phone"], "email": "nouvelle.adresse@fam.fr",
    }]}, headers=adm)
    ck("lien rompu", r.json()["guardians"][0]["has_account"], False)


def test_un_tuteur_deja_invite_est_refuse(client):
    c = client
    adm, enfant = _monde(c)
    g = enfant["guardians"][0]["id"]
    ck("première invitation", _invite(c, adm, g).status_code, 201)
    ck("seconde invitation", _invite(c, adm, g).status_code, 409)


# ── Le second enfant d'une famille ──────────────────────────────
def test_le_second_enfant_rattache_le_compte_existant(client):
    """Le cas le plus courant : les mêmes parents reviennent."""
    c = client
    adm, aine = _monde(c)
    email = aine["guardians"][0]["email"]
    _invite(c, adm, aine["guardians"][0]["id"])

    cadet = _enfant(c, adm, "Bruno", email=email)
    r = _invite(c, adm, cadet["guardians"][0]["id"], nickname="Papa Bruno")
    ck("rattachement", r.status_code, 201)
    corps = r.json()
    # ⚠️ C'est `created` qui porte toute l'information : rien n'a été créé,
    # aucun email n'est parti, et le mot de passe saisi n'a servi à rien —
    # l'écran doit le DIRE au lieu de proposer des accès qui ne marchent pas.
    ck("aucun compte neuf", corps["created"], False)

    enfants = {e["id"] for e in corps["parent"]["assigned_children"]}
    ck("les DEUX enfants rattachés", enfants, {aine["id"], cadet["id"]})

    liste = c.get("/parents", headers=adm).json()
    ck("un seul compte parent", liste["total"], 1)
    # Le surnom du compte EXISTANT n'est pas réécrit : « Papa Bruno » ne doit
    # pas renommer quelqu'un que l'établissement appelle déjà « Papa Awa ».
    ck("surnom d'origine conservé", liste["items"][0]["nickname"], "Papa Awa")

    # Et le mot de passe d'origine marche toujours — on n'a pas périmé celui
    # que le parent utilise.
    login(c, email, MDP)


def test_la_casse_de_l_email_ne_cree_pas_de_doublon(client):
    c = client
    adm, aine = _monde(c)
    email = aine["guardians"][0]["email"]
    _invite(c, adm, aine["guardians"][0]["id"])

    cadet = _enfant(c, adm, "Bruno", email=email.upper())
    r = _invite(c, adm, cadet["guardians"][0]["id"])
    ck("rattaché malgré la casse", r.status_code, 201)
    ck("aucun compte neuf", r.json()["created"], False)
    ck("toujours un seul compte", c.get("/parents", headers=adm).json()["total"], 1)


# ── Les refus ───────────────────────────────────────────────────
def test_un_tuteur_sans_email_ne_peut_pas_etre_invite(client):
    """Un compte s'identifie par son email : sans lui, rien à inviter."""
    c = client
    adm, _ = _monde(c)
    muet = _enfant(c, adm, "Chloé", email=None)
    r = _invite(c, adm, muet["guardians"][0]["id"])
    ck("refus explicite", r.status_code, 422)
    ck("le motif est une phrase", isinstance(r.json()["detail"], str), True)


def test_un_tuteur_d_un_autre_etablissement_est_un_404(client):
    """404 et jamais 403 : on ne révèle pas son existence."""
    c = client
    adm_a, _ = _monde(c, "TUTA")
    adm_b, enfant_b = _monde(c, "TUTB")
    r = _invite(c, adm_a, enfant_b["guardians"][0]["id"])
    ck("isolation", r.status_code, 404)
    r = _invite(c, adm_a, str(uuid.uuid4()))
    ck("tuteur inexistant", r.status_code, 404)


def test_un_email_de_personnel_est_un_conflit(client):
    """On ne détourne pas le compte d'un membre du personnel."""
    c = client
    adm, _ = _monde(c)
    agent = c.post("/staff", json={
        "first_name": "Victoire", "last_name": "A", "nickname": "Tata Victoire",
        "phone": "+229", "email": "tata.v@tutr.fr", "password": "Staff2026",
        "staff_type": "secretaire"}, headers=adm)
    ck("personnel créé", agent.status_code, 201)

    enfant = _enfant(c, adm, "Dora", email="tata.v@tutr.fr")
    r = _invite(c, adm, enfant["guardians"][0]["id"])
    ck("conflit", r.status_code, 409)


def test_un_compte_desactive_n_est_pas_reactive_en_passant(client):
    """Une désactivation est une décision ; elle ne se défait pas par hasard."""
    c = client
    adm, aine = _monde(c)
    email = aine["guardians"][0]["email"]
    parent_id = _invite(c, adm, aine["guardians"][0]["id"]).json()["parent"]["id"]
    ck("désactivation",
       c.patch(f"/parents/{parent_id}", json={"is_active": False}, headers=adm).status_code,
       200)

    cadet = _enfant(c, adm, "Bruno", email=email)
    r = _invite(c, adm, cadet["guardians"][0]["id"])
    ck("refus", r.status_code, 409)
    fiche = c.get(f"/parents/{parent_id}", headers=adm).json()
    ck("toujours désactivé", fiche["is_active"], False)
    ck("cadet NON rattaché",
       cadet["id"] in [e["id"] for e in fiche["assigned_children"]], False)


def test_le_mot_de_passe_suit_la_politique_de_la_plateforme(client):
    """Même type `StrongPassword` que partout : pas d'exception ici."""
    c = client
    adm, enfant = _monde(c)
    r = _invite(c, adm, enfant["guardians"][0]["id"], password="faible")
    ck("refus du mot de passe", r.status_code, 422)


# ── La permission ───────────────────────────────────────────────
def test_la_garde_est_parents_write_et_pas_children_write(client):
    """Le geste crée un COMPTE : c'est la permission des parents qui décide."""
    c = client
    adm, enfant = _monde(c)
    g = enfant["guardians"][0]["id"]

    def staff_avec(codes, email):
        """⚠️ Le rôle est RELU avant de conclure quoi que ce soit.

        Première version écrite avec la clé `permission_codes`, qui n'existe
        pas : le schéma l'ignorait en silence, et le rôle naissait SANS AUCUNE
        permission. Le contrôle « `children:write` ne suffit pas » passait donc
        pour la mauvaise raison — un 403 obtenu avec un rôle vide ne prouve
        rien du tout. C'est le seul endroit de ce fichier où un montage de
        décor faux peut faire réussir un test sur du code cassé, d'où ces deux
        contrôles.
        """
        role = c.post("/rbac/roles", json={
            "name": f"R{email[:4]}", "permissions": codes}, headers=adm)
        assert role.status_code == 201, role.text[:300]
        role = role.json()
        ck(f"le rôle porte bien {codes}",
           sorted(p["code"] for p in role["permissions"]), sorted(codes))
        u = c.post("/staff", json={
            "first_name": "S", "last_name": "T", "nickname": "Tata S",
            "phone": "+229", "email": email, "password": "Staff2026",
            "staff_type": "secretaire"}, headers=adm).json()
        lien = c.post(f"/rbac/staff/{u['id']}/roles/{role['id']}", headers=adm)
        assert lien.status_code in (200, 201, 204), lien.text[:300]
        h = login(c, email, "Staff2026")
        detenues = c.get("/rbac/me", headers=h).json()
        ck(f"{email} détient bien {codes}",
           set(codes) <= set(detenues["permissions"]), True)
        return h

    saisie = staff_avec(["children:write", "children:read"], "saisie@tutr.fr")
    ck("children:write ne suffit pas", _invite(c, saisie, g).status_code, 403)

    comptes = staff_avec(["parents:write", "parents:read"], "comptes@tutr.fr")
    ck("parents:write autorise", _invite(c, comptes, g).status_code, 201)


def test_le_superadmin_est_exclu(client):
    """Comme partout : il gère le SaaS, pas les données des enfants (RGPD)."""
    c = client
    su = login(c, SUPERADMIN_EMAIL, SUPERADMIN_PASSWORD)
    adm, enfant = _monde(c)
    r = _invite(c, su, enfant["guardians"][0]["id"])
    ck("refus du superadmin", r.status_code, 403)
