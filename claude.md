# CLAUDE.md — LPRDS · Les Petits Rayons De Soleil

> Fichier de contexte pour Claude Code. Lis ce fichier en entier avant toute action sur le projet.

---

## Vue d'ensemble du projet

**LPRDS** est une plateforme SaaS de gestion globale de crèches, garderies et écoles maternelles.
Elle couvre : gestion des enfants, présences, personnel, facturation, messagerie parent-éducateur et administration multi-établissements.


---

## Architecture générale

```
lprds-backend/      ← FastAPI + PostgreSQL + Redis
lprds-frontend/     ← Next.js 15 + shadcn/ui + Framer Motion
```

Les deux projets sont dans des dossiers séparés au même niveau (`~/`).

---

## Stack technique

### Backend
| Outil | Version | Rôle |
|---|---|---|
| Python | 3.12.3 | Runtime |
| FastAPI | 0.115.0 | Framework API |
| SQLAlchemy | 2.0.35 | ORM async |
| asyncpg | 0.29.0 | Driver PostgreSQL async |
| Alembic | 1.13.3 | Migrations DB |
| Pydantic v2 | 2.9.2 | Validation + settings |
| PyJWT | 2.9.0 | Tokens JWT |
| bcrypt | 4.2.0 | Hachage mots de passe |
| itsdangerous | 2.2.0 | Tokens reset password |
| fastapi-mail | 1.4.2 | Envoi emails |
| Jinja2 | 3.1.4 | Templates emails HTML |
| Redis | 5.1.0 | Cache + sessions |
| Celery | 5.4.0 | Tâches asynchrones |
| cryptography | 49.0.0 | Chiffrement Fernet des QR codes (présences) |
| qrcode + Pillow | 8.2 / 12.3.0 | Génération d'image PNG des QR codes |
| reportlab | 5.0.0 | Génération PDF du bulletin annuel (module Rapports) |
| openpyxl | 3.1.5 | Génération Excel de l'export présences (module Présences) |

### Frontend
| Outil | Version | Rôle |
|---|---|---|
| Next.js | 16.2.10 | Framework React (App Router) |
| TypeScript | 5.x | Typage statique strict |
| Tailwind CSS | v4 | Styling utility-first |
| shadcn/ui | latest | Composants UI (New York style, Zinc) |
| Framer Motion | latest | Animations |
| Zustand | latest | État global (auth session) |
| React Hook Form | latest | Formulaires |
| Zod | latest | Validation schémas |
| Axios | latest | Client HTTP |
| Sonner | latest | Toasts notifications |
| pnpm | 11.x | Gestionnaire de paquets |

---

## Structure des dossiers

### Backend — `lprds-backend/`

```
app/
├── main.py                        # Point d'entrée FastAPI + lifespan + CORS
├── core/
│   ├── config.py                  # Settings Pydantic (lire .env)
│   ├── database.py                # Engine SQLAlchemy async + get_db + task_sessions()
│   ├── models.py                  # ⚠️ Registre central des modèles (cf. ci-dessous)
│   ├── redis.py                   # Client Redis async partagé
│   ├── links.py                   # ⚠️ Liens vers le frontend — source UNIQUE
│   ├── storage.py                 # Stockage fichiers (backend local uniquement)
│   ├── media.py                   # ⚠️ Porte UNIQUE des téléversements — type lu
│   │                              #   dans les octets, images recompressées
│   ├── thumbnails.py              # Vignettes à la demande, gardées sur disque
│   ├── media_serving.py           # ⚠️ Service des médias — source UNIQUE (9 endpoints)
│   ├── rate_limit.py              # Anti brute-force générique (INCR+EXPIRE Redis)
│   ├── i18n.py                    # Locale, t(), ContextVar de requête, format_long_date()
│   ├── translation.py             # Traduction auto du contenu saisi (SDK Anthropic)
│   ├── translation_models.py      # TranslationMemory — séparé pour que le registre
│   │                              #   n'ait pas à importer le SDK
│   └── seed.py                    # Script seed superadmin (idempotent)
├── locales/
│   ├── fr.py / en.py              # Catalogues plats (334 clés/langue)
│   └── __init__.py                # CATALOGS
├── modules/
│   ├── auth/
│   │   ├── models.py              # User, UserRole (StrEnum)
│   │   ├── schemas.py             # Pydantic v2 I/O + type StrongPassword
│   │   ├── security.py            # JWT, bcrypt, reset token, révocation Redis
│   │   ├── email.py               # Envoi emails via fastapi-mail + Jinja2
│   │   ├── service.py             # Logique métier auth
│   │   ├── router.py              # Endpoints HTTP /auth/*
│   │   ├── dependencies.py        # get_current_user, require_roles()
│   │   └── templates/{fr,en}/     # HTML emails (welcome_*, reset_password) — un dossier par langue
│   ├── establishments/
│   │   ├── models.py              # Establishment, MAX_ADMINS_PER_ESTABLISHMENT
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique métier établissements
│   │   └── router.py              # Endpoints HTTP /establishments/*
│   ├── rbac/
│   │   ├── models.py              # Permission, Role, PermissionCode, BaselineRoleKind,
│   │   │                          #   tables M2M
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique métier rôles/permissions
│   │   ├── dependencies.py        # require_permission() (ET),
│   │   │                          #   require_any_permission() (OU)
│   │   └── router.py              # Endpoints HTTP /rbac/*
│   ├── organization/
│   │   ├── models.py              # Department, Section, Group (hiérarchie)
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique départements / sections / groupes
│   │   └── router.py              # /departments/*, /sections/*, /groups/*
│   ├── children/
│   │   ├── models.py              # Child (+ photo de profil), Guardian, AuthorizedPerson
│   │   ├── matricule.py           # Génération <CODE>-<5 alphanum>
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique métier enfants
│   │   └── router.py              # Endpoints HTTP /children/*
│   ├── parents/
│   │   ├── models.py              # Table d'association parent_children (M2M)
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique métier parents
│   │   └── router.py              # Endpoints HTTP /parents/*
│   ├── staff/
│   │   ├── models.py              # Enum StaffType (pas de table : staff = User)
│   │   ├── matricule.py           # Génération <CODE>-<3 alphanum>
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Logique métier personnel
│   │   └── router.py              # Endpoints HTTP /staff/*
│   ├── attendance/
│   │   ├── models.py              # AttendanceEvent, *AttendanceSettings, StaffAttendanceSchedule
│   │   ├── schemas.py             # Pydantic v2 I/O schemas (horaires staff + export)
│   │   ├── service.py             # Scan, calcul présence/retard/absence à la volée, export agrégé
│   │   ├── export.py              # Rendu PDF (reportlab) + Excel (openpyxl) de l'export présence
│   │   ├── email.py + templates/  # Enquête d'absence envoyée aux parents (best-effort)
│   │   └── router.py              # Endpoints HTTP /attendance/*
│   ├── messaging/                 # ⚠️ HORS RBAC — admin/parent uniquement
│   │   ├── models.py              # Announcement, AnnouncementRead, Conversation, Message, Attachment
│   │   ├── schemas.py             # Pydantic v2 I/O schemas
│   │   ├── service.py             # Diffusions + conversations, publie sur Redis
│   │   ├── dependencies.py        # get_admin / get_parent / get_admin_or_parent
│   │   ├── ws_auth.py             # Authentification WebSocket (jeton en query string)
│   │   ├── email.py + templates/  # Notification de diffusion (best-effort)
│   │   ├── ws_manager.py          # Relais pub/sub Redis ↔ WebSocket
│   │   └── router.py              # REST /messaging/* + WS /messaging/ws
│   ├── reports/
│   │   ├── models.py              # ReportType/Status, DepartmentReportType, Report, ReportRead
│   │   ├── schemas.py             # Pydantic v2 I/O schemas — contenu structuré par type
│   │   ├── service.py             # Cycle de vie, calcul de période, publication
│   │   ├── tasks.py               # Reprise planifiée des traductions manquantes
│   │   ├── pdf.py                 # Génération PDF du bulletin annuel (reportlab)
│   │   ├── dependencies.py        # get_parent (portail)
│   │   ├── email.py + templates/  # Notification de publication (best-effort)
│   │   └── router.py              # Endpoints HTTP /reports/*
│   ├── directory/                 # Pas de models.py — porte UNIQUE des sélecteurs
│   │   ├── schemas.py             # ⚠️ Ce qu'un sélecteur exige, et RIEN de plus
│   │   ├── service.py             # Colonnes nommées, jamais l'entité ORM
│   │   └── router.py              # /directory/{children,staff,units}
│   ├── gallery/                   # Pas de models.py — agrégation live, aucune table propre
│   │   ├── schemas.py             # GalleryMediaItem unifié (source report|message)
│   │   ├── service.py             # Requêtes agrégées sur report_attachments + attachments
│   │   ├── dependencies.py        # get_parent (portail)
│   │   └── router.py              # Endpoints HTTP /gallery/*
│   ├── menus/
│   │   ├── models.py              # WeeklyMenu (1 ligne = 1 semaine, content JSONB typé)
│   │   ├── schemas.py             # DayMenu, MenuCreateRequest/WriteRequest/Response
│   │   ├── service.py             # Règles lundi/passé, contrôle d'accès historique
│   │   ├── tasks.py               # Reprise planifiée des traductions manquantes
│   │   ├── dependencies.py        # get_establishment_member (lecture ouverte à tous)
│   │   └── router.py              # Endpoints HTTP /menus/*
│   ├── blog/                      # ⚠️ SEUL module avec un volet public sans authentification
│   │   ├── models.py              # BlogTag (libre), Article (draft/published, soft delete), ArticleAttachment
│   │   ├── schemas.py             # Schémas gestion (internes) + publics (site vitrine)
│   │   ├── service.py             # Workflow publication, soft delete, requêtes publiques scopées establishment_code
│   │   ├── router.py              # /blog/* — authentifié, blog:write
│   │   ├── tasks.py               # Reprise planifiée des traductions manquantes
│   │   └── public_router.py       # /public/blog/* — AUCUNE authentification
│   ├── library/
│   │   ├── models.py              # Livres, prêts, paramètres bibliothèque
│   │   ├── schemas.py / service.py / router.py / dependencies.py
│   │   ├── tasks.py               # Relances des prêts en retard + reprise des traductions
│   │   └── email.py + templates/  # Emails de rappel (best-effort)
│   └── notifications/             # Push Web (PWA Phase 2) — cf. section dédiée
│       ├── models.py              # PushSubscription
│       └── schemas.py / service.py / router.py
└── api/
    └── v1/
        └── router.py              # Agrège tous les modules

migrations/
├── env.py                         # Config Alembic async
└── versions/                      # Fichiers de migration générés

tests/                             # cf. section "Tests automatisés"
├── conftest.py
├── helpers.py
└── e2e/

Dockerfile / docker-compose.yml / docker/entrypoint.sh   # cf. section "Docker"
.env.example                       # cf. section ".env.example"
pytest.ini
```

#### ⚠️ Registre central des modèles — `app/core/models.py`

Les modèles vivent chacun dans leur module métier et se référencent **par nom**
(`relationship("Establishment")`). SQLAlchemy ne résout ces noms que si **tous**
les modèles sont importés avant la première utilisation d'un mapper.

**Règle : tout point d'entrée (app, seed, Alembic) importe `app.core.models`,
jamais les modules de modèles un par un.** Tout nouveau module contenant des
modèles doit s'ajouter à ce registre, sinon les relations casseront au runtime.

### Frontend — `lprds-frontend/`

```
messages/                          # Catalogues de traduction — ~1830 clés par langue
├── fr/ · en/                      # 19 domaines JSON (admin, auth, blog, errors, enums…)
└── {fr,en}/index.ts               # ⚠️ Tout nouveau domaine DOIT y être enregistré

scripts/
├── check-messages.mjs             # Clé appelée absente du catalogue
├── check-hardcoded-text.mjs       # Texte visible en dur dans le JSX (analyse AST)
├── check-zod-messages.mjs         # Messages de validation Zod en français
├── check-private-routes.mjs       # Route échappant à la garde d'authentification
├── check-sw-cache.mjs             # Stratégies de cache du SW, rejouées hors navigateur
├── check-public-assets.mjs        # Asset statique servi à travers le middleware de langue
└── stamp-version.mjs              # public/version.json au build (PWA auto-update)

src/
├── i18n/
│   ├── routing.ts                 # LOCALES, localePrefix 'as-needed', asAppLocale()
│   ├── use-locale-switch.ts       # Le geste de bascule — cookie + compte + navigation
│   ├── client-locale.ts           # clientLocale() — URL puis cookie, hors React
│   ├── slugs.ts                   # Slugs publics traduits (/a-propos ↔ /en/about)
│   ├── detect.ts                  # Règle de détection (FR seulement si préféré)
│   ├── navigation.ts              # ⚠️ SEULE source de Link/useRouter/usePathname
│   ├── request.ts                 # Chargement des catalogues
│   └── metadata.ts                # localePath() / localeAlternates() (hreflang)
├── app/
│   ├── layout.tsx                 # Root layout (Providers + Toaster) + métadonnées PWA
│   ├── globals.css                # Tailwind v4 + variables CSS shadcn
│   ├── providers.tsx              # QueryClientProvider React Query
│   ├── manifest.ts                # Manifest Web App (PWA) — /manifest.webmanifest
│   ├── sitemap.ts                 # Les deux langues
│   └── [locale]/                  # ⚠️ TOUTES les routes vivent sous ce segment
│       ├── offline/page.tsx       # Page hors-ligne (fallback du service worker)
│       ├── (marketing)/           # Site vitrine public (a-propos, galerie, actualités…)
│       ├── auth/                  # login, reset-password, new-password
│       └── dashboard/             # super, admin, staff, parent
├── components/
│   ├── locale-switcher.tsx        # Menu de langue (en-tête vitrine + espaces)
│   ├── dashboard/
│   │   └── language-settings-card.tsx  # Même geste, en RÉGLAGE, dans les 4 espaces
│   ├── menus/
│   │   └── menu-translation-dialog.tsx  # Relecture FR/EN d'une semaine de menus
│   ├── theming/                   # Thèmes saisonniers — provider (monté UNE fois),
│   │                              #   logo décoré, guirlande, particules
│   ├── pwa/pwa-provider.tsx       # Enregistrement SW + prompt d'installation + voile hors-ligne
│   └── ui/                        # Composants shadcn (button, input, card, form, sonner...)
├── lib/
│   ├── api/
│   │   ├── client.ts              # Axios + intercepteurs JWT + refresh auto
│   │   └── auth.api.ts            # Appels API auth
│   ├── i18n/labels.ts             # useLabel() / useLabelMap() — libellés d'énumération
│   ├── hooks/
│   │   └── use-report-vocabulary.ts  # Vocabulaire rapports, locale dans la clé de cache
│   ├── auth/
│   │   └── logout.ts              # ⚠️ Le geste de déconnexion — source UNIQUE
│   ├── pwa/
│   │   └── sw-messages.ts         # Messages au service worker (fin de session, langue)
│   ├── stores/
│   │   └── auth.store.ts          # Store Zustand (session + tokens)
│   └── utils/
│       ├── uploads.ts             # Pré-sélection : ne refuser que le sûr
│       ├── api-error.ts           # getApiErrorMessage() — lit le cookie de langue
│       ├── locale-format.ts       # intlLocale() (fr→fr-FR, en→en-GB), intlLocaleFor()
│       └── cn.ts                  # Utilitaire Tailwind merge
├── types/
│   ├── auth.ts                    # UserRole, User, TokenResponse, ROLE_HOME...
│   └── api.ts                     # ApiResponse<T>, PaginatedResponse<T>
└── proxy.ts                        # Langue + garde auth/rôle — ex-`middleware.ts`
                                    #   (cf. § Internationalisation)

public/
├── sw.js                          # Service worker PWA (app shell + vitrine)
│                                  #   ⚠️ sous garde : scripts/check-sw-cache.mjs
├── icons/                         # Icônes PWA (192/512, maskable, apple-touch, favicon)
└── images/                        # Assets marketing (dont images du site)
```

### ⚠️ La coque du dashboard est BORNÉE à la hauteur de la fenêtre

`dashboard/layout.tsx` : `h-dvh`, jamais `min-h-screen`. L'image de fond est
posée en `fill` dans `main`, et la zone de contenu a son PROPRE défilement
(`.dashboard-view`, `h-full overflow-y-auto`) — ce montage ne tient que si la
coque est bornée. Avec un simple MINIMUM, elle grandit avec le contenu : le
défilement repasse au document entier et l'image, dimensionnée sur `main`,
grandit puis se recadre avec lui.

Signalé comme « l'image de fond bouge », et c'en était bien la cause : déplier
une diffusion faisait passer l'image de **1210 à 1322 px** de haut, donc
`object-cover` la recadrait. Le défaut était là bien avant l'accordéon — toute
page assez longue le produisait — mais plier et déplier une carte le rend
visible à volonté.

`dvh` et non `vh` : sur mobile, la barre d'adresse qui se rétracte change la
hauteur utile, et `vh` l'ignore (bas de page coupé). L'impression garde
`print:h-auto` — une feuille n'a pas de hauteur de fenêtre.

### PWA — coque d'application installable (Phase 1)

La plateforme est installable comme une application native (mobile/desktop) :
**manifest**, **service worker** (hors-ligne), **bouton d'installation** et
**voile hors-ligne**. La **Phase 2 (notifications push Web)** est implémentée — cf. section
« Phase 2 — Notifications Push (PWA) » en fin de fichier.

⚠️ **Le nom de l'application a UNE seule source : `src/lib/brand.ts`.**

Il en existait trois, et elles se contredisaient : le manifeste le lisait dans
les catalogues de traduction, le titre du navigateur dans
`NEXT_PUBLIC_APP_NAME`, et la barre iOS l'avait en dur. Le passage du manifeste
à l'i18n a donc **changé le nom de l'application installée sans que personne ne
l'ait demandé** — les navigateurs ont affiché « Examiner la modification du
nom » aux utilisateurs, avec un bouton « Désinstaller » à côté. Un nom
d'application n'est pas un libellé d'écran : le changer est un événement
visible, et coûteux à refaire.

C'est un **nom propre**, donc il n'a rien à faire dans un catalogue de
traduction — au même titre que « LPRDS » dans l'ALLOWLIST des gardes de lint.
`NEXT_PUBLIC_APP_NAME` n'est plus lu ; la variable reste sans effet dans les
`.env` existants. Le jour où un second établissement déploiera la plateforme,
c'est là qu'il faudra décider d'un paramètre — en une fois, pas en trois
endroits.

`short_name` reste « LPRDS » : les lanceurs tronquent l'étiquette sous l'icône
au-delà d'une douzaine de caractères.

- **Manifest** (`src/app/manifest.ts`) : `display: standalone`,
  `theme_color #F5AA2D` (Jaune Soleil), `background_color #FFFFFF`, icônes
  `any` + `maskable`, raccourcis vitrine (Galerie, Actualités). Servi sur
  `/manifest.webmanifest`.
- **Meta iOS / app-like** (`src/app/layout.tsx`) : `appleWebApp.capable`,
  `viewportFit: cover`, `themeColor`, `formatDetection.telephone: false`.
- **Service worker** (`public/sw.js`, enregistré par `pwa-provider.tsx`) —
  stratégies volontairement simples, **pas de réseau-first partout** :
  | Ressource | Stratégie |
  |---|---|
  | Navigation (pages) | network-first, repli HTML en cache → `/offline` |
  | `/_next/static/*` | stale-while-revalidate (chunks hashed) |
  | `/icons`, `/images` | cache-first |
  | `/api/*` | **jamais caché** (données authentifiées, sensibles RGPD) |
  | `/dashboard/*` (et `/en/dashboard/*`) | **jamais caché**, ni servi du cache |
  ⚠️ **`CACHE_VERSION`** en tête de `sw.js` : l'incrémenter à chaque
  changement de stratégie/des assets pré-cachés, sinon les clients gardent le
  worker précédent.

  ⚠️ **L'espace connecté n'est jamais mis en cache.** Le principe « données
  authentifiées jamais cachées » était écrit mais n'était appliqué qu'aux
  APPELS d'API : le HTML des pages du tableau de bord passait par le
  gestionnaire de navigation, et leurs charges **RSC** (`?_rsc=`, qui portent
  des données rendues côté serveur) tombaient dans le filet final
  `staleWhileRevalidate`. Le dossier d'un enfant restait donc sur le disque,
  lisible hors ligne, et **survivait à la déconnexion**. Sur un appareil
  partagé, c'est exactement ce qu'on ne veut pas, et pour des données d'enfants
  la question est réglementaire.
  `isPrivate()` dans `sw.js` reflète `PRIVATE_PREFIX` du middleware : **les
  deux doivent dire la même chose**. Conséquence assumée : une page de l'espace
  connecté demandée hors ligne retombe sur `/offline` plutôt que d'afficher un
  écran périmé.

  ⚠️ **La fin de session purge les pages mises en cache** — ceinture et
  bretelles, maintenant que l'espace connecté n'y entre plus du tout.
  `clearSession()` (`lib/stores/auth.store.ts`) poste `session-ended` au worker,
  qui retire les **pages visitées** (documents HTML et charges RSC). La purge
  part de là, et non du bouton « Se déconnecter », parce qu'une session se
  termine par **trois** chemins : les deux boutons (barre latérale, navigation
  mobile) et l'expiration du jeton de rafraîchissement (intercepteur Axios) —
  les accrocher un par un, c'est en oublier un, et celui qu'on oublierait est
  justement celui que personne ne déclenche volontairement.
  ⚠️ **On ne vide PAS le cache entier.** Le shell (pages hors-ligne, icônes,
  accueil) n'est précaché qu'à l'INSTALLATION du worker : le supprimer
  laisserait l'appareil sans repli hors ligne jusqu'au prochain changement de
  `CACHE_VERSION`, c'est-à-dire longtemps. Les URL précachées et les assets
  statiques sont donc conservés — ils ne portent rien de personnel.
  Et la déconnexion fait un **rechargement complet** (`lib/auth/logout.ts`, geste
  unique qui vivait en deux copies) : `router.push()` gardait en mémoire le cache
  de React Query et le cache de routeur de Next, qui peut réafficher une page du
  tableau de bord sur un retour arrière.

  ⚠️ **`/offline` échappe à la détection de langue** (middleware). Le worker
  précache les deux versions pour que chacun retrouve la sienne sans réseau —
  mais sur un appareil anglophone, `/offline` était redirigé vers `/en/offline`
  PENDANT le précache : le contenu anglais se retrouvait stocké sous la clé
  française, et un utilisateur repassé en français lisait une page hors-ligne
  anglaise. La langue de cette page suit donc son URL, jamais le navigateur —
  c'est le worker qui choisit la bonne clé au moment de servir. Vérifié dans un
  vrai navigateur : `/offline` contient `lang="fr"`, `/en/offline` `lang="en"`.

  ⚠️ **L'ACCUEIL précaché avait le même défaut, en pire.** `/offline` a pu être
  exempté de la détection de langue ; l'accueil, lui, ne peut pas l'être — c'est
  la détection même qu'il faudrait couper. Hors ligne, un francophone sur un
  appareil anglophone voyait donc l'accueil en anglais, **et rien ne venait
  jamais le rattraper**. Le défaut avait en plus un second foyer, invisible : le
  gestionnaire de navigation regravait l'accueil anglais sous la clé `/` à
  CHAQUE visite, à l'exécution.
  Trois règles le referment, et il les faut toutes les trois :
  1. **jamais `cache.addAll`** au précache — il suit les redirections et stocke
     le résultat sous l'URL DEMANDÉE (c'est l'origine exacte du défaut
     `/offline`). On précache un par un, en écartant toute réponse
     `response.redirected` ;
  2. **même test dans le gestionnaire de navigation** : une réponse redirigée
     est servie normalement mais jamais mise en cache sous une clé qui n'est pas
     la sienne ;
  3. **l'accueil est réaligné sur la langue CHOISIE** : `PwaProvider` poste
     `locale-changed` à chaque rendu de page (pas seulement à la bascule — le
     worker peut s'être installé avant que l'utilisateur n'ait choisi), et le
     worker redemande `/`, qui n'est plus redirigé une fois le cookie de langue
     posé. Idempotent : aucun appel réseau si le cache est déjà dans l'état
     voulu.
  Hors ligne, la racine retombe donc sur `/` s'il est en cache (français avéré)
  et sinon sur `/en` — c'est-à-dire exactement ce que le réseau aurait servi à
  cet appareil. Vérifié en vrai navigateur, sur un appareil anglophone : `/`
  absent du cache, puis français sous `/` après passage au français, puis de
  nouveau absent après retour à l'anglais.
  #### ⚠️ « Service Worker context closed » — Safari casse là où Chrome tolère

  Second signalement du même établissement : **« Safari ne parvient pas à
  ouvrir la page. Erreur : Service Worker context closed »**. Quatre chemins
  du worker pouvaient résoudre `respondWith()` sur **`undefined`**, et deux
  laissaient des écritures de cache **flottantes**.

  | Défaut | Chrome | Safari |
  |---|---|---|
  | `respondWith(undefined)` | erreur réseau sur CETTE ressource | **la navigation entière échoue** |
  | Écriture de cache non suivie par `waitUntil` | le worker survit assez longtemps | **worker fermé dès la réponse → contexte mort** |

  Les quatre chemins rendaient `undefined` **quand le cache est vide et le
  réseau absent** : exactement un worker fraîchement installé dont le précache
  a été interrompu — ce que Safari fait volontiers, en tuant le worker.
  `unavailable()` (503) est désormais le dernier recours de chacun : une
  réponse, toujours.

  ⚠️ **`waitUntil` a une durée de vie, et elle se referme.** L'événement reste
  actif tant que `respondWith` n'a pas abouti ou qu'un `waitUntil` est en
  cours ; au-delà, l'appel lève `InvalidStateError`. D'où **deux formes
  différentes** dans le même fichier, et c'est voulu :
  - `cacheFirst` et la navigation posent leur `waitUntil` **dans la chaîne de
    `respondWith`** — l'événement y est encore actif ;
  - `staleWhileRevalidate` le pose **SYNCHRONEMENT, avant `respondWith`** :
    sur un succès de cache — le cas courant — la réponse part aussitôt et la
    revalidation se termine bien plus tard, donc hors événement actif.

  `check-sw-cache.mjs` modélise désormais les deux choses que seul un vrai
  navigateur montrait : un cache dont l'écriture **coûte un tour de boucle**
  (une écriture flottante n'a alors pas le temps d'atterrir) et la **durée de
  vie de l'événement** (un `waitUntil` tardif est enregistré comme tel).
  ⚠️ Les deux premières versions de ces gardes passaient sur du code saboté —
  l'une parce que le harnais offrait un tour de boucle gratuit, l'autre parce
  qu'elle lisait son drapeau avant que la revalidation n'ait eu lieu. Trois
  sabotages les prouvent maintenant.

- **Tapotement sur une notification** (`notificationclick`) : deux défauts
  cumulés, et aucun ne se voyait.
  1. La **destination était ignorée** — on ouvrait toujours `/`. Un parent qui
     tapotait « rapport validé » arrivait sur son accueil et devait retrouver le
     rapport à la main, un clic perdu à chaque notification. Le backend joint
     désormais `data.url`, pris dans `app/core/links.py` : la destination dépend
     du DESTINATAIRE (l'admin et le parent n'ont pas le même écran de
     messagerie), donc elle est choisie au point d'envoi.
  2. La recherche d'un onglet déjà ouvert testait `client.url.startsWith('/')` —
     or `client.url` est une URL **absolue**. Le test était donc toujours faux,
     la branche « ramener l'onglet au premier plan » ne s'exécutait jamais, et
     une fenêtre neuve s'ouvrait à chaque fois. (`client.closed` n'existe pas
     davantage sur un `WindowClient`.) On compare les ORIGINES, et on fait
     **naviguer** l'onglet retrouvé : le ramener au premier plan ne suffit pas,
     il peut être sur une tout autre page que celle qu'annonce la notification.
  - L'URL est résolue contre notre propre origine et refusée si elle en sort :
    le contenu d'un push ne doit jamais pouvoir ouvrir un site tiers.
  - Vérifié en rejouant le vrai `sw.js` hors navigateur, sur quatre cas (aucun
    onglet, onglet ailleurs, push sans destination, destination hors domaine) —
    l'ancienne version ouvrait `/` dans les quatre.
- **`PwaProvider`** (`src/components/pwa/pwa-provider.tsx`, monté dans le root
  layout) : enregistre `/sw.js` (avec `registration.update()`), capture
  `beforeinstallprompt` → bouton flottant « Installer l'application »
  (masqué une fois installé / standalone), affiche un bandeau « hors ligne »
  sur `offline`/`online`, et applique les **mises à jour automatiquement**
  (cf. ci-dessous).

  #### ⚠️ Le bouton d'installation n'apparaissait JAMAIS sur Safari

  Signalé par un établissement, sur un MacBook. `beforeinstallprompt` n'existe
  que sur Chromium, d'où un **mode guidé** (`detectInstallFallback` : « Partage
  → Sur l'écran d'accueil » sur iOS, « Fichier → Ajouter au Dock » sur macOS).
  Il était inatteignable, et l'ironie est entière : c'est la ligne censée
  détecter l'état installé **de Safari** qui le rendait inaccessible.

  ```js
  'standalone' in window.navigator ||     // ← vrai dès que la PROPRIÉTÉ existe
  ```

  `in` teste l'**existence**, pas la valeur. Safari expose `navigator.standalone`
  en permanence — sur iOS depuis toujours, sur **macOS depuis Safari 17**
  (« Ajouter au Dock ») — et elle vaut `false` dans un onglet ordinaire.
  `isStandalone()` répondait donc **toujours vrai** sur Safari :
  `setInstalled(true)`, et ni le bouton ni le mode guidé n'étaient affichés.
  Le test de la ligne suivante (`.standalone === true`) était juste depuis le
  début ; la clause fautive ne faisait que le court-circuiter.

  ⚠️ Conséquence : sur **iOS, 100 % des navigateurs** sont concernés (tous sont
  WebKit). Un parent iPhone ne s'est donc jamais vu proposer l'installation —
  alors que le push, lui, **exige** l'application installée depuis l'écran
  d'accueil. Toute la Phase 2 reposait sur un geste que personne ne pouvait
  faire.
- **Auto-update sans geste manuel** : `scripts/stamp-version.mjs` (hook
  `prebuild`) écrit `public/version.json` au build ; le bundle embarque la
  même version via `NEXT_PUBLIC_APP_VERSION`. Le provider sonde
  `/version.json` (`cache: no-store`, **jamais caché** côté SW) toutes les
  15 min + à chaque retour visible/en ligne : version différente = nouveau
  déploiement → toast + `location.reload()` (garde anti double-reload).
  En parallèle, `controllerchange` recharge aussi (cas d'un `sw.js` modifié —
  le worker `skipWaiting`/`claim` déjà en place prend aussitôt le contrôle),
  sauf à l'installation initiale. Toast « Application mise à jour. » après
  rechargement (flag `sessionStorage`). Sans `NEXT_PUBLIC_APP_VERSION` au
  build (dev local), le sondage est désactivé — aucun risque de boucle.
  ⚠️ En prod Docker, penser à fixer `NEXT_PUBLIC_APP_VERSION` (ex. hash git)
  dans `frontend/.env` **avant** `docker compose up --build` (variable lue
  au build, pas au runtime).
- **Page `/offline`** : repli hors-ligne stylé vitrine, publiée en statique,
  exclue des moteurs de recherche, **exclue du middleware** (elle doit rester
  accessible sans session).
- **Proxy** (`src/proxy.ts`, ex-`middleware.ts`) : les ressources PWA
  (`manifest.webmanifest`, `sw.js`, `offline`, `version.json`, icônes/images)
  sont exclues du matcher — sans quoi un visiteur anonyme serait redirigé
  vers `/auth/login`.
- Aucune variable d'env supplémentaire pour cette phase (les icônes sont
  dérivées de `public/images/marketing/logo.png`).

Test local : `pnpm dev` sur `http://localhost:3000` (contexte sécurisé) →
DevTools > Application > Manifest / Service Workers ; mode hors-ligne = le
voile s'affiche et la navigation retombe sur `/offline`. En production, le
service worker exige HTTPS.


---

## Base de données

### Connexion
```
postgresql+asyncpg://adminlprds:lprds@localhost:5432/lprds_database
```

### Tables existantes
- `establishments` — établissements (crèches, garderies, maternelle)
  (porte `active_theme` : le thème saisonnier, NULL = apparence habituelle)
- `users` — tous les utilisateurs (tous rôles confondus)
- `permissions` — catalogue RBAC (seedé par migration, lecture seule)
- `roles` / `role_permissions` / `user_roles` — RBAC par établissement (`roles.baseline_kind` = clé des rôles socles)
- `departments` / `sections` / `groups` — hiérarchie interne (dept → section → groupe)
- `children` — fiches enfants (matricule unique)
- `guardians` — parents/tuteurs d'un enfant (fiches de contact)
- `authorized_persons` — personnes autorisées à récupérer un enfant
- `parent_children` — association compte parent ↔ enfants (M2M)
- `attendance_events` — journal append-only des scans QR (présence)
- `department_attendance_settings` / `attendance_settings` — horaires + fuseau
- `staff_attendance_schedules` — horaires personnalisés par membre du personnel (surcharge l'horaire général)
- `attendance_exemptions` — dispenses de pointage SUR UNE PÉRIODE (personnel, enfant, ou section entière)
- `announcements` / `announcement_reads` — diffusions admin → parents + accusés de lecture
- `announcement_signatures` — attestations de lecture signées par les parents
- `conversations` / `messages` — messagerie privée admin ↔ parent (1 conv/parent)
- `attachments` — pièces jointes (messages OU diffusions, jamais les deux)
- `department_report_types` — types de rapport activés par département
- `reports` — rapports de vie de l'enfant (workflow brouillon → validé)
- `report_reads` — accusés de lecture d'un parent sur un rapport
- `report_attachments` — photos/vidéos jointes à un rapport

### Rôles utilisateurs (`UserRole` enum)
| Rôle | Description | Peut créer |
|---|---|---|
| `superadmin` | Gestion complète du SaaS | `superadmin`, `admin` |
| `admin` | Gestion d'un établissement | `staff`, `parent` (dans SON établissement uniquement) |
| `staff` | Éducatrices, secrétaires, etc. | — |
| `parent` | Parents d'enfants | — |

L'enum PostgreSQL `userrole` stocke les **valeurs en minuscules** (`superadmin`),
pas les noms de membres. C'est le rôle de `values_callable` sur le modèle `User` :
la base, l'API, le frontend et les futures policies RLS parlent le même langage.
Ne pas retirer ce paramètre.

### Commandes Alembic
```bash
# Nouvelle migration après modification d'un modèle
alembic revision --autogenerate -m "description"

# Appliquer
alembic upgrade head

# Revenir en arrière
alembic downgrade -1
```

**Alembic est la seule autorité sur le schéma.** Il n'y a volontairement plus de
`Base.metadata.create_all` dans le lifespan : deux sources de vérité finiraient
par diverger. Après un `git pull` ou un changement de modèle → `alembic upgrade head`.

> ⚠️ L'autogenerate **ne détecte pas** les changements de *valeurs* d'un enum
> PostgreSQL (seulement l'ajout de colonnes/types). Ces migrations doivent être
> écrites à la main — cf. `d1c025df8c1a` qui bascule `userrole` en minuscules.

---

## Authentification

### Flux complet
1. `POST /api/v1/auth/login` → retourne `access_token` (15min) + `refresh_token` (30j)
2. Redirection vers `ROLE_HOME[user.role]`
3. `GET /api/v1/auth/me` → profil utilisateur (header `Authorization: Bearer <token>`)
4. Refresh auto via intercepteur Axios sur erreur 401

> **Plus de changement de mot de passe imposé au premier login** (décision
> produit, colonne `must_change_pwd` supprimée — migration `1455017b2af8`). Un
> compte créé avec un mot de passe temporaire s'en sert tel quel ; les emails
> de bienvenue invitent à le changer depuis les paramètres, sans l'exiger.
>
> La fonctionnalité n'avait de toute façon jamais tenu en entier : l'API REST
> ne l'imposait pas, la page de login ne redirigeait pas, mais le handshake
> WebSocket de la messagerie refusait les comptes concernés — un compte neuf
> n'avait donc pas de temps réel, sans la moindre explication.

### Endpoints auth disponibles
```
POST   /api/v1/auth/login
POST   /api/v1/auth/refresh            # Rotation : l'ancien refresh est révoqué
POST   /api/v1/auth/logout             # Révoque access + refresh (blacklist Redis)
GET    /api/v1/auth/me
POST   /api/v1/auth/users              # Créer un utilisateur (admin+ requis)
POST   /api/v1/auth/password-reset     # Demande reset (public)
POST   /api/v1/auth/password-reset/confirm
POST   /api/v1/auth/password-change    # Changement mdp (connecté)
```

### ⚠️ Les liens des emails — `app/core/links.py`, et nulle part ailleurs

Six modules fabriquaient leur URL à la main (`f"{settings.frontend_url}/..."`),
et l'un d'eux s'est trompé : l'email « rapport disponible » pointait vers
`/parent/reports` au lieu de `/dashboard/parent/reports`. C'est **l'email le
plus envoyé de la plateforme** — un par parent à chaque rapport validé.

Le défaut a vécu longtemps parce qu'il était **masqué** : tant que le middleware
redirigeait toute URL inconnue vers l'écran de connexion, le parent atterrissait
sur le login, se connectait, et arrivait sur son espace — agaçant, mais
fonctionnel en apparence. Le jour où ce middleware a cessé de rediriger une URL
inconnue (cf. § « Protection des routes (frontend) »), le lien s'est mis à
afficher une 404. **Corriger un défaut en a révélé un autre, plus ancien** — et
c'est ainsi que l'établissement l'a signalé.

Les cinq chemins sont nommés une fois dans `app/core/links.py`, et
`tests/e2e/test_email_links.py` compare chacun à l'arborescence RÉELLE du
frontend (`frontend/src/app/[locale]/…/page.tsx`), pas à une liste recopiée —
une liste recopiée serait exactement le miroir qui diverge sans qu'on le voie.
Le test se saute proprement si le frontend est absent (backend déployé seul).

⚠️ **Aucun préfixe de langue dans ces liens**, volontairement. Avec
`localePrefix: 'as-needed'` le français n'en porte pas, et un destinataire dont
le compte est en anglais est redirigé vers `/en/...` par le middleware, qui lit
sa langue dans le cookie de session. Préfixer ici obligerait à connaître la
langue à l'envoi ET à refaire la résolution côté backend.

### Envoi d'emails — deux comportements volontairement différents

`send_*_email()` lève `EmailDeliveryError` si le SMTP échoue. Les appelants la
traitent **différemment**, et ce n'est pas une incohérence :

| Chemin | Échec SMTP | Pourquoi |
|---|---|---|
| `POST /auth/users`, `POST /parents`, `POST /parents/{id}/reset-password` | **503**, transaction annulée | Le mot de passe n'existe que dans cet email : sans lui le compte/reset serait inutilisable. Mieux vaut aucun compte qu'un compte inaccessible. |
| `POST /auth/password-reset` | **204** (identique au cas nominal), échec journalisé | Un 503 sur email connu contre un 204 sur email inconnu permettrait d'**énumérer les comptes**. La réponse doit être invariante. |

L'envoi passe par `_send()` (`auth/email.py`), point unique qui : court-circuite
si `MAIL_SUPPRESS_SEND` (dev/test), sinon appelle le mailer et convertit toute
erreur SMTP en `EmailDeliveryError`.

> ⚠️ `MAIL_USERNAME` / `MAIL_PASSWORD` doivent contenir de **vraies** identifiants
> Mailtrap. Tant qu'ils valent `<mailtrap>` (placeholders), les chemins ci-dessus
> renverront 503 (sauf si `MAIL_SUPPRESS_SEND=true`). La création d'admin via
> `/establishments` n'est pas concernée (elle n'envoie pas d'email).

### ⚠️ Ce que Yahoo exige d'un email, et que notre code ne donnait pas

Signalé par un établissement : les adresses **yahoo** ne recevaient **jamais**
rien, quand Gmail recevait tout. Deux défauts, tous deux dans notre code, tous
deux invisibles côté expéditeur — le DMARC du domaine est en `p=quarantine`,
donc un message écarté par Yahoo disparaît **sans rebond** : le parent ne
reçoit rien, et l'établissement n'a aucune trace de l'échec.

1. **Le `Message-ID` ne portait pas notre domaine.** `fastapi-mail` le fabrique
   avec `make_msgid()` **sans argument**, donc avec le nom d'hôte de la
   machine : en conteneur, l'identifiant Docker (`<…@3f2a1b9c4d5e>`, pas même
   un FQDN), et sur un poste de développement `<…@…ip6.arpa>`. Un Message-ID
   étranger à l'expéditeur est l'une des signatures que Yahoo retient contre un
   message ; Gmail la tolère.
   ⚠️ **Il ne peut pas se poser par `headers=`** : la bibliothèque écrit
   toujours le sien, et le message partirait avec **DEUX** `Message-ID` — pire
   que le défaut corrigé. On remplace donc le fabricant à la source
   (`functools.partial(make_msgid, domain=…)`), au point unique de transport.
   Un test vérifie que la bibliothèque expose toujours ce symbole : un
   correctif qui s'éteint en silence à la prochaine montée de version ne
   protège rien.
2. **Tous nos emails partaient en HTML SEUL**, sans partie `text/plain`. C'est
   un critère de filtrage constant chez Yahoo. La version texte est
   **DÉRIVÉE** du HTML (`_text_from_html`), jamais écrite à la main : dix
   templates texte à tenir en deux langues divergeraient du HTML au premier
   changement de formulation, et une version texte qui ne dit pas la même chose
   est pire que pas de version texte. Les liens sont conservés en clair — un
   bouton « Lire la diffusion » n'est rien en texte sans son URL.
   ⚠️ `subtype=plain` + `alternative_body=html` n'est pas une inversion : dans
   un `multipart/alternative`, c'est la **dernière** partie qui est préférée
   par le client, et la bibliothèque attache `body` d'abord. Annoncer le HTML
   en `body` le reléguerait en premier, et tout le monde lirait du texte brut.

Les quatre points de construction de message passent désormais par la fabrique
unique `_html_message()` — les ajouter un par un, c'était quatre occasions de
n'en faire que trois.

⚠️ **Le reste du problème est HORS DÉPÔT**, et rien dans le dépôt ne le
rappellera : le domaine publie bien un SPF (`-all`), un DKIM (sélecteur `dkim`)
et un DMARC, mais
- `MAIL_SERVER` de la production doit être **dans** le SPF — avec `-all`, un
  relais absent de l'enregistrement est un refus franc chez Yahoo ;
- le DMARC n'a **aucun `rua=`** : personne ne peut voir ce que Yahoo fait de
  nos messages ;
- réputation d'IP, rDNS et HELO du serveur d'envoi ne se corrigent que là-bas.

Le diagnostic décisif reste la réponse SMTP, dans les journaux du backend :
`docker compose logs backend | grep -iE "yahoo|smtp|EmailDeliveryError"`.

### Révocation de tokens (Redis)

Chaque JWT porte un `jti` unique. `POST /auth/logout` et la rotation du refresh
inscrivent ce `jti` dans une blacklist Redis (`revoked_jti:<jti>`), avec un TTL
aligné sur l'`exp` du token.

**Fail-closed** : si Redis est injoignable, les requêtes authentifiées renvoient
**503** et non 401 — sans Redis on ne peut pas prouver qu'un token n'a pas été
révoqué, et refuser vaut mieux qu'accepter un token révoqué. Redis est donc une
dépendance dure du chemin d'authentification.

### Anti brute-force sur `/auth/login` (Redis)

`app/core/rate_limit.py` — compteur `INCR` + `EXPIRE` (fenêtre fixe), clé
`login_attempts:<ip>:<email>`, **avant** toute vérification de mot de passe
(sinon le coût bcrypt lui-même reste exploitable comme oracle de charge).
Configurable via `LOGIN_RATE_LIMIT_MAX_ATTEMPTS` (défaut 5) et
`LOGIN_RATE_LIMIT_WINDOW_SECONDS` (défaut 300) — `app/core/config.py`.

- Compté par **(IP, email)**, pas par IP seule : un attaquant ne peut pas
  bloquer les comptes des autres utilisateurs juste en les nommant depuis la
  même IP (chaque email a son propre quota), et une même IP peut légitimement
  servir plusieurs comptes (foyer, établissement) sans se gêner mutuellement.
- **Remis à zéro uniquement sur connexion réussie** — un utilisateur qui tape
  la bonne combinaison du premier coup n'est jamais ralenti ; seules les
  tentatives échouées consomment le quota.
- Quota dépassé → **429**, `detail` inclut le TTL restant en secondes
  (`Retry-After` implicite dans le message, pas encore un header HTTP dédié).
- Pas de dépendance externe (slowapi, etc.) — Redis est déjà une dépendance
  dure du module (révocation de tokens ci-dessus), pas besoin d'un second
  système.

### Anti-abus sur `/auth/password-reset` (Redis) — DEUX compteurs

C'est le seul endpoint de la plateforme capable d'envoyer un email à une
adresse **arbitraire sans aucune authentification**. Il était sans borne.

```
pwreset_email:<email>   3 demandes / heure    (password_reset_rate_limit_per_email)
pwreset_ip:<ip>        10 demandes / heure    (password_reset_rate_limit_per_ip)
```

**Il faut les deux, et chacun couvre l'angle mort de l'autre** : la borne par
email empêche d'inonder UNE boîte, celle par IP empêche d'arroser mille
adresses différentes — qu'un compteur par email ne rencontre jamais, puisque
chaque adresse repart de zéro.

⚠️ **Les deux sont décomptés AVANT la lecture en base.** Les poser après, ou ne
les appliquer qu'à un utilisateur trouvé, ferait du 429 un **signal
d'existence de compte** : 204 sur une adresse inconnue, 429 sur une adresse
connue, et l'énumération que ce endpoint ferme précisément en répondant
toujours 204 serait rouverte par sa propre protection. Sous test, et prouvé par
sabotage : déplacées dans le `if user`, le contrôle sur l'adresse inconnue
tombe.

⚠️ **Jamais remis à zéro « sur succès »**, contrairement à `/auth/login` : ici
le succès EST l'envoi de l'email, c'est-à-dire exactement ce qu'on borne.

### Temporisation sur la relance d'invitation

`invitation_resend_cooldown_seconds` (60 s), par compte visé. Ce n'est pas un
quota d'abus — le geste exige `parents:write` / `staff:write` — mais une
protection contre le **DOUBLE CLIC** : la seconde relance régénère un mot de
passe, donc **périme l'email de la première**, que le destinataire est
peut-être en train de lire. Deux invitations dont la plus ancienne ne marche
plus est le pire résultat possible pour un dépannage.

⚠️ **La borne est LEVÉE si l'envoi échoue** (`rate_limit.reset`) : rien n'a été
délivré, le mot de passe est annulé par le rollback, et laisser le verrou posé
interdirait de réessayer dès que le SMTP est revenu — soit exactement au moment
où l'admin a besoin que ça marche. Les deux comportements sont sous test, et
prouvés par sabotage dans les deux sens.

⚠️ `check_and_increment` accepte un `message_key` parce que toutes les bornes ne
protègent pas de la même chose : « trop de tentatives » décrit une attaque par
force brute, pas une relance déclenchée deux fois d'affilée. Le mécanisme est le
même, la phrase ne doit pas l'être.

### Protection des routes (backend)
```python
# Route publique — aucune dépendance
@router.post("/login")

# Route authentifiée (jeton valide, non révoqué, compte actif)
current_user: User = Depends(get_current_user)

# Route par rôle (implique get_current_user)
creator: User = Depends(require_roles(UserRole.ADMIN, UserRole.SUPERADMIN))

# Dépendance sur tout un router (cf. module establishments)
router = APIRouter(dependencies=[Depends(require_roles(UserRole.SUPERADMIN))])
```

> `get_active_user` a été **supprimé** avec `must_change_pwd` : il ne faisait
> plus que déléguer à `get_current_user`, qui vérifie déjà `is_active`. Deux
> noms pour la même garde invitaient à croire qu'ils différaient.

### ⚠️ `middleware.ts` est devenu `proxy.ts` (Next 16)

Le fichier ET l'export ont changé de nom : `export function middleware` est
`export function proxy`. L'ancien nom reste accepté par Next 16 mais est
déprécié et disparaîtra ; la logique, elle, est identique — mêmes
`NextRequest`/`NextResponse`, même `config.matcher`.

⚠️ **Un changement n'est pas cosmétique : le proxy s'exécute par défaut sur le
runtime Node**, là où le middleware tournait sur l'Edge. Rien ici n'en dépendait
(lecture de cookies et d'en-têtes, réécritures d'URL), mais toute addition
future peut désormais s'appuyer sur Node — en se souvenant que ce fichier
s'exécute à CHAQUE requête.

⚠️ **Deux gardes de lint LISENT ce fichier par son chemin** et devaient suivre :
`check-private-routes.mjs` (qui y cherche `PRIVATE_PREFIX` et les listes
publiques) et `check-public-assets.mjs` (qui y cherche le matcher). Les laisser
en arrière aurait coûté exactement ce qu'elles protègent — la première ne voit
plus les routes privées posées hors `/dashboard`, la seconde ne voit plus un
asset servi à travers la détection de langue.

⚠️ **« Le build passe » ne prouve rien ici.** Si Next n'avait pas pris le
fichier, rien n'aurait échoué : l'espace connecté serait simplement devenu
PUBLIC. Vérifié sur un serveur réel, quatre comportements : un anonyme sur
`/dashboard/admin` finit sur `/auth/login` (et `/en/auth/login` en anglais), un
visiteur hispanophone est envoyé sur `/en`, `/nos-sections` mène à
`/en/our-sections`, et une URL inconnue rend bien une **404** au lieu de
rediriger vers la connexion. Le build affiche désormais `ƒ Proxy (Middleware)`
et l'avertissement de dépréciation a disparu.

### Protection des routes (frontend)
Le `proxy.ts` (ex-`middleware.ts`) lit le cookie `lprds-auth` (Zustand persist) et redirige les
non-authentifiés vers `/auth/login` — **mais seulement depuis l'espace privé**,
qu'il NOMME (`PRIVATE_PREFIX = '/dashboard'`).

⚠️ La garde raisonnait d'abord par la négative : « tout ce qui n'est pas listé
comme public exige une session ». Juste pour les routes qui existent, faux pour
toutes les autres — une URL inconnue n'étant dans aucune liste,
`/une-page-inconnue` renvoyait un visiteur anonyme vers l'écran de connexion au
lieu d'une 404. Un moteur y voyait une redirection et non une page disparue, un
visiteur suivant un vieux lien se croyait déconnecté, et rien ne distinguait
« cette adresse n'existe pas » de « cette page est protégée ».

Nommer le privé remet le défaut du bon côté, mais déplace le risque : une route
privée posée **ailleurs** que sous `/dashboard` serait servie à n'importe qui,
sans la moindre erreur. D'où `scripts/check-private-routes.mjs`, dans
`pnpm lint` : chaque route du disque doit être soit sous le préfixe privé, soit
déclarée dans `PUBLIC_ROUTES` / `MARKETING_ROUTES`.

La règle « authentifié sur une page publique → son tableau de bord » continue,
elle, de tester l'appartenance aux listes : une URL inconnue ne doit pas
davantage rediriger un utilisateur connecté — elle n'existe pour personne.

### Redirection par rôle après login
```typescript
// src/types/auth.ts
export const ROLE_HOME: Record<UserRole, string> = {
  superadmin: '/dashboard/super',
  admin:      '/dashboard/admin',
  staff:      '/dashboard/staff',
  parent:     '/dashboard/parent',
}
```

---

## Module Établissements

Espace superadmin — version simplifiée : **pas** de gestion d'abonnement SaaS ni
de features avancées. Les établissements sont gérés **exclusivement par les
superadmins** (dépendance `require_roles(SUPERADMIN)` posée sur tout le router).

### Endpoints
```
POST   /api/v1/establishments                        # Établissement + son 1er admin
GET    /api/v1/establishments                        # ?search= &include_inactive= &skip= &limit=
GET    /api/v1/establishments/{id}                   # Détail + admins actifs
PATCH  /api/v1/establishments/{id}                   # Modification partielle
DELETE /api/v1/establishments/{id}                   # Désactivation (SOFT delete)
GET    /api/v1/establishments/{id}/admins            # Lister les admins actifs
POST   /api/v1/establishments/{id}/admins            # Ajouter un admin (max 3)
PATCH  /api/v1/establishments/{id}/admins/{user_id}  # Surnom d'un admin existant
DELETE /api/v1/establishments/{id}/admins/{user_id}  # Retirer un admin
```

### Champs d'un établissement
| Champ | Contrainte |
|---|---|
| `code` | **unique**, indexé, 2–10 caractères alphanumériques, normalisé en MAJUSCULES |
| `name` | requis, 200 max |
| `address` | requis, 500 max |
| `email` | requis, validé `EmailStr` |
| `phone` | requis, 20 max |
| `is_active` | soft delete |

### ⚠️ Le SURNOM est le nom affiché — partout, pour tout le monde

L'établissement nomme les gens par leur surnom (« Tata Victoire », « Papa
Anaïs ») ; l'état civil n'est que le repli. Signalé par l'utilisateur, et trois
défauts se cumulaient — aucun ne cassait quoi que ce soit, chacun affichait
simplement le mauvais nom :

1. **`UserResponse` ne portait pas `nickname`.** `GET /auth/me` ne le renvoyait
   donc jamais : aucun écran ne POUVAIT nommer l'utilisateur connecté
   autrement que par son état civil — ni l'en-tête, ni le profil, ni la liste
   des admins d'un établissement. Le champ existait en base depuis toujours.
2. **L'admin était le seul compte sans champ surnom.** `EstablishmentAdminCreate`
   l'exige désormais, comme `POST /parents` et `POST /staff`. Pour les comptes
   créés AVANT, `PATCH /establishments/{id}/admins/{user_id}` (superadmin) pose
   le surnom et rien d'autre : leur fiche ne se saisit qu'à la création, et un
   compte admin ne se recrée pas (quota de 3, le retrait désactive au lieu de
   supprimer).
3. **Les six templates d'email de bienvenue disent `{{ nickname }}` et personne
   ne le passait.** Jinja rend une variable absente par une chaîne VIDE : tous
   ces emails saluaient donc « Bienvenue sur LPRDS,  ! ». Un template ne casse
   pas sur une variable manquante, et l'email part quand même — rien ne pouvait
   le signaler.

La règle a **une source de chaque côté** : `display_name()`
(`app/core/people.py`) et `displayName()` (`lib/utils/display-name.ts`). Elle
vivait en une trentaine de copies à l'écran et cinq côté serveur, et elles ne
disaient pas toutes la même chose — six écrans l'avaient simplement oubliée
(journal de présence, filtres de galerie, attribution des rôles, liste des
admins, en-tête, profil), et deux copies accolaient le nom de famille au surnom
(« Tata Victoire Dupont »).

⚠️ **Ne s'applique PAS aux enfants** : leur fiche n'a pas de surnom et porte
`first_names` (au pluriel) — les deux cas sont impossibles à confondre à
l'appel, ce qui est précisément pourquoi le helper ne prend pas de `first_names`.

⚠️ **L'écran de profil garde l'état civil**, sous son libellé « Nom complet »,
et montre le surnom à côté : ce sont deux informations différentes, pas deux
façons d'écrire la même. Même raison dans la liste des admins du superadmin —
il gère des comptes, pas des personnes dans une crèche.

### Le code établissement

Champ **structurant** : il sert de préfixe aux matricules des membres (enfants,
staff) — ex. `LPRDS` → `LPRDS-2026-0001`. D'où sa normalisation stricte
(majuscules, alphanumérique, sans espace ni accent) : un code mal formé
produirait des matricules bancals. `"lprds"` est accepté et stocké `"LPRDS"`.

> La **génération des matricules** elle-même reste à implémenter dans les modules
> enfants / staff. Le code est la brique de base.

### Règles métier (invariants)
- **Max 3 admins actifs** par établissement (`MAX_ADMINS_PER_ESTABLISHMENT`).
  Vérifié via `ensure_admin_quota()`, appelé **aussi** depuis `POST /auth/users`
  (import local pour éviter un cycle) — sinon la règle serait contournable.
- **Le dernier admin ne peut pas être retiré** (409) : un établissement sans
  admin ne serait plus gérable.
- **Un admin est confiné à son établissement** : `POST /auth/users` force
  `establishment_id = creator.establishment_id` et ignore la valeur du payload.
  Seul un superadmin choisit librement l'établissement.
- **Retirer un admin** = désactiver son compte (`is_active=False`), jamais de
  suppression.
- **Le surnom de l'admin est requis à la création** et modifiable ensuite par
  `PATCH .../admins/{user_id}` — cf. la section ci-dessus.
- **Le mot de passe de l'admin est saisi par le superadmin** à la création.
  **Aucun email n'est envoyé sur ce chemin** : il
  contiendrait un mot de passe en clair. Le superadmin transmet les identifiants
  hors plateforme. (`welcome_admin.html` ne sert qu'à `POST /auth/users`.)
- **Le `code` est figé dès qu'un matricule enfant a été émis** (409). Les
  matricules embarquent le code en préfixe (`LPRDS-M87D1`) : le changer les
  désynchroniserait silencieusement de leur établissement.

---

## Module RBAC (rôles & permissions)

### ⚠️ Deux notions de « rôle » coexistent — ne pas les confondre

| | `User.role` (UserRole) | `Role` (RBAC) |
|---|---|---|
| Nature | Enum figé dans le code | Ligne en base, créée par l'admin |
| Portée | Type de compte | Droits fins dans un établissement |
| Valeurs | superadmin / admin / staff / parent | Directeur, Assistant de direction… (libres) |
| Qui l'attribue | Le créateur du compte | L'admin de l'établissement |

`UserRole` dit **ce qu'est** le compte, `Role` dit **ce que le staff a le droit de
faire**. Les deux sont vérifiés : `require_roles()` pour le premier,
`require_permission()` pour le second.

### Endpoints (réservés à l'admin de SON établissement)
```
GET    /api/v1/rbac/permissions                    # Catalogue (lecture seule)
POST   /api/v1/rbac/roles                          # Créer un rôle
GET    /api/v1/rbac/roles                          # ?include_inactive=
GET    /api/v1/rbac/roles/{id}
PATCH  /api/v1/rbac/roles/{id}                     # permissions=[] vide les droits
DELETE /api/v1/rbac/roles/{id}                     # Désactivation (soft)
GET    /api/v1/rbac/staff/{user_id}/roles          # Rôles + permissions effectives
POST   /api/v1/rbac/staff/{user_id}/roles/{role_id}    # Attribuer
DELETE /api/v1/rbac/staff/{user_id}/roles/{role_id}    # Révoquer
```

### Catalogue des permissions

Source de vérité : l'enum `PermissionCode` (`rbac/models.py`). La table
`permissions` en est le reflet, **seedée par migration**.

| Code | Effet |
|---|---|
| `children:read` | Consulter les fiches enfants |
| `children:write` | Créer et modifier les fiches enfants |
| `children:archive` | Activer / désactiver une fiche enfant |
| `parents:read` | Consulter les comptes parents |
| `parents:write` | Créer, modifier et réinitialiser les comptes parents |
| `staff:read` | Consulter les comptes du personnel |
| `staff:write` | Créer, modifier et réinitialiser les comptes du personnel |
| `organization:read` | Consulter départements, sections et groupes |
| `organization:write` | Gérer départements, sections et groupes |
| `attendance:scan` | Scanner les codes QR de présence |
| `attendance:read` | Consulter les présences et tableaux de bord |
| `attendance:qrcode` | Générer et imprimer les badges QR |
| `attendance:correct` | Rectifier un pointage (saisie manuelle, correction d'heure) + enquête d'absence |
| `attendance:write` | Configurer les paramètres de présence (horaires, exemptions, fuseau) |
| `reports:read` | Consulter les rapports |
| `reports:write` | Créer, modifier et soumettre des rapports |
| `reports:validate` | Valider ou rejeter les rapports soumis |
| `gallery:read` | Consulter la galerie de médias (photos/vidéos des rapports) |
| `menus:read` | Consulter le menu de la semaine et son historique |
| `menus:write` | Créer et modifier les menus de la semaine, consulter l'historique |
| `blog:write` | Rédiger, publier, modifier et supprimer les actualités du site vitrine (pas de `blog:read` — la lecture interne exige l'écriture) |
| `library:read` | Consulter le catalogue et le suivi des prêts |
| `library:write` | Créer, modifier et désactiver les livres |
| `library:lend` | Enregistrer prêts, retours et rappels |

> **Ajouter une permission** demande quatre gestes, dont deux de chaque côté —
> cf. § « Ajouter une permission — la marche à suivre » plus bas. `PERMISSION_LABELS`
> ne sert plus qu'au seed : l'API ne renvoie que le code, le libellé vit dans
> `messages/{locale}/rbac.json`.

### Règle d'autorisation — `require_permission` (ET) / `require_any_permission` (OU)
- **Admin** de l'établissement → autorisé d'office (tous les droits chez lui)
- **Staff** → `require_permission(*codes)` exige **toutes** les permissions
  listées (ET) ; `require_any_permission(*codes)` se satisfait d'**au moins
  une** (OU)

⚠️ **Les deux sont nécessaires, et le OU manquait.** Cinq gardes le
réimplémentaient à la main (`_can_see_reports`, `_vocabulary_access`,
`_read_types`, `_read_history`), chacune avec sa copie du test de rôle et sa
propre 403 — autant d'occasions de n'en corriger que quatre. Le ET reste
indispensable là où un seul geste écrit ET désactive (`POST /children/import`
exige `children:write` ET `children:archive`).

Le OU n'est pas une facilité : la barre latérale affiche un module dès UNE
permission détenue, donc une garde plus étroite donnerait « page visible,
données 403 ». `_vocabulary_access` reste écrit à la main — il a une branche
`parent`, que la primitive ne couvre pas.
- **Superadmin** → **refusé** (403). Il gère le SaaS et les établissements, pas
  les données des enfants — minimisation RGPD. C'est volontaire, pas un oubli.
- **Parent** → refusé (son portail dédié est hors RBAC)

### ⚠️ Les rôles SOCLES ont une clé, pas un nom

Deux rôles sont attribués **automatiquement** d'après `staff_type`, sans que
l'admin les coche : `educateur` → rapports de son groupe + consultation du
menu ; `bibliothecaire` → les trois permissions `library:*`. Ils restent de
vrais rôles RBAC, visibles et révocables depuis l'écran Rôles.

Ils étaient retrouvés **par leur NOM**. Or ce nom est un libellé que l'admin
peut éditer, et trois défauts en découlaient — tous mesurés, aucun visible :

1. **Renommé, le socle était recréé en double** à l'embauche suivante, et la
   rétrogradation d'un éducateur supprimait le lien du **mauvais** rôle : il
   conservait `reports:write`. C'est le défaut du seed qui s'identifiait par
   email, à l'identique.
2. **Un socle désactivé était silencieusement RÉACTIVÉ** : l'admin le retirait
   à toutes ses éducatrices, et la simple embauche de la suivante le rendait —
   à toutes. Une décision prise dans l'écran Rôles ne doit pas être défaite par
   une action sans rapport.
3. **Le socle attribué à la main puis le membre promu** violait
   `user_roles_pkey` : la promotion répondait **500**. Le socle étant un rôle
   ordinaire, l'admin peut parfaitement l'attribuer lui-même.

`roles.baseline_kind` (migration `a7e3c91f4d22`, index unique **partiel** par
établissement) porte désormais la clé, qu'aucune interface n'expose. Un libellé
est fait pour être lu et changé ; une clé, pour rester.

- **`ensure_baseline_role` ne réactive JAMAIS.** Le nouveau membre reçoit bien
  le rôle ; tant qu'il est désactivé, celui-ci ne confère rien, et le jour où
  l'admin le réactive tout le monde en bénéficie — ce qu'il aura demandé.
- **`_link_baseline` est idempotent** (`ON CONFLICT DO NOTHING`).
- **Le libellé suit la langue de la requête** (`rbac.baseline.*`) : un
  établissement qui s'installe en anglais ne lit pas « (socle) ». Si le nom est
  déjà pris par un rôle créé à la main, on retombe sur la clé plutôt que de
  faire échouer l'embauche sur une collision de libellé.
- **Une seule table `BASELINE_BY_STAFF_TYPE`** : le troisième poste qui
  recevra un socle ne touchera que cette ligne. Les deux sortes étaient
  traitées par deux blocs jumeaux, donc deux occasions de n'en corriger qu'un.

### ⚠️ Ajouter une permission — la marche à suivre

1. l'ajouter à `PermissionCode` **et** à `PERMISSION_LABELS` (`rbac/models.py`) ;
2. écrire une migration qui l'insère dans `permissions` — sans elle, toute
   tentative de l'attribuer renvoie une 500 explicite ;
3. l'ajouter à `PERMISSION_CODES` **et** à `PERMISSION_GROUPS`
   (`frontend/src/types/rbac.ts`) — sans le groupe, elle n'apparaît que dans le
   repli « Autres » de l'éditeur de rôles ;
4. poser son libellé dans `messages/{fr,en}/rbac.json`.

⚠️ Si elle **restreint** un geste couvert jusque-là par une permission plus
large, la migration doit **l'attribuer aux rôles qui portaient l'ancienne** :
redécouper retire sinon des capacités en production, en silence, et personne ne
le découvre avant qu'un utilisateur ne se heurte à un bouton disparu.

`tests/e2e/test_rbac.py` compare les quatre points aux sources RÉELLES (enum,
table servie par l'API, fichier du frontend, catalogues de traduction) : en
oublier un fait échouer la suite, pas la production.

### Granularité bibliothèque — un geste = une permission
Le module Bibliothèque applique le principe fin (pas de garde groupée) :
`GET /books`, `/books/{id}`, `/lendings` → `library:read` ;
`POST /books`, `PATCH/DELETE /books/{id}` → `library:write` ;
`POST /lendings`, `/lendings/{id}/return`, `/lendings/{id}/confirm`,
`/lendings/{id}/decline`, `/reminders/run` → `library:lend` — confirmer la
remise d'une demande, c'est enregistrer un prêt.
Le rôle socle « Bibliothécaire » porte les 3 (accès complet inchangé) ; un
rôle partiel (ex. lecture seule) n'ouvre que son geste. Les paramètres
(`GET/PUT /library/settings`) restent **admin uniquement** (décision testée).
Portails hors RBAC : `/mine/*` (parent), `/educator/books` (staff).

### Portails hors RBAC (pas de permission, rôle + scope)
Certains endpoints ne passent jamais par `require_permission`, par décision :
- **Messagerie** : `get_admin` / `get_parent` uniquement (staff exclu partout).
- **Socle staff** (`require_roles(STAFF)` seul, scopé au groupe mené) :
  `GET /children/my-group`, `/attendance/daily/my-group`,
  `/gallery/my-uploads`, `/library/educator/books`.
- **Portails parent** : `/parents/me/children` (+ `/me/children/{id}` et ses
  documents), `/attendance/mine/*`, `/reports/mine/*`, `/gallery/mine`,
  `/library/mine/*` (`get_parent`) — dont `POST`/`DELETE /library/mine/lendings`,
  par lesquels un parent réserve un livre et retire sa demande.
- **Notifications push** : self-service (`get_current_user`, ses propres
  abonnements uniquement) — aucune permission `notifications:*` n'est
  nécessaire ; `GET /vapid-public-key` est public (clé publique uniquement).
- **Blog public** : `/public/blog/*` sans authentification (vitrine).
- **Thèmes saisonniers** : `GET /theming/current` est ouvert à tout compte
  authentifié (une décoration ne se cache pas derrière une permission), et
  `GET /public/theming/{code}` est **sans authentification** — seconde route
  publique du projet après le blog. L'ÉCRITURE, elle, est `require_roles(ADMIN)`
  et n'est déléguable par aucune permission.

⚠️ **L'annuaire n'est PAS un portail hors RBAC** : `/directory/*` est gardé par
`require_any_permission` sur les permissions dont le geste a réellement besoin
de choisir quelqu'un (cf. § Module Annuaire). Il réduit ce qui est EXPOSÉ, pas
qui y a droit.

### Route legacy — `POST /auth/users`
Route historique de création d'utilisateurs (`require_roles(SUPERADMIN,
ADMIN)`), sans granularité `staff:write` / `parents:write`. Créer le
personnel via `POST /staff` et les parents via `POST /parents` (permissions
fines). Conservée pour compatibilité, pas pour l'usage courant.

### Gating côté frontend (masquage, jamais une sécurité)

Le backend reste la seule autorité (un staff en deep-link sur une page
interdite reçoit 403). Le frontend masque pour éviter les impasses :

- **Codes centraux** : `PermissionCode` + `PERMISSION_GROUPS`
  (`types/rbac.ts`, miroir du backend) — jamais de littéral en dur dans le
  nouveau code ; le dialogue de création de rôle groupe les permissions par
  module (avec repli « Autres » pour tout code backend inconnu d'ici).
- **Navigation staff** : `STAFF_MODULE_ITEMS` (`components/dashboard/nav-items.ts`,
  `permissions: PermissionCode[]`, `requireAll?`) filtrée dans
  `useNavItems()` — même logique réutilisée sur `/dashboard/staff`
  (cartes modules, avec `requireAll` respecté partout).
- **Pattern de page** : `const canWrite = user?.role === 'admin' ||
  permissions.has('...:write')` (`useMyPermissions()` — l'admin reçoit tout
  le catalogue via `GET /rbac/me`, donc le test couvre les deux rôles).
  Appliqué aux boutons créer/modifier/désactiver des pages enfants, parents,
  personnel (dont l'onglet « Rôles RBAC », **admin uniquement**), organisation,
  bibliothèque (write/lend séparés, paramètres admin uniquement), menus
  (`menus:write` sur les cellules + boutons) et aux onglets présences
  (dashboard/journal/export → `attendance:read`, QR → `:qrcode`, réglages →
  `:write`, scanner → `:scan`, correction d'une ligne → `:correct`, onglet par
  défaut = premier permis).
- ⚠️ **Le `Set` de `useMyPermissions()` est typé `Set<PermissionCode>`**, et ce
  n'est pas de la cosmétique : en `Set<string>`,
  `permissions.has('children:wrtie')` **type-checke**, renvoie toujours `false`
  et masque le bouton POUR TOUJOURS. Rien ne l'attrapait — ni `tsc`, ni le
  lint, ni un test — pour une trentaine de littéraux répartis dans
  l'interface. Vérifié dans les deux sens : la même faute échoue désormais en
  `TS2345`. Un helper local qui élargit le type (`can = (code: string) => …`)
  rouvre le trou : l'annoter `PermissionCode`.
- **Pages `new`** (enfants/parents/personnel) : garde anti deep-link —
  message « Droits insuffisants » au lieu du formulaire.
- **Pages de MODULE** : `<ModuleGuard anyOf={[...]}>`
  (`components/dashboard/shared/page.tsx`), sémantique OU comme
  `require_any_permission` côté serveur.
  ⚠️ **Six pages n'en avaient aucune** — rôles, actualités, galerie,
  organisation, bibliothèque, menus, rapports — alors que les pages `new` en
  portaient une depuis toujours. Le proxy laisse délibérément tout compte
  `staff` entrer sous `/dashboard/admin/*` (il y réutilise les mêmes écrans) :
  un membre sans le droit voyait donc la page s'afficher et ses requêtes
  répondre 403, et l'écran annonçait « aucun rôle », « aucun article » — une
  absence de données là où il fallait lire un refus. Vu de l'établissement, ça
  ressemble à une panne de son compte.
  La garde **NOMME le droit manquant** (libellés de `rbac.permissions.*`), et
  c'est tout son intérêt : « droits insuffisants » n'apprend rien à qui doit le
  réparer, le libellé exact est ce que l'admin va chercher dans l'écran Rôles.
  `adminOnly` pour ce qu'aucune permission ne délègue (Rôles).
  ⚠️ Elle ne refuse **pas** pendant le chargement des permissions (asynchrone),
  sinon un refus clignoterait sur l'écran de quelqu'un qui a le droit.
  ⚠️ `errors.insufficientRights` existait **dans les deux catalogues sans être
  appelé par personne** : la traduction était là, le code l'ignorait. Un
  catalogue complet ne prouve rien tant que personne ne vérifie qu'il est lu.
- ⚠️ **Les SÉLECTEURS passent par l'annuaire**, jamais par le module voisin —
  cf. § « Module Annuaire ». Un filtre rempli depuis `/children` exige
  `children:read`, ce qu'un porteur de `attendance:read` n'a pas : la liste
  restait vide, sans un mot.
- ⚠️ **Onglet « Paramètres bibliothèque » : ADMIN SEUL**, comme
  `GET/PUT /library/settings`. L'entrée de navigation et l'onglet s'ouvraient à
  qui portait les trois permissions `library:*` — un bibliothécaire, donc — et
  le serveur répondait 403. Pire qu'une impasse : le formulaire affichait ses
  valeurs **par défaut** (3 jours, 14 jours), si bien qu'il lisait des réglages
  inventés et croyait les enregistrer.
- **Galerie staff** : `source` forcée à `report`, sélecteur masqué (la
  messagerie reste hors RBAC, 403 sinon).
- **Ne pas gater** : portails parent (`/mine/*`, hors RBAC), socle staff,
  messagerie (admin/parent par rôle), pages publiques.

---

## Module Organisation (départements, sections & groupes)

Hiérarchie stricte, propre à chaque établissement :

```
Department  1 ──< N  Section  1 ──< N  Group
                                        ├── educatrice (1 staff type=educateur, unique/section)
                                        └── enfants (N, même section, 1 groupe max)
```

**On ne peut pas sauter un niveau** : pas de section sans département (422 si
`department_id` manquant, 404 si le département n'existe pas), pas de groupe sans
section. Tout est géré par un **admin ou un staff porteur de `organization:write`**
(superadmin exclu, 403).

### Endpoints
```
POST/GET/PATCH/DELETE  /api/v1/departments[/{id}]      # DELETE = soft
POST/GET/PATCH/DELETE  /api/v1/sections[/{id}]         # ?department_id= ; DELETE = soft
POST/GET/PATCH/DELETE  /api/v1/groups[/{id}]           # ?section_id= ; DELETE = soft
POST   /api/v1/groups/{id}/children/{child_id}         # Assigner / déplacer un enfant
DELETE /api/v1/groups/{id}/children/{child_id}         # Retirer un enfant
```

Permissions : `organization:read` (GET) / `organization:write` (le reste).
Unicité des noms par parent : département unique/établissement, section
unique/département, groupe unique/section.

### Départements & sections
Juste un `name` (+ `description` optionnelle). La section porte en plus un
`department_id` obligatoire, validé dans l'établissement.

### Groupes — la partie complexe
- **Éducatrice obligatoire**, et **unique par section** : une éducatrice ne mène
  qu'un groupe actif par section (409 sinon), **mais peut en mener plusieurs dans
  des sections différentes**. Doit être un staff **actif** de type `educateur`
  (422 sinon).
- **Nom** optionnel : par défaut le **surnom de l'éducatrice** (repli sur
  `prénom nom`). Surchargeable.
- **Enfants** : assignables à la création (`child_ids`) ou via les endpoints
  dédiés. Un enfant ne peut être assigné qu'à un groupe **de sa propre section**
  (422 sinon).
- **Un enfant appartient à 0 ou 1 groupe** (`children.group_id`). L'assigner à un
  nouveau groupe le retire automatiquement de l'ancien → le « déplacement » se
  fait donc toujours dans la même section (la section de l'enfant est fixe).

### ⚠️ Unicité et soft-delete → index PARTIELS
Les contraintes d'unicité des groupes (nom, éducatrice) sont des **index uniques
partiels `WHERE is_active`** (`uq_group_name_active_per_section`,
`uq_group_educatrice_active_per_section`), pas des contraintes pleines. Sinon un
groupe désactivé bloquerait la réutilisation du nom (= surnom de l'éducatrice,
récurrent) ou la réassignation de l'éducatrice. Les checks applicatifs filtrent
donc aussi `is_active=True`. **Tout couple unicité + soft-delete doit suivre ce
patron** (index partiel + filtre applicatif cohérent).

---

## Module Enfants

### Endpoints
```
POST   /api/v1/children                 # Matricule généré côté serveur
GET    /api/v1/children                 # ?search= &department_id= &section_id=
                                        #  &include_inactive= &skip= &limit=
GET    /api/v1/children/{id}            # Fiche complète (dont médical)
PATCH  /api/v1/children/{id}            # Modification partielle
PATCH  /api/v1/children/{id}/status     # Activer / désactiver
```

**Il n'existe AUCUN endpoint DELETE** — c'est délibéré. Une fiche enfant ne se
supprime jamais, elle se désactive (`PATCH /status`). Données RGPD sensibles.

### Permissions requises
| Endpoint | Permission |
|---|---|
| `POST`, `PATCH /{id}` | `children:write` |
| `GET`, `GET /{id}` | `children:read` |
| `PATCH /{id}/status` | `children:archive` |

### Le matricule

Format : **`<CODE ÉTABLISSEMENT>-<5 caractères alphanumériques>`** — ex. `LPRDS-M87D1`.

- Généré **côté serveur**, jamais fourni par le client
- Alphabet `A-Z0-9`, tirage aléatoire (`secrets`), unicité vérifiée avec retry
  (10 tentatives) + contrainte `UNIQUE` en base comme garde-fou final
- 36⁵ ≈ 60 millions de combinaisons par établissement
- **Immuable** : jamais régénéré, y compris à la modification de la fiche
- Voir `children/matricule.py`

### Structure des informations
| Groupe | Champs |
|---|---|
| Base | `last_name`, `first_names`, `birth_date`, `birth_place` (facultatif), `admission_date`, `residence_address`, `department_id`, `section_id` |
| Comportement | `behavioral_notes`, `preferences` |
| Médical | `medical_notes`, `dietary_restrictions`, `medications`, `doctor_name`, `doctor_phone` |
| Tuteurs (1-N) | `guardians[]` : `last_name`, `first_names`, `phone`, `email` (optionnel) |
| Personnes autorisées (0-N) | `authorized_persons[]` : `last_name`, `first_names`, `phone` |

### Règles métier (invariants)
- **Le lieu de naissance est FACULTATIF**, et la colonne est nullable. Les
  fiches déjà saisies n'en portent pas : une colonne NOT NULL aurait exigé une
  valeur inventée pour chacune, qu'on ne saurait plus distinguer d'une vraie
  saisie. Il n'est d'ailleurs pas toujours connu à l'inscription (état civil en
  cours, enfant né à l'étranger), et un champ obligatoire qu'on ne peut pas
  remplir fait saisir n'importe quoi. Vidé à l'écran = `null`, jamais `""`.
  ⚠️ **Il a dû entrer dans le FORMAT D'ÉCHANGE** (`lieu_naissance`, après
  `date_naissance`) : une colonne ajoutée au modèle mais oubliée de
  `IMPORT_COLUMNS` s'efface en silence au premier aller-retour — l'export rend
  une cellule vide, et le réimport écrase la vraie valeur. Les lignes étant
  lues par NOM de colonne, un fichier antérieur reste importable ; il laisse
  simplement le champ vide. Sous test, et prouvé par sabotage des deux côtés
  (non lu à l'import / non écrit à l'export).
- **Tuteur non obligatoire** : une fiche peut être créée/importée sans tuteur
  (`guardians=[]` accepté — règle assouplie sur demande : les lignes d'import
  sans tuteur créent la fiche au lieu d'être rejetées)
- **Dates cohérentes** : naissance non future, admission ≥ naissance — vérifié
  aussi au PATCH partiel (en recroisant avec les valeurs déjà en base)
- **Département / section doivent appartenir au même établissement** (404 sinon).
  ⚠️ `department_id` et `section_id` de l'enfant restent **indépendants** l'un de
  l'autre (on ne vérifie pas encore que la section appartient au département de
  l'enfant, contrairement à la hiérarchie du module Organisation) — à durcir si
  le métier l'exige.
- **Groupe** : un enfant a 0 ou 1 groupe (`group_id`), assigné/déplacé via les
  endpoints `/groups/{id}/children/{child_id}` du module Organisation, jamais via
  `/children`. L'enfant et le groupe doivent partager la même section.
- **Isolation multi-établissement** : toutes les requêtes sont bornées à
  `current_user.establishment_id`. Une fiche d'un autre établissement renvoie
  **404, jamais 403** — on ne révèle pas son existence.
- **`guardians` / `authorized_persons` au PATCH** : `None` = inchangé, une liste
  fournie **REMPLACE** l'ensemble existant (pas de fusion).
- **Parents/tuteurs = fiches de contact**, sans compte de connexion — mais on
  peut désormais en OUVRIR un depuis la fiche, et le rattachement est mémorisé
  dans `guardians.user_id` (cf. § « Inviter un tuteur » au module Parents).
- ⚠️ **Le `PATCH` des tuteurs REMPLACE la liste, donc détruit et recrée les
  lignes** — et emportait avec elles ce rattachement. Il est désormais REPORTÉ
  par l'email d'un tuteur à son remplaçant. Trouvé à l'écran, pas par
  relecture : le tuteur portait « Compte ouvert », puis corriger un numéro de
  téléphone le faisait repasser à « Ouvrir un compte », et l'écran proposait
  d'ouvrir un SECOND compte à quelqu'un qui en avait déjà un. Rien ne cassait —
  le compte existait toujours, la fiche avait seulement oublié qu'elle le
  connaissait. Conséquence assumée : CHANGER l'email rompt le lien, et c'est
  juste — l'ancien compte reste celui de l'ancienne adresse.

### Photo de profil — une règle d'accès qui n'existe nulle part ailleurs

Quatre colonnes directes sur `children` (`photo_filename`, `photo_content_type`,
`photo_size_bytes`, `photo_storage_key`, migration `ea688d161f50`) — relation
strictement 1–1, même patron que l'image à la une d'un article. Demandée par un
établissement : reconnaître un enfant d'un coup d'œil dans les listes, les
présences et le trombinoscope, au lieu de lire un nom.

```
PUT    /api/v1/children/{id}/photo          # multipart — remplace la précédente
GET    /api/v1/children/{id}/photo?thumb=   # authentifié, jamais en statique
DELETE /api/v1/children/{id}/photo          # idempotent
```

⚠️ **Ces trois routes n'utilisent PAS `require_permission`**, parce que le
droit ne dépend pas que d'une permission RBAC. Peuvent déposer la photo :
l'**admin**, un **parent** de l'enfant depuis son compte, l'**éducatrice** qui
mène son groupe, et tout **staff porteur de `children:write`**. C'est plus
large que la seule permission (un parent n'en a aucune) sans être plus étroit
qu'elle. La règle vit dans `_child_for_photo`, au même endroit pour les trois
routes.

#### ⚠️ Le porteur de `children:write` en était EXCLU — corrigé le 30/10/2026

Signalé par un établissement : une **assistante de direction**, à qui les
fiches enfants avaient été confiées, voyait « Ajouter une photo » et récoltait
un 403. Ne menant aucun groupe, elle n'aurait JAMAIS pu en déposer une.

L'exclusion était motivée ainsi : « un staff porteur du droit mais étranger au
groupe n'a rien à faire sur la photo d'un enfant qu'il n'encadre pas ». Elle
ne tient pas, et **l'argument qui la défait était déjà écrit deux paragraphes
plus bas, pour la LECTURE** : avec `children:write`, cette assistante modifie
déjà le nom de l'enfant, sa date de naissance, son adresse ET ses notes
médicales (l'onglet Médical est gardé par la même permission). Protéger la
photo pendant que le dossier médical reste ouvert ne protège personne — ça
rend seulement inutilisable une permission dont le libellé dit « créer et
modifier les fiches enfants », la photo étant une donnée de la fiche.

⚠️ **L'écran et le serveur ne disaient pas la même chose** : la fiche affiche
le bouton dès `children:write`, et son commentaire annonce même qu'il « évite
l'impasse d'un bouton voué à un 403 ». C'est le défaut « bouton visible qui
échoue » que le projet s'interdit ailleurs (carte des médias d'un rapport,
onglet des paramètres de bibliothèque) — il était ici, à l'envers : c'est la
GARDE qui avait tort, pas l'écran.

⚠️ **Pourquoi le test ne l'a pas vu** : il n'exerçait que l'éducatrice hors de
son groupe, qui ne porte aucune permission sur les enfants, et concluait « le
lien à l'enfant fait foi, pas la permission ». Vrai pour les cas qu'il
montait, faux pour celui-ci. Le monde de test porte désormais une assistante
de direction sans groupe ; prouvé par sabotage — la branche retirée, le 403
signalé reparaît à l'identique.

⚠️ **La LECTURE est plus large que l'écriture**, et ce n'est pas un oubli : un
staff qui a déjà `children:read` voit le nom, la date de naissance et les notes
médicales. Lui cacher la photo n'ajouterait aucune protection, et rendrait le
trombinoscope inutilisable pour quiconque ne mène pas tous les groupes d'une
section. Le superadmin reste exclu, comme partout.

- **`has_photo` est un BOOLÉEN, pas une URL** : l'image passe par un endpoint
  authentifié. Exposer une URL donnerait l'illusion d'un lien utilisable tel
  quel ; et sans ce drapeau, chaque case d'une liste lancerait une requête
  vouée à une 404.
- **Images seulement** (`images_only=True`) : le dossier d'inscription accepte
  le PDF, pas l'avatar — rien ne saurait le dessiner dans un rond.
- La vignette (`?thumb=true`) est ce que demandent les listes : l'original est
  une photo de téléphone.
- **La CARTE d'une liste porte la photo en 64 px** (`ChildAvatar size="lg"`),
  la LIGNE d'un tableau en 32 px. Demandé par l'établissement, et c'est la
  raison d'être de la photo : une carte sert à reconnaître un enfant d'un coup
  d'œil, ce que 40 px ne permettent pas. La vignette servie faisant 480 px de
  côté long, elle reste nette jusqu'à 3× de densité — aucun octet de plus à
  télécharger. Vérifié à 1440 px et à 375 px : le nom se replie à côté du rond
  sans déborder, y compris sur un nom composé de trente-six caractères.

### Trombinoscope — une grille de photos par SECTION, imprimable

`/dashboard/admin/children/trombinoscope` — par section seulement pour
l'instant, sur décision explicite. La section vit **dans l'URL** : une feuille
imprimée se rejoue, se partage et se met en favori.

La mise en page du tableau de bord porte des `print:hidden` (barre latérale,
en-tête, image de fond) : à l'impression, seul le contenu compte.
`break-inside-avoid` sur chaque case, sans quoi une photo se coupe en deux au
saut de page.

⚠️ Un `Select` dont les options arrivent en ASYNCHRONE affiche l'identifiant
brut tant que le libellé n'est pas rendu explicitement — vu à l'écran, pas au
type-check : le sélecteur annonçait « 77f4347a-7258-41de-… » au lieu de
« Petite Section ».

### Import one-shot depuis l'export legacy (`backend/scripts/import_children.py`)

Script CLI de migration unique (jamais d'endpoint API pour ça — pas de surface
d'attaque permanente). Chaque ligne passe par `create_child` (+ `set_child_status`
si `inactive`) : matricules générés par `children/matricule.py`, validations
Pydantic natives, rattachement département/section vérifié. **Dry-run par défaut**,
`--apply` pour écrire ; rapport CSV systématique (`legacy_id → OK + matricule /
REJETÉE + motif / avertissements`) + `--resume-from-report` (les doublons se
créent quand même par décision produit : la reprise évite le double import).

Mapping legacy (72 lignes testées : 71 OK, 1 rejetée sur dates incohérentes) :
`first_name/last_name`, dates ISO, `address` (vide → mention par défaut +
avertissement), `status` active/inactive, `section` (slug → `--section-map` puis
repli nom exact, inconnu → NULL + avertissement ; `department_id` dérivé de la
section), `emergency_contacts_detailed` (JSON : `parent`/`guardian` → `guardians[]`
dédupliqués par téléphone puis fusion même-nom-tél-différent avec avertissement ;
autres + `is_pickup_authorized` → `authorized_persons[]` ; autres non autorisés
ignorés car aucun champ ne les porte), `medical_info_detailed` + `medical_info` +
`special_needs` → champs médicaux, `dietary_restrictions`/`behavioral_notes`/
`preferences` homonymes (`"[]"` = vide), `usual_name` → préfixé à
`behavioral_notes` si non inclus dans `first_names`. Emails invalides → `None` +
avertissement (jamais de rejet) ; téléphone > 20 car. → 1er segment avant `/` +
avertissement, sinon rejet.

**Colonnes ignorées** (`IGNORED_COLUMNS` dans le script) : `id`/`created_at`/
`updated_at` (régénérés), `code_qr_id` (QR legacy — nos QR d'attendance dérivent
des IDs internes, jamais du matricule), `group_id`/`assigned_educator_id` (IDs
legacy — assignation aux groupes après coup via `/groups/...`), `photo_url`
(aucun fichier), `administrative_documents`/`dietary_restrictions`/
`medical_history`/`allergies`/`special_needs` plats (vides dans l'export),
`emergency_contacts` plat (vide — seul le JSON est lu).

Garde-fous : vérification `to_regclass` du schéma effectif avant toute écriture
(sans elle, un `DB_SCHEMA` sans migrations ferait retomber les écritures sur
`public` — piège vécu en test) ; CSV **jamais versionné** (`**/children_rows*.csv`
au `.gitignore`, données RGPD).

Runbook VPS : backup `pg_dump` → `scp` + `docker cp` du CSV → `docker compose exec
backend python scripts/import_children.py --csv /tmp/... --establishment-code
LPRDS` (dry-run d'abord, `--apply` ensuite) → récupérer le rapport (`docker cp`)
→ supprimer les CSV (conteneur + VPS). Détail complet dans le docstring du script.

---

## Module Parents

Un compte parent **est un `User` (role=parent)**, pas un modèle à part. Il porte
le champ `nickname` (surnom d'identification, ex. « Papa Anaïs »). Ce module
n'ajoute qu'une table d'association `parent_children`.

### ⚠️ Deux notions distinctes — `guardians` vs compte parent

| | `guardians` | Compte parent (`User` role=parent) |
|---|---|---|
| Nature | Fiche de contact sur la fiche enfant | Compte connectable |
| Créé | À la création de l'enfant | Via `POST /parents` |
| Portée | 1 enfant | N enfants (via `parent_children`) |
| Login | Non | Oui |

Les deux **coexistent** et ne sont pas synchronisés : un guardian déclaré sur une
fiche n'a pas forcément de compte, et un compte parent ne crée pas de guardian.
`guardians.user_id` (nullable) est le point de jonction, désormais ÉCRIT par
`POST /parents/from-guardian` — cf. § « Inviter un tuteur » ci-dessous.

### Endpoints
```
POST   /api/v1/parents                       # Crée le compte + envoie les identifiants
POST   /api/v1/parents/from-guardian         # Ouvre un compte à un TUTEUR d'une fiche
                                             #   enfant {guardian_id, nickname, password}
GET    /api/v1/parents/me/children/{child_id}            # PARENT — la fiche COMPLÈTE, lecture seule
GET    /api/v1/parents/me/children/{id}/documents/{did}  # PARENT — une pièce du dossier
GET    /api/v1/parents                       # ?search= &include_inactive= &skip= &limit=
GET    /api/v1/parents/{id}                  # Détail + enfants assignés
PATCH  /api/v1/parents/{id}                  # Modifie tout (email inclus)
POST   /api/v1/parents/{id}/reset-password   # Reset administré (voir ci-dessous)
```

Pas d'endpoint DELETE : un compte se désactive via `PATCH {is_active:false}`.

### Permissions requises
| Endpoint | Permission |
|---|---|
| `POST`, `POST /from-guardian`, `PATCH`, `reset-password` | `parents:write` |
| `GET`, `GET /{id}` | `parents:read` |

L'admin de l'établissement a tout d'office ; le superadmin est **exclu** (403),
comme pour les enfants.

### Création
Champs saisis par le créateur : `first_name`, `last_name`, `nickname`, `phone`,
`email`, `password` (temporaire), `child_ids` (≥ 1). Le parent reçoit
**automatiquement** un email de bienvenue avec ses identifiants
(`welcome_parent.html`). Il s'en sert tel quel : plus aucun changement n'est
imposé au premier login (cf. § Authentification), l'email l'y invite seulement.
Les enfants assignés **doivent appartenir au même établissement** (404 sinon).

### Inviter un tuteur — le compte se crée DEPUIS la fiche enfant

Demandé par l'établissement. Les parents sont saisis à l'inscription de
l'enfant, en fiches de contact (`guardians`) ; leur ouvrir un compte obligeait
ensuite à rouvrir l'écran des parents et à **retaper les mêmes informations** —
nom, prénoms, téléphone, email. Deux saisies de la même personne, donc deux
occasions de ne pas écrire la même chose, et en pratique un geste que personne
ne faisait : des parents restaient sans accès alors que leur fiche était
complète.

`POST /parents/from-guardian` `{guardian_id, nickname, password}`, `parents:write`.

⚠️ **Le tuteur est la SOURCE : rien de son état civil n'est redemandé.** Ne
restent que les deux choses qu'une fiche de contact ne porte pas — le
**surnom**, qui est le nom affiché partout sur la plateforme, et le **mot de
passe** temporaire, saisi par l'admin comme sur tous les autres chemins de
création (un mot de passe généré par la plateforme ne traverse jamais une
réponse HTTP, donc personne ne pourrait le faire copier).

⚠️ **Gardé par `parents:write`, pas par `children:write`** : le geste crée un
compte de CONNEXION. Un porteur de `children:write` seul saisit bien le tuteur
mais ne lui ouvre pas un accès à la plateforme — et l'écran applique la même
règle, sans quoi on retomberait sur le « bouton visible qui échoue » que le
projet s'interdit ailleurs.

#### ⚠️ Le second enfant d'une famille n'est pas un conflit

C'est le cas le plus courant d'une crèche : les mêmes parents reviennent, donc
l'email est déjà celui d'un compte. Un 409 « email déjà utilisé » serait exact
et **inutilisable** — l'admin n'aurait plus qu'à aller rattacher l'enfant à la
main sur un autre écran, sans que rien ne le lui dise.

Le compte existant est donc **RATTACHÉ** au nouvel enfant, et la réponse porte
`created: false` :
- **aucun email, aucun changement de mot de passe** — le compte fonctionne
  déjà, lui en renvoyer un périmerait celui que le parent utilise ;
- **le surnom n'est pas réécrit** : « Papa Bruno » ne doit pas renommer
  quelqu'un que l'établissement appelle déjà « Papa Awa » ;
- **l'écran le DIT** au lieu de proposer des accès à transmettre, puisque le
  mot de passe saisi n'a servi à rien.

⚠️ **La casse de l'email ne décide de rien** : « Papa@ex.fr » sur la fiche et
« papa@ex.fr » sur le compte sont la même boîte. En comparant strictement, la
branche « rattacher » serait manquée et la création buterait ensuite sur
l'unicité de l'email — un 409 pour le cas qui devait précisément en être
dispensé.

Sont en revanche de vrais conflits (409) : un email de **personnel** (on ne
détourne pas un compte), un compte d'un **autre établissement**, et un compte
**désactivé** — une désactivation est une décision, elle ne se défait pas par
un geste sans rapport.

#### Le rattachement est mémorisé, et `has_account` en découle

Sans la trace en base, rien ne distingue un tuteur déjà invité d'un tuteur qui
ne l'a jamais été, et on lui refabriquerait un compte. `GuardianResponse`
expose donc `has_account` — ⚠️ **un booléen, et pas `user_id`** : l'écran n'a
qu'une question (proposer l'invitation, ou dire que le compte existe déjà), et
un identifiant interne de plus dans une réponse est une donnée que personne ne
sait utiliser.

⚠️ **`Guardian.user` est passée en `lazy="raise_on_sql"`.** Elle était en
`selectin` et n'était lue par PERSONNE : chaque lecture d'une fiche enfant
émettait un SELECT de plus par tuteur pour hydrater un compte que rien
n'affiche. `has_account` se lit sur la colonne déjà chargée. Et `raise_on_sql`
plutôt que `select` : mieux vaut une erreur qui NOMME la relation qu'un
chargement paresseux interdit en async, qui part en 500 (cf. § Performance).

#### Les deux écrans, et pourquoi il en faut deux

- **L'assistant de création** (étape « Parents / tuteurs ») : une case à cocher
  par tuteur, qui déplie surnom et mot de passe. Les invitations partent
  **APRÈS** la création de l'enfant — un compte parent se rattache à un enfant
  qui existe déjà, le serveur refusant d'ailleurs un parent sans enfant.
- **La fiche d'un enfant** (onglet Tuteurs) : un bouton par tuteur enregistré.
  ⚠️ C'est le plus important des deux, et c'est celui qu'on oublie : tous les
  enfants DÉJÀ inscrits passent par là. Le projet s'est fait prendre quatre
  fois par la même asymétrie (cf. § « Les pages de DÉTAIL n'acceptaient qu'un
  fichier à la fois »).

⚠️ **Les tuteurs créés sont retrouvés par leur EMAIL, jamais par leur
position** : la relation `guardians` n'a aucun tri déclaré, donc rien ne
garantit que le serveur les rende dans l'ordre de saisie — vérifié à l'écran,
où l'ordre a effectivement changé après un enregistrement. Un rapprochement par
index ouvrirait un compte au nom d'un tuteur avec l'email d'un autre, et
personne ne le verrait.

⚠️ **Les champs sont nommés un par un dans le payload de l'enfant, jamais
`{...g}`** : l'objet du formulaire porte désormais le mot de passe du compte à
ouvrir, et un spread l'aurait envoyé au module Enfants — donc dans les journaux
d'accès d'un endpoint qui n'a rien à en faire.

⚠️ **Un échec d'invitation n'arrête pas les suivantes, et il est DIT.** La
fiche de l'enfant est déjà enregistrée : la perdre parce qu'un email a été
refusé serait hors de proportion. C'est le raisonnement inverse de
`_create_parent_account`, où un échec SMTP annule le compte — là, le mot de
passe n'existe QUE dans cet email.

⚠️ **Les accès s'affichent en FILE**, un message à la fois, et la navigation
vers la fiche attend le dernier : on peut inviter les deux parents d'un coup,
et ces mots de passe ne se réaffichent jamais. Même piège côté fiche — le
dialogue d'invitation ne se referme qu'une fois le message lu, sinon l'appelant
le démonte et le mot de passe part avec lui (défaut introduit puis corrigé en
cours de route).

`tests/e2e/test_guardian_invitation.py` — 14 contrôles, huit sabotages prouvés
(casse de l'email, garde du déjà-invité, `is_active`, rattachement remplacé par
un 409, lien jamais posé, permission `children:write`, report du lien retiré,
report inconditionnel). Vérifié en vrai navigateur, en français et en anglais,
à 1024 px et à 375 px : les trois validations conditionnelles s'affichent sous
leur propre champ, le message d'accès salue par le SURNOM, le badge « Compte
ouvert » apparaît, et un second clic sur un email déjà connu ne crée pas de
doublon (deux comptes à l'arrivée, pas trois).

### Transmettre les accès autrement que par email — le message à copier

Demandé par l'établissement, et la raison est la même que celle qui a mené au
chantier Yahoo : **l'email est un canal qui échoue**, et un compte dont les
identifiants n'arrivent jamais est un compte inutilisable. L'admin doit pouvoir
envoyer les accès par le canal qu'il a sous la main.

`CredentialsDialog` (`components/dashboard/shared/credentials-dialog.tsx`)
affiche un message prêt à coller — lien de connexion, email, mot de passe — avec
un bouton « Copier ». Il s'ouvre après **quatre** gestes : création d'un parent,
création d'un membre du personnel, réinitialisation administrée, relance
d'invitation.

⚠️ **Le mot de passe vient de l'ÉCRAN, jamais d'une réponse d'API.** Sur trois
de ces quatre chemins c'est l'admin qui l'a saisi : il est déjà dans l'état du
formulaire. La règle « aucun mot de passe dans une réponse HTTP » reste donc
entière — c'est elle qui protège les journaux d'accès, le cache de requêtes et
tout ce qui relit une réponse.

⚠️ **La relance d'invitation est le quatrième, et il ne pouvait pas marcher
ainsi** : le mot de passe qu'elle GÉNÈRE n'existe que dans l'email parti, et
personne ne peut le relire (bcrypt). `POST /{parents,staff}/{id}/resend-invitation`
accepte donc un corps **facultatif** `{password}` (`StrongPassword`, validé
comme partout) : fourni, c'est lui qui vaut et l'écran peut le faire copier ;
absent, le comportement d'origine est strictement inchangé — généré, jamais
retourné, et l'écran ne propose aucune copie puisqu'il n'a rien à copier.

⚠️ **Rien n'est persisté** : ni `localStorage`, ni cache de requête. Le message
vit dans l'état du composant et disparaît à sa fermeture. Sur les écrans de
création, la navigation vers la fiche est pour cette raison **repoussée à la
fermeture du dialogue** — partir aussitôt le démonterait, et ce mot de passe ne
se réaffiche jamais.

⚠️ **Le texte est affiché dans un champ sélectionnable EN PLUS du bouton**, et
la copie a deux recours. Mesuré à l'écran : dans une vue intégrée,
`navigator.clipboard` est **refusé** (`clipboard-write: denied`) alors même que
le contexte est sécurisé. On retombe alors sur la sélection du texte puis
`document.execCommand('copy')`, qui n'exige aucune permission dans un geste
d'utilisateur ; si les deux échouent, le texte reste sélectionné et le message
le dit. Un bouton de copie qui échoue en silence serait pire que pas de bouton.

Le lien porte le **préfixe de langue** de l'interface (`/en/auth/login` en
anglais) : un destinataire envoyé sur un écran dans la mauvaise langue est
exactement ce que tout le chantier i18n cherche à éviter. Le nom de la
plateforme vient de `lib/brand.ts`, source unique (cf. § PWA).

⚠️ **Le message salue par le SURNOM**, pas par l'état civil. Les **six** points
d'appel passaient `first_name`, si bien qu'un parent que tout l'établissement
nomme « Papa Anaïs » lisait « Bonjour Anaïs » dans le seul message qui lui soit
ADRESSÉ — signalé par l'établissement. Septième foyer du même oubli, et la
source unique existait depuis le chantier du surnom : `displayName()`
(`lib/utils/display-name.ts`). La prop est désormais documentée au composant,
faute de quoi le prochain appelant repassera l'état civil sans que rien ne le
signale — un nom s'affiche, il est juste le mauvais.

⚠️ **La dernière ligne invite à activer les NOTIFICATIONS**, et non plus à
changer son mot de passe. Plus aucun changement n'est imposé au premier login
(cf. § Authentification), donc cette phrase ne demandait plus rien ; le push,
lui, exige un abonnement **par appareil** que personne ne pense à accorder —
c'est le trou que la notification par email a dû combler côté diffusions et
conversations. Autant le demander dans le message que le destinataire lit
forcément.

⚠️ **La boîte de texte s'ajuste à son CONTENU.** Un `rows` fixe est un pari sur
le nombre de lignes RENDUES, et ce nombre dépend du nom de la plateforme, de la
longueur du lien et du repli de chaque ligne : mesuré à l'écran, 239 px de texte
dans 200 px de boîte — la **dernière ligne était coupée**, c'est-à-dire
précisément celle qui demande quelque chose au destinataire. Trois détails, tous
invisibles au type-check :
- l'ajustement vit dans la **ref de rappel**, jamais dans un effet de montage :
  `DialogContent` monte son contenu dans un SECOND commit, donc l'effet du
  parent passe quand la ref est encore nulle, et ses dépendances ne rebougeant
  plus, il ne repasse jamais (première version écrite ainsi — l'attribut `style`
  restait absent) ;
- `scrollHeight` ignore la **bordure**, que `height` inclut en `border-box` :
  239 px posés laissaient 237 px utiles, soit deux pixels rognés ;
- **on ne remesure PAS** après coup. Un auditeur de redimensionnement a été
  essayé, puis retiré : sa mesure tombait sur une disposition que le navigateur
  n'avait pas encore recalculée et ramenait la boîte à sa hauteur de repli
  (202 px pour 239 px de texte) — donc pire que rien, et différer d'une image
  n'y changeait rien. Une fenêtre redimensionnée pendant que le dialogue est
  ouvert laisse simplement la boîte défiler.
Vérifié dans un vrai navigateur à 1280 px et à 375 px : rien de coupé, aucun
débordement horizontal.

### Relance d'invitation — et pourquoi « le même mot de passe » est impossible

Demandé par un établissement : des parents ne retrouvent pas l'email reçu à la
création, ou affirment ne l'avoir jamais eu.

⚠️ **Le mot de passe d'origine ne peut PAS être renvoyé.** Seule son empreinte
bcrypt est conservée — propriété voulue : si la plateforme pouvait le relire,
une fuite de base livrerait tous les comptes parents en clair. Et le point
décisif : même si on décidait de stocker désormais les mots de passe de façon
déchiffrable, cela n'aiderait AUCUN des comptes déjà créés.

`POST /parents/{id}/resend-invitation` et `POST /staff/{id}/resend-invitation`
(`parents:write` / `staff:write`) régénèrent donc un mot de passe et renvoient
**l'email de bienvenue**, pas celui de réinitialisation : du point de vue du
destinataire, c'est bien l'invitation qu'il n'avait pas — même adresse, même
message, un mot de passe qui marche.

- **Le geste vit dans `auth/service.py::resend_invitation`**, pas dans chaque
  module : parents et personnel partagent le flux, donc deux copies seraient
  deux occasions de corriger la politique d'échec à moitié. Chaque module garde
  sa résolution scopée (404 inter-établissement) avant d'appeler.
- **Un échec SMTP annule la régénération** (503 + rollback), comme à la
  création. L'ordre inverse mettrait DEHORS quelqu'un qui avait peut-être encore
  accès, sans aucun moyen de le prévenir. Prouvé par sabotage : en avalant
  l'exception, le test tombe.
- **Aucun mot de passe dans la réponse HTTP** — il ne doit exister que dans
  l'email, pas traverser les journaux d'accès ni le reverse proxy. ⚠️ C'est
  pourquoi un mot de passe **fourni** par l'admin (corps facultatif
  `{password}`) est le seul chemin possible vers le message d'accès à copier :
  cf. § « Transmettre les accès autrement que par email ».
- **Une temporisation de 60 s par compte visé** empêche le double clic de
  périmer l'email qu'on vient d'envoyer — cf. § « Temporisation sur la relance
  d'invitation ». Levée si l'envoi échoue.
- ⚠️ **L'écran avertit quand `last_login_at` est renseigné** : un compte déjà
  utilisé a probablement son propre mot de passe, qu'une relance lui retire.
  Refuser serait faux (perdre son mot de passe après s'être connecté est banal),
  mais proposer le même bouton sans rien dire ferait d'un dépannage une mise
  dehors. Le texte du dialogue dépend donc de ce champ.

#### ⚠️ Le générateur produisait 15,4 % de mots de passe NON CONFORMES

`generate_temp_password()` existait déjà (utilisé par `POST /auth/users`) et
tirait chaque caractère dans l'alphabet entier. Mesuré sur 20 000 tirages :
**15,4 % sans aucun chiffre**, 0,1 % sans majuscule — alors que
`validate_password_strength` exige un de chaque. Un compte sur six recevait donc
un mot de passe que la plateforme aurait refusé s'il avait voulu le CHOISIR. La
connexion marchait (le login ne revalide pas la politique), donc rien ne le
signalait. La majuscule et le chiffre sont maintenant garantis par construction,
puis mélangés (Fisher-Yates avec `secrets`) pour ne pas figer leur position.
Le paramètre `length`, déclaré et documenté, était en outre totalement ignoré.

⚠️ **Le contrôle se fait en VOLUME, jamais sur un tirage unique.** La première
version du test se contentait du mot de passe parti dans l'email : prouvé par
sabotage, en retirant la garantie du chiffre il passait quand même, les dix
caractères libres en contenant un dans ~84 % des cas. Un test qui réussit cinq
fois sur six sur du code cassé ne prouve rien —
`tests/e2e/test_resend_invitation.py` tire donc 500 mots de passe, et les trois
sabotages (chiffre, majuscule, caractères ambigus) sont désormais attrapés.

L'alphabet exclut `O/0` et `l/I/1` : ce mot de passe est RECOPIÉ À LA MAIN
depuis un email, souvent sur un téléphone.

### Reset de mot de passe — « administré », spécifique aux parents
`POST /parents/{id}/reset-password` avec `{new_password}` :
- l'admin/staff **saisit** le nouveau mot de passe
- il est envoyé au parent par email (`parent_password_reset.html`)
- le parent s'en sert tel quel — aucune redéfinition n'est imposée, à la
  différence du flux `/auth/password-reset` qui, lui, fait saisir le nouveau
  mot de passe derrière un lien.

> C'est distinct du reset self-service `/auth/password-reset` (lien de reset) :
> ici c'est l'établissement qui pilote et communique le mot de passe.

### Invariants
- **Isolation** : toutes les requêtes bornées à `current_user.establishment_id`.
  Un parent d'un autre établissement → **404** (jamais 403).
- **`child_ids` au PATCH** : `None` = inchangé, une liste **REMPLACE** l'assignation.
- **Email unique** sur toute la table `users` (409 sinon).
- **Envoi d'email obligatoire** : si le SMTP échoue à la création ou au reset, la
  transaction est annulée (**503**) — un compte/reset dont les identifiants ne sont
  pas délivrés serait inutilisable. (Cf. `MAIL_SUPPRESS_SEND` pour dev/test.)

### Le portail parent — la fiche de son enfant et ses présences

Demandé par l'utilisateur. Un parent ne voyait de son enfant qu'un nom et un
matricule, dans les sélecteurs des autres écrans ; pour savoir si son enfant
était bien arrivé le matin, ou combien de fois il avait manqué, il fallait
écrire à l'établissement — qui ouvrait le même écran pour lui répondre.

```
GET /parents/me/children/{child_id}                      # la fiche complète
GET /parents/me/children/{child_id}/documents/{doc_id}   # une pièce du dossier
GET /attendance/mine/children?date=                      # le statut du JOUR
GET /attendance/mine/children/{child_id}/history         # absences, retards, dispenses
```

⚠️ **Le périmètre est un lien de FILIATION, pas un droit délégué.** Un parent
ne porte aucune permission `children:read` ni `attendance:*`, et n'en recevra
jamais : les quatre routes passent par `get_parent`, hors RBAC, comme
`/reports/mine/*` et `/gallery/mine`. L'appartenance se lit dans
`parent_children`, déjà chargée sur le compte (`assigned_children`,
`lazy="selectin"`) — aucune requête de plus.

⚠️ **Un enfant qui n'est pas le sien renvoie 404, JAMAIS 403**, et
l'établissement est reborné en plus du lien de filiation. Les deux gardes sont
redondantes, et c'est assumé : un 403 confirmerait que cette fiche existe, et
le second contrôle couvre le jour où la première requête changera de forme.

#### Le parent voit TOUT — décision explicite

Y compris le médical, **et les observations internes** (`behavioral_notes`,
`preferences`), qui sont pourtant les notes que l'équipe prend sur l'enfant.
La question a été posée et tranchée ainsi ; elle est donc **sous test**
(`test_le_parent_voit_la_fiche_entiere_de_son_enfant`), pour que la réduire un
jour fasse échouer quelque chose au lieu de passer inaperçu.

⚠️ C'est `ChildResponse`, **la même** que celle servie à l'établissement, pas
une « vue parent » réduite. Un second schéma serait un miroir libre de
diverger, et la divergence serait invisible — elle se verrait à la colonne que
quelqu'un aurait oublié de reporter.

#### LECTURE SEULE — et pourquoi aucun `PATCH` ne fait face

Un parent qui constate un écart le signale par la **messagerie**, qui existe
déjà et laisse une trace de qui a demandé quoi ; un chemin d'écriture ouvert
sur des notes médicales n'en laisserait aucune. L'écran ne montre d'ailleurs
pas des champs désactivés mais une présentation en lecture : un formulaire
grisé invite à chercher comment le dégriser.

#### Les présences DÉLÈGUENT, elles ne recalculent pas

`get_my_children_daily_status` appelle `get_children_daily_status` (filtrée par
`child_ids`) et `get_my_child_attendance_history` appelle
`get_child_attendance_history`, qui emprunte lui-même `_build_export_rows`.
Les règles en jeu sont trop subtiles pour être rejouées — journée LOCALE et
non minuit UTC, tolérance de retard, horaire du département, dispense
nominative **ou** de section, rabotage à aujourd'hui. Un portail qui les
rejouerait finirait par annoncer au parent autre chose que ce que
l'établissement lit sur son propre tableau de bord, et l'écart se découvrirait
dans une conversation avec une famille. Même raisonnement que
`app/core/links.py`.

Vérifié à l'écran, côte à côte sur le même enfant et la même période : 62 jours
attendus, 11 présences, 51 absences, 3 retards (1 h 25 cumulées), 2 dispenses
— les deux écrans, au chiffre près. Et le test exige les deux réponses
**rigoureusement identiques**, pas seulement cohérentes.

⚠️ **Une liste vide est un cas NORMAL**, pas une erreur : c'est le compte d'un
parent dont le seul enfant a été désactivé en cours d'année. Le court-circuit
sur `child_ids` vide évite un `IN ()`.

#### Côté écran

- `/dashboard/parent/children` (liste) et `/dashboard/parent/children/{id}`
  (six onglets : Infos, Présences, Comportement, Médical, Tuteurs, Documents).
  Les cartes de l'accueil parent mènent désormais là, et non plus à la liste
  des rapports.
- ⚠️ **`AttendanceHistory` est le MÊME composant** que celui de la fiche de
  l'établissement, avec un `variant` — il a d'ailleurs dû déménager de
  `app/…/admin/children/[id]/history-tab.tsx` vers
  `components/dashboard/children/`. Deux copies finiraient par diverger sur un
  libellé ou un arrondi, c'est-à-dire exactement ce que le serveur s'interdit
  juste au-dessus.
- ⚠️ **Pas d'export PDF côté parent** : `GET /attendance/export` est gardé par
  `attendance:read`. Afficher le bouton donnerait le « bouton visible qui
  échoue » que le projet s'interdit ailleurs. (Lui ouvrir un export reste à
  trancher — ce n'est pas un oubli.)
- ⚠️ **L'en-tête n'est PAS dans une carte.** `.dashboard-view h1` est **blanc**
  (`globals.css`), parce que le titre d'une page est posé SUR l'image hero :
  dans une carte crème, le nom de l'enfant sortait blanc sur crème — rapport
  de contraste **1,06**, illisible. Vu à l'écran ; ni `tsc`, ni le lint, ni le
  build ne voient une couleur.
- ⚠️ **Les sous-composants vivent au niveau du MODULE**, jamais dans le corps
  de la page : une fonction définie à l'intérieur change d'identité à chaque
  rendu, donc React démonte et remonte tout son sous-arbre — la carte du jour
  perdrait son état de requête et relancerait son appel au moindre rendu.
  Défaut introduit puis corrigé en cours de route, et rien ne l'aurait
  signalé : l'écran s'affiche correctement.
- ⚠️ **`myChildren` et non `children`** dans la navigation : un parent lit
  « Mes enfants ». Le libellé de l'établissement laisserait croire qu'il y
  voit tout le monde.

`tests/e2e/test_parent_child_portal.py` — 9 contrôles, quatre sabotages
prouvés (garde de filiation de la fiche retirée, filtre `child_ids` retiré,
garde de filiation de l'historique retirée, portail ouvert à l'admin).

---

## Module Personnel (staff)

Un compte staff **est un `User` (role=staff)**, porteur du `nickname` (surnom, ex.
« Tata Victoire ») et de deux colonnes propres au staff : `matricule` et
`staff_type`. Ce module ne définit **aucune table** — juste l'enum `StaffType`.

### ⚠️ `staff_type` est une métadonnée, PAS une permission

Le type de personnel est un **poste descriptif**, totalement indépendant de :
- `UserRole` — le compte reste `role=staff`
- le RBAC — les droits viennent des rôles/permissions attribués

**Choisir le type « administrateur » ne confère AUCUN droit d'administration.**
Pour donner des droits à un staff, l'admin lui attribue un rôle RBAC (`/rbac`).

Valeurs (`StaffType`) : `administrateur`, `educateur`, `prestataire`,
`directrice`, `redacteur`, `secretaire`, `restaurateur`, `bibliothecaire`.
Stockées en **texte**
(validées côté API), pas en enum PostgreSQL : ajouter un type = éditer l'enum,
sans migration.

> `community_manager` a été renommé `redacteur` (migration `e65737c171e1`,
> `UPDATE users SET staff_type='redacteur' WHERE staff_type='community_manager'`)
> à l'introduction du module Blog — rappel : ce renommage ne change **aucun
> droit** (`staff_type` reste purement descriptif), c'est `blog:write` (RBAC)
> qui gouverne qui peut rédiger/publier.

### Endpoints
```
POST   /api/v1/staff                      # Crée le compte (matricule) + envoie les identifiants
GET    /api/v1/staff                      # ?search= &staff_type= &include_inactive= &skip= &limit=
GET    /api/v1/staff/{id}                 # Détail
PATCH  /api/v1/staff/{id}                 # Modifie tout (email, type inclus)
POST   /api/v1/staff/{id}/reset-password  # Reset administré (cf. module Parents)
PATCH  /api/v1/staff/{id}/status          # Activer / désactiver
```

Pas d'endpoint DELETE : un compte se désactive via `PATCH /status`.

### Permissions requises
| Endpoint | Permission |
|---|---|
| `POST`, `PATCH`, `reset-password`, `status` | `staff:write` |
| `GET`, `GET /{id}` | `staff:read` |

Admin d'office ; superadmin **exclu** (403).

### Le matricule staff
Format : **`<CODE ÉTABLISSEMENT>-<3 caractères alphanumériques>`** — ex. `LPRDS-D2Y`.
Généré côté serveur, immuable, unique (colonne `users.matricule`, index unique).
36³ ≈ 46 656 combinaisons/établissement (bien moins que les 5 caractères des
enfants → 20 tentatives de retry). Cf. `staff/matricule.py`.

### Création / reset / statut
Mêmes règles que le module Parents : mot de passe temporaire saisi par le
créateur + email de bienvenue (`welcome_staff.html`) ; reset administré
(mot de passe fourni, envoyé, sans redéfinition imposée) ;
isolation en 404 ; envoi d'email obligatoire (503 + rollback sinon).

> ⚠️ Un staff créé via l'ancien `POST /auth/users` n'a **ni matricule ni
> staff_type**. Créer le personnel via `POST /staff` désormais.

---

## Module Présences (attendance)

Pointage par scan de QR code : arrivée, départ, cantine (staff uniquement),
avec accompagnateur pour les enfants. **Aucune UI de dashboard n'est fournie
ici** — le module expose les données agrégées (présence/retard/absence/cantine
du jour), à consommer par le frontend.

### Modèle : un journal, pas un état

`attendance_events` est **append-only** : chaque scan crée une ligne, jamais de
mise à jour. Présence, retard, absence et cantine du jour sont **calculés à la
volée** (`attendance/service.py`) à partir des événements du jour, jamais stockés.
Avantages : traçabilité complète (qui a scanné, quand), plusieurs scans par jour
sans rien écraser, aucune désynchronisation possible entre un état et son historique.

**Journée locale de bout en bout** : le bucket « jour » est la journée
[00:00, 24:00) **dans le fuseau configuré** de l'établissement (convertie en
UTC avec DST via `_local_day_bounds`), jamais minuit UTC — dashboards, journal,
export et `verify` partagent ce découpage. Les heures affichées (export,
dashboards) sont converties dans ce fuseau (`_to_local`) ; les réponses
dashboards/journal exposent `timezone` pour que le frontend affiche la même
heure que celle qui a décidé du retard.

**Anti-rebond au scan** : même personne + même geste dans les 60 dernières
secondes → **409** (double-clic ou badge présenté 2 fois) — un geste différent
reste accepté aussitôt.

Deux contraintes **CHECK** en base (pas seulement applicatives) :
- exactement une des deux FK (`child_id` / `staff_id`) est renseignée, cohérente
  avec `person_type`
- `event_type='meal'` impossible si `person_type != 'staff'` — **pas de cantine
  pour les enfants**, imposé au niveau SQL, pas seulement par l'API

### QR code — chiffré, avec image générée côté backend

Les QR sont imprimés sur des cartes/badges et **présentés physiquement** par le
parent ou le personnel au scan (arrivée comme départ). Le contenu doit donc être
**illisible pour un tiers** qui scannerait le badge avec une app quelconque :

- Le payload est un jeton **chiffré** (Fernet/`cryptography`, clé dérivée de
  `SECRET_KEY` — pas de nouvelle variable d'env), **pas seulement signé**. Un
  simple token signé (type `itsdangerous`) reste décodable en base64 par
  n'importe qui ; ici le contenu est réellement opaque.
- **Versionnage + rotation sans casse** : jetons préfixés `v1:` (anciens jetons
  sans préfixe toujours acceptés) ; `QR_KEY_PREVIOUS` (ancienne valeur de
  `SECRET_KEY`, cf. `.env.example`) garde les anciens badges lisibles pendant
  la réimpression — sans elle, toute rotation invalide tout d'un coup.
- Les endpoints QR renvoient `Cache-Control: private, max-age=3600` (tout jeton
  émis reste valide, inutile de régénérer l'image à chaque affichage).
- Le payload n'encode **jamais le matricule**, ni même en clair le type de
  personne — seulement `{type, id interne}` chiffré. Même en cas de faiblesse
  cryptographique hypothétique, le pire qui fuiterait est un UUID interne,
  inutilisable sans accès API authentifié.
- **Pas d'expiration** : le badge doit rester valide au long cours (Fernet le
  permet nativement, `ttl=None` au déchiffrement).
- Le backend génère aussi l'**image PNG** (`qrcode` + `Pillow`), renvoyée en
  data URI base64 (`qr_image`) — prête à imprimer, aucune génération requise
  côté frontend.
- ⚠️ **Rupture volontaire** : l'ancien format `"CHILD:<matricule>"` en clair
  (première version de ce module) n'est plus accepté par `/scan` — il n'y a
  jamais eu d'usage réel, aucune compatibilité à préserver.

`GET /attendance/qrcode/child/{id}` et `.../staff/{id}` renvoient
`{ matricule, qr_payload, qr_image }` — `matricule` reste utile à l'écran pour
l'admin authentifié (impression lisible sur le badge à côté du QR), mais n'est
**jamais** ce qui est encodé dans le QR lui-même.

### Endpoints
```
GET  /api/v1/attendance/qrcode/child/{id}         # Jeton chiffré + image PNG (attendance:write)
GET  /api/v1/attendance/qrcode/staff/{id}         # Jeton chiffré + image PNG (attendance:write)
POST /api/v1/attendance/scan/verify               # Valide un QR + état du jour, sans écrire (attendance:scan)
POST /api/v1/attendance/scan                      # Enregistre un scan (attendance:scan)
POST /api/v1/attendance/absent-notifications     # Enquête manuelle d'absence (attendance:write) — ?date= (défaut aujourd'hui, jamais future), ?department_id= &section_id= : email + message conversation aux COMPTES PARENTS assignés aux enfants absents (aucune arrivée), pour connaître le motif. Anti-doublon journalier par enfant (Redis 48 h) : un second clic ne touche que les nouveaux absents. `child_id` = relance individuelle (renvoi forcé, 404 hors établissement, 422 si non absent). Best-effort double canal (comme les rappels biblio). Réponse : total_absent, notified (email_sent/message_sent par parent), skipped_no_parent, already_notified
POST /api/v1/attendance/events/manual             # Saisie manuelle arrivée/départ (attendance:write)
PATCH /api/v1/attendance/events/{event_id}        # Rectifie l'heure d'une ligne (attendance:write)
GET  /api/v1/attendance/events                    # Journal (attendance:read)
GET  /api/v1/attendance/daily/children            # ?date= &department_id= &section_id=
GET  /api/v1/attendance/daily/staff                # ?date=
GET  /api/v1/attendance/children/{child_id}/history  # attendance:read — ?date_from= &date_to=
                                                  #  absences / retards / dispenses d'UN enfant
                                                  #  (onglet de sa fiche) : jours NOTABLES seulement,
                                                  #  compteurs sur la période entière, rabotée à
                                                  #  aujourd'hui. Même calcul que l'export.
GET  /api/v1/attendance/mine/children             # PARENT (hors RBAC) — ?date= : statut du jour de
                                                  #  SES enfants, même réponse que /daily/children
GET  /api/v1/attendance/mine/children/{child_id}/history  # PARENT — ?date_from= &date_to= :
                                                  #  RIGOUREUSEMENT la même réponse que la route
                                                  #  de l'établissement ci-dessus. 404 (jamais 403)
                                                  #  sur un enfant qui n'est pas le sien.
GET  /PUT /api/v1/attendance/settings/departments/{department_id}   # attendance:write
GET  /PUT /api/v1/attendance/settings/general                        # fuseau + horaires staff
GET  /POST /api/v1/attendance/settings/exemptions                    # ?scope=&include_revoked= — attendance:write
PATCH /DELETE /api/v1/attendance/settings/exemptions/{exemption_id}  # période/motif ; DELETE = annulation
GET  /PUT /DELETE /api/v1/attendance/settings/staff/{staff_id}       # horaire personnalisé staff
GET  /api/v1/attendance/export                      # ?format=&person_type=&date_from=&date_to=
                                                    #  &department_id=&section_id=&child_id=&staff_id=
```

Export agrégé PDF/Excel (statut par personne × jour, max 366 jours) :
`child_id` / `staff_id` (exclusifs, 422 sinon) restreignent à UNE personne
précise — 404 si hors établissement — et priment sur `person_type` /
département / section (le nom de fichier suit le périmètre effectif).
Heures affichées en heure locale établissement, extension `.xlsx` (l'enum API
reste `excel`), textes échappés pour le PDF, et **périmètre complet** : les
inactifs ayant scanné dans la période sont inclus (avec les mêmes filtres).

### Scan en deux temps — `verify` puis `scan`

Le flux de pointage gère **deux appels distincts**, pas un seul :
1. `POST /scan/verify` — **valide le QR sans rien écrire** (préfixé avant
   `/scan`, chemins différents sans ambiguïté de routage) : déchiffre le jeton,
   vérifie que la personne (enfant OU staff) est un membre **actif** de
   l'établissement courant (404 si inconnue ailleurs), et renvoie `person_type`,
   `matricule`, `display_name` + l'**état du jour** (`has_arrived` /
   `has_departed` / `has_meal` — `has_meal` toujours `false` pour un enfant).
2. `POST /scan` — n'enregistre l'événement qu'une fois la personne affichée et
   le type d'événement choisi côté UI.

L'état du jour sert à **suggérer le prochain geste** (indicateur clignotant sur
le bon bouton) :
- **Enfant** : `has_arrived && !has_departed → departure`, sinon `arrival`.
  Champs « accompagnateur » affichés uniquement après sélection d'un type.
- **Staff** : `!has_arrived → arrival` ; sinon `!has_meal → meal` ; sinon
  `!has_departed → departure` ; sinon `arrival`. Pas de champ accompagnateur.

Le backend, lui, **impose** la cohérence pendant le scan réel : il rejette
déjà 422 une cantine pour un enfant et un accompagnateur pour un staff. Le
`verify` n'ajoute aucune contrainte côté serveur — il ne fait qu'aider l'UI à
présenter le bon geste avant d'écrire. La vérification n'écrit **jamais**
d'événement (append-only préservé).

### Correction manuelle — édition directe de la ligne (décision produit)

Le journal reste append-only **pour les scans** (jamais d'UPDATE sur ce chemin),
mais une heure fausse ou un scan manquant se corrige **en touchant la ligne** —
décision explicite (alternative « nouvel event manuel avec flag » écartée) :

- `POST /events/manual` (`attendance:write`) : crée une arrivée/départ —
  cantine aussi pour le staff (seul l'enfant la refuse, 422) — avec
  `{person_type, child_id|staff_id, event_type, date, time}` —
  `date`+`time` interprétés dans le **fuseau de l'établissement**, heure future
  refusée (422, même repère local que la rectification). `scanned_by` =
  l'auteur de la correction. Mêmes gardes qu'au scan (personne active, pas de
  cantine enfant, pas d'accompagnateur staff).
- `PATCH /events/{event_id}` (`attendance:write`) : ne change que `scanned_at`
  (naïf = fuseau établissement, aware = normalisé, futur local = 422) —
  **type et personne inchangés**, la cohérence du journal est préservée.
  **Cohérence temporelle** : arrivée déplacée après le dernier départ du jour
  (ou départ avant la première arrivée) → 422. 404 inter-établissement.
- Pas de suppression de ligne : une heure ne s'efface pas, elle se rectifie.
- Le statut du jour étant calculé à la volée, la correction est **visible
  immédiatement** (dashboard, export, pré-remplissage des rapports quotidiens).
- Côté UI (`dashboard-tab.tsx`) : lignes cliquables (admin ou
  `attendance:write` uniquement — le dashboard reste lisible avec
  `attendance:read` seul), dialogue arrivée/départ pré-rempli (1re arrivée /
  dernier départ, même règle que le backend), PATCH si la ligne existe sinon
  création manuelle, vide = inchangé.

### La modale d'un statut porte le PÉRIMÈTRE, pas sa propre copie

Les six cartes du tableau de bord (présents, absents, en retard…) ouvrent la
liste des personnes de ce statut. Demandé par l'établissement : pouvoir y
filtrer par département et par section, et une modale plus grande.

⚠️ **Les sélecteurs de la modale pilotent le MÊME état que la barre de filtres
de l'onglet** (`ScopeSelects`, rendu aux deux endroits). Un jeu de filtres
propre à la modale serait une seconde source de vérité pour la même question :
les compteurs des cartes sont calculés sur le périmètre CHARGÉ, donc on lirait
« 28 absents » sur la carte au-dessus d'une liste de quatre. En partageant
l'état, restreindre depuis la modale restreint tout l'écran — carte, liste et
tableau disent la même chose, et on referme le dialogue sur le périmètre qu'on
vient de choisir.

⚠️ **Un changement de périmètre ne referme plus la modale.** Un seul effet
remettait à zéro la pagination ET fermait la modale sur `[date, département,
section, recherche]` : le premier clic sur un département l'aurait fait
disparaître, c'est-à-dire que la fonctionnalité demandée se serait annulée
elle-même. Seul le changement de JOUR la referme désormais — son contenu
parlerait d'une autre journée.

- **Enfants seulement** : le personnel n'est rattaché à aucun département (cf.
  § Paramètres), donc sa modale n'a pas de filtres.
- Les listes viennent de l'**ANNUAIRE**, comme la barre de filtres :
  `/departments` exige `organization:read`, que la plupart des porteurs de
  `attendance:read` n'ont pas.
- La boîte passe de `max-w-lg` à **`max-w-3xl`** (448 → 768 px mesurés) : on y
  lit un nom, deux heures et un statut sur une seule ligne, et un nom composé y
  était tronqué. La pagination interne suit (8 → 12 lignes) — une boîte deux
  fois plus large qu'on pagine toutes les huit lignes perd ce qu'on vient de
  lui donner. Hauteur en `dvh` et non `vh` : sur mobile la barre d'adresse qui
  se rétracte change la hauteur utile.
- ⚠️ `min-w-0` sur la zone défilante : `DialogContent` est une GRILLE, dont la
  piste se dimensionne sur le plus grand `min-content` de ses enfants — le
  piège déjà vécu sur le registre d'une diffusion.

Vérifié dans un vrai navigateur : 768 px à 1280, filtrage « Maternelle » puis
« Moyenne Section » qui fait passer la modale de 4 à 3 puis 1 enfant **sans la
refermer**, et à 375 px aucun débordement horizontal
(`scrollWidth === clientWidth`).

### L'historique d'un enfant — sur SA fiche, avec la permission des PRÉSENCES

`GET /attendance/children/{child_id}/history?date_from=&date_to=` alimente
l'onglet « Historique » de la fiche d'un enfant : ses absences, ses retards et
ses dispenses sur une période. Demandé par l'établissement — jusque-là, savoir
si un enfant manquait souvent exigeait d'exporter un PDF et de le lire.

⚠️ **Le calcul est celui de l'EXPORT**, pas un second.
`get_child_attendance_history` appelle `_build_export_rows` avec `child_id` et
agrège le résultat. Les règles en jeu sont nombreuses et subtiles — journée
LOCALE et non minuit UTC, tolérance de retard, horaire du département,
dispense nominative **ou** de section — et un écran qui les rejouerait à sa
façon finirait par contredire le PDF que l'établissement imprime pour la même
période. Même raisonnement que `app/core/links.py` : la seconde copie n'a pas
besoin d'être fausse tout de suite, il suffit qu'elle puisse diverger.
`_ensure_range` (période inversée, plafond de 366 jours) est partagé pour la
même raison.

⚠️ **Une journée à VENIR n'est pas une absence.** `_compute_status` rend
« absent » pour tout jour ouvré sans arrivée et ne regarde pas si ce jour est
passé : sur un « mois en cours » demandé le 3, l'enfant serait porté absent
pour les vingt jours ouvrés qui restent. La période est donc **rabotée à
aujourd'hui** (heure de l'établissement), et la réponse annonce la fenêtre
réellement COUVERTE, jamais celle qui a été demandée — l'écran le dit quand
les deux diffèrent. C'est le contrôle décisif de ce module.
(L'export garde le défaut sur une période future : son contrat documenté est
de rendre l'état de la période DEMANDÉE. À reprendre si quelqu'un l'exporte
un jour vers l'avant.)

⚠️ **Seuls les jours NOTABLES sont listés** — `late`, `absent`, `exempt`. Une
année scolaire fait près de deux cents lignes « présent » qui ne se lisent pas
et ne s'impriment pas, et l'onglet répond à « quand cet enfant a-t-il manqué ? »,
pas « donne-moi le journal ». Les **compteurs**, eux, portent la période
entière : sans eux, trois absences ne diraient pas si elles tombent sur dix
jours ou sur six mois. `exempt` est dans la liste parce qu'un trou dispensé
par l'établissement lui-même resterait sinon inexpliqué — la même raison qui
interdit d'interroger les parents d'un enfant dispensé sur son absence.

- `expected_days = attended + absent` : week-ends et dispenses exclus, donc le
  ratio affiché ne ment pas. `attended_days` compte les retards, comme le
  compteur « présents » du tableau de bord.
- ⚠️ **`schedule_configured`** dit si le département de l'enfant a un horaire
  d'arrivée. Sans horaire, `_compute_status` rend « présent » sans écart :
  l'écran afficherait « 0 retard » sur un enfant qui arrive à onze heures tous
  les jours, et l'établissement conclurait à une panne plutôt qu'à un réglage
  manquant. Le drapeau existe pour que l'écran le DISE.
- Le plus **récent d'abord** — on ouvre cet onglet pour savoir ce qui vient de
  se passer. L'export garde l'ordre chronologique : on y suit une période.

⚠️ **Gardé par `attendance:read`, pas par `children:read`.** Ce sont des
données de PRÉSENCE, affichées sur une fiche enfant : les faire suivre la
permission de l'écran qui les montre serait le couplage caché que le projet
refuse ailleurs (« `gallery:read` n'implique pas `reports:read` »), et il
ouvrirait l'historique de pointage à tout porteur de `children:read`.
Conséquence assumée et traitée côté écran : **l'onglet n'est pas AFFICHÉ**
sans la permission — un onglet visible qui répond 403 est le défaut déjà
corrigé sur la carte des médias d'un rapport et sur les paramètres de la
bibliothèque.

Le bouton « Exporter la période » réutilise `GET /attendance/export` avec
`child_id` : l'onglet n'a pas de rendu à lui, il emprunte celui que
l'établissement imprime déjà.

`tests/e2e/test_child_attendance_history.py`, six sabotages prouvés (rabotage
retiré, journées normales listées, dispenses comptées dans les jours attendus,
tri chronologique, drapeau d'horaire toujours vrai, garde posée sur
`children:read`). Vérifié dans un vrai navigateur sur des données réelles :
compteurs cohérents (`expected = attended + absent`), retard cumulé de 85 min
sur trois retards, dispense de deux jours affichée, journées normales absentes
de la liste, et une borne haute au 31/12 qui ne change AUCUN compteur.

### Permissions — CINQ, et c'est un découpage voulu

Contrairement aux autres modules (`read`/`write`), celui-ci a **cinq**
permissions distinctes, car ce sont cinq gestes différents dans la vraie vie
(un agent d'accueil scanne, sans pouvoir consulter les présences ni changer la
configuration de l'établissement) :

| Permission | Couvre |
|---|---|
| `attendance:scan` | `POST /scan`, `POST /scan/verify` |
| `attendance:read` | Journal, dashboards journaliers, export |
| `attendance:qrcode` | `GET /qrcode/child/{id}`, `GET /qrcode/staff/{id}` |
| `attendance:correct` | `POST /events/manual`, `PATCH /events/{id}`, `POST /absent-notifications` |
| `attendance:write` | `GET`/`POST`/`PUT`/`PATCH`/`DELETE /settings/*` (horaires, exemptions, fuseau) |

⚠️ **`attendance:write` ne désignait pas ce que son libellé annonce**, et
l'établissement l'a signalé sur un cas concret : une **assistante de
direction** ne pouvait ni imprimer un badge ni rectifier une heure de pointage
sans recevoir en même temps **les réglages de l'établissement** — horaires de
tous les départements, exemptions, fuseau horaire. Imprimer une carte et
corriger un oubli de scan sont des gestes **quotidiens** ; configurer les
horaires est un acte de direction. Les confondre obligeait à confier le second
pour permettre le premier.

⚠️ **L'enquête d'absence part avec `:correct`**, pas avec `:write` : c'est une
action sur la journée en cours, au même titre qu'une rectification. Côté écran,
le bouton « Prévenir les parents » n'avait **aucune** garde — il s'affichait dès
`attendance:read` et répondait 403 au clic, alors que la relance individuelle
juste en dessous était gardée depuis toujours.

⚠️ **`:correct` ne se suffit pas à lui-même en pratique** : on rectifie une
ligne qu'on VOIT, et le tableau de bord exige `attendance:read`. Les deux vont
donc ensemble dans un rôle, sans que le code impose le couplage — c'est à
l'admin de composer, comme partout ailleurs.

⚠️ **Le redécoupage RETIRE des capacités aux rôles existants, en silence.** La
migration `a7e3c91f4d22` attribue donc `:qrcode` et `:correct` à **tout rôle
qui portait `attendance:write`** — il les exerçait déjà, on ne fait que nommer
ce qu'il faisait. Sans cette reprise, une éducatrice se serait découverte
incapable d'imprimer un badge au lendemain d'un déploiement, sans qu'aucun
écran ne l'annonce.

⚠️ **Les SÉLECTEURS de personne ne sont plus ici.** L'onglet QR et l'export
appelaient `/children` et `/staff` pour remplir leurs listes, donc exigeaient
`children:read` / `staff:read` : c'est la **seconde** moitié du défaut
signalé — la permission autorisait le geste, l'écran ne pouvait pas le
proposer. Cf. § « Module Annuaire ».

Admin d'office sur les cinq ; superadmin exclu (403), comme partout ailleurs.

### Calcul du statut journalier

Pour chaque personne active d'un établissement (enfants ou staff, un dashboard
séparé pour chacun) :

| Situation | `status` | `late_minutes` |
|---|---|---|
| Pas d'arrivée, jour ouvré (lun-ven) | `absent` | `null` |
| Pas d'arrivée, week-end | `not_expected` | `null` |
| Arrivée, aucun horaire configuré | `present` | `null` (indéterminable) |
| Arrivée après l'horaire attendu + tolérance | `late` | écart en minutes |
| Arrivée dans les temps (+ tolérance) | `present` | `0` |
| **Exempté** (staff, enfant, ou section de l'enfant), pas d'arrivée | `exempt` | `null` |
| **Exempté**, arrivée quand même | calculé normalement | idem |

`arrival_time` = **premier** événement `arrival` du jour ; `departure_time` =
**dernier** événement `departure` du jour (en cas de scans multiples/erreurs).

> ⚠️ Pas de gestion de calendrier (congés, jours fériés) dans cette version —
> volontairement simplifié à « jours ouvrés lun-ven ». Un enfant/staff absent un
> jour férié apparaîtra `absent`. Calendrier d'exception à trancher avec le
> métier si besoin (décision produit en suspens, pas un oubli).
>
> Le bucket « jour » est la journée locale de l'établissement (cf. « Modèle »
> ci-dessus) — plus de décalage UTC proche de minuit.

### Paramètres — fuseau horaire + asymétrie enfants/staff assumée

Un seul jeu de **paramètres généraux** par établissement
(`attendance_settings`, table singleton) — configurable par l'admin ou un
staff porteur de `attendance:write` :

- **`timezone`** (nom IANA, ex. `Africa/Porto-Novo`) : utilisé pour **les deux**
  calculs de retard (enfants ET staff) **et** tout le bucket « jour »
  (dashboards, journal, export, verify). Validé via `zoneinfo` à la saisie (422
  si le nom n'existe pas). Défaut implicite `UTC` tant que rien n'est configuré.
  Une valeur corrompue en base lève une 500 explicite (« reconfigurez ») au lieu
  d'un calcul faux silencieux.
- **`staff_expected_arrival_time` / `staff_expected_departure_time`** : **un
  seul horaire pour tout le personnel** de l'établissement — pas de découpe par
  département pour le staff (confirmé : *« Tous les personnels ont une même
  heure d'arrivée et de départ »*).
- **`late_grace_minutes`** (défaut 0 = aucun pardon) : tolérance en minutes
  avant qu'une arrivée tardive compte « en retard » — enfants comme staff,
  dashboards comme export. Migration `7ee86cf2ad2a`.
- Upserts **atomiques** (`ON CONFLICT`) sur les trois réglages : 2 PUT
  concurrents ne violent plus les contraintes d'unicité en 500.

Les enfants restent différents : horaires **par département**
(`department_attendance_settings`, 1 ligne par département,
`GET`/`PUT /attendance/settings/departments/{id}`) — *« La découpe des horaires
par département ne concerne que les enfants »*. Le fuseau horaire, lui, est
**unique pour l'établissement** et s'applique aussi aux enfants (pas de fuseau
par département).

> ⚠️ Le staff n'est **rattaché à aucun département** dans le modèle actuel. Même
> si on voulait un jour des horaires staff par département, il faudrait d'abord
> ajouter ce lien — non fait ici, hors périmètre de la demande actuelle.

### Exemptions — une PÉRIODE, et les enfants par leur SECTION

Une exemption ne pouvait concerner qu'un membre du personnel, et seulement
« pour toujours » : un booléen `users.attendance_exempt`. Elle porte désormais
une **période** et peut viser un **enfant** ou une **section entière** — table
`attendance_exemptions` (migration `b4c82e07f1a9`), et le booléen a disparu.

⚠️ **La migration REPREND les exemptions existantes** en périodes sans bornes,
ce qui est exactement ce que le booléen voulait dire. Sans cette reprise, tout
personnel exempté se serait découvert compté « absent » au lendemain du
déploiement, sans qu'aucun écran ne l'annonce — le même défaut silencieux que
le redécoupage de `attendance:write`, qui avait dû réattribuer ses permissions
aux rôles existants. Aller-retour `upgrade`/`downgrade` vérifié sur une base
réelle, avec une exemption en place.

**La SECTION est le chemin principal pour les enfants**, décision explicite de
l'utilisateur : une sortie, une fermeture, une semaine de stage concernent la
classe, pas vingt enfants nommés un par un. L'exemption nominative reste là
pour le cas particulier — un enfant en convalescence dans une section qui,
elle, fonctionne normalement. Un enfant est couvert par SA propre exemption
**OU** par celle de sa section : un OU, jamais une exclusion. Retirer un enfant
d'une section exemptée n'a pas été demandé, et une exception à l'exception
rendrait la règle illisible.

#### ⚠️ Rien n'est éteint en base à l'échéance — et c'est tout le sujet

« L'exemption est désactivée automatiquement quand la période est passée » se
tient **sans écrire une ligne** : le statut de présence est calculé à la volée
(comme tout le module), donc il suffit que la date du jour sorte de
`[starts_on, ends_on]`. Basculer un `is_active=False` à l'échéance aurait fait
deux dégâts, et le second est bien pire :

1. l'exemption resterait **en force jusqu'au prochain passage du beat** — une
   journée entière dans le pire des cas, et indéfiniment si le worker est à
   terre : un enfant compté « exempté » un jour où il était attendu ;
2. surtout, **l'export recalcule le passé.** Une exemption du 1<sup>er</sup> au
   15 octobre, éteinte le 16, ferait réapparaître ces quinze jours en
   « absent » : une tâche de fond réécrirait l'historique, des mois plus tard,
   sans que personne n'ait rien demandé.

Prouvé par sabotage : en faisant basculer `is_active` par la tâche,
`test_expiry_never_rewrites_the_past` tombe exactement là — un jour couvert
repasse à « absent ».

L'écran doit pourtant **lire** « Expirée », sinon la fonctionnalité paraît ne
pas marcher. D'où `state` (`upcoming` / `active` / `expired` / `revoked`),
champ **DÉRIVÉ** des dates, jamais stocké ni lu en base.

Les trois gestes ont donc trois sens distincts, et il faut les trois :

| Geste | Effet | Pour quoi |
|---|---|---|
| échéance | ne couvre plus les jours suivants | fin normale |
| `ends_on` raccourci (`PATCH`) | **fin anticipée** — le passé reste couvert | « finalement il revient lundi » |
| `DELETE` (`is_active=False`) | **annulation**, y compris dans l'historique | « cette ligne est une erreur » |

⚠️ `is_active` est filtré **deux fois** — par la requête de `_load_exemptions`
et par `AttendanceExemption.covers()`, la seule autorité. Redondance assumée,
mais elle rend le contrôle par HTTP **aveugle** : prouvé par sabotage, retirer
la garde du modèle laisse le test de l'annulation passer, le filtre SQL
suffisant à lui seul. D'où un contrôle **au ras du modèle** sur `covers()` et
`state()` (bornes incluses des deux côtés, annulation, bornes ouvertes) — un
test qui réussit sur du code cassé ne prouve rien.

#### La notification d'échéance

`attendance/tasks.py`, 06:00 UTC — **avant** les rappels de bibliothèque de
07:00 : l'admin doit lire qu'une dispense est terminée au début de sa journée,
pas après avoir découvert l'absence au tableau de bord. La tâche **constate**,
elle ne décide de rien.

- **Deux canaux, best-effort** : email aux admins actifs (`exemption_expired`,
  dans la langue de chacun) **et** push. L'email est le canal qui n'exige RIEN
  du destinataire — le push suppose un abonnement **par appareil**, accordé à
  la main, donc un admin qui n'a jamais ouvert cet écran ne serait prévenu de
  rien.
- Le push mène à `/dashboard/admin/attendance?tab=settings`. L'écran des
  présences choisissait sinon son premier onglet permis : la notification
  tombait sur le tableau de bord, **juste à côté** de ce qu'elle annonce —
  exactement le défaut déjà corrigé sur les deux écrans de messagerie.
- **`expired_notified_at` est l'anti-doublon** : un admin ne doit pas relire
  chaque matin que l'exemption de mardi dernier est finie. Il est remis à NULL
  quand la période est **prolongée**, sans quoi une exemption rouverte
  finirait en silence. Les deux comportements sont sous test, et prouvés par
  sabotage.
- ⚠️ **La tâche COMMITE explicitement.** Hors d'une requête HTTP il n'y a pas
  de `get_db` pour le faire en sortie : sans ce commit, `expired_notified_at`
  ne survit pas à la session et l'anti-doublon existe sans rien protéger.
  Trouvé par le test, pas par relecture.

#### Les parents d'un enfant dispensé ne sont jamais interrogés sur son absence

Conséquence que la demande ne nommait pas, mais qui en découle : demander
« pourquoi votre enfant était-il absent ? » quand c'est l'établissement
lui-même qui l'a dispensé est le pire message possible.

**Deux voies, deux gardes**, et c'est la seconde qui manquait :
`POST /absent-notifications` en masse est protégé **par construction** (un
enfant exempté a le statut `exempt`, jamais `absent`), mais la **relance
individuelle** fabrique « absent » à la main, sans passer par le statut du
jour. Elle refuse donc explicitement, en 422 — et c'est justement la voie
ciblée, celle qu'on emprunte pour UN enfant précis.

#### Permission et périmètre

`attendance:write`, comme les autres réglages du module — une dispense est un
paramètre de l'établissement, pas un geste quotidien. Admin d'office,
superadmin exclu (403), cible hors établissement en **404 jamais 403**.

⚠️ Les sélecteurs de personne passent par l'**annuaire**, jamais par
`/children` ni `/staff` : poser une exemption n'exige pas d'ouvrir un dossier.
C'est le couplage que le module Annuaire a dû refermer ailleurs.

⚠️ **Rupture volontaire** : `GET /settings/exempt-staff` et
`PATCH /settings/exempt-staff/{staff_id}` ont disparu. Elles ne savaient dire
qu'« exempté pour toujours », et les garder à côté des périodes aurait fait
deux sources de vérité pour la même question. Le seul consommateur était
l'écran des réglages, refait avec les nouvelles.

### Horaires personnalisés par membre du personnel (table dédiée)

Au-delà de l'horaire général unique, chaque membre du personnel peut recevoir un
**horaire personnalisé** (`staff_attendance_schedules`, table dédiée — 1 ligne
par staff) qui **surcharge** l'horaire général pour le calcul de ses retards :

- `GET /attendance/settings/staff/{staff_id}` → **404 si aucun horaire
  personnalisé** (pas une erreur : c'est le signal « horaire général »).
- `PUT /attendance/settings/staff/{staff_id}` → **upsert** (crée ou remplace la
  ligne). `expected_departure_time` doit être **postérieur** à
  `expected_arrival_time` (422 sinon). Un staff d'un autre établissement → 404.
- `DELETE /attendance/settings/staff/{staff_id}` → supprime la ligne, le membre
  retombe sur l'horaire général. Idempotent : pas d'horaire personnalisé → 204
  quand même.

Priorité dans `get_staff_daily_status` et l'export : **horaire personnalisé
d'abord, sinon horaire général** (`staff_expected_arrival_time`). Même
mécanisme de repli pour les jours sans horaire personnalisé.
### Export agrégé PDF / Excel (`GET /attendance/export`)

Téléchargement d'un état des présences sur une période (`attendance:read`) —
une ligne **par personne et par jour**, statut calculé à la volée avec les
mêmes règles que les dashboards journaliers. Les lignes portent des **codes**
(`present`, `late`, `child`…), le rendu pose les libellés dans la langue du
document — cf. § « Internationalisation » :

- Query params : `format` (`pdf`|`excel` — la valeur enum est `excel`, pas
  `xlsx`), `person_type` (`children`|`staff`|`both`), `date_from`/`date_to`
  (ISO, **obligatoires**), `department_id`/`section_id` optionnels (filtrant
  les enfants uniquement — le staff n'est rattaché à aucun département).
- Période inversée (`date_from > date_to`) → 422. Écart > 366 jours → 422.
- **Périmètre complet** : les enfants **inactifs** du département sélectionné
  sont inclus s'ils ont un scan dans la période ; les actifs sans scan
  apparaissent `absent`/`not_expected`. Le personnel suit la même logique.
- Rendu : PDF paysage A4 via **reportlab** (tableau en-têtes Type / Nom /
  Matricule / Date / Statut / Arrivée / Départ / Retard / Cantine) ou classeur
  XLSX via **openpyxl** (dépendance ajoutée, `freeze_panes` + filtre auto).
  Générés via `asyncio.to_thread` (pattern `reports/pdf.py`).
- Réponse : `Content-Disposition: attachment` + nom de fichier
  `{presences|enfants|personnel}_{date_from}_{date_to}.{pdf|xlsx}` (suit le
  périmètre effectif si `child_id`/`staff_id`).
- `child_id` / `staff_id` (exclusifs, 422 sinon) restreignent à UNE personne
  (404 hors établissement) et priment sur `person_type`/département/section.
- Heures affichées en heure locale établissement, textes échappés pour le PDF.
- Consommé par l'onglet export du frontend, qui télécharge le blob et
  déclenche le téléchargement navigateur.

### Isolation
Toutes les opérations (scan, QR, dashboards, réglages) sont bornées à
`current_user.establishment_id`. Scanner ou consulter une personne d'un autre
établissement → **404**, y compris quand le matricule scanné existe réellement
mais ailleurs (le matricule seul ne suffit pas à identifier une personne hors
de son établissement). Même discipline pour les filtres : `department_id` /
`section_id` (dashboard), `child_id` / `staff_id` (journal) hors établissement
→ **404**, jamais un vide silencieux ; `date_from > date_to` (journal) → 422.

---

## Module Messagerie (temps réel)

Deux volets : **diffusions** (un admin publie pour tous les parents de
l'établissement **ou** pour un à plusieurs départements cochés avant l'envoi)
et **conversations privées** (une par parent — pas par membre du staff :
« l'administration » est collective, n'importe quel admin peut répondre dans
n'importe quelle conversation ; photos ET vidéos acceptées).

### ⚠️ HORS RBAC — la seule exception du projet

Ce module ne passe **jamais** par `require_permission`. Seul le rôle de compte
est vérifié (`UserRole.ADMIN` / `UserRole.PARENT`), via
`messaging/dependencies.py` (`get_admin`, `get_parent`, `get_admin_or_parent`).
**Le staff est exclu même avec toutes les permissions RBAC possibles**, et le
superadmin aussi — sur demande explicite (*« très sensible [...] uniquement les
comptes admin et parents »*). Vérifié par test : un staff ou un superadmin
reçoit 403 sur chaque endpoint, y compris le WebSocket.

### Architecture temps réel : REST pour écrire, WebSocket pour pousser

Toutes les écritures passent par des endpoints REST classiques (validés,
permissionnés, testables comme le reste de l'app). Le WebSocket ne contient
**aucune logique métier** — il relaie uniquement ce qui est publié sur Redis
après une écriture réussie :

```
Client → POST /messaging/... → service (DB + validation)
                                    │
                                    └─→ publish_event(canal, contenu complet) → Redis
                                                                                    │
Client ← WS (relais transparent) ←──────────── tous les workers abonnés ──────────┘
```

- **Contenu complet publié, pas un pointeur** : l'événement Redis contient déjà
  toute la donnée (le message, l'annonce...), pas juste "il y a du nouveau, va
  recharger". Ça contourne la question d'ordonnancement commit/publish (publier
  légèrement avant la fin de la transaction HTTP n'expose aucune donnée
  incohérente au client, qui n'a rien à requêter).
- **Multi-workers correct** : le relais passe par Redis (déjà une dépendance du
  projet — révocation de tokens), pas par un registre de connexions en mémoire
  locale à un process. Un message publié depuis une requête traitée par le
  worker A atteint bien un client connecté au worker B.
- **Best-effort, jamais bloquant** : contrairement à l'email (canal de
  délivrance critique sans filet, cf. module Parents), un échec Redis sur
  `publish_event` est **journalisé, jamais remonté en erreur HTTP** — le
  message est déjà persisté en base, il sera vu au prochain chargement REST
  même sans le push temps réel.

### WebSocket — `GET /api/v1/messaging/ws?token=<jwt>`

- **Jeton en query string**, pas en header `Authorization` : un navigateur ne
  peut pas poser de header custom sur un handshake WS. Authentification
  manuelle (`ws_auth.py`), réplique de `get_current_user` (jeton `access`,
  non révoqué, compte actif).
  ⚠️ Ce contrôle a longtemps refusé en plus les comptes à `must_change_pwd`,
  alors que l'API REST ne l'imposait plus : un compte neuf n'avait donc pas de
  temps réel, sans erreur visible. Garder cette réplique alignée sur
  `get_current_user` fait partie de son entretien.
- **Défense en profondeur** : l'`Origin` du handshake, quand le navigateur en
  envoie un, est vérifié contre `settings.cors_origins` (CORSMiddleware ne
  s'applique PAS aux WebSocket — Starlette ne le fait qu'sur le scope `http` —
  donc cette vérification est la seule protection d'origine sur ce endpoint).
- **Rejet = fermeture avant `accept()`** : un jeton invalide/révoqué ou un rôle
  non éligible (staff/superadmin) ferme la connexion sans l'accepter (code
  `1008`). Côté client : **pas de reconnexion sur 1008** (sinon boucle
  infinie), backoff exponentiel + jitter sinon (1s→30s), reconnexion immédiate
  au retour `online`. Selon le serveur ASGI, ça se traduit soit par un refus HTTP direct du handshake
  (`InvalidStatus`, observé avec uvicorn), soit par une fermeture juste après
  (`ConnectionClosed`, code `1008`) — les deux prouvent la même chose : jamais
  de session WS utilisable sans jeton admin/parent valide.
- **Heartbeat applicatif** : le client envoie `{"type":"ping"}` toutes les 25 s,
  le serveur répond `{"type":"pong"}` (seul contenu entrant traité, le reste
  est ignoré) ; sans pong sous 10 s le client force la fermeture → cycle
  reconnect + resync (détecte les connexions mortes NAT/proxy idle).
- **Resync au reconnect** : à chaque réouverture après coupure, le client
  invalide les clés `messaging/*`, `parent/conversation*`,
  `parent/announcements` — aucun trou permanent (le publish Redis étant
  best-effort).
- **Session DB éphémère** : la connexion n'ouvre une session DB QUE pour la
  phase d'authentification (+ get-or-create de la conversation côté parent),
  commit, puis referme — une connexion WS peut vivre des heures, hors de
  question de garder une connexion du pool ouverte tout ce temps.
- **Canaux abonnés** :
  | Rôle | Canaux |
  |---|---|
  | Parent | `messaging:estab:{id}:announcements` + `messaging:conv:{sa_conversation_id}` |
  | Admin | `messaging:estab:{id}:announcements` + `messaging:estab:{id}:admin` (agrégé : tous les messages de toutes les conversations, pour rafraîchir la liste en direct) |

### Notifications à la réception (conversations privées)

- **Email au destinataire** (best-effort, temporisé) — cf. « Conversations
  privées — notification par email » ci-dessous. C'est le seul des quatre
  canaux qui n'exige du destinataire ni onglet ouvert, ni abonnement, ni
  visite spontanée.

- **Push Web au destinataire** (`send_message`, best-effort) : aux admins si
  l'expéditeur est le parent, au seul parent de la conversation
  (`parent_ids={...}`) si l'expéditeur est un admin — couvre l'app fermée.
- **Temps réel applicatif** : `MessagingSocketProvider` est monté dans
  `dashboard/layout.tsx` (admin/parent uniquement — le serveur rejetterait les
  autres rôles), plus seulement sur les pages messagerie. `MessagingNotifier`
  (même niveau) affiche un **toast au destinataire** à chaque message reçu
  (nom + extrait, silence pour ses propres messages multi-onglets), sauf sur
  sa page messagerie où le fil est déjà en direct — et invalide les requêtes
  de compteurs pour garder les pastilles fraîches hors page messagerie.
- **Pastilles de non-lus** : par conversation côté admin (existait déjà) +
  sur l'entrée **Messagerie** de la navigation (sidebar + mobile) via
  `useMessagingUnread()` (somme côté admin, conversation unique côté parent,
  mêmes clés react-query que les onglets — aucune requête en double).
  `NavList` accepte `badges: Record<href, count>` (masquées à 0).
- **Fil de conversation** (`useConversationThread`, partagé admin/parent) :
  historique paginé vers le haut (`before_id`, ancrage du scroll, pastille
  « N nouveaux » quand on n'est pas en bas), `MediaPicker` multi-médias
  (max 15) avec aperçu avant envoi, édition inline de ses messages (fenêtre
  15 min, mention « modifié »), suppression douce (confirm `AlertDialog`,
  placeholder « Message supprimé »), retrait de ses pièces jointes (croix),
  temps réel `message_updated` / `message_deleted` appliqués au cache.
  `MessageBubble` rend la bulle + menu (survol) dans les deux portails.


### Endpoints REST
```
POST   /api/v1/messaging/announcements                     # admin
GET    /api/v1/messaging/announcements                     # admin ou parent (vue différente)
GET    /api/v1/messaging/announcements/{id}
PATCH  /api/v1/messaging/announcements/{id}                # admin — dont désactivation (soft)
POST   /api/v1/messaging/announcements/{id}/read           # parent
POST   /api/v1/messaging/announcements/{id}/sign           # parent — atteste sa lecture
                                                           #   {signed_name} ; 409 si déjà signé,
                                                           #   422 si la diffusion n'en demande pas
GET    /api/v1/messaging/announcements/{id}/recipients     # admin — registre : TOUTE l'audience,
                                                           #   état par parent (rien / lu / signé)

GET    /api/v1/messaging/conversations/me                  # parent — auto-créée si absente
GET    /api/v1/messaging/conversations/me/messages         # ?skip= &limit= &before_id= (curseur stable)
POST   /api/v1/messaging/conversations/me/messages
POST   /api/v1/messaging/conversations/me/read
PATCH  /api/v1/messaging/conversations/me/messages/{msg_id}            # édition auteur, 15 min
DELETE /api/v1/messaging/conversations/me/messages/{msg_id}            # suppression douce auteur (204, idempotent)
POST   /api/v1/messaging/conversations/me/messages/{msg_id}/attachments/batch          # lot, max 15
DELETE /api/v1/messaging/conversations/me/messages/{msg_id}/attachments/{att_id}       # retrait auteur

GET    /api/v1/messaging/conversations                     # admin — liste, triée par activité
POST   /api/v1/messaging/conversations                     # admin — ouvre (get-or-create) une conversation
                                                           #   avec un parent {parent_id, body?} ; body = 1er
                                                           #   message d'ouverture (optionnel) — 201
GET    /api/v1/messaging/conversations/{id}/messages       # admin — ?skip= &limit= &before_id=
POST   /api/v1/messaging/conversations/{id}/messages       # admin — répond « au nom de l'administration »
POST   /api/v1/messaging/conversations/{id}/read           # admin
PATCH  /api/v1/messaging/conversations/{id}/messages/{msg_id}          # édition auteur, 15 min
DELETE /api/v1/messaging/conversations/{id}/messages/{msg_id}          # suppression douce auteur
POST   /api/v1/messaging/conversations/{id}/messages/{msg_id}/attachments/batch        # lot, max 15
DELETE /api/v1/messaging/conversations/{id}/messages/{msg_id}/attachments/{att_id}     # retrait auteur

POST   /api/v1/messaging/announcements/{id}/attachments                     # admin — 1 média
POST   /api/v1/messaging/announcements/{id}/attachments/batch               # admin — lot (tout ou rien)
POST   /api/v1/messaging/conversations/me/messages/{msg_id}/attachments     # parent
POST   /api/v1/messaging/conversations/{id}/messages/{msg_id}/attachments   # admin
GET    /api/v1/messaging/attachments/{id}                                   # admin ou parent — téléchargement
```

### Diffusions — médias multiples (max 15, photos/vidéos/PDF)

Une diffusion peut porter jusqu'à **`MAX_ANNOUNCEMENT_ATTACHMENTS = 15`**
médias, quota imposé à l'upload unitaire comme en lot (**409** au-delà).
L'envoi en lot (`POST .../attachments/batch`, champ multipart `files`) est
**tout ou rien** : tous les fichiers sont lus et validés avant toute écriture
— un fichier invalide ou le dépassement du quota rejette le lot entier, sans
envoi partiel. Un événement temps réel `announcement_attachment` est publié
par pièce jointe (même contrat que l'unitaire). Depuis cette évolution, la
**vidéo est acceptée en diffusion** comme dans les conversations (plafond
`MESSAGING_MAX_VIDEO_MB`) — le frontend propose sélection multiple +
prévisualisation (miniatures photo, lecteur vidéo, fiche PDF) avant envoi,
côté création comme sur une diffusion existante.

Double chemin volontaire : `/me` pour le parent (toujours SA conversation,
auto-résolue), `/{id}` pour l'admin (n'importe laquelle, par id) — les deux
acteurs ont des règles de portée trop différentes pour partager un seul jeu
d'endpoints proprement.

### Diffusions — lecture asymétrique
`AnnouncementResponse` porte des champs qui n'apparaissent JAMAIS ensemble :
- vue **parent** : `is_read` (son statut personnel)
- vue **admin** : `read_count` / `total_parents` (« combien de parents ont vu »)

### Diffusions — signature des parents (attestation de lecture)

Une diffusion peut EXIGER une signature (`announcements.requires_signature`,
coché à la création comme le ciblage par départements, migration
`c5e9a74b0812`). Les parents concernés recopient leur nom et cochent une
attestation ; l'admin dispose d'un registre nominatif.

⚠️ **Signer n'est pas lire, et ce n'est pas la même table.** Ouvrir une
diffusion est PASSIF — l'affichage suffit à poser l'accusé de lecture ; signer
est un acte DÉCLARÉ. Dériver l'un de l'autre viderait l'attestation de son
sens : on n'atteste pas à la place de quelqu'un parce qu'il a fait défiler un
écran. D'où `announcement_signatures`, à côté de `announcement_reads`.

- **Le drapeau est par diffusion, pas global.** Proposer le geste partout
  banaliserait l'attestation et rendrait le compteur illisible : on ne
  distinguerait plus « personne n'a signé » de « ce n'était pas demandé ».
  Signer une diffusion qui ne le demande pas → **422**.
- **Pas idempotent, contrairement au `read`** : resigner renvoie **409**.
  Réécrire `signed_at` déplacerait la date d'un engagement déjà pris — c'est
  exactement ce qu'une attestation ne doit pas faire. Marquer lu, à l'inverse,
  est un constat qu'on repose sans rien altérer.
- **Signer marque AUSSI comme lu** (le service réutilise
  `mark_announcement_read`, pas une insertion à la main) : sans ça, « non lu
  mais signé » devient possible et le compteur de lecture dit moins que celui
  des signatures.
- **Deux noms conservés** : `signed_name` (ce que le parent a TAPÉ) et
  `account_name` (le nom du compte à cet instant, figé — un parent peut être
  renommé ensuite). Une saisie qui diffère du compte n'est **jamais refusée** :
  noms composés, nom d'épouse, ordre inversé, accents — un contrôle automatique
  rejetterait des signatures légitimes. L'écart est simplement VISIBLE au
  registre, et l'admin seul peut en juger.
- **Ni IP ni agent utilisateur** : peu de valeur probante ajoutée, beaucoup de
  données personnelles à conserver (RGPD).
- **Retirer le drapeau n'efface jamais une signature** : il gouverne ce qu'on
  DEMANDE, pas ce qui a été donné. Sous test, dans les deux sens (on peut le
  remettre, et le parent déjà signataire n'a rien à refaire).
- ⚠️ **Au reciblage, les lectures hors périmètre sont élaguées — les signatures
  NON.** La cohérence du « X/Y ont signé » est obtenue autrement :
  `_signature_count` ne compte que les signataires de l'audience COURANTE, donc
  il ne dépasse jamais son total, et la ligne reste en base. C'est pourquoi
  `_signature_parent_ids` ramène des identifiants et pas un `COUNT` — un agrégat
  SQL ne saurait pas écarter un signataire sorti du périmètre.
  ⚠️ Le test de ce point recible vers un département **peuplé** : la première
  version visait un département vide, donc le court-circuit `if not audience:
  return 0` suffisait à le faire passer. Prouvé par sabotage — sans
  l'intersection, il passait quand même.
- **Temps réel** : `{"type": "announcement_signed", announcement_id,
  signature_count}` sur le **seul canal admin**, comme `announcement_read` (la
  signature d'un parent ne concerne pas les autres). Le registre étant
  nominatif, le client l'invalide plutôt que de deviner QUI a signé depuis un
  compteur.

**Diffusions repliables (accordéon)** — chaque carte porte un chevron qui
plie son contenu. ⚠️ **L'état par défaut n'est pas le même des deux côtés, et
ce n'est pas une incohérence** : l'admin SURVEILLE une liste (qui a lu, qui a
signé, quel périmètre) et a écrit ces textes lui-même — tout est replié ; le
parent vient les LIRE — une diffusion non lue, ou dont la signature est
attendue, reste dépliée, le reste est replié. Un même défaut pour les deux
aurait forcé l'un ou l'autre à cliquer partout, et replier d'office une
diffusion jamais lue ferait disparaître derrière un chevron exactement ce qu'il
ne faut pas manquer.
- Les **badges restent visibles replié** (« À signer », « Nouveau », périmètre,
  X/Y) : c'est ce qui permet de repérer, dans une liste fermée, ce qui demande
  encore quelque chose. Côté admin, la **rangée d'actions** aussi — « Registre »
  et « Modifier » sont les gestes courants, les cacher ajouterait un clic pour
  gagner la hauteur de quatre boutons. C'est le TEXTE et les MÉDIAS qui
  encombrent.
- **Le repli est ANIMÉ** (`announcement-collapse.tsx`, Framer Motion) : on anime
  `height: auto`, jamais une hauteur en pixels — le contenu d'une diffusion n'a
  aucune taille connue d'avance (texte libre, grille de médias, bloc de
  signature). `overflow-hidden` pendant toute la transition, sans quoi le
  contenu déborde par-dessus la diffusion suivante ; `initial={false}` pour
  qu'une carte déjà ouverte au chargement ne se déroule pas toute seule ; et
  `prefers-reduced-motion` est honoré — le mouvement devient instantané, il ne
  disparaît pas.
- ⚠️ **L'en-tête est passé à DEUX rangées** (titre + chevron, puis badges). Le
  groupe de badges est en `shrink-0` — il ne doit jamais être tronqué — donc sur
  la même ligne il prend la largeur en premier : à 375 px le titre tombait à
  **53 px**, « Réunion / de / rentrée », un mot par ligne. `min-w-0 flex-1` sur
  le titre n'y change rien, puisque c'est le VOISIN qui refuse de rétrécir —
  piège vécu, corrigé seulement à la seconde tentative. Mesuré à l'écran
  (255 px sur une ligne après correction), invisible au type-check.

**Registre (`GET .../recipients`, admin)** : la liste part de l'**audience**,
pas des accusés de lecture, et elle est triée par ÉTAT puis par nom — sans
trace d'abord, signataires en dernier. L'écran la présente en **trois onglets**
(Rien / Lu / Signé) qui **partitionnent** l'audience : « Lu » signifie lu ET non
signé, sinon les compteurs ne feraient pas le total et un signataire
apparaîtrait deux fois. Les ratios cumulés (« X/Y ont lu ») restent affichés
au-dessus. L'onglet ouvert par défaut est « Rien » — la seule liste qui appelle
une action. L'onglet des signatures disparaît si la diffusion n'en demande pas
(et reste affiché s'il en reste d'une période où le drapeau était posé).
⚠️ `DialogContent` est une **grille** : sa piste se dimensionne sur le plus
grand `min-content` de ses enfants, et les pastilles d'onglets sont insécables.
Sans `min-w-0` sur la racine des onglets, c'est TOUT le dialogue qui déborde —
mesuré à 375 px, 402 px de contenu dans un dialogue de 343, description et dates
coupées. Les trois pastilles sont en outre **sans icône** : avec, la troisième
passait hors champ derrière un défilement horizontal que rien n'annonce. Une liste des lecteurs et une liste des
signataires répondraient à la lettre de la demande en taisant la réponse
utile : **qui n'a rien fait**, c'est-à-dire les seuls à relancer. Côté écran, le
bouton « Registre » est proposé sur TOUTE diffusion, signature demandée ou non :
« qui a lu » est la question la plus fréquente et ne dépend pas du drapeau.

### Diffusions — notification par email (le canal qui n'exige rien du parent)

Une diffusion ne disposait que de DEUX canaux, et aucun n'atteint un parent qui
n'a rien fait : le WebSocket suppose un onglet ouvert à cet instant précis, le
push suppose un abonnement **par APPAREIL**, que le parent doit accorder
lui-même dans ses réglages — sur iOS, après avoir installé l'application depuis
l'écran d'accueil. Un parent qui n'a jamais ouvert cette carte n'était donc
prévenu de **rien** : il découvrait la diffusion à sa prochaine visite
spontanée. D'autant plus lourd depuis qu'une diffusion peut EXIGER une
signature — l'admin lisait « 2/18 ont signé » sans que les seize autres aient
été sollicités ailleurs que dans l'application.

`messaging/email.py` + `templates/{fr,en}/announcement_available.html`, même
patron que la notification de rapport.

- **L'audience est celle qui vient d'être calculée pour le compteur**, pas une
  requête refaite : la recalculer serait une seconde implémentation de la règle
  de ciblage, libre de diverger — et un email parti à un département non
  concerné est exactement ce qu'un ciblage sert à éviter. C'est aussi la seule
  fuite de ce module qu'aucun écran ne montrerait, puisqu'elle se produit dans
  la boîte de quelqu'un d'autre.
- **Les comptes désactivés sont écartés** : ils ne peuvent plus se connecter,
  donc le lien mènerait à un espace qu'ils ne peuvent pas ouvrir.
- ⚠️ **Le CORPS de la diffusion n'est pas repris, seulement son titre.** Un
  email part en clair chez un fournisseur de messagerie et y reste ; une
  diffusion peut nommer des enfants. Le titre voyage déjà comme corps du push,
  donc ce choix n'expose rien de nouveau, et le lien mène au texte complet
  derrière une authentification. Sous test.
- **Le bouton mène à LA diffusion**, pas à l'onglet qui en contient trente :
  `links.parent_announcement_query()` ajoute `announcement=<id>` à côté de
  `tab=announcements`, et **le push emprunte le même constructeur** (ils ne
  diffèrent que par l'hôte, `url` contre `url_path`). Deux copies finiraient par
  mener à deux endroits, dont un seul serait vérifié.
  Côté écran, le portail parent déplie la diffusion visée, **l'amène sous les
  yeux** (`scrollIntoView`) et la cercle d'un liseré. Déplier ne suffit pas :
  la diffusion peut être la trentième de la liste, donc hors écran — le parent
  verrait s'ouvrir la plus récente et conclurait que le lien l'a mal mené. Le
  défilement ne joue qu'UNE fois (l'invalidation du cache après le marquage
  « lu » le rejouerait à chaque rafraîchissement).
- **Le texte dépend du drapeau de signature** : une attestation attendue
  demande un GESTE, et un email annonçant « une information est disponible » ne
  le dit pas. Le bouton devient « Lire et signer ».
- **Langue du DESTINATAIRE**, titre traduit compris (`title_en`) : une diffusion
  touche tout l'établissement, anglophones inclus, et l'admin qui publie n'a pas
  à connaître la langue de chacun.
- **Best-effort PAR destinataire** : un SMTP qui refuse une adresse ne prive pas
  les suivants de leur notification, et l'échec n'est jamais remonté en erreur
  HTTP — la diffusion est déjà publiée et consultable. À l'opposé du mot de
  passe temporaire, qui EST son seul canal de délivrance et bloque donc la
  création.
- ⚠️ **L'envoi part EN FOND ; la publication ne l'attend pas.** `fastapi-mail`
  ouvre une connexion SMTP par message : à une demi-seconde l'unité, une
  diffusion à 150 parents tiendrait la requête plus d'une minute et le reverse
  proxy la couperait — l'admin verrait une erreur sur une diffusion pourtant
  publiée. Les destinataires sont donc LUS pendant la requête (la session
  existe encore), l'envoi se fait ensuite sans base. Les tâches sont gardées
  dans un ensemble : `asyncio` ne retient qu'une référence FAIBLE, et une tâche
  ramassée en plein vol ne laisserait aucune trace.
  Conséquence sur les tests : « la publication répond 201 » ne prouve plus rien
  (elle répondrait 201 même si la tâche explosait). Ce qui est vérifié, c'est
  que le SECOND parent reçoit son email quand le premier échoue.
- Le push suit désormais la même règle (cf. « Push : lecture dans la requête,
  envoi en fond » au module Notifications).
- Les contrôles sont prouvés par sabotage. ⚠️ Celui des comptes désactivés ne
  tombe qu'en retirant les DEUX filtres `is_active` (audience et requête
  d'envoi) : chacun suffit seul, c'est une redondance assumée.
- ⚠️ **Rien n'est envoyé au `PATCH`** d'une diffusion, volontairement : une
  correction de coquille ne doit pas réécrire à tout l'établissement. Seule la
  publication notifie.

### Conversations privées — notification par email (le MÊME trou, refermé)

Les diffusions avaient trois canaux dont aucun n'atteignait un parent inactif ;
les conversations privées avaient exactement les mêmes trois, et le même défaut
est resté ouvert un mois de plus — WebSocket (suppose un onglet ouvert à cet
instant), push (suppose un abonnement **par appareil**, accordé à la main), et
pastille de non-lus (suppose qu'on revienne de son propre chef). Un parent qui
n'a jamais ouvert la carte des réglages de notifications n'était prévenu de
rien, et un message privé **attend souvent une réponse** — c'est plus gênant
qu'une diffusion, qui est purement informative.

`messaging/email.py::send_message_email` +
`templates/{fr,en}/message_available.html`, même patron que la diffusion.

- ⚠️ **AUCUN extrait du corps, pas même tronqué** — et c'est plus strict que
  la diffusion, dont le TITRE voyage. Une diffusion est écrite pour tout
  l'établissement ; une conversation privée porte précisément ce qu'on ne dit
  qu'à une famille : un souci de santé, une difficulté de comportement, un
  retard de paiement. Le push, lui, en expose 120 caractères — mais il va à un
  appareil que le destinataire a lui-même enrôlé, alors qu'un email reste en
  clair chez un fournisseur de messagerie, pour des années. La fonction d'envoi
  **ne reçoit même pas le corps** : la fuite est structurellement impossible,
  pas seulement interdite.
- **Les deux sens**, avec la règle de destinataire du push : au parent de la
  conversation si l'expéditeur est un admin, à **tous** les admins actifs
  sinon. Un admin n'est pas davantage devant son écran qu'un parent, et c'est
  lui qu'un parent attend.
- ⚠️ **Côté parent, l'expéditeur annoncé est l'ÉTABLISSEMENT, pas l'admin qui
  a écrit.** Le portail n'affiche jamais le nom de celui qui a répondu
  (« l'administration » est collective, cf. `sender_role`) : nommer la personne
  dans l'email contredirait l'écran et promettrait un interlocuteur attitré.
  Côté admin, l'expéditeur EST nommé par son surnom — il a plusieurs familles
  en face.
- ⚠️ **Une seule notification par conversation et par destinataire sur
  `MESSAGE_EMAIL_COOLDOWN_MINUTES`** (30 min). Sans elle, un échange de dix
  allers-retours en un quart d'heure — le cas NORMAL quand un parent et
  l'établissement règlent quelque chose — ferait dix emails, alors que le
  premier a déjà dit tout ce qu'il avait à dire : « allez voir votre
  messagerie ». C'est la différence de fond avec la diffusion, qui est un
  événement ponctuel et n'a besoin d'aucune borne.
- ⚠️ **La temporisation est réservée PENDANT la requête** (`rate_limit.claim_once`,
  `SET NX` atomique), jamais dans la tâche de fond : deux messages envoyés dans
  la même seconde y arriveraient tous les deux avant que le premier n'ait posé
  sa clé. Un `GET` suivi d'un `SET` rouvrirait le trou — l'atomicité EST la
  garde.
- ⚠️ **Un échec d'envoi LÈVE la temporisation**, comme la relance d'invitation :
  rien n'a été délivré, et laisser la clé priverait le destinataire de toute
  notification pour la demi-heure suivante — soit précisément au moment où le
  SMTP revient.
- **Lecture dans la requête, envoi en fond** (`app/core/background.py`), comme
  la diffusion et le push : `fastapi-mail` ouvre une connexion SMTP par
  message, et c'est ici le chemin le plus fréquent de la plateforme, dans une
  interface qui se veut temps réel. ⚠️ Les deux envois du module passent par
  `background.spawn` — `messaging/service.py` gardait sa PROPRE collection de
  tâches, écrite avant que le helper n'existe. Deux copies de la référence
  forte sur une tâche, c'est deux occasions d'en oublier une, et la tâche
  oubliée est emportée par le ramasse-miettes en plein vol, sans trace.
- **Le lien mène à LA conversation**, et ce n'est pas le même écran des deux
  côtés : `links.parent_conversation_query()` (le parent n'en a qu'une, mais
  l'onglet reste à nommer — cet écran ouvre les diffusions par défaut) et
  `links.admin_conversation_query(id)` (l'admin les a toutes, il faut désigner
  laquelle). ⚠️ **Les deux constructeurs servent l'email ET le push**, qui ne
  diffèrent que par l'hôte — les requêtes étaient jusqu'ici écrites à la main
  dans `send_message`, donc libres de diverger de l'email qu'on ajoutait.
- **Langue du destinataire**, best-effort par destinataire, jamais remonté en
  erreur HTTP : le message est déjà persisté, visible dans le fil et compté
  dans les pastilles.
- **L'email DIT qu'il ne se répétera pas** (« Vous ne recevrez pas d'email pour
  chaque message de cet échange ») : sans cette phrase, le destinataire conclut
  à une panne au deuxième message resté sans notification.

Les contrôles sont prouvés par sabotage (`tests/e2e/test_message_email.py`) :
temporisation retirée → quatre messages font quatre emails ; aperçu du corps
injecté → la fuite est attrapée ; levée sur échec supprimée → le second message
ne notifie plus ; filtre `is_active` retiré → un compte désactivé est écrit.

⚠️ **Une cinquième « garde » s'est révélée du CODE MORT au sabotage** : un
`if destinataire.id == sender.id: continue` censé empêcher un admin de s'écrire
à lui-même. Le test passait encore une fois la garde retirée — parce que les
deux branches ne lisent QUE l'autre côté de la conversation : l'expéditeur ne
peut pas s'y trouver. La propriété tient par la FORME des requêtes, pas par ce
`if`, qui a donc été supprimé. Sans la passe de sabotage, il serait resté là à
faire croire qu'il protégeait quelque chose.

### Diffusions — ciblage par départements (1 à N, coché avant l'envoi)

UX voulue : la diffusion se rédige **en entier d'abord**, puis l'admin coche
les départements concernés avant d'envoyer (un seul ou plusieurs) —
`POST /announcements {title, body, department_ids: [...]}`. **Liste vide =
broadcast** à tous les parents (comportement historique inchangé).

- Stockage : table d'association `announcement_departments` (aucune ligne =
  broadcast), relation `Announcement.departments` (`lazy="selectin"`).
  FK côté département en `RESTRICT` : une suppression ne doit jamais élargir
  silencieusement une audience ciblée vers un broadcast (les départements ne
  sont de toute façon que soft-deleted via l'API).
- **Audience d'un parent** = les départements de SES enfants (via
  `parent_children` + `children.department_id`, enfants sans département
  ignorés). Un parent sans enfant dans le périmètre : la diffusion n'apparaît
  ni en liste, ni au détail, ni en `POST .../read` (**404 partout**, jamais
  403 — on ne révèle pas l'existence, comme tout le projet).
- **Compteur admin X/Y sur l'audience réelle** : `total_parents` = parents
  actifs ayant ≥ 1 enfant dans le périmètre (broadcast = tous les parents).
  Au `PATCH` du périmètre, les lectures de parents sortis du périmètre sont
  **supprimées** (sinon `read_count > total`). `PATCH {department_ids: [...]`
  remplace le ciblage (`[]` = retour au broadcast, `null` = inchangé).
- **Temps réel & push ciblés** : l'événement WS `announcement` inclut
  `department_ids` (même canal établissement — le client filtre) ; le push
  (`send_push_to_establishment_parents(..., parent_ids=...)`) et le
  téléchargement des pièces jointes de diffusion respectent le périmètre
  (404 hors périmètre côté parent).
- Validation : chaque `department_id` doit appartenir à l'établissement
  (404 sinon, doublons dédupliqués).

### Conversations — édition, suppression douce, lot de médias

- **Édition** (`PATCH .../messages/{msg_id}`, variantes `/me` + `/{id}`) :
  **auteur uniquement** (403 sinon, même admin sur message parent et
  inversement), **fenêtre de 15 min** (`MESSAGE_EDIT_WINDOW`, 409 au-delà),
  corps revalidé (max 5000, vide accepté seulement si le message garde ≥ 1
  pièce jointe — 422 sinon). Pose `edited_at`, publie **`message_updated`**
  (message complet). Éditer un message supprimé → 409.
- **Suppression** (`DELETE .../messages/{msg_id}`, auteur uniquement, tout
  âge, **idempotente** — 204 même si déjà supprimé) : **douce** — la ligne est
  conservée (`is_deleted=True`, corps vidé, `body=null` + `attachments=[]` en
  réponse pour garder l'ordre et les accusés du fil), les **pièces jointes
  sont effacées** (lignes + fichiers). Publie **`message_deleted`**
  (`{conversation_id, message_id}`). Un message supprimé est **exclu des
  non-lus** (`_unread_count`, liste admin) et **non téléchargeable** (404).
- **Lot de médias** (`POST .../messages/{msg_id}/attachments/batch`, champ
  `files`) : même contrat tout-ou-rien que les diffusions, quota
  **`MAX_MESSAGE_ATTACHMENTS = 15` par message** (409 au-delà, y compris à
  l'upload unitaire qui passe par le même chemin). Réservé à l'auteur, message
  non supprimé (404 sinon). Un événement `attachment` est publié par pièce
  jointe (même contrat que l'unitaire).
- **Retrait d'une pièce jointe** (`DELETE .../messages/{msg_id}/attachments/{att_id}`,
  auteur uniquement) : fichier + ligne supprimés, republie **`message_updated`**
  (message rafraîchi — un seul type d'événement à gérer côté client). Refusé
  en 422 si c'est le dernier média d'un message sans texte (garde l'invariant
  « texte ou média »).
- **Pagination curseur** : `GET .../messages` accepte `before_id` (en plus de
  `skip/limit`, défaut 50, max 200) — messages strictement antérieurs au
  curseur `(created_at, id)`, ordre stable déterministe, total inchangé, 404
  sur curseur inconnu. Le verrouillage en écriture (`SELECT ... FOR UPDATE`)
  sérialise édition/suppression/uploads concurrents sur un même message.

### Conversations — un seul niveau de lu/non-lu
`Message.read_at` = lu **par l'autre côté**, un seul champ (pas de suivi par
admin individuel). Un admin qui ouvre le fil et appelle `POST .../read` marque
lu **pour toute l'administration** — un seul parent en face, une équipe de
l'autre, le suivi collectif correspond à l'usage réel. `sender_role` est une
**photo** du rôle au moment de l'envoi (pas le rôle actuel de l'expéditeur) :
sert à afficher « Administration » côté parent et à filtrer qui-doit-marquer-lu
sans jointure.

### Accusés de lecture — poussés en temps réel (pas juste au rechargement)
`mark_conversation_read` / `mark_announcement_read` publient un événement Redis
en plus d'écrire en base — le côté qui a envoyé voit le « lu » apparaître sans
recharger :

| Action | Événement | Canaux |
|---|---|---|
| Admin/parent marque une conversation lue | `{"type": "read_receipt", conversation_id, reader_role, message_ids: [...], read_at}` | `messaging:conv:{id}` + `messaging:estab:{id}:admin` |
| Parent marque une diffusion lue | `{"type": "announcement_read", announcement_id, read_count}` | `messaging:estab:{id}:admin` **uniquement** |

La lecture d'une diffusion ne notifie **jamais les autres parents** (non
pertinent pour eux) — seul le compteur admin (« X/Y ont lu ») a besoin d'être
poussé en direct. Testé explicitement : le canal parent ne reçoit rien sur
`announcement_read`.

### Pièces jointes

Une pièce jointe appartient à **un message OU une diffusion, jamais les
deux** — même pattern « double FK nullable + `CHECK`» que
`AttendanceEvent.child_id`/`staff_id`. Upload en **deux temps** (pas dans le
même appel que l'envoi du texte) : le message/l'annonce existe déjà, on y
attache un fichier après coup via un endpoint dédié — ça n'a rien cassé des
endpoints JSON existants (`send_message` reste inchangé). Côté UI le trombone
vit dans la barre de saisie (au-dessus du bouton d'envoi), plus sur chaque
bulle : choisir un fichier crée le message (texte éventuel, corps vide sinon
— `MessageCreateRequest.body` accepte `""`) puis y attache le média dans la
foulée, façon WhatsApp.

- **Stockage local uniquement** (`app/core/storage.py`, backend `local` —
  `STORAGE_BACKEND`/`STORAGE_LOCAL_PATH` étaient déjà dans `Settings` mais
  jusqu'ici inutilisés par aucun module ; celui-ci est le premier à les
  câbler). Nom sur disque = UUID généré, **jamais** le nom original (évite
  collisions et path traversal) ; le nom original n'est conservé qu'en base
  pour l'affichage/téléchargement.
- **Écriture disque hors thread principal** (`asyncio.to_thread`) — ne bloque
  pas la boucle asyncio le temps de l'I/O.
- **Téléchargement authentifié uniquement** : `GET /messaging/attachments/{id}`
  vérifie l'établissement (404 si différent), pour une pièce jointe de
  message que le demandeur est admin OU le parent propriétaire de la
  conversation, et pour une pièce jointe de **diffusion ciblée** que le parent
  est dans le périmètre (404 sinon). **Jamais de fichier servi en statique**
  (pas de `StaticFiles` mount) — un accès direct au chemin de stockage ne
  suffirait à rien voir, toute lecture passe par cette vérification.
- **Validation** : entièrement déléguée à `app/core/media.py` (cf. §
  « Téléversement de médias »). Le TYPE est lu dans les octets — plus de liste
  blanche de MIME — et une image trop lourde est **recompressée** au lieu
  d'être refusée. Plafonds : `MESSAGING_MAX_ATTACHMENT_MB` (30 Mo) et
  `MESSAGING_MAX_VIDEO_MB` (50 Mo, inchangé : tripler la vidéo la ferait
  dépasser le `client_max_body_size 60M` de nginx — cf. § « reverse proxy » —
  et une vidéo n'est pas transcodée, donc son dépassement reste
  un refus). Images, vidéos et PDF sont admis dans les conversations privées
  comme dans les diffusions ; le SVG est refusé partout (XSS).
- **Poussé en temps réel** comme un message : `{"type": "attachment", conversation_id, message_id, ...}`
  sur les mêmes canaux (`messaging:conv:{id}` + `messaging:estab:{id}:admin`),
  ou `{"type": "announcement_attachment", ...}` sur le canal diffusions pour
  une pièce jointe d'annonce.

### Limites connues (hors périmètre de cette version)
- Pas de limitation de débit sur l'envoi de messages/fichiers.
- Les **vidéos ne sont pas transcodées** : au-delà du plafond, c'est un refus
  (cf. § « Téléversement de médias »). Le type, lui, est bien vérifié dans le
  contenu depuis que `app/core/media.py` existe.
- Un seul backend de stockage (local) — `S3`/objet distant non implémenté
  malgré le paramètre `storage_backend` qui l'anticipe.

---

## Module Rapports

Récapitulatif de la vie de l'enfant, rédigé par l'éducatrice de son groupe (ou
un admin), validé par l'admin (ou un staff délégué), publié automatiquement au
parent (portail + email) une fois validé.

### Contenu : les 3 types sont maintenant structurés

`content` est validé contre un schéma Pydantic strict dédié à chaque type
(`DailyReportContent` / `BiMensuelReportContent` / `AnnualReportContent`,
`reports/schemas.py`) — 422 avec le détail des erreurs si non conforme.
`summary` reste accepté mais **optionnel** pour les 3 types (tout est porté
par le contenu structuré).

⚠️ **Le strict ne s'applique qu'au passage vers le parent** (`submit` et
`validate`). L'enregistrement d'un brouillon (`POST /reports`, `PATCH`)
accepte le PARTIEL — un champ manquant ou vide vaut « non rempli », jamais
une erreur : obliger à tout remplir d'un coup interdisait d'enregistrer un
travail en cours. Restent refusés à l'écriture l'incohérent (durée de sieste
sans sieste — l'inverse, sieste sans durée, est juste inachevé) et le
malformé (code d'enum inconnu, température hors 30–43 °C). Le brouillon
stocké ne garde que les valeurs significatives (vide = absent, `False` et
`0` conservés) ; la soumission/validation stocke au passage la version
normalisée (doublons dédupliqués, espaces rognés).
`tests/e2e/test_reports_draft_partial.py` verrouille le contrat, dont le
trou refermé : un admin retouche un soumis SANS restriction de groupe, donc
sans le contrôle strict à la validation il pourrait publier un rapport
vidé.

Cette validation est décidée **dans `_validate_content()`** (service.py), via
une table `_CONTENT_SCHEMA_BY_TYPE = {ReportType: schéma}` — pas de
discriminated union Pydantic globale (toujours pas justifié avec seulement 3
schémas indépendants, chacun avec ses propres règles). Ajouter un futur type
de rapport ne touche que cette table.

#### Contenu du rapport quotidien (`DailyReportContent`)
| Champ | Type | Règle |
|---|---|---|
| `arrival_time` / `departure_time` | `time \| None` | **Pré-remplis automatiquement** depuis les scans du module Présences si non fournis — cf. ci-dessous. Toujours éditables. |
| `health_status` | `bien \| a_surveiller \| malade` | Requis |
| `temperature_arrival` / `temperature_departure` | `float \| None` | Optionnel, borné 30–43°C (repère nonsense — ex. une saisie en Fahrenheit) |
| `health_notes` | `str \| None` | Optionnel |
| `breakfast` / `lunch` / `snack` | `bien_mange \| peu_mange \| rien_mange` | Requis chacun |
| `nap` | `bool` | Requis |
| `nap_duration_minutes` | `int \| None` | **Cohérence imposée** : requis si `nap=true`, doit être absent si `nap=false` (422 sinon) |
| `bath` / `poop` | `bool` | Requis |
| `moods` | `list[Mood]`, ≥1 | Cases cochées (au moins une) ; doublons silencieusement dédupliqués, pas une erreur |
| `activities` | `list[str]`, ≥1 | Saisie une par une côté formulaire (input + bouton « + ») ; espaces rognés, entrées vides écartées, au moins une activité réelle exigée (422 sinon). Les rapports historiques stockent encore une `str` : normalisée en liste à la lecture côté frontend (`normalizeActivities`), jamais migrée en base.
| `behaviors` | `list[BehaviorTag]`, ≥1 | Idem `moods` — dédupliqué automatiquement |
| `highlight` | `str \| None` | Facultatif (« petit fait marquant ») |

#### Contenu du rapport bi-mensuel (`BiMensuelReportContent`)
| Champ | Type | Règle |
|---|---|---|
| `oral_written_language`, `physical_activities`, `artistic_activities`, `math_foundations`, `world_exploration`, `english` | `str`, non vide | 6 champs texte requis (« Activités & apprentissages ») |
| `class_behaviors` | `list[ClassBehavior]`, ≥1 | Cases cochées, dédupliquées |
| `peer_relations` | `list[PeerRelation]`, ≥1 | Idem |
| `emotion_management` | `list[EmotionManagement]`, ≥1 | Idem |
| `teacher_observations` | `str`, non vide | Requis |

> ⚠️ **« Date de début & date de fin »** demandées dans la spec ne sont **pas**
> des champs de `content` : elles correspondent aux `period_start`/`period_end`
> déjà calculés automatiquement (découpage 1–15 / 16–fin de mois). Les
> dupliquer dans `content` créerait une seconde source de vérité pouvant
> diverger de la période réelle du rapport — interprétation à confirmer si le
> besoin réel était des dates librement éditables.
>
> **« Photos & vidéo de la période »** ne sont pas non plus un champ de
> `content` : gérées par le mécanisme générique de pièces jointes du module
> (déjà valable pour tous les types, cf. ci-dessous), pas de code spécifique
> au bi-mensuel nécessaire.

#### Contenu du rapport annuel (`AnnualReportContent`) — bulletin par domaine

6 domaines fixes, chacun noté (`AcquisitionLevel`) **et** commenté par
l'éducatrice — pas de liste libre de domaines, les 6 champs sont nommés :

| Champ | Domaine (libellé) |
|---|---|
| `oral_written_language` | Développement et structuration du langage oral et écrit |
| `physical_activities` | Agir, s'exprimer, comprendre à travers les activités physiques |
| `artistic_activities` | Agir, s'exprimer, comprendre à travers les activités artistiques |
| `math_foundations` | L'acquisition des premiers outils mathématiques |
| `world_exploration` | Explorer le monde |
| `english` | Anglais |

Chaque champ est un objet `DomainAssessment` :
```json
{"rating": "acquis | en_cours_acquisition | a_consolider", "observation": "texte libre, non vide"}
```
`rating` et `observation` sont tous deux **requis** — un domaine sans
observation (422) n'a pas de sens pour un bulletin. Comme pour bi_mensuel, la
période (année civile) est déjà portée par `period_start`/`period_end`, pas un
champ de `content` ; les photos/vidéo réutilisent le mécanisme générique de
pièces jointes.

Tous les enums de cases à cocher/notation (`Mood`, `BehaviorTag`,
`ClassBehavior`, `PeerRelation`, `EmotionManagement`, `AcquisitionLevel` —
6+15+9+5+6+3 valeurs) sont des **codes stables** (ex. `pleasant_day`), jamais
les phrases françaises brutes — même pattern que `PermissionCode`/
`PERMISSION_LABELS` : la base ne dépend jamais du texte affiché, qui peut
changer sans migration. Libellés exposés via `GET /reports/vocabulary` (cf.
plus bas — 8 catégories au total).

#### Pré-remplissage des horaires depuis le module Présences

Si `arrival_time`/`departure_time` ne sont **pas fournis** par le client à la
création d'un `quotidien`, le service interroge `attendance_events` (même
enfant, même `reference_date`) et pré-remplit avec le premier scan `arrival` /
dernier scan `departure` du jour, convertis dans le **fuseau horaire configuré**
de l'établissement (`AttendanceSettings.timezone`, même mécanisme que le
module Présences — UTC par défaut si non configuré). Le « jour » interrogé
est la journée LOCALE (`_local_day_bounds`, pas minuit UTC — un scan de
00h30 heure locale tombait sinon dans la journée UTC précédente).
**Le client reste prioritaire** : une valeur fournie n'est jamais écrasée.

Côté formulaire, le remplissage est aussi **visible avant soumission** :
`useAttendancePrefill` (`lib/reports/`, création + édition d'un brouillon)
interroge `GET /attendance/daily/children?date=` (ou `/daily/my-group` pour
une éducatrice sans `attendance:read`) dès que l'enfant et la date sont
choisis, et renseigne les champs `time` encore vides — une seule fois par
couple enfant/date, jamais d'écrasement d'une saisie manuelle.

### Pièces jointes (photos / vidéos)

Table dédiée `report_attachments` (pas de polymorphisme avec les pièces
jointes de la messagerie — modules indépendants, pas de FK croisée) :
- Upload en **deux temps**, comme la messagerie : le rapport existe déjà
  (JSON), le fichier s'ajoute après via `multipart/form-data`.
- Limite **propre au module** : `REPORTS_MAX_ATTACHMENT_MB` (défaut 50 Mo —
  plus haut que la messagerie car la vidéo est acceptée). Le TYPE est lu dans
  les octets par `app/core/media.py` (cf. § « Téléversement de médias ») : pas
  de liste blanche, une image trop lourde est recompressée, le SVG est refusé.
- **Téléchargement authentifié uniquement**, jamais de fichier servi en
  statique — même principe que la messagerie. Côté parent
  (`GET /reports/mine/{id}/attachments/{id}`), les pièces jointes ne sont
  accessibles **qu'une fois le rapport `validated`** (404 avant, même règle
  que la lecture du rapport lui-même).

### ⚠️ Affichage des médias — le plafond de 10 s du client ne vaut pas ici

Les photos d'un rapport s'affichaient en « image indisponible » chez les
parents. La cause n'était ni le backend ni les droits : `apiClient` impose
`timeout: 10_000`, et ce plafond s'appliquait à TOUT, fichiers compris.

C'est juste pour un appel JSON — une API qui ne répond pas en dix secondes est
en panne — et faux pour un fichier, dont la durée dépend de sa TAILLE et du
DÉBIT, pas de la santé du serveur. Le défaut était donc invisible depuis un
poste de bureau et systématique sur un téléphone.

⚠️ **Le même réglage ne se comporte pas pareil des deux côtés.** Dans Node,
le `timeout` d'axios est une inactivité de socket : un téléchargement lent mais
régulier ne le déclenche jamais. Dans un NAVIGATEUR, il passe par
`XMLHttpRequest.timeout`, qui est un délai FERME sur l'échange entier. Un banc
d'essai en Node conclut donc exactement l'inverse de la réalité — piège vécu en
diagnostiquant ce défaut.

Mesuré dans un vrai navigateur :

| Cas | Avec le plafond | Sans |
|---|---|---|
| 1 photo 8 Mo, lien 10 Mbit/s | passe (6,9 s) | passe |
| 1 photo 8 Mo, lien 3 Mbit/s | **coupée à 10,0 s** | passe (22,5 s) |
| Grille de 4 photos 4 Mo, 10 Mbit/s | **0/4** | 4/4 (13,9 s) |
| Grille de 6 photos 4 Mo, 10 Mbit/s | **0/6** | — |

Une grille partage la bande passante entre ses cases : plus il y a de médias,
plus chacun est lent, et le plafond les fauche TOUS d'un coup. C'est pourquoi le
défaut se voyait sur un rapport chargé et pas sur un rapport à une photo.

`lib/api/blob-request.ts` porte donc la configuration des requêtes de FICHIER —
médias, exports, PDF — avec `timeout: 0`. Zéro plutôt qu'une valeur généreuse :
toute borne finie recrée le même défaut pour quelqu'un dont le lien est plus
lent. ⚠️ Cela valait aussi pour les **exports** (présences, enfants), fabriqués
par le serveur avant l'envoi : dix secondes ne suffisent pas toujours sur une
longue période.

⚠️ **Une vignette de vidéo ne télécharge plus la vidéo.** `<video src="blob:…">`
exige le fichier ENTIER avant d'afficher la moindre image : une case de cent
pixels rapatriait jusqu'à 50 Mo. Contrepartie assumée — la case ne montre plus
une image du film, faute de vignette fabriquée par le serveur.

⚠️ **`!objectUrl` est un état d'ATTENTE, pas une erreur.** Il était traité comme
un échec, donc l'icône « image indisponible » clignotait sur un média
parfaitement valide, le temps d'un rendu. De quoi faire chercher une panne là où
il n'y en a pas.

`AuthMedia` existait en **deux copies identiques** (une pour le blog) : la
seconde a été supprimée, sans quoi chacun de ces correctifs aurait été à faire
deux fois.

### ⚠️ Le reverse proxy plafonnait les envois à 1 Mo

« Impossible de joindre le serveur » en voulant déposer une photo d'enfant. Ni
l'application ni la base : **nginx renvoyait `413 Request Entity Too Large`
au-delà de 1 Mo** — sa valeur par DÉFAUT — sur les deux environnements. Soit en
 dessous de toute photo de téléphone, et très en dessous des plafonds de la
plateforme (30 Mo en messagerie, 50 Mo pour les rapports et le blog).

⚠️ Le 413 n'arrive pas toujours jusqu'à l'écran : nginx ferme la connexion
(`Connection: close`) pendant que le navigateur envoie encore, et celui-ci
signale alors une panne RÉSEAU. L'utilisateur lit donc « Impossible de joindre
le serveur », qui n'évoque en rien un problème de taille. `getApiErrorMessage`
traite désormais le 413 explicitement, pour les cas où la réponse arrive.

**La correction est côté SERVEUR**, hors du dépôt — c'est ce qui la rend
fragile : rien dans le dépôt ne la rappelle, et une réinstallation du VPS la
perdrait sans le moindre signal. D'où ce qui suit.

Le réglage était **absent de toute la configuration** (`grep -rn
"client_max_body_size" /etc/nginx/` ne renvoyait rien), donc nginx appliquait
son défaut. Il vit maintenant dans un fichier à lui, au niveau `http` :

```nginx
# /etc/nginx/conf.d/upload-size.conf
client_max_body_size 60M;
```

- **Au niveau `http`, pas dans un bloc `server`** : les deux environnements
  tournent sur le même nginx, et `conf.d/` les couvre tous les deux d'un coup.
  Un réglage par site serait à refaire pour chacun, donc à oublier pour l'un.
- **60 Mo et non 50** : le plafond le plus haut de la plateforme est 50 Mo
  (rapports, blog), et l'encodage multipart ajoute quelques pour cent au poids
  réel. Un plafond à 50 Mo pile refuserait un fichier de 50 Mo.
- ⚠️ **Un `client_max_body_size` posé dans un `server` ou un `location`
  l'emporterait** sur celui-ci. Le `grep` ci-dessus portait sur TOUT
  `/etc/nginx/` et ne renvoyait rien : aucun des deux sites n'en porte. Mais une
  directive ajoutée plus bas annulerait ce correctif silencieusement.

⚠️ **`nginx -t` ne prouve PAS que le fichier est lu**, seulement que la syntaxe
est bonne : sans `include /etc/nginx/conf.d/*.conf;` dans `nginx.conf`, le test
passerait à l'identique et le plafond resterait à 1 Mo. Vérifié présent (ligne
59), puis prouvé par un envoi RÉEL de 2 Mo à travers le proxy — qui renvoie
422 (l'API refuse le corps) et non 413 (nginx refuse la taille). C'est le seul
contrôle qui distingue les deux.

⚠️ Cette limite a probablement contribué au signalement « certains fichiers
passent, d'autres non » — attribué à l'époque au seul MIME déclaré. Les deux
causes étaient réelles et indépendantes : le type lu dans les octets a réglé la
première, celle-ci restait entière. Une petite image passait, une photo de
téléphone non.

### ⚠️ Un transfert de fichier n'a pas de délai — dans les DEUX sens

Le plafond de 10 s du client avait été levé pour les TÉLÉCHARGEMENTS
(`BLOB_REQUEST`), et le raisonnement s'arrêtait là : les douze points d'ENVOI
gardaient le plafond. Or l'envoi est le pire des deux cas — le débit montant
d'un abonnement mobile est couramment trois à dix fois plus faible que le
descendant, donc une photo de 4 Mo qui descend en six secondes en met trente à
remonter.

`UPLOAD_REQUEST` (`lib/api/file-transfer.ts`, qui remplace `blob-request.ts`)
couvre les douze. Sans cela, corriger nginx aurait simplement déplacé l'échec :
même message, autre cause.

### ⚠️ Les pages de DÉTAIL n'acceptaient qu'un fichier à la fois

Signalé par un établissement : impossible de joindre plusieurs photos à un
rapport bi-mensuel. Sur iOS, le sélecteur se referme sur la première photo
touchée — il n'offre **aucune** sélection multiple quand l'`input` ne porte pas
`multiple`.

Le défaut n'était pas isolé, et sa forme est instructive : **les pages de
CRÉATION l'avaient, les pages de DÉTAIL non** — alors que les deux alimentent le
même objet. Quatre foyers, découverts d'un coup en relevant tous les
`type="file"` du projet :

| Écran | Création | Détail (avant) |
|---|---|---|
| Rapport — pièces jointes | lot | **un seul** |
| Article de blog — médias | lot | **un seul** |
| Dossier d'inscription enfant | lot | **un seul** |
| Galerie du site vitrine | — | **un seul** |

C'est le détail qui compte le plus, pas la création : les photos d'une journée
arrivent APRÈS la rédaction — c'est la raison même pour laquelle le `submitted`
a été ouvert au staff. Le cas le plus fréquent était donc le seul mal servi.

`lib/api/upload-many.ts` porte la boucle, une fois pour les quatre :

- **Séquentiel, jamais en parallèle.** Les envois simultanés se partagent le
  débit MONTANT, déjà trois à dix fois plus faible que le descendant sur un
  abonnement mobile : les lancer ensemble ne va pas plus vite et retarde le
  premier résultat. C'est le raisonnement INVERSE d'une grille de vignettes, où
  le parallélisme sert l'affichage — d'où le risque de transposer l'un à l'autre.
- **Un échec n'arrête pas les suivants**, et le bilan est DIT (`common.uploads.*`,
  pluriels ICU). Sur dix photos, la neuvième qui passe mal ne doit pas faire
  perdre la dixième, et un envoi partiel annoncé comme un succès laisserait
  l'utilisateur ignorer ce qu'il doit reprendre.
- **Les fichiers douteux sont écartés un par un**, pas la sélection entière : un
  intrus parmi dix ne doit pas faire tout recommencer.
- `ACCEPT_MEDIA` (`lib/utils/uploads.ts`) remplace la chaîne `image/*,video/*,…`
  qui vivait en littéral dans quatre fichiers — une extension ajoutée à l'un ne
  l'était pas aux autres, et une extension manquante GRISE le fichier dans le
  sélecteur sans rien signaler.

Les quatre appels passent déjà par `UPLOAD_REQUEST` (aucun plafond de délai),
sans quoi une série de photos de téléphone se serait fait couper en route.

Prouvé par sabotage (cf. [[lint-guards-must-fail-first]]) : rendu parallèle, le
contrôle de simultanéité tombe ; arrêté au premier échec, trois contrôles
tombent ; en retenant la dernière erreur au lieu de la première, celui qui la
vise tombe.

### Vignettes — `?thumb=true` sur les onze endpoints de média

Retirer le plafond rendait l'affichage possible ; il restait **cher**. Une image
n'est recompressée au téléversement qu'au-dessus du plafond du module (50 Mo
pour les rapports), donc une photo de téléphone est stockée TELLE QUELLE, et
chaque case de grille téléchargeait l'ORIGINAL — 30 médias par page de galerie
parent, soit des dizaines de Mo du forfait du parent pour une page de
miniatures.

`app/core/thumbnails.py` fabrique une vignette JPEG (côté long 480 px,
qualité 72) **à la demande**, puis la garde dans `media/_derived/`. Mesuré sur
les vraies images du dépôt : **~40 Ko par vignette, 4 à 74× plus léger** selon
l'original — davantage encore sur une photo de téléphone.

- **À la demande, pas au téléversement** : les médias déjà en ligne en
  bénéficient sans reprise de données, et changer la taille ne demande que de
  vider `_derived/` — le nom du dérivé (`VARIANT`) porte la taille, donc le
  cache s'invalide tout seul si elle change.
- **Écriture atomique** (fichier temporaire puis renommage) : une grille demande
  douze vignettes d'un coup, c'est le cas NORMAL. Une écriture directe
  laisserait une autre requête servir un fichier à moitié écrit — image
  tronquée, et mise en cache pour de bon.
- **Dégradation volontaire** : vignette impossible (vidéo, PDF, image
  illisible) → on sert l'ORIGINAL. L'appelant n'a jamais à savoir si un fichier
  est « vignettable » ; au pire la case est lourde, jamais vide.
- **Les dérivés suivent l'original** : `storage.delete_file` les supprime aussi.
- **`Cache-Control`** sur tous les médias : un média ne change jamais pour un
  identifiant donné, il est remplacé par un autre avec un autre identifiant.
  `private` pour l'espace connecté (données authentifiées), `public` pour le
  site vitrine. Sur un forfait mobile, ne pas retélécharger compte autant que la
  vignette.
- **Un seul helper** (`app/core/media_serving.py`) pour les onze endpoints des
  cinq modules. Les ajouter onze fois, c'était onze occasions de n'en faire
  que dix — ce qui est exactement ce qui était arrivé à la validation des
  téléversements avant `media.py`.

⚠️ **Ce qui diffère d'un module à l'autre, c'est le NOM de la clé de stockage**
(`storage_key`, `cover_storage_key`). Une faute de frappe ne se verrait qu'à
l'exécution, sur ce module-là seulement : `test_media_thumbnails.py` couvre donc
deux modules distincts, pas seulement les rapports.

⚠️ **Côté frontend, la vignette et l'original sont deux fichiers différents** et
doivent avoir des clés de cache DISTINCTES. Les confondre ferait enregistrer la
vignette à la place de la photo — dans la messagerie, le même blob servait
l'aperçu ET l'enregistrement, donc le bouton « enregistrer » va désormais
chercher l'original explicitement. Les grilles demandent
`thumb` (`lib/media/thumb.ts` côté public, un drapeau sur les API
authentifiées) ; les visionneuses plein écran gardent l'original.

Le **site vitrine** en bénéficie aussi : ses `<Image unoptimized>` servaient
l'original jusque pour une miniature de 48 px.

### Téléchargement PDF (rapport annuel uniquement)

Le parent peut télécharger le **bulletin annuel** en PDF (`GET
/reports/mine/{id}/pdf`) — pas les autres types, dont la mise en page
« bulletin par domaine » n'a pas de sens (422 si appelé sur un `quotidien`/
`bi_mensuel`). Réservé au parent (comme tout `/mine/*`), mêmes règles de
visibilité que le rapport lui-même (`validated` uniquement, sinon 404).

- Génération via **reportlab** (`reports/pdf.py`, `render_annual_report_pdf`)
  — rendu synchrone (bloquant), appelé via `asyncio.to_thread` depuis le
  service pour ne pas bloquer la boucle événementielle asyncio.
- Une table (domaine / notation / observation), un en-tête
  (établissement, enfant, période) — pas de template Jinja2/HTML→PDF : mise en
  page simple, reportlab suffit sans dépendance système supplémentaire
  (contrairement à weasyprint qui nécessite cairo/pango).
- `Content-Disposition: attachment` — le fichier est bien téléchargé, pas
  affiché inline dans le navigateur.

### ⚠️ Lecture d'un rapport : des LISTES, pas des pastilles

Les activités et les comportements s'affichaient en pastilles. Sur un
téléphone, leur texte était **coupé** — un établissement l'a signalé depuis le
portail parent.

La cause n'était pas dans l'écran mais dans le composant partagé : la base de
`badgeVariants` impose `h-5` (hauteur FIXE) **et** `overflow-hidden`. Les
appelants posaient bien `whitespace-normal break-words`, le texte passait bien à
la ligne — et se faisait couper à vingt pixels. L'appelant voyait ses classes
appliquées ; c'est la base qui gagnait. `h-5` est devenu `min-h-5` : rien ne
change pour une pastille d'une seule ligne, celles qui débordent grandissent.

Mais la forme était aussi en cause, et c'est le fond de la correction : un
comportement monte à **58 caractères** (« A eu besoin d'être accompagné(e) dans
certaines activités. ») et une activité est du **texte libre**, donc sans
limite. Une pastille étiquette ; passée à trois lignes elle n'étiquette plus
rien. Les deux sont donc des listes — numérotée pour les activités (la
numérotation était écrite À LA MAIN dans le libellé, « 1-… » ; c'est la liste
qui la porte), à puces pour les comportements.

Les **humeurs restent des pastilles** : onze caractères et un émoji, c'est
exactement ce pour quoi la forme est faite. Même raisonnement pour les
vocabulaires du bi-mensuel (18 à 39 caractères), que le `min-h-5` protège
désormais s'ils venaient à déborder.

Vérifié à 375 px : aucun élément coupé, aucun débordement horizontal. Le
`min-h-5` a été prouvé par sabotage — remis à `h-5`, la pastille n'affiche plus
que 18 px sur les 27 nécessaires.

### ⚠️ Les RETOURS À LA LIGNE d'une éducatrice, et le titre d'un domaine

Deux signalements du même écran — la lecture d'un rapport par le **parent**,
qui est le seul à voir `ContentView` pour le quotidien et le bi-mensuel (un
admin peut corriger à tout statut, donc son écran affiche le FORMULAIRE).

**1. Les retours à la ligne étaient avalés.** Les éducatrices rédigent en
paragraphes ; un navigateur rend un `\n` comme une espace, donc trois
paragraphes arrivaient au parent en un bloc, les phrases recollées bout à bout.
Le texte était bien là, entier, simplement illisible — aucun écran, aucun test
et aucun type ne pouvait le signaler.

La convention existait depuis toujours partout où la plateforme affiche de la
prose saisie : diffusions, messages, et jusqu'au `summary` d'un rapport, deux
cartes au-dessus. **Le contenu STRUCTURÉ des rapports était le seul endroit qui
ne la suivait pas** — parce qu'il a été écrit comme une liste de CHAMPS (une
étiquette, une valeur) et qu'un champ se pense court. `Prose`
(`content-view.tsx`) porte la règle pour les notes de santé, le fait marquant,
les six domaines du bi-mensuel, les observations de l'enseignante et
l'observation d'un domaine du bulletin annuel ; `Field` et les puces d'activité
la portent aussi, inoffensive sur une valeur d'une ligne.

`pre-wrap` et non `pre-line`, comme les quatre autres foyers : une éducatrice
qui indente une liste à la main a voulu cette indentation.

⚠️ **Le PDF du bulletin annuel avait le MÊME défaut**, et un second avec lui.
reportlab lit du mini-HTML : un saut de ligne y vaut une espace, exactement
comme dans un navigateur. `_prose()` (`reports/pdf.py`) pose donc des `<br/>`
— et **échappe**, ce que ce document ne faisait nulle part, pas même pour le
nom de l'enfant, alors que l'export des présences échappe depuis toujours. Un
« & » dans une observation partait tel quel dans le balisage. L'ordre compte :
échapper d'abord, poser les `<br/>` ensuite.

**2. Le titre d'un domaine se confondait avec son contenu** (bi-mensuel). Les
six domaines étaient annoncés par un libellé de douze pixels en gris posé
juste au-dessus du texte : on ne voyait plus où un domaine s'arrêtait. C'est
le pire cas possible de cette forme — les libellés sont des PHRASES
(« Développement et structuration du langage oral et écrit »), donc eux-mêmes
longs de plusieurs mots, et le corps en dessous est du texte libre de plusieurs
paragraphes. Le quotidien, lui, avait ses sections bordurées à bandeau de titre
depuis le chantier précédent.

Le bi-mensuel les reprend telles quelles : un `<Section>` par domaine, et un
aussi pour les trois groupes de pastilles et les observations. **Le bandeau
BORNE le domaine au lieu de le précéder** — c'est tout ce qu'une étiquette ne
pouvait pas faire.

Vérifié dans un vrai navigateur, sur le portail du parent, à 1050 px et à
375 px : `white-space: pre-wrap` effectif, paragraphes séparés, titres repliés
sur deux lignes sans débordement horizontal (`scrollWidth === clientWidth`).

### Trois types, affectés par département (pas globalement)

```
ReportType : quotidien | bi_mensuel | annuel
```

Un département peut avoir **plusieurs types actifs simultanément** (ex:
quotidien + annuel, mais pas bi-mensuel). Un rapport ne peut être créé que si
son type est activé pour le département de l'enfant — sinon 422. Table
`department_report_types`, gérée par `reports:write`.

### Périodes — calculées automatiquement, jamais saisies à la main

À partir d'une `reference_date` (défaut aujourd'hui, ne peut pas être dans le
futur) :
| Type | Période | Exemple de `period_label` |
|---|---|---|
| `quotidien` | Le jour lui-même | « 20 juillet 2026 » |
| `bi_mensuel` | 1–15 ou 16–fin de mois (bi-mensuel = **deux fois par mois**, pas « tous les deux mois ») | « 16–31 juillet 2026 » |
| `annuel` | Année civile complète | « Année 2026 » |

Contrainte `UNIQUE(child_id, report_type, period_start)` : empêche deux
rapports du même type, pour le même enfant, sur la même période (409 sinon) —
la période elle-même sert de garde-fou anti-doublon, pas besoin de logique
applicative séparée.

### Circuit de validation — machine à états

```
draft ──submit──> submitted ──validate──> validated (publié au parent)
  ▲                    │
  └──────reject────────┘  (avec motif, conservé dans rejected_reason)
```

- **Modifiable** : l'**admin à tout moment** — même `validated`, même déjà lu
  par le parent (le statut ne change pas, aucune re-notification ; le parent voit
  le contenu corrigé à sa prochaine visite). Y compris les **dates** :
  `PATCH {reference_date}` recalcule `period_start`/`period_end`/`period_label`
  (n'importe quel jour de la période visée convient), avec les mêmes gardes
  qu'à la création — pas de futur (422), pas de doublon sur la période cible
  (409, le rapport lui-même exclu). **Les dates sont admin seul, à tout
  statut** (403 pour le staff, même sur son brouillon) : déplacer un rapport
  dans le temps change sa place dans le calendrier, ce n'est pas un geste
  d'éducatrice. Côté écran, la date s'édite dans la carte d'en-tête du détail
  (admin uniquement). Le **staff** le peut tant que le
  rapport n'est pas `validated` : `draft`, `rejected` **et `submitted`**. Les
  médias suivent exactement la même règle (`POST`/`DELETE .../attachments`), via
  l'unique garde `_ensure_mutable`.
  ⚠️ **Le `submitted` a été ouvert au staff sur décision explicite de
  l'utilisateur**, après un signalement de l'établissement : les photos d'une
  journée arrivent souvent après la rédaction, et s'arrêter à la soumission
  obligeait à faire REJETER le rapport pour chaque photo oubliée. La frontière
  est donc la **validation**, qui est le moment où le parent découvre le
  rapport : avant, rien ne lui a échappé ; après, modifier reviendrait à changer
  sous ses yeux ce qu'il a déjà lu, sans qu'il en soit prévenu.
  Contrepartie assumée : un validateur peut voir le contenu bouger pendant sa
  relecture. Le staff ne peut toujours pas **resoumettre** un rapport déjà
  soumis — la décision reste au validateur.
- **Soumissible** depuis `draft` ou `rejected` (`rejected_reason` est effacé au
  moment de la resoumission — la prochaine décision de l'admin repart neuve),
  **si et seulement si le contenu est COMPLET** (422 sinon, avec le détail
  champ par champ) — y compris pour l'admin, dont la soumission publie
  immédiatement. Côté écran, « Enregistrer » contourne la validation Zod
  stricte (`getValues()`, le backend fait foi) quand « Soumettre » la garde ;
  une mention sous les boutons le dit (`form.partialDraftHint`).
- **Supprimable** (hard delete) **seulement en `draft` jamais soumis** — dès
  qu'un rapport a été soumis une fois, son historique est conservé.
- **Qui peut créer/modifier/soumettre** (`reports:write`, cumulatif avec la
  règle métier ci-dessous — la permission RBAC ouvre l'accès au module, la
  règle de groupe restreint ensuite QUELS enfants) :
  - **Éducatrice (staff)** : uniquement les enfants de son **propre groupe**
    (`Group.educatrice_id == current_user.id`, vérifié via `child.group_id`,
    PAS une vérification redondante de `staff_type` — la direction d'un
    groupe implique déjà `staff_type=educateur`, imposé à l'assignation dans
    le module Organisation).
  - **Admin** : n'importe quel enfant de l'établissement, sans restriction de
    groupe.
- **Qui valide/rejette** (`reports:validate`, **délégable** via RBAC — admin
  d'office, ou un staff de confiance type Directrice/Assistante de direction) :
  n'importe quel rapport `submitted` de l'établissement, sans restriction de
  groupe (contrairement à la création).
- **Qui VOIT quoi (lecture)** : garde d'entrée en OU — admin, ou staff porteur
  d'au moins une permission du module (read, write ou validate) ; la sidebar
  affiche le module dès une permission, la garde ne peut pas être plus étroite
  (« page visible, données 403 » sinon). Périmètre ensuite :
  - groupe(s) mené(s) en intégralité (tous statuts) ;
  - **plus**, pour un porteur de `reports:validate` (ex. directrice SANS groupe
    mené, cas réel) : le soumis/validé de **tout** l'établissement — sinon le
    rôle validateur serait inutilisable (la validation elle-même est sans
    restriction de groupe). Les brouillons/rejetés d'autrui restent invisibles.

### ⚠️ Le périmètre d'une éducatrice suit le groupe ACTUEL de l'enfant

Signalé par un établissement, sur le **bi-mensuel** : « Un rapport bi_mensuel
existe déjà pour cette période » alors qu'aucun rapport n'était visible nulle
part. Le rapport existait — l'unicité porte sur `(child_id, report_type,
period_start)` — mais la lecture testait `reports.group_id`, **figé à la
création**. Deux rapports fantômes en découlaient :

1. un **admin** rédige pour un enfant pas encore affecté à un groupe :
   `group_id` reste NULL, et plus aucune éducatrice ne verra ce rapport, même
   après l'affectation de l'enfant ;
2. un enfant **change de groupe** : ses rapports de la période en cours restent
   accrochés à l'ancien.

Dans les deux cas, l'éducatrice se heurtait à un 409 pour un rapport qu'elle ne
pouvait ni voir, ni ouvrir, ni reprendre — seul un admin pouvait le débloquer.
⚠️ **C'est le bi-mensuel qui le révèle** : sa période couvre une quinzaine, donc
une affectation tardive ou un changement de groupe tombe DANS la période d'un
rapport déjà écrit. Un quotidien n'offre qu'une journée pour ça, et l'annuel au
plus un rapport par an.

`_led_scope_clause` (liste) et `_staff_leads_report_child` (gardes unitaires)
testent donc le groupe du rapport **OU** le groupe actuel de l'enfant. La photo
est conservée en plus du groupe actuel, volontairement : une éducatrice garde
accès à ce qu'elle a écrit pour un enfant qui a depuis quitté son groupe.

⚠️ Au passage, la branche « validateur délégué » de `_authorize_read` était
**imbriquée** dans `if report.group_id` : un rapport soumis sans groupe n'était
ouvrable par aucun validateur. Elle est désormais au même niveau.

⚠️ **Le message du 409 nomme la période et l'état du rapport qui bloque** —
« Un rapport bi-mensuel existe déjà pour la période « 1–15 octobre 2026 »
(brouillon) ». Sans ça le blocage reste illisible : une date de référence du 3
ou du 14 octobre désigne la même quinzaine, et la liste s'ouvre sur la pastille
« Soumis » quand le rapport qui bloque est presque toujours un BROUILLON. Le
code brut du type (`bi_mensuel`) y était en outre interpolé tel quel, d'où
`reports.status.*` et l'usage de `reports.types.*` dans les deux catalogues.

### ⚠️ Après une validation, on revient LÀ D'OÙ L'ON VIENT

Signalé par un établissement : après avoir validé un rapport bi-mensuel, l'admin
était renvoyé à la racine de la liste, **qui rouvre l'onglet « Quotidien »**. Il
devait donc re-naviguer à chaque validation — et il en enchaîne des dizaines.
Ses filtres aussi étaient perdus.

La cause n'était pas la redirection mais l'ÉTAT : les onglets de type et les
pastilles de statut vivaient en `useState`, donc rien ne survivait à une
navigation. `list-params.ts` les porte désormais **dans l'URL**
(`?type=&status=&q=`) ; le lien vers le détail recopie cette requête dans un
paramètre `from`, et le détail y revient après enregistrement, validation ou
suppression — ainsi que par le lien « Retour à la liste ».

Effets de bord gratuits : le lien devient partageable, et le retour arrière du
navigateur retrouve le bon écran.

⚠️ `from` vient de la BARRE D'ADRESSE. `reportsBackHref` n'y obéit que s'il
désigne bien la liste des rapports — sans quoi un lien piégé ferait sortir du
site au moment où l'on clique « retour », juste après avoir validé quelque
chose. Un `startsWith` seul ne suffirait pas : « /dashboard/admin/reportsXYZ »
le satisferait.

⚠️ **Trois états de cet écran étaient restés en arrière**, et la cinquième
pastille portait les deux premiers : la **date** de « Non soumis », qui a son
PROPRE sélecteur, et sa recherche ; plus la **page** et le mode d'affichage des
quatre autres. Un correctif qui ne traite que ce qu'on voit d'abord laisse
derrière lui exactement ce qui se voit le moins — ici, le filtre qui demandait
le plus de clics à reposer. `?date=&skip=&view=` les rejoignent donc dans
`list-params.ts`.

⚠️ **La date par défaut est VIDE, pas « aujourd'hui »**. Graver la date du jour
dans tous les liens fabriqués ce jour-là ferait afficher la veille à qui
rouvrirait le lien le lendemain — un filtre que personne n'a demandé. Vide se
lit « aujourd'hui », quel que soit le jour où l'on relit.

### ⚠️ Auto-publication quand l'auteur est admin — et ce que l'écran doit en dire

Quand `POST /reports/{id}/submit` est appelé par un **admin**, le rapport est
**validé et publié immédiatement dans le même appel** — pas de détour par
`submitted` en attente d'un validateur : personne n'est « au-dessus » de
l'admin pour approuver son propre rapport, l'aller-retour serait artificiel.
Décision explicitement confirmée avec l'utilisateur avant implémentation
(alternative envisagée : passer quand même par le circuit standard — écartée).
Un rapport soumis par un **staff** suit le circuit complet normal.

⚠️ **L'interface doit le DIRE, sinon la décision devient un piège.** Le bouton
portait « Soumettre » pour tout le monde et le toast annonçait « Rapport
soumis » — un établissement a publié le rapport d'un enfant en croyant
enregistrer ses modifications, et l'a découvert au statut. Pour un admin, le
bouton dit donc « Valider et publier », demande confirmation (les parents sont
prévenus par email et notification, c'est irréversible de leur point de vue), et
le toast lit le statut que l'API renvoie au lieu de le supposer. Même traitement
sur l'écran de création. Sous test : `test_reports_attachment_rules.py`.

### ⚠️ Les médias suivent la règle du contenu — l'écran aussi

`POST/DELETE /reports/{id}/attachments` passent par `_ensure_mutable`, comme le
contenu : une seule garde, donc aucun moyen que les deux divergent.

La carte des médias de l'écran de détail, elle, n'avait **aucune garde de
statut** : une éducatrice voyait « Ajouter une photo » sur un rapport qu'elle ne
pouvait plus toucher, cliquait, et recevait un 409. Vu de l'établissement, ça
ressemblait à un problème sur son compte — d'autant que l'admin, lui, réussit
toujours. Le formulaire du contenu juste au-dessus se cachait déjà ; seule cette
carte avait été oubliée.

Elle affiche désormais, à la place du bouton, la raison (le parent a déjà reçu le
rapport). Masquer sans expliquer laisserait la même question sans réponse.
⚠️ `isEditable` côté écran doit rester aligné sur `_ensure_mutable` côté API,
sinon on retombe exactement sur ce défaut : un bouton visible qui échoue.

### Publication — portail parent + email (best-effort)

À la validation (explicite par un validateur, ou automatique si auteur=admin) :
- Le rapport devient visible via `GET /reports/mine/list` (parent) — **jamais**
  avant `validated` : un parent ne voit ni brouillons, ni rapports soumis, ni
  rejetés, seulement l'état final.
- Tous les comptes parents assignés à l'enfant (`child.parents`) reçoivent un
  email (`reports/templates/report_available.html`).
- **Best-effort, comme la messagerie (pas comme le mot de passe temporaire)** :
  un échec d'envoi est journalisé, jamais bloquant — le rapport reste
  consultable sur le portail indépendamment de la délivrance de l'email
  (contrairement au mot de passe temporaire, qui EST le seul canal de
  délivrance et bloque donc la création si l'email échoue, cf. module Parents).

### ⚠️ Valider ne doit pas attendre le facteur — « Impossible de joindre le serveur »

Un établissement a signalé des erreurs « Impossible de joindre le serveur » à
la soumission et à la validation, surtout sur les **bi-mensuels**. Ce n'était
pas le réseau : ce message est celui que `getApiErrorMessage` affiche quand il
n'y a **aucune réponse**, ce qui inclut le délai d'attente d'`apiClient` —
**10 s** pour tout appel JSON.

En face, la requête attendait du travail que rien ne bornait utilement :

| Travail tenu par la requête | Plafond réel AVANT |
|---|---|
| Un email **par parent**, séquentiel | **60 s chacun** — défaut d'`aiosmtplib`, jamais surchargé |
| Un push **par appareil** | **10 000 s** — défaut de `pywebpush` |
| La traduction du contenu sur `PATCH` | 20 s (`TRANSLATION_TIMEOUT_SECONDS`) |

⚠️ **Le défaut n'est pas l'erreur affichée, c'est ce qu'elle cache.** Mesuré
sur l'installation réelle, avec un envoi ralenti à 12 s : côté navigateur
`net::ERR_ABORTED` et le toast d'échec ; côté serveur, au même instant,
`statut = validated` — **le rapport était publié et le parent prévenu**.
L'admin lit donc un échec sur une action réussie et irréversible, et son
second clic récolte un **409 « Seul un rapport soumis peut être validé »**, qui
n'a aucun sens pour lui.

**Pourquoi le bi-mensuel d'abord** : ses **sept** champs de texte libre sont
tous **obligatoires**, c'est donc toujours la charge de traduction maximale. Un
quotidien n'en a que trois, courts et facultatifs.

Quatre corrections, et il les faut toutes :

1. **L'email et le push partent EN FOND** (`app/core/background.py`). Ce qui
   exige la base est lu pendant la requête ; le réseau se déroule après la
   réponse. Même patron que les diffusions, pour la même raison.
2. **Le push passe par la porte du module Notifications**
   (`send_push_to_establishment_parents`) au lieu de la boucle recopiée dans
   `reports/service.py`, qui faisait une requête d'abonnements par parent et
   n'avait ni envoi en fond ni retrait des abonnements morts.
   ⚠️ Le corps est rendu **langue par langue** (`body_by_locale`) : le libellé
   de période en dépend, donc `body_params` mettrait « 1–15 octobre 2026 »
   dans un push anglais.
3. **Les plafonds des bibliothèques sont posés** : `MAIL_TIMEOUT_SECONDS`
   (20 s) et `PUSH_TIMEOUT_SECONDS` (10 s). Une tâche de fond qui attend une
   minute par message reste une tâche qui n'avance pas.
4. **Les écritures de rapport ont leur propre plafond client**
   (`WRITE_REQUEST`, 30 s, `lib/api/client.ts`) : elles attendent encore la
   traduction, qui reste dans la requête. Dix secondes conviennent à une
   lecture, pas à une écriture qui appelle un service tiers.

`tests/e2e/test_reports_validation_flow.py` verrouille les quatre, et les
quatre sabotages tombent : envoi remis dans la requête (latence), `try/except`
par destinataire retiré (le second parent n'est plus servi), retouche d'un
soumis refusée, plafond SMTP retiré (60 s réapparaît).

⚠️ **Conséquence assumée** : la requête ne connaît plus l'issue de ce qu'elle
n'attend pas. Elle ne rapporte que des envois PROGRAMMÉS — c'est le prix de ne
plus la faire attendre, et c'est acceptable parce que ce canal est
best-effort. Un mot de passe temporaire, lui, continue de bloquer : il n'existe
que dans son email.

### ⚠️ Valider ENREGISTRE d'abord — une correction de relecture ne se perd pas

Second signalement, même écran. L'admin retouche un rapport pendant sa
relecture — c'est le but de l'écran, le `submitted` ayant été ouvert pour ça —
puis clique « Valider et publier ». La mutation n'envoyait que l'identifiant :
**la correction était perdue, le rapport partait au parent avec l'ancien
texte, et le toast annonçait un succès.** Reproduit dans un vrai navigateur,
puis lu en base.

Le bon enchaînement existait déjà juste au-dessus : `submitMutation` fait
`update` puis `submit` **depuis toujours**. La validation était le seul des
trois gestes à ne pas le suivre.

- **On n'enregistre que si le formulaire a CHANGÉ.** Un `PATCH` systématique
  relancerait la traduction (elle se déclenche sur toute écriture dont le
  texte diffère) et réécrirait un rapport que l'admin n'a pas touché.
- **Rien de changé → on valide tel quel, sans validation stricte** : le
  contenu est déjà passé par la porte de la soumission, et un rapport ancien
  n'a pas à buter sur un schéma durci depuis. **Quelque chose a changé → même
  exigence de complétude que « Soumettre »**, puisque valider publie de la
  même façon.
- ⚠️ **`formState` de React Hook Form est un PROXY : `isDirty` doit être lu
  PENDANT LE RENDU.** Lu seulement dans le gestionnaire de clic, il garde la
  valeur du rendu précédent — faux — et la validation conclut qu'il n'y a rien
  à enregistrer. Première version du correctif écrite ainsi : vérifiée dans un
  vrai navigateur, **aucun `PATCH` n'était émis et la correction se reperdait
  à l'identique**. Ni `tsc` ni le build ne voient ce défaut.
- ⚠️ **« Enregistrer » ne quitte plus l'écran.** On enregistre au milieu d'une
  relecture pour ne pas perdre son travail, pas pour en sortir ; l'écran
  éjectait vers la liste, qu'il fallait rouvrir à chaque sauvegarde
  intermédiaire. « Soumettre », juste à côté, restait déjà en place : c'est
  « Enregistrer » qui était l'exception. Le formulaire est **reposé sur les
  valeurs écrites** (`reset`), sinon `isDirty` resterait vrai et la validation
  croirait avoir encore quelque chose à enregistrer.

### ⚠️ Le renouvellement de jeton pendant une longue relecture

Deux faiblesses de `lib/api/client.ts`, du même signalement (« après un long
moment passé sur le rapport ») :

- **`_retry` ne se posait pas sur le chemin de la FILE D'ATTENTE.** Une requête
  rejouée avec le jeton frais qui reçoit malgré tout un 401 repassait dans
  l'intercepteur, ne voyait plus de renouvellement en cours et en déclenchait
  un **second**, avec un jeton de rafraîchissement déjà rotaté donc révoqué :
  session vidée, retour à l'écran de connexion, **saisie perdue**. C'est
  exactement le scénario de l'admin qui reste longtemps sur un rapport —
  plusieurs requêtes expirent alors ensemble et une seule renouvelle.
- **L'appel de renouvellement n'avait aucun plafond** (`axios.post` nu, qui
  n'hérite ni des intercepteurs ni du délai). Un réseau muet laissait
  `isRefreshing` à vrai indéfiniment : toutes les requêtes suivantes
  s'empilaient dans la file et plus rien n'aboutissait ni n'échouait.

### Endpoints
```
GET/POST/DELETE /api/v1/reports/settings/departments/{id}/types[/{report_type}]  # GET : lecture ouverte (reports:read OU reports:write — le formulaire de création en a besoin) ; POST/DELETE : ADMIN uniquement (non délégable — une éducatrice porte reports:write mais ne configure pas les types actifs)

GET    /api/v1/reports/vocabulary         # reports:read — libellés (mood, behavior_tag, ...) DANS LA LANGUE DE L'APPELANT
                                          #   ⚠️ la locale doit faire partie de la clé de cache côté frontend
POST   /api/v1/reports                    # reports:write (+ règle de groupe pour le staff)
GET    /api/v1/reports                    # garde OU (read/write/validate) — scope auto par groupe si staff, + soumis/validé partout si reports:validate ; ?search= (nom/prénoms/matricule)
GET    /api/v1/reports/missing            # reports:read — NON SOUMIS pour la période contenant la date (?report_type=, défaut quotidien ; date défaut aujourd'hui, jamais future) : seuls les enfants ACTIFS dont le DÉPARTEMENT a ce type activé comptent (cohérent avec la création) ; l'admin voit d'un coup d'œil qui n'a rien soumis sans croiser les absences ; staff = ses groupes uniquement. has_draft = brouillon/rejeté en cours. Côté UI : 5e pill « Non soumis » sous chaque onglet de type (avec sélecteur de date)
GET    /api/v1/reports/{id}
PATCH  /api/v1/reports/{id}               # admin : tout statut ; staff : draft/rejected — revalide le contenu
DELETE /api/v1/reports/{id}               # draft jamais soumis uniquement
POST   /api/v1/reports/{id}/submit        # admin → auto-validé ; staff → submitted
POST   /api/v1/reports/{id}/validate      # reports:validate
POST   /api/v1/reports/{id}/reject        # reports:validate — body {reason}
POST   /api/v1/reports/{id}/attachments               # reports:write — multipart (même règle de statut que PATCH)
DELETE /api/v1/reports/{id}/attachments/{attachment_id}  # retrait d'un média (même règle de statut que PATCH)
GET    /api/v1/reports/{id}/attachments/{attachment_id}

GET    /api/v1/reports/mine/list          # parent — rapports VALIDÉS de ses enfants
GET    /api/v1/reports/mine/{id}
POST   /api/v1/reports/mine/{id}/read
GET    /api/v1/reports/mine/{id}/attachments/{attachment_id}
GET    /api/v1/reports/mine/{id}/pdf      # bulletin annuel uniquement — 422 sur les autres types
```

> ⚠️ Chemins parent sous `/mine/list` et `/mine/{id}` (pas `/mine` seul), et
> `/vocabulary` placé **avant** `/{report_id}` dans le router — évite toute
> ambiguïté de routage (segments différents pour `/mine/*`, ordre de
> déclaration pour `/vocabulary` vs `/{report_id}` puisqu'ils ont la même
> forme à un segment). Vérifié explicitement au chargement de l'app à chaque
> ajout de route dans ce module.

### Isolation
Toutes les opérations sont bornées à `establishment_id`. Un rapport d'un autre
établissement → **404** partout (admin comme staff), cohérent avec tous les
autres modules.

---

## Module Annuaire (directory)

Porte **unique** des sélecteurs : les listes déroulantes, les filtres de
périmètre et les recherches « choisir une personne ». Aucune table, aucun
modèle — des requêtes en lecture sur `children`, `users` et la hiérarchie.

### ⚠️ Pourquoi il existe — un couplage qui n'apparaissait nulle part

Signalé par l'établissement : une **assistante de direction** à qui les
présences avaient été confiées ne pouvait pas générer les badges QR des
enfants ni du personnel. La permission disait « générer les badges » et le
backend l'autorisait ; c'est le **sélecteur de personne** qui appelait
`/children` et `/staff`, donc exigeait `children:read` / `staff:read`. Liste
vide, aucun badge imprimable, et rien à l'écran pour le dire.

Le défaut n'était pas isolé : **neuf écrans** remplissaient leurs listes en
appelant le module d'à côté — export de présences, réglages d'horaires, prêts
de la bibliothèque, création de rapport, filtres de galerie, rattachement d'un
enfant à un compte parent, désignation d'une éducatrice, trombinoscope, fiches
enfants. Et l'onglet QR téléchargeait la **fiche complète** de l'enfant — notes
médicales, médications, médecin traitant — pour imprimer un nom sur une carte.

Élargir les permissions existantes aurait créé le couplage caché que le projet
refuse explicitement ailleurs (« `gallery:read` n'implique pas `reports:read` »)
et étendu l'accès aux données sans que l'admin le voie. L'annuaire sépare donc
les deux questions : **de quoi ai-je besoin pour remplir une liste
déroulante** (un nom, un matricule, un rattachement) et **de quoi ai-je besoin
pour ouvrir un dossier** (la permission du module).

### Endpoints
```
GET /api/v1/directory/children   # ?search= &section_id= &include_inactive= &skip= &limit=
GET /api/v1/directory/staff      # ?search= &staff_type= &include_inactive= &skip= &limit=
GET /api/v1/directory/units      # départements + sections + groupes ; ?include_inactive=
```

### Ce qu'il ne dit PAS

C'est le cœur du module. `DirectoryChild` porte le nom affichable, **les
prénoms et le nom séparément** (le badge physique les imprime sur deux lignes
distinctes, à des positions et dans des couleurs différentes — les recoller
changerait la carte), le matricule, le département, la section, `is_active` et
`has_photo`. Rien d'autre : ni date de naissance, ni adresse, ni médical, ni
tuteurs.

⚠️ **Les requêtes nomment les COLONNES**, jamais l'entité ORM : `select(Child)`
hydraterait le dossier entier pour n'en garder que deux champs, et une future
colonne sensible sur `children` entrerait dans la réponse sans que personne ne
le décide. ⚠️ L'email du personnel n'y est pas : les deux tableaux de réglages
de présence qui l'affichaient montrent désormais le **matricule** — il
distingue deux homonymes sans diffuser une adresse personnelle à qui règle un
horaire.

### Autorisation — un OU par ressource, jamais un passe-droit

Chaque liste est gardée par `require_any_permission` sur les permissions dont
le geste a **réellement besoin** de choisir quelqu'un. Les listes sont longues
et explicites ; ce qui compte est ce qui en est absent : `blog:write` n'y
figure pas — rédiger une actualité ne désigne personne — et le superadmin est
exclu comme partout. Sous test dans les deux sens.

### Côté frontend

`directoryApi` (`lib/api/directory.api.ts`) et `useDirectoryUnits()`
(`lib/hooks/use-directory.ts`), qui ramène départements, sections et groupes en
**une** requête et filtre les sections côté client : changer de département ne
relance plus d'appel.

⚠️ **Ne pas l'utiliser pour une LISTE DE TRAVAIL.** Une liste d'enfants qu'on
consulte passe par son propre module, qui porte les champs du métier et la
permission qui va avec. L'annuaire ne sert qu'à CHOISIR.

⚠️ **`display_name` vient du serveur** : la règle du surnom (« Tata Victoire »)
y vit une fois, au lieu d'être rejouée par chaque écran — c'est la même
discipline que `app/core/people.py`, appliquée aux sélecteurs.

### Isolation
Toutes les requêtes sont bornées à `establishment_id`.

---

## Module Galerie

Répertorie tous les médias (photos/vidéos) qui ont transité sur la plateforme,
pour deux usages :
- **Admin/staff délégué** : filtrer par enfant, groupe, département,
  éducatrice (auteur de l'upload), type de rapport, période.
- **Parent** : voir toutes les photos/vidéos de ses enfants, qu'elles viennent
  des rapports ou de sa messagerie privée avec l'établissement.

### Architecture : agrégation live, aucune nouvelle table

Décision explicite (confirmée avec l'utilisateur avant implémentation, avec 2
alternatives écartées : table d'index dédiée synchronisée à chaque upload, et
duplication complète des métadonnées). La galerie **ne stocke rien** : elle
interroge directement `report_attachments` (module Rapports) et `attachments`
(module Messagerie) à chaque requête, sans jamais dupliquer ni fichier ni
métadonnée — cohérent avec le principe déjà établi ailleurs dans le projet
(« pas de table polymorphe / pas de FK croisée entre modules indépendants »).

Trois relations ORM pures (aucune migration, pas de nouvelle colonne) ont été
ajoutées pour permettre à `gallery/service.py` de remonter jusqu'à
l'enfant/parent/diffusion sans requête séparée par élément listé :
- `ReportAttachment.report` (`reports/models.py`)
- `Attachment.message` et `Message.conversation` (`messaging/models.py`)
- `Attachment.announcement` (`messaging/models.py`, pour la source `announcement`)

Les URL de téléchargement renvoyées par la galerie **pointent toujours vers
les endpoints authentifiés déjà existants** de chaque module d'origine
(`/reports/{id}/attachments/{id}`, `/reports/mine/{id}/attachments/{id}`,
`/messaging/attachments/{id}`) — la galerie ne sert jamais elle-même un
fichier, elle ne fait qu'agréger et filtrer.

### Trois sources traitées différemment — décision explicite

Les pièces jointes de messagerie ne sont liées **qu'à un parent** (sa
conversation), jamais à un enfant précis (un parent peut avoir plusieurs
enfants) — contrairement aux pièces jointes de rapport, liées à un enfant, un
département, un groupe et un auteur. Plutôt que de modifier le module
Messagerie (volontairement simple, hors RBAC) pour y ajouter un tag enfant,
la décision retenue (confirmée avec l'utilisateur, 2 alternatives écartées :
tag enfant optionnel à l'envoi, attribution automatique si un seul enfant) est
de traiter la messagerie comme une **catégorie à part**, jamais filtrable par
enfant/groupe/département/éducatrice :

- **`source=report`** : filtrable par `child_id`, `group_id`, `staff_id`
  (auteur de l'upload, `ReportAttachment.uploaded_by_id`), `department_id`,
  `report_type`, `date_from`/`date_to`.
- **`source=message`** : filtrable seulement par date. Si un filtre propre aux
  rapports est posé (`child_id`, `group_id`, `staff_id`, `department_id`,
  `report_type`), la messagerie est **silencieusement exclue** du résultat
  (jamais une erreur : ces filtres n'ont simplement rien à y apporter).
- **`source=announcement`** : médias des diffusions (jamais liés à un enfant
  précis, mais utiles établissement-wide). Filtrable par `department_id`
  (diffusion ciblée vers ce département **ou broadcast**, visible par tous)
  et par date ; `child_id`, `group_id`, `staff_id`, `report_type` l'excluent
  silencieusement comme pour les messages. Chaque item expose
  `announcement_id` + `announcement_title` (regroupement d'affichage) ; le
  téléchargement réutilise `/messaging/attachments/{id}`, dont le contrôle de
  périmètre existant s'applique tel quel.

### Accès — décision explicite

- **Admin** : galerie complète (rapports + messages + diffusions), toujours.
- **Staff** : nouvelle permission RBAC délégable `gallery:read` — mais
  **rapports uniquement**, jamais la messagerie (`source=message` ou
  `source=announcement` → 403), qui reste hors RBAC et hors d'atteinte du
  staff partout ailleurs dans l'application (cf. module Messagerie).
  Établissement entier une fois la permission accordée, **pas de scoping par
  groupe** (contrairement à `reports:read`) — modèle de délégation de
  confiance, comme `reports:validate`, pas un outil d'auto-consultation par
  groupe.
- **Parent** : rapports **validés** de ses enfants + messages de **sa propre
  conversation** + médias des diffusions **actives dans son périmètre**
  (broadcast, ou ciblées vers un département de l'un de ses enfants — une
  diffusion désactivée disparaît de sa galerie comme du portail).

> ⚠️ **`gallery:read` n'implique pas `reports:read`.** Un membre du staff avec
> seulement `gallery:read` voit la liste (miniatures, métadonnées), mais reçoit
> un 403 en cliquant l'URL de téléchargement d'un média de rapport — chaque
> permission garde son périmètre propre, aucun couplage caché entre modules.
> Si le staff délégué doit aussi pouvoir télécharger, l'admin doit inclure
> `reports:read` dans le même rôle RBAC. Documenté ici pour éviter la surprise
> côté frontend.

### Endpoints
```
GET /api/v1/gallery/media   # gallery:read — admin: tout ; staff: rapports uniquement
GET /api/v1/gallery/mine    # parent — ses enfants (rapports validés + messagerie propre)
```

Paramètres de `/gallery/media` : `source` (`report`/`message`/`announcement`),
`child_id`, `group_id`, `staff_id`, `department_id`, `report_type`,
`date_from`, `date_to`, `skip`, `limit`. Paramètres de `/gallery/mine` :
`source`, `child_id`, `skip`, `limit`.

### Isolation
Toutes les requêtes sont bornées à `establishment_id` — même principe que le
reste de l'application.

---

## Module Menus

Menu hebdomadaire (lundi–vendredi) informant les parents des repas servis par
l'établissement. Une semaine = 5 jours × 4 créneaux, **toujours dans cet ordre
réel des repas** : collation → déjeuner → dessert → goûter.

### Une ligne = une semaine pour UN département (plus de menu général)

Chaque menu appartient à **un département** (`department_id` obligatoire,
unicité `(establishment_id, department_id, week_start)`) — il n'existe plus de
menu « général » d'établissement. La réponse dénormalise `department_name`
(le parent ne peut pas appeler `/departments`, `organization:read` requis).

### Une ligne = une semaine entière, contenu typé (pas de `content: dict` ouvert)

Contrairement aux rapports, la structure ne varie jamais (toujours 5 jours ×
4 créneaux) : pas besoin d'une validation par type en service — le schéma de
requête FastAPI (`MenuCreateRequest`/`MenuWriteRequest`, `menus/schemas.py`)
suffit à lui seul à valider `content` à la frontière de l'API. Chaque créneau
(`collation`/`dejeuner`/`dessert`/`gouter`) est un `str | None` **facultatif**
(`min_length=1` si fourni, jamais de chaîne vide) — remplissage progressif au
fil de la semaine, pas besoin que tout soit prêt d'un coup.

`week_start` doit être un **lundi** exact (422 sinon, jamais snappé
silencieusement) — `week_end` (vendredi) est calculé, jamais saisi.

### Écriture — admin ou staff délégué (`menus:write`), jamais dans le passé

Nouvelle permission RBAC délégable `menus:write` — typiquement accordée à un
staff `staff_type=restaurateur`, mais **RBAC seul fait foi** : `staff_type`
reste une métadonnée descriptive sans effet sur les droits (cf. module Staff),
n'importe quel staff peut recevoir `menus:write` si l'admin le décide.
L'écriture couvre TOUS les départements (la restauration reste centrale) :
`department_id` passé en body (POST) ou query (PATCH/DELETE, 422 si absent),
vérifié dans l'établissement (404 sinon), 409 par (semaine, département).

**On ne réécrit jamais l'historique** : création, modification (`PATCH`,
remplace `content` en entier — pas de fusion partielle implicite, comme pour
les rapports) et suppression sont toutes les trois limitées à la semaine en
cours ou à venir (`week_start >= lundi de cette semaine`, 422 sinon).

### Lecture — scopée aux départements visibles

- **Admin / `menus:write`** : tous les départements (gestion).
- **Parent** : départements de SES enfants — multi-départements = tous les
  siens (`GET /current` renvoie UN menu par département visible).
- **Éducatrice** (≥ 1 groupe mené) : départements de ses groupes (menus:read
  du socle automatique + scope, cf. `ensure_educatrice_baseline_role`).
- **Autre staff** (aucun groupe, pas de `menus:write`) : tout, comme avant —
  seuls parents et éducatrices sont scopés (décision explicite).
- **`GET /menus/departments`** : départements visibles de l'appelant —
  alimente les sélecteurs UI sans passer par `/departments` (inaccessible
  parent). Placé AVANT `/{week_start}` dans le router.
- **Semaine passée** : réservé admin / `menus:write` / `menus:read` — 403 pour
  les autres. Le contrôle d'accès prime sur l'existence (403 avant 404) :
  périmètre d'abord, historique ensuite, existence en dernier.
- **`GET /menus`** (historique, `?department_id=` optionnel) : réservé admin /
  `menus:read` / `menus:write`, scopé aux départements visibles — jamais les
  parents (403, inchangé).

### Endpoints
```
POST   /api/v1/menus                # menus:write — department_id obligatoire, 409 par (semaine, dept)
PATCH  /api/v1/menus/{week_start}?department_id=  # menus:write — remplace le contenu entier
DELETE /api/v1/menus/{week_start}?department_id=  # menus:write
GET    /api/v1/menus?department_id=  # admin/menus:read/menus:write — historique scopé, paginé
GET    /api/v1/menus/departments      # départements visibles (sélecteurs UI)
GET    /api/v1/menus/{week_start}/translation?department_id=   # menus:write — FR + EN côte à côte
PATCH  /api/v1/menus/{week_start}/translation?department_id=   # menus:write — anglais relu à la main
                                      #   (seule écriture du module admise sur une semaine passée)

GET    /api/v1/menus/current         # UN menu par département visible (liste, éventuellement vide)
GET    /api/v1/menus/{week_start}?department_id=  # 403 hors périmètre, 403 historique sans droit, 404 si rien
```

> ⚠️ `/departments` et `/current` placés **avant** `/{week_start}` dans le
> router — même précaution de routage que `/vocabulary` (rapports).

### Registre central — leçon apprise

`menus/models.py` manquait dans `app/core/models.py` (`WeeklyMenu` figurait
dans `__all__` mais l'import avait été oublié) : l'app tournait quand même
(import en cascade via le router), mais **l'autogenerate Alembic ne voyait
jamais la table** et proposait de la SUPPRIMER à chaque revision (fantôme
`weekly_menus` croisé deux fois avant diagnostic).

Même classe de problème, deuxième occurrence : `blog_gallery_categories.created_at`
créée sans `nullable=False` alors que le modèle la déclare NOT NULL
(`b71c4e02a9f3`). L'autogenerate proposait la correction à chaque revision ;
deux migrations successives ont dû l'écarter à la main pour ne pas l'embarquer
par mégarde, avant qu'elle soit enfin traitée dans sa propre révision
(`064cd5ec1350`).

**Ce contrôle n'est plus à la charge d'un humain** :
`tests/e2e/test_schema_drift.py` compare les métadonnées SQLAlchemy au schéma
réellement migré et échoue en nommant la table et la colonne fautives. Il
attrape les deux cas ci-dessus — modèle absent du registre comme migration
divergente. Un échec veut dire : modèle changé sans migration, migration
écrite de travers, ou module manquant au registre.

### Isolation
Toutes les requêtes sont bornées à `establishment_id` — même principe que le
reste de l'application.

---

## Module Blog

Actualités du **site vitrine** (page publique) : actualités, événements,
projets pédagogiques, etc. Rédigées et publiées par l'admin ou un staff
délégué (`blog:write` — typiquement `staff_type=redacteur`, mais RBAC seul
fait foi, même principe que partout ailleurs).

### ⚠️ Seule exception du projet à « toujours authentifié »

La consultation (liste, détail, image à la une, médias) est **volontairement
publique, sans jeton JWT** — décision explicite confirmée avec l'utilisateur
(alternative écartée : ouvert seulement aux comptes connectés, comme le
module Menus). Un site vitrine sert justement à être visible par des
visiteurs sans compte. C'est la **seule** donnée de toute l'application
exposée sans authentification — partout ailleurs, y compris les pièces
jointes, tout passe par un token.

- **Router authentifié** (`blog/router.py`, prefix `/blog`) : gestion —
  CRUD articles/étiquettes, upload cover/médias, workflow de publication.
  Réservé à `blog:write` (admin ou staff délégué). Inclut aussi la
  consultation interne (brouillons compris) — pas de vue lecture séparée
  pour le reste du staff/les parents, qui consultent comme n'importe quel
  visiteur via le router public.
- **Router public** (`blog/public_router.py`, prefix `/public/blog`) :
  **aucune dépendance d'authentification**. Scopé par `establishment_code`
  (le code court déjà utilisé comme préfixe de matricule, ex. `LPRDS`) plutôt
  que par UUID — n'expose jamais d'identifiant interne dans une URL publique.
  Ne renvoie **jamais** que du contenu `published` + `is_active=True` — la
  garde est dans `service.py` (`list_public_articles`/`get_public_article`/
  `get_public_cover`/`get_public_attachment`), pas seulement dans le router.

### Portée : par établissement, jamais un blog global

Chaque établissement a ses propres actualités/étiquettes, visibles uniquement
sur son propre site (`/public/blog/{code}/...`) — cohérent avec l'isolation
stricte par `establishment_id` appliquée partout ailleurs (décision
explicite, alternative « blog global partagé » écartée).

### Étiquettes : liste libre, pas un enum fermé

Contrairement à `Mood`/`HealthStatus`/etc., l'étiquette d'un article
(`BlogTag`) est une **vraie table**, créée à la volée par l'admin/rédacteur
(`POST /blog/tags`) — décision explicite de l'utilisateur (« le rédacteur ou
l'admin doit pouvoir créer des étiquettes à sa guise »), pas un vocabulaire
figé en code comme le reste de l'application. Nom unique par établissement
(409 sinon). Suppression d'une étiquette = **suppression définitive** (pas de
soft delete pour les étiquettes elles-mêmes) ; les articles qui la
portaient passent silencieusement à `tag=None` (`ON DELETE SET NULL`).

### Workflow : brouillon → publication explicite

```
draft ──publish──> published
```
Décision explicite (alternative « publication immédiate à la création »
écartée) : un article se prépare en brouillon (titre, contenu, image à la
une, médias) avant d'être rendu public via `POST /articles/{id}/publish`.

- **`publish` exige une image à la une ET une étiquette** (422 sinon) — les
  trois attributs cités par la demande initiale (image à la une, titre,
  contenu) doivent être réunis avant l'exposition publique ; `title`/
  `content` sont déjà garantis non vides dès la création.
- **Republier un article déjà publié → 409** (pas d'effet, pas de nouvelle
  date de publication silencieuse).
- **Modifiable en brouillon COMME après publication** (demande explicite —
  contrairement aux rapports, verrouillés après soumission) : `PATCH`
  fonctionne à tout moment tant que l'article n'est pas soft-deleted.

### Image à la une vs médias — deux mécanismes distincts

- **Image à la une** : UNE seule, colonnes directes sur `Article`
  (`cover_filename`/`cover_content_type`/`cover_size_bytes`/
  `cover_storage_key`), pas de table à part (relation strictement 1–1).
  Upload en 2 temps comme partout (`POST /articles/{id}/cover`, remplace
  l'image existante — l'ancien fichier est supprimé du stockage). Doit être
  une **image** (`content_type` commençant par `image/`), jamais une vidéo
  (422 sinon), même si le type autorisé pour les médias inclut la vidéo.
- **Médias (galerie)** : table dédiée `article_attachments` (même pattern que
  `ReportAttachment`/messaging `Attachment` — pas de polymorphisme entre
  modules), liste illimitée d'images/vidéos, upload/suppression indépendants
  de l'article. `BLOG_MAX_ATTACHMENT_MB` (défaut 50 Mo). Idem rapports : le
  type est lu dans les octets, pas de liste blanche, et seul le SVG est rejeté
  (cf. § « Téléversement de médias »).

### Suppression : soft delete explicite (demande utilisateur)

`DELETE /blog/articles/{id}` ne fait jamais disparaître la ligne — bascule
`is_active=False`. Un article désactivé :
- disparaît immédiatement du site public (même s'il était `published`) ;
- reste visible et consultable **côté gestion** (utile pour audit/restauration
  manuelle future — pas d'endpoint de restauration pour l'instant, non
  demandé) ;
- devient **non modifiable** (`PATCH` → 409) — cohérent avec « supprimé »,
  même en soft delete.

`GET /blog/articles` exclut les inactifs par défaut ; `?include_inactive=true`
les inclut (vue de gestion complète, réservée à `blog:write`).

### Galerie du site vitrine — catégories libres (comme les étiquettes)

Les photos (`blog_gallery_photos`, upload = publication immédiate, suppression
définitive) sont classées par **catégories créées à la volée** (`blog_gallery_categories`,
nom unique par établissement — migration `b71c4e02a9f3`). L'ancien enum figé
`GalleryCategory` (6 codes en dur) est supprimé : à la migration, une catégorie
a été créée par ancien code retrouvé (libellés FR historiques), photos
rattachées, sans orphelin.

- CRUD complet `blog:write` : `POST/GET /blog/gallery/categories`,
  `PATCH/DELETE /blog/gallery/categories/{id}` (409 sur doublon, comme les
  étiquettes). Supprimer une catégorie **conserve les photos**, qui passent
  « sans catégorie » (`category_id` NULL, FK `ON DELETE SET NULL`).
- Upload `POST /blog/gallery` avec `category_id` (Form, **requis**, 404 si hors
  établissement) ; filtre `GET /blog/gallery?category_id=` ; la réponse expose
  `category: {id, name} | null`.
- Côté public : filtre `?category_id=` + `GET
  /public/blog/{code}/gallery/categories` (pastilles de filtre, seuls id+nom
  exposés). Le site vitrine (`galerie/page.tsx` + `GalleryExplorer`) charge ses
  pastilles depuis l'API — plus aucune catégorie en dur côté frontend
  (`GALLERY_CATEGORIES` / `GALLERY_PHOTO_CATEGORIES` supprimés).

### Endpoints
```
# Gestion (authentifiée, blog:write)
POST   /api/v1/blog/tags
GET    /api/v1/blog/tags
PATCH  /api/v1/blog/tags/{tag_id}
DELETE /api/v1/blog/tags/{tag_id}                       # suppression définitive

POST   /api/v1/blog/gallery/categories                  # nom libre, unique/établissement
GET    /api/v1/blog/gallery/categories
PATCH  /api/v1/blog/gallery/categories/{category_id}    # renommage (409 si doublon)
DELETE /api/v1/blog/gallery/categories/{category_id}    # définitive — photos conservées, sans catégorie
POST   /api/v1/blog/gallery                             # multipart category_id + file — publication immédiate
GET    /api/v1/blog/gallery                             # ?category_id= &skip= &limit=

POST   /api/v1/blog/articles                            # créé en draft
GET    /api/v1/blog/articles                             # ?status= &tag_id= &include_inactive= &skip= &limit=
GET    /api/v1/blog/articles/{id}
PATCH  /api/v1/blog/articles/{id}                        # draft ou published, jamais si soft-deleted
DELETE /api/v1/blog/articles/{id}                        # soft delete
POST   /api/v1/blog/articles/{id}/publish                # 422 si pas de cover/étiquette
POST   /api/v1/blog/articles/{id}/cover                  # multipart — remplace l'image existante
GET    /api/v1/blog/articles/{id}/cover                  # aperçu authentifié (tout statut)
POST   /api/v1/blog/articles/{id}/attachments             # multipart
GET    /api/v1/blog/articles/{id}/attachments/{aid}
DELETE /api/v1/blog/articles/{id}/attachments/{aid}

# Consultation (PUBLIQUE, sans authentification, site vitrine)
GET /api/v1/public/blog/{establishment_code}/articles              # published + actifs uniquement
GET /api/v1/public/blog/{establishment_code}/articles/{id}
GET /api/v1/public/blog/{establishment_code}/tags
GET /api/v1/public/blog/{establishment_code}/articles/{id}/cover
GET /api/v1/public/blog/{establishment_code}/articles/{id}/attachments/{aid}
```

### Isolation
Toutes les opérations authentifiées sont bornées à `establishment_id` ; côté
public, le scoping se fait via `establishment_code` (l'établissement doit en
plus être `is_active`, sinon 404 — un établissement désactivé n'a plus de
site vitrine visible).

---

## Module Bibliothèque (library)

Catalogue de livres multi-sections, prêts aux enfants, retours et rappels.
Permissions fines par geste (cf. section RBAC — granularité bibliothèque) :
lecture (`library:read`), catalogue (`library:write`), prêts (`library:lend`).

### Endpoints
```
GET/PUT  /api/v1/library/settings                       # ADMIN uniquement (non délégable)
POST     /api/v1/library/books                          # library:write
GET      /api/v1/library/books                          # library:read — ?section_id= &include_inactive= &skip= &limit=
GET      /api/v1/library/books/{id}                     # library:read
PATCH    /api/v1/library/books/{id}                     # library:write
DELETE   /api/v1/library/books/{id}                     # library:write — soft delete (409 si prêts en cours)
PUT      /api/v1/library/books/{id}/cover               # library:write — multipart, remplace la précédente
GET      /api/v1/library/books/{id}/cover?thumb=        # TOUT lecteur du catalogue (cf. ci-dessous)
DELETE   /api/v1/library/books/{id}/cover               # library:write — 204, idempotent
POST     /api/v1/library/lendings                       # library:lend — {book_id, child_id, borrowed_at?, due_date?}
GET      /api/v1/library/lendings                       # library:read — ?book_id= &child_id= &status=
POST     /api/v1/library/lendings/{id}/return           # library:lend (409 si déjà rendu)
POST     /api/v1/library/lendings/{id}/confirm          # library:lend — la REMISE d'une demande
POST     /api/v1/library/lendings/{id}/decline          # library:lend — demande refusée
POST     /api/v1/library/reminders/run                  # library:lend — relances (email + message conversation)

GET    /api/v1/library/mine/books                       # parent — sections des enfants
GET    /api/v1/library/mine/lendings                    # parent — ses prêts
POST   /api/v1/library/mine/lendings                    # PARENT — demande {book_id, child_id}
DELETE /api/v1/library/mine/lendings/{id}               # PARENT — retire SA demande (204)
GET    /api/v1/library/educator/books                   # staff — livres de sa section (hors RBAC)
```

### Le parent RÉSERVE, l'établissement REMET — un seul livre par enfant

Demandé par l'utilisateur : les cartes du catalogue parent étaient inertes, et
rien ne permettait d'emprunter. Deux décisions ont été prises explicitement, et
chacune écartait une alternative :

- **une DEMANDE à confirmer**, pas un prêt direct. Un parent ne peut pas se
  servir lui-même : le prêt ne devient réel qu'au moment où un membre du
  personnel remet physiquement le livre et le confirme ;
- **un livre par ENFANT**, pas par compte parent. Une famille de deux enfants
  peut donc avoir deux livres — un chacun.

#### ⚠️ Le statut est DÉRIVÉ, et il n'y a qu'une seule table

`LendingStatus` gagne `requested` et `cancelled`, calculés depuis les colonnes
(`requested_at`, `confirmed_at`, `cancelled_at`, `returned_at`, `due_date`) —
jamais stockés, comme le statut de présence. Une seconde table
`book_lending_requests` a été écartée : la disponibilité d'un livre se
calculerait alors à DEUX endroits, donc deux occasions de n'en corriger qu'un.

| Colonne | Ce qu'elle dit |
|---|---|
| `requested_at` + `requested_by_id` | un parent a réservé, et lequel |
| `confirmed_at` + `lent_by_id` | qui a remis le livre, et quand |
| `cancelled_at` | demande retirée par le parent, ou refusée |

⚠️ **`lent_by_id` est devenu NULLABLE.** Y mettre le parent aurait fait dire à
la colonne le contraire de son nom : personne n'a prêté quoi que ce soit tant
que le livre est sur l'étagère.

#### ⚠️ Une demande en attente IMMOBILISE un exemplaire

Sans quoi deux familles réservent le dernier exemplaire le même soir et l'une
des deux s'entend dire non au comptoir, après avoir lu « demande
enregistrée ». `_holds_a_copy()` est le prédicat partagé par les deux
compteurs : `returned_at IS NULL` **ET** `cancelled_at IS NULL`.

⚠️ **Le second test ne pouvait pas être omis** : une demande refusée n'a jamais
été remise, donc elle n'est pas « rendue » — sur le seul `returned_at`, elle
garderait son exemplaire pour toujours, et le catalogue se viderait sans qu'un
livre ait quitté l'étagère.

#### ⚠️ La section de l'ENFANT, pas celle de la fratrie

Le catalogue du parent est scopé aux sections de ses enfants
(`list_parent_books`), mais l'API accepte un `book_id` quelconque. Sans garde,
un parent dont l'aîné est en Grande Section pouvait réserver un livre de GS
**pour son cadet de Petite Section** : une demande qu'on refusera au comptoir,
après avoir immobilisé un exemplaire. Le serveur reste l'autorité, l'écran ne
fait que masquer — c'est la règle du projet, et elle manquait ici.

422, et non 404 : le livre existe, et le parent peut légitimement le voir si un
AUTRE de ses enfants est dans cette section. C'est la combinaison qui est
invalide, pas le livre.

#### ⚠️ Les dates sont RECALCULÉES à la remise

`borrowed_at` et `due_date` sont obligatoires en base (contrainte CHECK), donc
une demande en porte de provisoires. Les garder ferait courir l'échéance depuis
le jour du clic : un parent qui réserve le vendredi et récupère le livre dix
jours plus tard partirait avec dix jours déjà consommés, rappels compris.
`confirm_lending` les repose sur le jour de la REMISE.

⚠️ **Côté écran, les deux tableaux affichent « — »** sur une demande : annoncer
une échéance pour un livre qui n'a pas bougé est exactement ce que le recalcul
sert à éviter.

#### ⚠️ Aucun rappel sur une demande non confirmée

C'est le pire message que ce module pourrait envoyer : réclamer le retour d'un
livre jamais remis, par email **et** dans la conversation privée du parent. La
requête des rappels exclut donc `cancelled_at IS NOT NULL` et les lignes dont
`requested_at` est posé sans `confirmed_at`.

⚠️ **Aucune reprise de données dans la migration `0745fae3c2cc`, volontairement** :
`requested_at IS NULL` se lit « prêt saisi directement par le personnel », ce
que sont précisément toutes les lignes existantes. Une valeur par défaut aurait
transformé chaque prêt en cours en « demande » et l'aurait retiré des rappels
en silence.

⚠️ `downgrade()` **supprime les demandes en attente** avant de remettre
`lent_by_id` NOT NULL — elles n'en ont pas, l'`alter_column` échouerait sur
elles. Aller-retour vérifié sur la base de développement.

#### Côté écran

- La carte du catalogue parent est un **vrai `<button>`** qui ouvre la fiche
  (`components/library/book-detail-dialog.tsx`) : couverture agrandissable,
  description entière en `pre-wrap`, disponibilité, sections, et le geste de
  réservation. La couverture n'y est pas cliquable séparément — deux éléments
  interactifs imbriqués ne s'annoncent pas au clavier ni au lecteur d'écran.
- **Le bouton ne s'affiche que s'il peut aboutir** : plus d'exemplaire, ou
  chaque enfant déjà servi → la RAISON est écrite à sa place. C'est le « bouton
  visible qui échoue » que le projet s'interdit ailleurs.
- Le **sélecteur d'enfant n'apparaît qu'à partir de deux enfants disponibles** :
  demander de choisir quand il n'y a qu'un choix est un clic pour rien.
- ⚠️ **Les libellés d'action sont COURTS dans les tableaux.** Mesuré à l'écran :
  « Retirer ma demande » poussait le tableau parent à 767 px dans une carte de
  720, et « Livre remis » + « Refuser » poussaient celui de l'admin à 884 —
  c'est-à-dire que les boutons qu'on vient d'ajouter passaient derrière un
  défilement horizontal que rien n'annonce. Le tableau parent dit « Retirer »
  (la ligne donne le contexte), l'admin porte deux boutons-icônes avec leur
  libellé en `aria-label`. Vérifié à 1440 px, 1024 px et 375 px.
  ⚠️ Le tableau admin déborde **déjà sans aucune action** à 1024 px (760 px de
  colonnes pour 720 de carte) : c'est antérieur, et non traité ici.

### ⚠️ Une entrée du SOCLE qui double un écran de module

Signalé par un établissement : une éducatrice à qui la bibliothèque avait été
confiée « renseignait les livres mais n'arrivait pas à les éditer après ».

Rien n'était cassé côté serveur, et le gating de l'écran de module était juste
depuis le début (`canWrite` ouvre bien « Modifier » dès `library:write`). Le
défaut était dans la BARRE LATÉRALE : le socle staff porte une entrée
« Bibliothèque » vers `/dashboard/staff/library`, et l'écran de module en pose
une seconde vers `/dashboard/admin/library` — **même libellé, même icône**. Le
membre en voyait donc deux, et la première — le socle, affiché avant les
modules — est le portail en LECTURE SEULE de sa section, sans le moindre bouton
d'édition.

`NavItem.supersededBy` (`components/dashboard/nav-items.ts`) nomme les
permissions qui effacent l'entrée du socle ; `useNavItems()` l'applique. On ne
la RENOMME pas, on la retire : l'écran de module est un sur-ensemble strict —
tout l'établissement, avec un filtre par section.

⚠️ Ce n'est pas propre à la bibliothèque : toute entrée du socle qu'un module
redouble doit porter `supersededBy`, faute de quoi le même défaut se reproduira
avec un autre libellé.

### Couverture d'un livre — l'écriture est RBAC, la lecture ne peut pas l'être

Quatre colonnes directes sur `books` (`cover_filename`, `cover_content_type`,
`cover_size_bytes`, `cover_storage_key`, migration `f2b48c1a7e35`) — relation
strictement 1–1, même patron que l'image à la une d'un article et que la photo
de profil d'un enfant. Toutes nullables : un catalogue entier existe déjà sans
couverture, et il n'est pas question d'en exiger une pour continuer à prêter
des livres.

⚠️ **La lecture ne passe PAS par `require_permission`**, et c'est le même
raisonnement que la photo d'un enfant : l'audience est **hétérogène**. Trois
écrans affichent le même catalogue par trois portes différentes — la gestion
(`library:read`), le portail du **parent** (`/mine/books`) et celui de
l'**éducatrice** (`/educator/books`), ces deux derniers étant hors RBAC et
scopés par construction. Garder la couverture derrière `library:read` aurait
donc donné, dans les deux portails, une grille de cases vides sans un mot
d'explication — exactement la forme du défaut que le module Annuaire a dû
refermer ailleurs.

La règle de portée vit donc en UN endroit, `_book_for_cover_read` :

| Qui | Ce qu'il voit |
|---|---|
| Admin | toutes les couvertures de son établissement |
| Staff portant `library:read`/`:write`/`:lend` | idem — c'est la même grille à l'écran |
| Éducatrice (hors RBAC) | les livres **actifs** des sections de ses groupes |
| Parent (hors RBAC) | les livres **actifs** des sections de ses enfants, **plus ceux qu'ils ont empruntés** |
| Superadmin | rien (404), comme partout |

**Un seul endpoint plutôt que trois** (un par chemin de lecture) : l'écran n'a
alors qu'une adresse à appeler, donc un seul composant d'affichage
(`components/library/book-cover.tsx`). 404 partout, jamais 403 — on ne révèle
pas l'existence d'un livre hors de portée.

**Déposer et retirer restent `library:write`**, comme le reste du catalogue :
une couverture est une donnée du livre, pas une donnée de prêt.

- **`has_cover` est un BOOLÉEN, pas une URL** — même raison que `has_photo` sur
  un enfant : la couverture passe par un endpoint authentifié, et sans ce
  drapeau chaque case d'une grille lancerait une requête vouée à une 404.
- **Images seulement** (`images_only=True`), jamais de vidéo ni de PDF. Plafond
  propre au module (`LIBRARY_MAX_COVER_MB`, défaut 10) : au-dessus, l'image est
  **recompressée**, pas refusée.
- La **vignette** (`?thumb=true`) est ce que demandent les grilles. Mesuré sur
  une couverture réelle de 1200×1800 : **127 Ko → 9,6 Ko, 13× plus léger**.
- **Un repli TEINTÉ par titre** quand il n'y a pas de couverture, pas un cadre
  vide : un catalogue sans images ne doit pas être une colonne de rectangles
  identiques — même raisonnement que les initiales d'un enfant sans photo.
- **La liste des prêts porte le même drapeau** (`book_has_cover` sur
  `LendingResponse`) : elle montre les mêmes livres, elle doit pouvoir les
  reconnaître à leur couverture — en petit (`size="sm"`), une ligne de tableau
  se parcourant à l'œil.
  ⚠️ Et elle **ouvre un trou que le catalogue n'avait pas** : un livre emprunté
  peut avoir quitté le périmètre du parent — désactivé, ou l'enfant a changé de
  section — alors que sa ligne reste dans « Mes emprunts » tant que
  l'historique existe. Sans la branche « ce parent a-t-il emprunté ce livre »
  (`_parent_has_borrowed`), l'écran annoncerait une couverture que le serveur
  refuserait : un trou ouvert par l'ÉCRAN, pas par le modèle. Le livre est dans
  le cartable de l'enfant ; le lui cacher n'aurait protégé personne.
- ⚠️ **Côté écran, rien n'est envoyé au moment du choix.** Le fichier est
  retenu dans le dialogue et part **après** l'enregistrement du livre : un
  livre NEUF n'a pas encore d'identifiant où le déposer, et dans un formulaire
  « Annuler » doit tout annuler. L'échec du second temps ne défait donc pas le
  premier — l'écran le **dit** (« le livre est enregistré, mais la couverture
  n'a pas pu l'être »), là où un simple « livre ajouté » laisserait
  l'utilisateur ignorer ce qu'il doit reprendre.
- ⚠️ La vignette est en cache React Query « pour toujours » : un remplacement
  doit **invalider** `['library', 'cover-thumb', id]`, sinon l'ancienne image
  reste affichée.

### Pagination — 200, comme partout ailleurs
Le module plafonnait seul `limit` à **100** quand les dix autres acceptent 200,
et que le frontend demande 200 partout : `GET /library/lendings?limit=200`
(compteur « prêts en retard » du tableau de bord admin) renvoyait **422**, donc
un compteur qui ne se chargeait jamais sans rien afficher d'anormal. Les cinq
routes paginées sont alignées, et `test_library.py` le verrouille — bornes
testées par HTTP sur les deux routes de gestion, et contrôle à la source pour
les trois portails (un admin y reçoit 403 avant toute validation).

### Règles métier
- **Quantités** : `available_quantity` décrémenté à chaque prêt, restauré au
  retour ; prêt impossible sans exemplaire disponible (409), ni sur livre
  désactivé (409) ; `due_date < borrowed_at` → 422.
- **Rappels** (`POST /reminders/run`) : prêts en retard relancés une fois par
  jour max (anti-doublon `last_reminded_on`) — email best-effort + message
  injecté dans la conversation admin↔parent concernée.
- **Rôle socle « Bibliothécaire »** : attribué automatiquement (les 3
  permissions) — même pattern que le socle éducatrice.
- **Isolation** : tout est borné à `establishment_id` (404 inter-établissement) ;
  superadmin exclu (403).

---

## Module Thèmes saisonniers (theming)

Décor de saison appliqué à **toute** la plateforme — Noël, Pâques, fin d'année
scolaire, vacances. Demandé par l'établissement : changer le logo, poser des
guirlandes sur les en-têtes, la barre latérale et les boutons, avec un
interrupteur dans les réglages de l'admin.

### ⚠️ Un thème ne touche AUCUN composant

C'est la décision qui rend la fonctionnalité tenable. Un thème **redéfinit les
variables du système de design** sous les pieds des composants
(`globals.css`, `:root[data-season="noel"]`) : un bouton reste `bg-primary`,
la barre latérale reste `bg-accent` — seule la VALEUR change. Rien à
rebrancher quand un écran naît, et aucun `if (theme === …)` à semer dans
l'application.

La seule chose qui s'AJOUTE est décorative et vit dans trois composants :
l'ornement du logo, la guirlande sous un en-tête, les particules.

⚠️ **Chaque thème est déclaré DEUX fois, en clair et en sombre.** L'oublier ne
casse rien de visible pour qui développe en clair : c'est seulement un rouge
de Noël illisible sur fond nuit, chez les utilisateurs du mode sombre — qu'on
ne voit jamais si on ne pense pas à basculer. Vérifié à l'écran sur Pâques :
`--primary` passe bien de `280 42% 52%` à `280 55% 68%` sous `.dark`.

⚠️ **`--background` et `--foreground` ne bougent PAS.** Un décor n'a pas à
toucher au contraste du TEXTE : c'est la seule chose que personne ne doit
avoir à déchiffrer parce qu'on a voulu faire joli.

### Endpoints
```
GET /api/v1/theming/current                     # tout compte authentifié
PUT /api/v1/theming/current                     # ADMIN uniquement — {theme: "noel"|null}
GET /api/v1/public/theming/{establishment_code} # AUCUNE authentification (vitrine)
```

### ⚠️ `require_roles(ADMIN)`, et aucune permission RBAC

Comme les paramètres de la bibliothèque, et pour une raison plus forte encore :
ce réglage change l'apparence **pour tout le monde**, personnel et parents, et
jusque sur le site vitrine public. Ce n'est pas un geste quotidien qu'on
délègue avec un module. Sous test, avec un rôle portant **tout** le catalogue
de permissions : il reste en 403.

La LECTURE, elle, n'est gardée par rien d'autre que l'authentification — la
cacher derrière une permission rendrait l'interface différente selon les
droits, ce qui n'a aucun sens pour une décoration. Elle n'expose qu'un code
déjà visible à l'œil nu sur l'écran.

Superadmin exclu (403) comme partout ; il n'a d'ailleurs pas d'établissement à
décorer, et `GET` lui répond `null` plutôt qu'une erreur — son tableau de bord
appelle la même route.

### Stockage

`establishments.active_theme` (migration `c93d7a41f6b2`) — `VARCHAR(20)`
**nullable, sans défaut**.

⚠️ **NULL se lit « apparence habituelle »**, et c'est l'état de tous les
établissements existants. Poser un défaut non nul aurait allumé un décor chez
tout le monde au redéploiement, sans que personne ne l'ait demandé — le même
défaut silencieux que la reprise des exemptions et celle de `attendance:write`
avaient dû réparer après coup.

⚠️ **Du TEXTE, pas un enum PostgreSQL** (comme `staff_type`) : ajouter un thème
ne doit pas demander de migration, et l'autogenerate ne détecte de toute façon
pas un changement de VALEURS d'un enum. Une valeur inconnue relue en base
(thème retiré du catalogue depuis) vaut « aucun thème » : lever ferait tomber
le tableau de bord entier sur une donnée décorative.

### Deux portées, et la carte de réglages le DIT

| Réglage | Portée | Où il vit |
|---|---|---|
| Le THÈME | tout l'établissement, site vitrine compris | `establishments.active_theme` |
| Les ANIMATIONS | ce visiteur, sur cet appareil | `localStorage` |

Les mélanger sans le dire ferait croire à un admin qu'éteindre la neige
l'éteint pour tout le monde ; les séparer en deux cartes ferait chercher la
seconde. Une seule carte, deux blocs, chacun portant sa portée en toutes
lettres.

⚠️ **`prefers-reduced-motion` coupe les animations d'office**, sans que
personne n'ait à trouver un réglage : c'est une préférence système posée par
des personnes que le mouvement gêne réellement. L'interrupteur est pour celles
que ça distrait seulement — une éducatrice passe huit heures par jour dans cet
outil.

### Côté frontend — un seul provider, un seul écrivain

`SeasonalThemeProvider` est monté **une seule fois**, dans
`app/[locale]/layout.tsx`. L'espace connecté, le site vitrine et l'écran de
connexion sont trois arbres de composants différents : les décorer chacun avec
son provider aurait donné deux écrivains pour le même attribut `data-season`
sur `<html>`, et celui qui se démonte en dernier efface le thème de l'autre,
au hasard de l'ordre des effets.

La SOURCE se déduit de la session, elle ne se configure pas : connecté → la
route authentifiée ; anonyme → la route publique, par
`NEXT_PUBLIC_ESTABLISHMENT_CODE`. Se déconnecter bascule de l'une à l'autre
sans rien à rebrancher — vérifié à l'écran, le décor survit à la déconnexion.

⚠️ **Le logo décoré est UN composant** (`SeasonalLogo`) pour les **quatre**
endroits qui l'affichaient : barre latérale, navigation mobile, en-tête du site
vitrine, écran de connexion. Les décorer un par un, c'était quatre occasions
d'en oublier un — et l'oublié aurait été l'écran de connexion, le seul que
TOUT le monde voit, y compris les parents qui n'ouvrent la plateforme que trois
fois par an.

⚠️ **L'ornement est dessiné en SVG, pas livré en image.** Une image décorée est
un fichier par thème ET par logo, donc quatre fichiers à refaire le jour où
l'établissement change de logo — ou le jour où un second établissement déploie
la plateforme. Le fichier de Noël fourni était d'ailleurs un **JPEG sur fond
blanc**, donc inutilisable sur un en-tête coloré ou en mode sombre.

⚠️ **Mesuré à l'écran** : à `-top-[22%]`, le bonnet sortait du haut de la
fenêtre dans la barre latérale (bord supérieur à `y = -1,2 px`), donc coupé
net. Un ornement qui sort franchement du cadre se fait couper soit par la
fenêtre, soit par le premier parent en `overflow-hidden`, et personne ne le
remarque avant de voir un demi-bonnet.

⚠️ **La guirlande est une tuile SVG répétée en `repeat-x`**, posée À
L'INTÉRIEUR de son en-tête. Un nombre fixe d'ampoules serait tassé sur mobile
et clairsemé sur grand écran ; et un décor qui déborde sous l'en-tête passe
par-dessus la zone de contenu, qui a son propre défilement. Le `#` des
couleurs DOIT être encodé dans la data-URI : non échappé, il coupe l'URI et la
guirlande disparaît en silence.

⚠️ **Les particules tirent leur taille, leur dérive et leur rotation de
VARIABLES CSS**, jamais d'un `transform` posé en ligne : les images-clés
animent elles-mêmes `transform`, donc une valeur en ligne serait écrasée dès
la première image et toutes les particules seraient identiques. Et leur
position pseudo-aléatoire est **déterministe** (`Math.sin` sur l'index) —
`Math.random()` donnerait deux dispositions pour deux rendus, donc un
avertissement d'hydratation.

### ⚠️ Ajouter un thème — quatre gestes, et trois gardes

1. la valeur dans `SeasonalTheme` (`establishments/models.py`) ;
2. la valeur dans `SEASONAL_THEMES` (`frontend/src/types/theming.ts`) ;
3. son décor dans `SEASON_DECOR` (`lib/theming/seasons.ts`) **et** ses
   couleurs dans `globals.css`, en clair ET en sombre ;
4. son libellé **et** son explication dans les deux catalogues
   (`theming.themes.*`, `theming.hints.*`).

Trois gardes couvrent ces gestes, et aucune n'est humaine : le type
`Record<SeasonalTheme, SeasonDecor>` impose le décor (3), `ENUM_GROUPS` de
`check-messages.mjs` impose les deux libellés (4), et
`test_seasonal_theme.py::test_les_quatre_themes_sont_les_memes_des_deux_cotes`
compare l'enum backend au fichier RÉEL du frontend (1 ↔ 2). Les couleurs en
mode sombre restent, elles, à la charge du relecteur.

`tests/e2e/test_seasonal_theme.py` — 13 contrôles, quatre sabotages prouvés
(garde ADMIN remplacée par une permission RBAC, casse du code établissement
rendue stricte, filtre `is_active` retiré de la route publique, thème ajouté
côté serveur seulement). Vérifié dans un vrai navigateur sur les quatre
thèmes, en français et en anglais, à 1024 px et à 375 px
(`scrollWidth === clientWidth === 375`), en clair et en sombre, connecté et
**déconnecté** — c'est ce dernier cas qui exerce la route publique.

---

## Internationalisation (FR / EN)

Les établissements sont bilingues, donc les parents aussi : **toute** la
plateforme suit la langue de l'utilisateur — interface, messages d'erreur,
emails, notifications push, documents générés, et jusqu'au contenu rédigé par
l'établissement (blog, menus). Un parent qui choisit l'anglais ne doit jamais
recevoir un email, un bulletin ni un message d'erreur en français.

### Règle de détection — l'inverse d'un repli classique

**Le français n'est servi QUE s'il est explicitement préféré.** Toute autre
langue — anglais, espagnol, wolof — donne de l'anglais. Un navigateur
anglophone qui accepte le français en second (`en, fr;q=0.5`) reste en anglais.

C'est volontairement l'inverse du défaut de `next-intl` (qui retombe sur la
locale par défaut pour toute langue non reconnue), et la même règle est
implémentée **deux fois, à l'identique** : `src/i18n/detect.ts` côté frontend,
`resolve_accept_language()` (`app/core/i18n.py`) côté backend. Les deux ne
regardent que la préférence la MIEUX notée, jamais la liste entière.

### Deux sources de langue, une seule règle de priorité

| Contexte | Source | Pourquoi |
|---|---|---|
| Visiteur anonyme | Cookie `NEXT_LOCALE`, à défaut `Accept-Language` | Pas de compte à interroger |
| Utilisateur connecté | **`users.locale`** (colonne, `PATCH /auth/me/locale`) | Son choix explicite prime |
| Email, PDF, push | **`users.locale` du DESTINATAIRE**, passé en paramètre | Sort du cycle requête/réponse : le destinataire n'est pas l'appelant |

⚠️ **Côté navigateur, hors composant React : `clientLocale()`**
(`src/i18n/client-locale.ts`) — **le préfixe d'URL d'abord, le cookie ensuite.**

Quatre modules doivent connaître la langue sans pouvoir appeler `useLocale()`
(ils tournent dans des `catch`, des rappels asynchrones ou au niveau module) :
`lib/utils/locale-format.ts` (toutes les dates), `lib/utils/api-error.ts`
(replis d'erreur), `lib/push-subscription.ts`, et `lib/api/client.ts` qui pose
l'en-tête `Accept-Language` de **chaque** requête.

Les quatre lisaient le cookie **seul**, chacun avec sa propre copie de la
regex. C'était faux : avec `localePrefix: 'as-needed'`, on peut parfaitement se
trouver sur `/en/...` SANS cookie — lien partagé, favori, cookie expiré,
navigation privée. Constaté en recette : « JEUDI 1 OCTOBRE 2026 » en tête d'un
tableau de bord anglais, mois des anniversaires en français, et surtout
`Accept-Language: fr` envoyé au backend depuis une page anglaise. Le préfixe
d'URL est ce qui a décidé de la langue de la page : c'est donc lui qui fait foi.

(`manifest.ts` reste au cookie + `Accept-Language` : il est servi hors du
segment `[locale]`, il n'a aucune URL d'où déduire la langue.)

⚠️ **`users.locale` prime sur `Accept-Language` dès qu'on est authentifié** —
c'est vérifié par test en envoyant délibérément l'en-tête contraire
(`test_i18n.py::test_account_locale_wins_over_accept_language`). Un compte
basculé en anglais reçoit de l'anglais même avec `Accept-Language: fr`.


**Côté frontend, la résolution suit trois sources, dans cet ordre**
(`resolveLocale`, `src/i18n/detect.ts`) — un préfixe d'URL l'emportant sur tout,
puisqu'il exprime une intention explicite :

1. **le cookie `NEXT_LOCALE`** — choix fait DANS CE NAVIGATEUR, par le sélecteur ;
2. **`users.locale`**, lu dans le cookie de session `lprds-auth` — choix fait
   sur le COMPTE, valable sur tous les appareils ;
3. **`Accept-Language`** — une déduction, jamais un choix.

⚠️ **Le compte passe après le cookie, et c'est délibéré.** Le sélecteur de
langue enregistre le compte par un appel réseau asynchrone *pendant* qu'il
navigue déjà vers la nouvelle langue : faire primer le compte renverrait
l'utilisateur d'où il vient à chaque bascule — et définitivement si l'appel
échoue, puisqu'il est best-effort. C'est contre-intuitif, donc explicitement
sous garde (`check-locale-resolution.mjs`, qui échoue si l'ordre s'inverse).

Ce que le compte corrige, c'est **l'absence de cookie** : cookies effacés,
nouvel appareil, navigation privée. On retombait alors sur `Accept-Language`,
donc une préférence explicitement enregistrée cédait devant un réglage de
navigateur — et l'interface pouvait s'afficher en français pendant que l'API,
qui obéit au compte, répondait en anglais.

`PATCH /auth/me/locale` est sous `get_current_user`, comme toutes les routes
authentifiées.

### Deux surfaces pour changer de langue, une seule mécanique

`useLocaleSwitch()` (`src/i18n/use-locale-switch.ts`) porte le geste — cookie,
appel au compte, navigation — et rien d'autre ne doit le réimplémenter : l'ordre
des écritures est subtil (cf. ci-dessus) et deux copies finiraient par diverger.

- **`LocaleSwitcher`** (en-tête de la vitrine et de tous les espaces) : un menu
  déroulant globe + code, remplaçant le commutateur segmenté « FR | EN ». Les
  noms de langue y sont écrits **dans leur propre langue** (« English », jamais
  « Anglais ») : c'est la seule forme qu'un locuteur reconnaît depuis l'autre
  interface, et c'est la convention de tous les sélecteurs du Web.
- **`LanguageSettingsCard`** (`components/dashboard/`, montée dans
  `ProfileSettingsTab`, donc présente dans les **quatre** espaces) : le même
  geste, mais présenté comme un RÉGLAGE. Une bascule dans l'en-tête se lit
  « montre-moi cette page en anglais » ; un réglage se lit « je suis
  anglophone ». La carte dit explicitement ce que l'en-tête laissait supposer :
  ce choix gouverne aussi les emails, les bulletins PDF et les notifications —
  tout ce qui part du serveur quand personne n'est devant l'écran, et qui ne
  peut donc pas lire un cookie.
- Pas de bouton « Enregistrer » : l'enregistrement est l'effet du choix. Une
  validation en deux temps créerait un état où la langue affichée diffère de la
  langue cochée, ce qui n'a aucun sens pour un réglage dont l'effet est d'être
  immédiatement visible.

⚠️ **`DropdownMenuLabel` est le `Menu.GroupLabel` de Base UI : il exige un
`DropdownMenuGroup` au-dessus de lui.** Sans ce parent, le menu lève à
l'ouverture (« MenuGroupContext is missing »). Ni le nom — qui évoque un simple
titre — ni les types ne le disent : le défaut passe `pnpm type-check` ET
`pnpm build`, et ne se voit qu'en dépliant le menu pour de vrai. Piège vécu.

### Frontend — `next-intl`, préfixe EN seulement

```
src/i18n/
├── routing.ts      # LOCALES, DEFAULT_LOCALE, localePrefix 'as-needed', isAppLocale/asAppLocale
├── detect.ts       # prefersFrench() / resolveLocale() — la règle ci-dessus
├── navigation.ts   # ⚠️ SEULE source autorisée de Link/useRouter/usePathname/redirect
├── request.ts      # chargement des catalogues
└── metadata.ts     # localePath() / localeAlternates() (hreflang)

messages/{fr,en}/   # 19 domaines, ~1830 clés par langue
```

- **`localePrefix: 'as-needed'`** : le français garde les URL actuelles
  (`/a-propos`, `/dashboard/admin`), l'anglais prend `/en/*`. Aucun lien,
  favori ni référencement existant ne casse.
- **⚠️ `next/link` et `next/navigation` sont INTERDITS** dans les pages :
  importer depuis `@/i18n/navigation`, sinon les liens perdent le préfixe
  `/en` **silencieusement** (pas d'erreur, juste un visiteur anglophone
  ramené en français). Une règle ESLint l'interdit.
- **`proxy.ts`** cumule trois responsabilités dans un ordre imposé :
  résolution de langue → redirection de détection → garde auth/rôle **sur le
  chemin débarrassé de son préfixe**. Sans ce débarras, `/en/dashboard/admin`
  ne correspondrait à aucune règle et serait accessible sans session.
- **Vocabulaire métier anglais — correspondance 1:1 avec le français**, sur
  décision de l'utilisateur. `section` → **`section`**, `groupe` → **`group`**
  (d'où le slug `/en/our-sections`).
  ⚠️ L'anglais faisait auparavant un **double décalage** : `Section` rendu par
  « group » et `Group` par « class ». Il fallait le défaire des deux côtés en
  même temps, certaines phrases portant les deux termes (« un seul groupe actif
  par section »). Une substitution automatique s'y casse les dents — casse,
  pluriels et chevauchements — et le catalogue se contredisait déjà lui-même
  (`rbac.json` disait « sections and groups » quand `organization.json` disait
  « groups and classes »). Les 71 entrées ont été réécrites à la main, puis
  l'absence de décalage résiduel vérifiée dans les deux sens, par comparaison
  automatique du français et de l'anglais clé par clé.
  ⚠️ **Cette correction n'avait d'abord porté que sur les catalogues du
  frontend** : `app/locales/en.py` est resté en arrière, si bien que
  l'interface disait « section » là où l'API répondait « group » pour la même
  chose (9 entrées). La parité des clés et des paramètres ne pouvait pas le
  voir — les deux chaînes existaient et portaient les mêmes `{…}`. D'où
  `test_i18n.py::test_business_vocabulary_matches_one_to_one`, qui contrôle la
  correspondance TERME à terme : une entrée française parlant de « groupe »
  doit dire « group » et jamais « class », et inversement pour « section ».
  (« en classe », le lieu, n'est pas l'entité « groupe » : seul le mot employé
  pour TRADUIRE `groupe`/`section` est contrôlé.)
  ⚠️ **Ne jamais interpoler un nom d'entité écrit en dur dans un message
  traduit.** `organization/service.py` composait son 404 avec
  `{"departments": "Département", …}`, donc « Département not found in this
  establishment » pour un lecteur anglophone. Les quatre libellés
  (`organization.unit.*`) sont au catalogue, avec un repli explicite plutôt
  qu'une clé devinée depuis `__tablename__` — `t()` renverrait la clé telle
  quelle.
  Les noms de sections restent en français (Étoile, Nuage, Soleil,
  Petite/Moyenne/Grande Section) : ce sont des noms propres. `crèche` →
  `nursery`, `garderie` → `after-school care`, `maternelle` → `preschool`.
  L'établissement accueille **de 3 mois à 6 ans** — borne confirmée par
  l'utilisateur. Deux endroits annonçaient « 3 mois à 8 ans » (sous-titre de la
  page des sections, option d'âge du formulaire de contact) ; corrigés dans les
  deux langues. Toutes les bornes concordent désormais : garderie 3–6 ans,
  Grande Section 5–6 ans, pied de page et statistiques 3 mois à 6 ans.

- **Slugs traduits pour les pages PUBLIQUES** (`src/i18n/slugs.ts`) :
  `/a-propos` ↔ `/en/about`, `/galerie` ↔ `/en/gallery`, etc. L'espace connecté
  garde ses chemins (`/en/dashboard/admin`) : ces URL ne se partagent pas et ne
  s'indexent pas.
  - ⚠️ **`pathnames` de next-intl a été écarté sciemment.** Le déclarer rend le
    typage de `href` strict pour TOUTE l'application : 56 routes à énumérer et
    61 `href` dynamiques à convertir en `{pathname, params}` — cent cinquante
    points d'appel, dont tout l'espace connecté, pour sept URL publiques.
  - Le mécanisme tient en trois endroits : `marketingPath()` pour les liens
    sortants, le middleware pour la réécriture entrante, `localePath()` pour
    `hreflang` et le plan du site.
  - La forme non canonique (`/en/a-propos`) **redirige en 308** vers le slug
    anglais : deux URL pour une page, c'est du contenu dupliqué.
  - ⚠️ La réécriture doit reporter les en-têtes de `next-intl`, pas seulement
    changer le chemin. Deux pièges s'y cumulent, et chacun a son symptôme :
    lui passer la main rend `next()` sur la requête d'origine (404 muet) ;
    réécrire seul perd l'en-tête de locale, et `requestLocale` retombe sur le
    français — page au **titre anglais et au corps français**, que seule une
    vraie page ouverte à l'écran révèle.
  - `check-marketing-slugs.mjs` garde l'ensemble : carte cohérente avec les
    routes réelles, et aucun lien qui court-circuite `marketingPath` — ni en
    littéral (`href="/galerie"`), ni en indirect (`href={item.href}` depuis
    `MARKETING_NAV`, la forme qui a échappé deux fois à la première version).

### Backend — catalogues plats + ContextVar

```
app/core/i18n.py    # Locale, t(), current_locale(), coerce_locale(), format_long_date()
app/locales/{fr,en}.py   # 334 clés par langue : errors, emails, push, reports,
                         # date, validation, conversations, import, attendance, children
```

**Pourquoi une ContextVar plutôt qu'un paramètre `locale` partout** : les
`HTTPException` sont levées au fond des services, loin du routeur qui connaît
la requête. Propager la locale dans chaque signature aurait touché presque
toutes les fonctions du backend pour un seul paramètre. Une `ContextVar` est
isolée par tâche asyncio (deux requêtes concurrentes ne se marchent pas
dessus) et traverse les `await`.

Elle est posée **deux fois par requête** : d'abord depuis `Accept-Language`
(middleware HTTP), puis affinée par `users.locale` dès l'authentification.

```python
t("errors.children.not_found")                     # langue de la requête
t("emails.welcome.subject", user.locale, name=...)  # langue imposée
```

**Passer la locale explicitement pour tout ce qui sort du cycle
requête/réponse** — un email part vers UN destinataire, dans SA langue, qui
n'est pas celle de l'admin qui a déclenché l'envoi.

Repli : clé absente → tentative en français → à défaut la clé elle-même, avec
un avertissement journalisé. Une chaîne manquante dégrade l'affichage, elle ne
casse jamais une réponse HTTP.

### Emails — un environnement Jinja2 par langue

`app/modules/{auth,attendance,library,reports}/templates/{fr,en}/` — les 8
templates sont dédoublés, choisis d'après `users.locale` du destinataire. Les
environnements Jinja2 sont construits au chargement du module (un par langue) :
le rendu ne fait plus qu'indexer.

### Notifications push — rendues PAR destinataire

Un même événement (diffusion, rapport validé) touche des parents de langues
différentes : la locale **ne peut pas** être résolue en amont. Les services
passent des **clés** (`title_key`, `body_key`, `body_params`) et
`notifications/service.py` rend `t(key, locale)` **à l'intérieur** de la boucle
d'envoi.

### Documents générés — locale en paramètre EXPLICITE

| Document | Fichier | Langue |
|---|---|---|
| Bulletin annuel (PDF) | `reports/pdf.py` | `users.locale` du parent |
| Export présences (PDF + Excel) | `attendance/export.py` | Compte de l'appelant |
| Modèle / export enfants (XLSX, CSV) | `children/export.py` | Langue de la requête |

Jamais `current_locale()` ici : le rendu part dans un thread
(`asyncio.to_thread`), hors du contexte de la requête, et s'adresse souvent à
quelqu'un d'autre que l'appelant.

⚠️ **Les EN-TÊTES de colonnes de l'import/export enfants ne sont PAS
traduits** — ce sont les identifiants du format d'échange (`IMPORT_COLUMNS`),
reconnus tels quels à la relecture. Un export anglais à en-têtes anglais ne
serait pas réimportable, alors que le round-trip export → import est la raison
d'être du format. Seuls l'aide, les titres de feuille et le nom du fichier
suivent la langue.

### Codes stables : l'API ne parle aucune langue (deux exceptions)

Principe déjà posé ailleurs dans ce fichier (« la base ne dépend jamais du
texte affiché »), étendu à l'API :

- `GET /rbac/permissions` renvoie **le code seul**, plus de `label`. Ces
  libellés n'alimentent aucun document : ils vivent dans
  `messages/{locale}/rbac.json`.
- Le champ `statut` du rapport d'import enfants renvoie `created` / `updated` /
  `rejected`, plus « créé » / « mis à jour » / « rejeté » que le frontend
  comparait littéralement.
- Les lignes de l'export présences portent des codes (`present`, `child`…) ;
  le rendu pose les libellés.

**Exception assumée — `GET /reports/vocabulary`** renvoie des libellés
**traduits dans la langue de l'appelant**, parce que le PDF du bulletin annuel
lit exactement les mêmes 44 chaînes : une seconde copie côté frontend finirait
par diverger. ⚠️ **La locale doit donc faire partie de la clé de cache React
Query** — sans elle, un changement de langue continue de servir la réponse
précédente. Le hook `useReportVocabulary()` s'en charge.

**Exception assumée — `reports.period_label`** : la colonne conserve le
libellé français posé à la création, mais **ce n'est plus ce qui s'affiche**.
L'API et les documents le recalculent à la lecture depuis
`period_start`/`period_end` via `reports/service.py::period_label()`. Un
libellé figé en base ne peut pas suivre la langue du lecteur — or le même
rapport est lu par une éducatrice francophone et un parent anglophone.

### Contenu rédigé par l'établissement — traduction automatique

Blog et menus sont écrits **une seule fois, en français** ; la version anglaise
est générée puis **stockée** (`app/core/translation.py`, Claude Haiku 4.5 par
défaut). Jamais calculée à la lecture : le site vitrine doit rester instantané,
indexable, et debout quand l'API de traduction tombe.

**Deux moteurs, un seul contrat** (`TRANSLATION_PROVIDER`) :

| | `anthropic` (défaut) | `libretranslate` |
|---|---|---|
| Qualité | Meilleure, surtout sur le ton | Honnête sur du français courant, en retrait sur les tournures |
| Coût | Payant à l'appel | **Gratuit, sans limite** |
| Dépendance | Clé API, connexion sortante | Un conteneur à faire tourner |
| Confidentialité | Le contenu part chez un tiers | Auto-hébergé : **rien ne quitte le serveur** |
| Exige | `ANTHROPIC_API_KEY` | `LIBRETRANSLATE_URL` |

Les deux respectent le même contrat — même nombre d'éléments en sortie qu'en
entrée, même ordre, `TranslationUnavailable` sur tout échec — si bien que la
mémoire, le dédoublonnage, le repli et les trois invariants ci-dessous valent
pour l'un comme pour l'autre. Changer de moteur ne demande qu'une variable.

LibreTranslate se lance avec le profil dédié du compose, hors du démarrage
normal (l'image embarque les modèles de langue, plusieurs Go) :

```bash
docker compose --profile translate up -d
# puis, dans backend/.env :
#   TRANSLATION_PROVIDER=libretranslate
#   LIBRETRANSLATE_URL=http://libretranslate:5000
```

⚠️ **Un appel HTTP par élément** côté LibreTranslate, à dessein : le tableau
dans `q` existe sur les versions récentes mais n'est pas garanti sur une
instance quelconque, et un tableau refusé ferait échouer tout le lot. La
mémoire dédoublonne déjà en amont, et une instance locale répond en quelques
dizaines de millisecondes.

⚠️ **La mémoire est partagée entre moteurs** : une entrée produite par Claude
est resservie telle quelle sous LibreTranslate, et inversement. C'est voulu —
on ne retraduit pas ce qui l'est déjà, et la cohérence d'un libellé d'une
semaine à l'autre prime sur l'homogénéité de style entre moteurs.

**Trois invariants, chacun sous test (`tests/e2e/test_translation.py`) :**

1. **L'humain a le dernier mot** — pour le blog ET pour les menus, avec une
   granularité différente parce que l'unité éditoriale diffère.
   - **Blog** : `articles.translation_status` (`pending` → `auto` →
     `manual` / `failed`) porte l'état de l'ARTICLE entier. Tant qu'il vaut
     `auto`, modifier le texte français relance la traduction ; dès qu'un
     rédacteur a corrigé l'anglais (`manual`), la machine n'y touche plus, même
     après dix modifications du français. Seul
     `POST /articles/{id}/retranslate` — un geste explicite — reprend la main.
   - **Menus** : pas de statut de semaine, un **marquage par CRÉNEAU** dans la
     branche `manual` du JSONB (`{jour: {créneau: true}}`). Geler les 20
     créneaux parce qu'un seul plat a été relu empêcherait de traduire ceux
     ajoutés le lendemain — or un menu se remplit jour après jour. Un créneau
     marqué n'est ni renvoyé au modèle ni écrasé ; il perd son marquage dès que
     **son** plat français change (la correction portait sur un autre plat,
     l'afficher serait un contresens — même raisonnement que `_salvage_english`).
2. **Best-effort strict.** Un échec ne bloque jamais une publication ni un
   enregistrement de menu : statut `failed`, repli français à la lecture,
   bouton « Retraduire ». Même politique que la messagerie, à l'opposé du mot
   de passe temporaire (qui bloque parce qu'il EST le seul canal de
   délivrance).
3. **Mémoire de traduction** (`translation_memory`, clé
   `(source_hash, source_locale, target_locale)`) : les menus répètent les
   mêmes plats chaque semaine, une entrée déjà vue ne repart jamais au modèle.
   Au-delà du coût, c'est ce qui garantit qu'un plat est traduit **pareil**
   d'une semaine à l'autre. Table **globale**, pas scopée par établissement :
   « riz au gras » se traduit pareil partout, et c'est un cache linguistique
   sans donnée personnelle.
   ⚠️ N'ayant aucune FK vers `establishments`, elle échappe au
   `TRUNCATE ... CASCADE` de `conftest.py` — vidée explicitement, sinon une
   entrée posée par un test fait sauter l'appel du suivant.

   ⚠️ **Une correction de menu est écrite dans la mémoire** (`is_correction`,
   `ON CONFLICT DO UPDATE`), et c'est ce qui donne son sens au point 1. Sans
   cette écriture, corriger « riz au gras » cette semaine ne servirait à rien :
   la semaine suivante relirait l'entrée posée par la machine et réafficherait
   la même erreur. La machine, elle, n'écrase jamais une entrée existante
   (`ON CONFLICT DO NOTHING`) — l'humain seul peut le faire.
   Deux conséquences assumées : la mémoire étant **globale**, une correction
   vaut pour tous les établissements (cohérent avec le choix d'origine, et une
   relecture humaine vaut mieux qu'une sortie de modèle) ; et `is_correction`
   existe pour qu'un futur rejeu de la mémoire (changement de prompt) puisse
   régénérer l'automatique **sans effacer** le travail de relecture.

**Rapports** : `content_en` (JSONB) porte la version anglaise des seuls champs
de **texte libre**, dans la même arborescence que `content` — notes de santé,
fait marquant, activités, observations par domaine, et la colonne `summary`
via `summary_en`. Les énumérations gardent leurs codes stables, déjà rendus
dans la langue du lecteur par les catalogues et `GET /reports/vocabulary`.

C'est le texte le plus personnel de la plateforme : le laisser en français
revenait à refuser au parent anglophone ce que l'établissement écrit sur son
propre enfant. Le **PDF du bulletin annuel** suit la même règle — il part déjà
dans la langue du parent, son contenu aussi.

- Repli **par CHAMP**, jamais par rapport : un bulletin dont une observation
  manque en anglais affiche les cinq autres traduites.
- En cas d'échec, les champs dont le français n'a pas bougé gardent leur
  traduction ; ceux dont le français a changé la perdent — afficher
  l'observation d'une période révolue sur un enfant serait pire qu'un repli.
- ⚠️ **`translation_pending`**, drapeau DÉRIVÉ recalculé à chaque tentative,
  existe pour que le balayage de reprise reste exact ET bon marché. Les menus
  s'en passent (fenêtre de quelques lignes) ; ici le volume grandit d'un
  rapport par enfant et par jour. Un `content_en IS NULL` n'aurait pas été
  exact : il rate les rapports **partiellement** traduits, ceux qu'une panne en
  cours de modification laisse derrière elle. Sous test, prouvé par sabotage.
- ⚠️ **Piège JSONB** : sans `none_as_null=True`, SQLAlchemy écrit un `null`
  JSON (la valeur) et non un NULL SQL — `WHERE content_en IS NULL` ne ramène
  alors rien alors que la colonne paraît vide côté Python. Piège vécu.

**Diffusions** : `title_en` / `body_en`. Une diffusion part à TOUS les parents
de l'établissement, anglophones compris ; la notification push elle-même part
dans la langue de chaque destinataire (`body_by_locale`), car elle est souvent
la seule chose qu'on lit d'une diffusion.

⚠️ La **vue de gestion garde le français**, même pour un admin dont le compte
est en anglais : c'est ce qu'il a écrit et ce que son formulaire réaffiche. Lui
renvoyer l'anglais lui ferait écraser la source au premier enregistrement.
`title_en` / `body_en` sont exposés à côté, pour corriger sans confondre.
Pas de colonne de statut : la règle est celle des créneaux de menu — une
correction vaut tant que le texte français ne bouge pas.

**Bibliothèque** : `books.description_en` (migration `c4a1f0d93e77`). C'était
le dernier contenu saisi qu'un parent anglophone recevait en français — la
description s'affiche telle quelle dans son portail.

- **Titre et auteur ne sont jamais traduits** : ce sont des noms propres.
  Rendre « Le Petit Prince » par « The Little Prince » renverrait le parent
  vers un livre que l'établissement n'a pas en rayon.
- **Pas de colonne de statut**, comme pour les diffusions : une correction vaut
  tant que le texte français ne bouge pas. Une `description_en` **vidée**
  explicitement signifie « régénère » — même contrat que l'écran de relecture
  des menus, et c'est ce qui évite qu'un formulaire postant toujours son champ
  ne grave une chaîne vide dans la mémoire de traduction.
- La vue de **gestion** garde le français et expose `description_en` à côté ;
  les portails **parent et éducateur** reçoivent `description` déjà dans la
  langue du lecteur, et `description_en` à `null` (l'afficher deux fois n'aurait
  aucun sens).
- `library/tasks.py` balaie les fiches actives à description française sans
  anglais — ce qui rattrape aussi **l'existant**, les lignes antérieures à la
  colonne. Sans ce balayage, un parent anglophone les lirait en français jusqu'à
  ce qu'un admin rouvre la fiche, c'est-à-dire en pratique jamais.

⚠️ **Les conversations privées ne sont PAS traduites** — décision explicite.
Traduire un échange en direct changerait la nature de la fonctionnalité :
l'admin verrait-il en français le message anglais du parent ? C'est le seul
contenu rédigé que la plateforme laisse tel quel.

**Menus** : le JSONB `content` est un arbre `{langue: {jour: {créneau: plat}}}`
(migration `5e16d04b9050`, l'existant remonté sous `fr`). `_localized()` sait
encore lire l'ancienne forme à plat — une donnée JSONB n'a pas de schéma imposé
par la base. Le repli est **par créneau**, pas par semaine : un plat ajouté
pendant une panne s'affiche en français sans faire basculer toute la semaine.
En cas d'échec sur une modification, les traductions dont le texte français
n'a pas bougé sont **conservées** ; celles dont le français a changé sont
écartées (afficher la traduction d'un plat remplacé serait pire qu'un repli).

**Écran de relecture des menus** (`GET`/`PATCH /menus/{week_start}/translation`,
`menus:write`) : français et anglais côte à côte. Trois choix à connaître —
- l'anglais renvoyé est celui qui est **stocké**, sans le repli créneau par
  créneau servi partout ailleurs : cet écran doit montrer les TROUS, c'est ce
  qu'on y cherche ;
- le corps **remplace** la branche anglaise en entier (même contrat que
  `PATCH /menus/{week_start}`) — un créneau laissé vide perd sa traduction et
  son marquage, donc repasse à la machine ;
- **aucune garde « semaine passée »**, contrairement à toutes les autres
  écritures du module. La règle « on ne réécrit jamais l'historique » protège
  ce qui a été SERVI ; une traduction ne dit rien de plus sur le repas. L'interdire
  rendrait incorrigible une erreur repérée le vendredi.

**Reprise planifiée** (`blog/tasks.py`, `menus/tasks.py`, `reports/tasks.py`,
`library/tasks.py`, beat horaire) : la
traduction étant best-effort, un incident passager laissait derrière lui du
contenu que plus personne ne reprenait — le bouton « Retraduire » suppose que
quelqu'un revienne voir l'article. Les deux tâches balaient ce qui est resté
en arrière.
- **Blog** : articles `published` + actifs en `pending`/`failed`, les plus
  anciens d'abord (avec une limite par passage, servir les plus récents ferait
  attendre indéfiniment un article coincé derrière un flux de publications).
  Les **brouillons sont exclus** : invisibles du public, souvent jamais publiés.
- **Menus** : pas de statut à interroger, l'état se lit dans le JSONB
  (`needs_translation()` : un créneau français sans anglais, hors créneaux
  relus à la main). Fenêtre limitée à la **semaine en cours et aux suivantes**,
  les seules qu'un parent puisse lire.
- Les deux ne font **rien** si `TRANSLATION_ENABLED` est faux — sans ce garde,
  chaque passage poserait `failed` sur des articles parfaitement sains.
- ⚠️ Compromis assumé : **aucune limite de tentatives**. Un article qui
  échouerait à chaque passage serait réessayé indéfiniment. Plafonner
  rouvrirait le trou qu'on vient de combler (un contenu abandonné en silence) ;
  le coût reste borné par `limit` × la fréquence du beat.

**Vocabulaires libres — étiquettes d'article et catégories de galerie**
(`blog_tags.name_en`, `blog_gallery_categories.name_en`, migration
`356af593e71c`) : ces deux listes sont créées à la volée par l'établissement et
s'affichent **sur le site vitrine** (les pastilles de filtre de `/actualites` et
`/galerie`). Elles restaient en français sur les pages anglaises.

- Traduction à la création et à chaque **renommage**, best-effort : un échec
  laisse `name_en` à NULL et la lecture publique retombe sur le français.
  Créer une étiquette ne dépend pas d'un service de traduction.
- **Pas de statut `manual` ici**, à la différence des articles. Un `name_en`
  fourni explicitement vaut correction et part dans `translation_memory`, qui
  le restituera à la prochaine traduction du même libellé — y compris pour un
  autre établissement. Pour un nom de deux mots qui revient partout, la mémoire
  tient le rôle du drapeau, et la correction profite à tous.
- ⚠️ Les routes publiques renvoient `name` **déjà dans la langue demandée**
  (`?locale=`), prêt à afficher ; `name_en` n'est exposé que pour l'écran de
  gestion, où le rédacteur édite le français et corrige l'anglais à côté.
  Les trois listes concernées sont `/tags`, `/gallery/categories` et
  `/gallery` (catégorie embarquée dans chaque photo).

**Blog public** : `GET /public/blog/{code}/articles?locale=en`. Le `?locale=`
fait foi — une réponse publique indexable doit dépendre de l'URL seule — avec
repli sur `Accept-Language` pour un lien nu, et sur le français pour une valeur
inconnue (une page vitrine ne renvoie pas 422 à un visiteur). La réponse porte
`locale`, la langue **réellement servie** : quand la traduction manque, le site
affiche le français **avec une mention explicite** plutôt que de laisser le
visiteur croire à un bug.

⚠️ `TRANSLATION_ENABLED=false` par défaut, **y compris en test** : personne ne
doit appeler une API payante pour avoir cloné le repo. La suite substitue un
faux traducteur déterministe — aucun appel réseau.

### Trois gardes de lint i18n — aucune ne suffit seule

`pnpm lint` les enchaîne toutes trois (plus `check-password-policy`, qui ne
relève pas de l'i18n). Chacune couvre un angle mort des deux autres,
et **toutes trois portent sur des défauts silencieux** : rien ne casse, le
type-check passe, la page s'affiche — en français au milieu d'une interface
anglaise.

| Garde | Ce qu'elle attrape | Angle mort des autres |
|---|---|---|
| `check-messages.mjs` | Clé appelée absente du catalogue ; valeur d'énumération sans libellé | Une chaîne en dur n'appelle aucune clé |
| `check-hardcoded-text.mjs` | Texte visible en dur dans le JSX (`JsxText` + `placeholder`/`title`/`alt`/`aria-label`) | Un message Zod vit dans un argument de fonction, pas dans le JSX |
| `check-zod-messages.mjs` | Messages de validation Zod écrits en français | Invisible pour les deux autres, mais s'affiche sous le champ fautif |

⚠️ `check-hardcoded-text` couvre aussi le premier argument de `toast.*` —
troisième angle mort refermé. Un message de toast ne vit ni dans le JSX ni dans
une position Zod : aucune garde ne le voyait, et c'est pourtant la phrase que
l'utilisateur lit quand quelque chose se passe mal. Trois annonçaient en
français, dans une interface anglaise, qu'un fichier était trop volumineux.

Les noms propres (« Les Petits Rayons De Soleil », « LPRDS ») sont en
ALLOWLIST : ajouter tout nouveau nom propre plutôt que le traduire.

Côté backend, `tests/e2e/test_i18n.py` impose la parité : mêmes clés dans les
deux catalogues, **mêmes paramètres d'interpolation** (un `{seconds}` oublié en
anglais n'échoue pas, il affiche la chaîne non interpolée), aucune chaîne vide,
et chaque valeur du vocabulaire des rapports traduite des deux côtés.

### Ajouter une chaîne — la marche à suivre

**Frontend** : ajouter la clé dans `messages/fr/<domaine>.json` **et**
`messages/en/<domaine>.json` (le garde `satisfies Messages` impose la parité),
puis `t('...')`. Un nouveau domaine doit être **enregistré dans
`messages/{fr,en}/index.ts`** — un domaine absent des deux langues ne peut pas
être détecté par le `satisfies`, et la page affiche les clés brutes (piège
vécu).

**Backend** : ajouter la clé dans `app/locales/fr.py` **et** `en.py`, puis
`t("clé")`. Pour une énumération exposée par l'API, ajouter aussi son libellé
frontend sous le groupe correspondant, et le déclarer dans `ENUM_GROUPS` de
`check-messages.mjs`.

**Pluriels et accords** : pluriels ICU côté frontend
(`{count, plural, one {# enfant} other {# enfants}}`), deux clés distinctes
côté backend (cf. `conversations.library_reminder.overdue_one|many`). La règle
de pluriel appartient à la langue, jamais à l'appelant — pas de `+ "s"` en
Python ni en TypeScript.

**Dates** : `format_long_date()` côté backend (l'ORDRE des segments vient du
catalogue via `date.long`, pas du code) ; `useFormatter` / `intlLocale()` côté
frontend. Jamais de `strftime("%A %d %B %Y")` — il dépend de la locale
*système* du conteneur, souvent `C`, donc anglais quoi qu'on demande.

---

## Variables d'environnement

### Backend — `lprds-backend/.env`
```env
APP_NAME=LPRDS Backend
APP_ENV=development
DEBUG=true
DATABASE_URL=postgresql+asyncpg://adminlprds:lprds@localhost:5432/lprds_database
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=<hex 32 bytes>
# Rotation des badges QR : ancienne SECRET_KEY le temps de réimprimer (vide = aucune)
QR_KEY_PREVIOUS=
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=30
RESET_TOKEN_EXPIRE_MINUTES=60
FRONTEND_URL=http://localhost:3000
# Anti brute-force /auth/login — cf. section Authentification
LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5
LOGIN_RATE_LIMIT_WINDOW_SECONDS=300
# Anti-abus /auth/password-reset — cf. section Authentification. DEUX compteurs.
PASSWORD_RESET_RATE_LIMIT_PER_EMAIL=3
PASSWORD_RESET_RATE_LIMIT_PER_IP=10
PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS=3600
# Relance d'invitation : temporisation par compte visé (double clic).
INVITATION_RESEND_COOLDOWN_SECONDS=60
# Notification email d'un message privé : une seule par conversation et par
# destinataire sur cette fenêtre. Levée si l'envoi échoue (rien n'a été délivré).
MESSAGE_EMAIL_COOLDOWN_MINUTES=30
# Origines CORS supplémentaires (séparées par des virgules).
# FRONTEND_URL est toujours autorisée — inutile de la répéter ici.
CORS_EXTRA_ORIGINS=
MAIL_USERNAME=<mailtrap>
MAIL_PASSWORD=<mailtrap>
MAIL_FROM=hello@lespetitsrayonsdesoleil.net
MAIL_FROM_NAME=LPRDS
MAIL_PORT=587
MAIL_SERVER=sandbox.smtp.mailtrap.io
MAIL_STARTTLS=true
MAIL_SSL_TLS=false
# Dev/test : n'établit aucune connexion SMTP, les emails sont ignorés (défaut false)
MAIL_SUPPRESS_SEND=false
# Plafond d'une session SMTP. ⚠️ Le défaut d'aiosmtplib est de 60 s et n'était
# pas surchargé : c'était l'attente la plus longue de la plateforme, et elle se
# paie PAR message (cf. « Valider ne doit pas attendre le facteur »).
MAIL_TIMEOUT_SECONDS=20
STORAGE_BACKEND=local
STORAGE_LOCAL_PATH=./media
# Pièces jointes — le TYPE est lu dans le contenu du fichier, jamais dans ce
# que le navigateur en dit : plus aucune liste blanche à tenir (les anciennes
# *_ALLOWED_ATTACHMENT_TYPES sont ignorées, elles peuvent être effacées).
# Une IMAGE au-dessus du plafond est recompressée ; une VIDÉO est refusée.
MESSAGING_MAX_ATTACHMENT_MB=30
MESSAGING_MAX_VIDEO_MB=50
REPORTS_MAX_ATTACHMENT_MB=50
BLOG_MAX_ATTACHMENT_MB=50
# Dossier d'inscription enfant — images + PDF, jamais de vidéo. La compression
# ne descend pas sous 1600 px : une pièce d'identité doit rester lisible.
CHILDREN_MAX_ATTACHMENT_MB=10
# Couverture d'un livre (module bibliothèque) — UNE image par livre, jamais de
# vidéo ni de PDF. Plafond bas : elle s'affiche en vignette dans une grille.
LIBRARY_MAX_COVER_MB=10
# Notifications push Web (PWA Phase 2) — clés VAPID (privée JAMAIS exposée au frontend)
VAPID_PRIVATE_KEY=<vapid privée>
VAPID_PUBLIC_KEY=<vapid publique>
VAPID_SUBJECT=mailto:hello@lespetitsrayonsdesoleil.net
# Plafond d'un envoi push. ⚠️ pywebpush passe 10 000 s à requests par défaut —
# près de trois heures, c'est-à-dire aucune borne en pratique.
PUSH_TIMEOUT_SECONDS=10
# Traduction automatique du contenu saisi (blog, menus) — cf. section
# « Internationalisation ». Best-effort strict : un échec ne bloque jamais une
# publication, le site vitrine retombe sur le français.
# ⚠️ Laisser à false en dev ET en test — sinon chaque publication d'article et
# chaque enregistrement de menu appelle une API payante.
TRANSLATION_ENABLED=false
# Moteur : "anthropic" (payant, meilleure qualité) ou "libretranslate"
# (open source, auto-hébergeable, gratuit) — même contrat, cf. ci-dessus.
TRANSLATION_PROVIDER=anthropic
ANTHROPIC_API_KEY=
TRANSLATION_MODEL=claude-haiku-4-5
# Moteur gratuit — service "libretranslate" du compose, profil "translate".
LIBRETRANSLATE_URL=
# Uniquement pour une instance PUBLIQUE qui l'exige ; inutile en auto-hébergé.
LIBRETRANSLATE_API_KEY=
# Au-delà, la requête n'attend plus : statut `pending`, l'utilisateur relance
# depuis l'interface (« Retraduire »).
TRANSLATION_TIMEOUT_SECONDS=20
```

### Frontend — `lprds-frontend/.env`
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_APP_NAME=LPRDS - Gestion Crèche
# Code court unique de l'établissement (préfixe de matricule, ex. LPRDS) —
# sert de scope aux endpoints PUBLICS du site vitrine (/api/v1/public/blog/{code}/…)
NEXT_PUBLIC_ESTABLISHMENT_CODE=LPRDS
# Version du bundle, lue AU BUILD (pas au runtime) — sert au sondage
# /version.json qui déclenche le rechargement automatique après déploiement.
# ⚠️ En prod Docker, la fixer (ex. hash git) AVANT `docker compose up --build`.
NEXT_PUBLIC_APP_VERSION=
```

---

## Commandes de développement

### Backend
```bash
cd ~/lprds-backend
source .venv/bin/activate

# Démarrer le serveur
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Créer le premier superadmin
python -m app.core.seed

# Nouvelle migration
alembic revision --autogenerate -m "description"
alembic upgrade head

# Vérifier la syntaxe d'un fichier
python -c "import py_compile; py_compile.compile('app/modules/auth/models.py')"

# Suite de tests (cf. section "Tests automatisés" plus bas)
pytest

# Avec Docker (backend + Postgres + Redis, migrations auto au démarrage)
docker compose up --build
```

### Frontend
```bash
cd ~/lprds-frontend

# Démarrer le serveur de dev
pnpm dev

# Vérifications avant commit
pnpm type-check
pnpm lint      # eslint + check-messages + check-hardcoded-text + check-zod-messages
               #   + check-locale-resolution + check-marketing-slugs
               #   + check-private-routes + check-password-policy + check-sw-cache
               #   + check-public-assets
pnpm build

# Ajouter un composant shadcn
pnpm dlx shadcn@latest add <composant>
```

#### Les trois gardes i18n de `pnpm lint`

Aucune ne suffit seule : elles couvrent trois angles disjoints, et une chaîne
non traduite ne casse jamais rien — ni au type-check, ni à l'exécution.
(`pnpm lint` enchaîne deux autres gardes hors traduction :
`check-password-policy`, sur la politique de mot de passe, et `check-sw-cache`
+ `check-public-assets`, sur le service worker et les assets statiques —
cf. ci-dessous.)

| Script | Vérifie | Sans lui |
|---|---|---|
| `scripts/check-messages.mjs` | Toute clé `t('…')` appelée existe au catalogue français | `next-intl` affiche le chemin de la clé tel quel à l'écran |
| `scripts/check-hardcoded-text.mjs --strict` | Aucun texte visible n'est écrit en dur dans le JSX | La chaîne s'affiche telle quelle quelle que soit la langue choisie |
| `scripts/check-zod-messages.mjs --strict` | Aucun message de validation Zod n'est écrit en dur | Le message s'affiche en français sous le champ fautif, au premier formulaire mal rempli |

Le troisième cible les **positions où Zod attend un message** (`.min()`,
`.regex()`, `.refine()`, `message:`, `required_error:`…) — un message vit dans
un argument de fonction, jamais dans le JSX, donc le deuxième ne peut
structurellement pas le voir. Cibler la position plutôt que le fichier évite de
confondre un message avec une valeur d'énumération ou un nom de champ.

⚠️ **`check-hardcoded-text.mjs` a été réécrit après TROIS faux « aucune
occurrence »** — c'est la leçon la plus chère du chantier i18n :

1. l'analyse se faisait ligne à ligne, donc un paragraphe JSX écrit sur
   plusieurs lignes était invisible (toute la page `/offline`) ;
2. la détection reposait sur les accents et une poignée de mots-outils, donc
   « Hors ligne », « Retour », « Annuler » passaient — 78 chaînes ;
3. même élargie, elle ratait les mots isolés sans accent — « Repas »,
   « Personnel », « Oui », « Non », « Tableau de bord » — 148 chaînes.

Les trois échecs venaient de la même racine : **deviner du texte avec une
expression régulière sur du code**. Le fichier est donc désormais analysé par
le compilateur TypeScript (`ts.createSourceFile`), et seuls les nœuds qui sont
réellement du texte affiché sont examinés. La position suffisant à qualifier le
défaut, la question « ce texte est-il français ? » ne se pose plus : **tout**
littéral en position visible est signalé, anglais compris. C'est ce qui ferme
la classe de bug au lieu d'en corriger un symptôme de plus.

Une `ALLOWLIST` en tête de script porte les noms propres, sigles et formats
(LPRDS, PDF, Excel, JPG…) : un fragment n'est signalé que s'il reste des
lettres une fois ces jetons retirés. Lancés sans `--strict`, les scripts
listent sans échouer.

⚠️ **`VISIBLE_ATTRS` ne couvrait que les attributs HTML** (`placeholder`,
`title`, `alt`, `aria-label`). Or les composants du projet passent leur texte
par des **props** — `<ConfirmDialog description=… confirmLabel=…>`,
`<PageHeader description=…>` — et sept chaînes françaises y vivaient, dont six
dans des dialogues de confirmation : désactiver un parent ou un membre du
personnel, retirer une photo de galerie, un document d'enfant, prévenir les
parents d'absents. Toutes s'affichaient en français dans une interface
anglaise. La garde regardait exactement au bon endroit avec une liste trop
courte d'un cran ; `description`, `subtitle`, `confirmLabel`, `cancelLabel` et
`emptyLabel` l'ont rejointe, et le critère reste le même — le NOM qualifie le
défaut, la forme de la valeur (littéral, gabarit) n'a pas à être devinée.

Trois de ces sept chaînes avaient leur clé **déjà présente dans les deux
catalogues**, simplement jamais appelée (`status.confirmBody` côté parents et
personnel, `dashboard.notifyBody` côté présences) : la traduction existait, le
code l'ignorait. Un catalogue complet ne prouve rien tant que personne ne
vérifie qu'il est lu.

⚠️ **Angles morts restants, connus et non couverts** — dans les deux cas la
frontière entre texte affiché et valeur technique (classes CSS, identifiants,
paramètres d'API) n'est pas décidable par la position seule :

1. les littéraux passés dans une expression JSX (`{cond ? 'Oui' : 'Non'}`) —
   les **gabarits**, eux, sont désormais couverts dès qu'ils sont en position
   d'attribut visible ;
2. les **valeurs par défaut de paramètres** — `StatusPill` affichait « Actif »
   dans tout l'espace admin anglophone à cause de
   `activeLabel = 'Actif'`, et douze de ses treize appels ne passaient rien.
   Un composant qui affiche du texte doit le **traduire lui-même**, les props
   ne servant qu'à préciser (la bibliothèque dit « disponible »).

Les occurrences connues sont traitées ; un relevé par AST des valeurs par
défaut littérales ne laisse plus que des valeurs techniques.

#### `check-sw-cache.mjs` — le service worker, rejoué hors navigateur

`public/sw.js` n'est couvert ni par `tsc` ni par ESLint, et **tous ses défauts
sont silencieux** : la page s'affiche, simplement dans la mauvaise langue ou
avec un contenu qui aurait dû disparaître. Les trois qui ont réellement existé
le montrent — page hors-ligne anglaise stockée sous la clé française, espace
connecté qui restait sur le disque après déconnexion, accueil suivant la langue
de l'APPAREIL et non celle de l'utilisateur. Aucun n'aurait été vu sans ouvrir
un vrai navigateur hors ligne, dans la bonne langue, au bon moment.

La garde charge le VRAI fichier dans un contexte minimal (`caches`, `fetch`,
`self`) avec un `fetch` qui imite le middleware, et vérifie ce que le worker met
en cache, sous quelle clé, et ce qu'il sert hors ligne — précache selon la
langue, réalignement sur le choix de l'utilisateur, purge de fin de session.

⚠️ **Le `fetch` simulé doit rester le miroir de `src/proxy.ts`** : c'est
lui qui décide des redirections, donc de tout ce qui est vérifié. Sa première
version redirigeait `/icons/...`, que le matcher réel exclut — la garde
accusait alors le worker à tort. Les cinq contrôles ont été prouvés par
sabotage (cf. `lint-guards-must-fail-first`).

#### `check-public-assets.mjs` — un asset ne doit pas passer par le middleware

Un fichier de `public/` n'a aucune route sous le segment `[locale]` : s'il
n'est pas exclu du matcher, le middleware le réécrit vers ce segment et la
réponse est une 404 (ou une redirection vers `/en/...`, qui n'existe pas
davantage). **Rien ne le signale** — `pnpm build` passe, le fichier est dans
l'image, et c'est l'URL seule qui échoue.

La garde collecte les chemins référencés par `src/app/manifest.ts` et par la
liste précachée de `public/sw.js`, et exige que tout chemin portant une
EXTENSION soit exclu du matcher. Les chemins sans extension (`/`, `/en`,
`/offline`) sont des PAGES et doivent au contraire y passer — c'est le
middleware qui les réécrit vers la bonne langue. Prouvée par sabotage, dont le
faux positif inverse (une page ajoutée au précache ne doit pas être signalée).

⚠️ **Un schéma Zod constant au niveau module ne peut pas appeler `t`** (le hook
n'existe qu'à l'intérieur du composant). Le patron du projet est une fabrique :
`const makeSchema = (t: T) => z.object({…})`, `type Form =
z.infer<ReturnType<typeof makeSchema>>`, puis
`zodResolver(makeSchema(t))` au point d'appel.

La parité fr/en, elle, est tenue par le type : `messages/en/index.ts` porte un
`satisfies Messages` dérivé du français, donc une clé ajoutée d'un seul côté
casse `pnpm type-check`. Ajouter une clé = la poser dans **les deux**
catalogues.

---

## Tests automatisés

Suite pytest committée (`tests/`), portée à partir des scripts E2E manuels
utilisés pendant tout le développement du projet — même méthode, désormais
rejouable en CI/localement au lieu de vivre dans un répertoire jetable.

### Architecture : un vrai serveur, un schéma Postgres dédié

`tests/conftest.py` démarre un **vrai serveur uvicorn** (thread dédié, une
fois par session pytest) servant la même app FastAPI qu'en prod ; les tests
tapent dessus en HTTP via un client `httpx` synchrone — exactement la méthode
validée manuellement tout au long du projet, simplement automatisée.

**Isolation des données** : plutôt qu'une base Postgres séparée (`CREATEDB`
non disponible pour le rôle applicatif dans cet environnement), les tests
tournent dans un **schéma Postgres dédié** (`db_schema` dans
`app/core/config.py`, valeur fixe `pytest`) de la **même base** que le dev —
jamais dans `public`. Mécanisme :
- `app/core/database.py` et `migrations/env.py` acceptent tous les deux un
  `connect_args={"server_settings": {"search_path": "<schema>,public"}}`
  quand `settings.db_schema` est défini — **vide par défaut, donc strictement
  aucun effet en dev/prod** (`DB_SCHEMA` n'est jamais positionné hors tests).
- `tests/conftest.py` définit `DB_SCHEMA=pytest` dans `os.environ` **avant**
  le premier import de `app.core.config` (singleton résolu à l'import), crée
  le schéma, migre via Alembic (`command.upgrade(cfg, "head")`, programmatique),
  puis le supprime en fin de session (`DROP SCHEMA ... CASCADE`).
- **Garde de sécurité explicite** : si `DB_SCHEMA` résout à `public` ou une
  chaîne vide, la session pytest refuse de démarrer (`RuntimeError`) — aucun
  risque de vider la base de dev par erreur de configuration.
- Avant **chaque test** (fixture `autouse`), un moteur SQLAlchemy jetable
  (créé et `dispose()` à l'intérieur du même `asyncio.run()`, jamais partagé
  entre deux appels — évite tout risque de connexion asyncpg recyclée d'une
  boucle asyncio fermée à une autre) exécute `TRUNCATE TABLE establishments
  CASCADE` puis réinsère le superadmin — même discipline de reset que les
  scripts manuels utilisés pendant le développement.

⚠️ **`translation_memory` n'a aucune FK vers `establishments`** (cache
linguistique global, pas une donnée métier) : le `CASCADE` ci-dessus ne
l'atteint pas, elle est donc vidée explicitement. Sans ça, une entrée posée par
un test fait sauter l'appel de traduction du suivant — au point de masquer un
échec attendu (piège vécu). Toute future table hors graphe d'`establishments`
devra être ajoutée là.

**Isolation Redis** : même principe, mais par **index de base** plutôt que
par schéma (Redis n'a pas l'équivalent) — `tests/conftest.py` force
`REDIS_URL` sur l'index **15** (jamais le 0 du dev) avant le premier import
de `app.core.config`, et `FLUSHDB` cet index avant **chaque test**. Sans ça,
un compteur de rate-limit (`login_attempts:...`) ou un token révoqué posé par
un test contaminerait soit la session dev, soit le test suivant — les clés
Redis n'étant pas scopées comme les tables Postgres le sont par schéma.

### Lancer les tests

```bash
pytest                              # toute la suite
pytest tests/e2e/test_blog.py -v    # un seul module
pytest -k reports                   # par mot-clé
```

Aucune étape manuelle requise : le schéma de test, les migrations et le
superadmin sont entièrement pris en charge par `conftest.py`. Le `.env` du
dev (`DATABASE_URL`, `REDIS_URL`) sert de base — seuls le `search_path`
(Postgres) et l'index de base (Redis) sont dérivés pour les tests, jamais
la base, l'hôte ni le port.

### Contenu de la suite

```
tests/
├── conftest.py                          # infra : schéma, migrations, serveur live, reset
├── helpers.py                           # ck/login/onboard/PNG partagés
└── e2e/
    ├── test_smoke.py                    # santé de l'infra elle-même
    ├── test_core_modules_smoke.py       # golden path : auth, RBAC, organisation,
    │                                     #   enfants, parents, staff, présences, messagerie
    ├── test_attendance_correction.py      # correction manuelle (PATCH ligne + saisie manuelle, 403 sans write)
    ├── test_attendance_exemptions.py     # exemptions : la SECTION couvre ses
    │                                     #   enfants, la période décide seule, et
    │                                     #   l'échéance ne réécrit PAS l'historique ;
    │                                     #   annuler ≠ raccourcir ; parents d'un
    │                                     #   dispensé jamais interrogés (deux voies) ;
    │                                     #   notification une seule fois ; `covers()`
    │                                     #   prouvé au ras du modèle
    ├── test_reports_workflow.py         # cycle de vie complet (soumission/validation/rejet)
    ├── test_reports_daily_content.py    # contenu structuré quotidien + pièces jointes
    ├── test_reports_bimensuel_content.py
    ├── test_reports_annuel_content.py   # + génération PDF
    ├── test_reports_draft_partial.py  # brouillon partiel accepté, soumission/validation strictes
    ├── test_reports_group_scope.py       # un rapport sans groupe, un enfant qui
    │                                     #   change de groupe : visible de l'éducatrice
    │                                     #   au lieu d'un 409 sur un rapport fantôme
    ├── test_reports_attachment_rules.py # qui pose une photo et quand ; `submit`
    │                                    #   par un admin renvoie bien « validated »
    ├── test_reports_validation_flow.py  # valider n'attend ni l'email ni le push,
    │                                    #   un envoi refusé ne prive pas les AUTRES
    │                                    #   parents, retoucher un SOUMIS puis valider
    │                                    #   publie la RETOUCHE, et les plafonds des
    │                                    #   bibliothèques sont réellement posés
    ├── test_parent_child_portal.py       # le portail parent : la fiche ENTIÈRE de
    │                                     #   son enfant (observations internes
    │                                     #   comprises, décision explicite), en
    │                                     #   lecture seule ; l'enfant d'une autre
    │                                     #   famille en 404 et jamais 403 ; et le
    │                                     #   parent lit RIGOUREUSEMENT le même
    │                                     #   historique que l'établissement
    ├── test_guardian_invitation.py       # ouvrir un compte à un tuteur DEPUIS la
    │                                     #   fiche enfant : le second enfant d'une
    │                                     #   famille rattache au lieu de refuser, la
    │                                     #   casse de l'email ne crée pas de doublon,
    │                                     #   un compte désactivé n'est pas réactivé,
    │                                     #   et corriger la fiche ne rompt PAS le
    │                                     #   rattachement (trouvé à l'écran)
    ├── test_nicknames.py                # le surnom est le nom affiché : exigé pour
    │                                    #   un admin, posable après coup, renvoyé par
    │                                    #   /auth/me, et l'email de bienvenue le dit
    ├── test_email_deliverability.py     # Message-ID sur notre domaine, partie
    │                                    #   text/plain, HTML préféré — ce que Yahoo
    │                                    #   exigeait et que nous ne donnions pas
    ├── test_email_links.py              # les liens des emails mènent à une route
    │                                    #   qui existe (comparés à l'arbre frontend)
    ├── test_child_photo.py              # photo d'enfant : qui peut la poser
    │                                    #   (admin, parent, éducatrice du groupe)
    ├── test_media_thumbnails.py         # ?thumb : nettement plus léger, original
    │                                    #   intact, vidéo servie telle quelle, cache
    ├── test_media_uploads.py            # même photo acceptée quel que soit le MIME
    │                                    #   annoncé, image recompressée, fichier
    │                                    #   déguisé refusé — les QUATRE modules,
    │                                    #   + plancher de lisibilité des documents
    ├── test_gallery.py                  # agrégation rapports/messagerie, filtres RBAC
    ├── test_menus.py                    # lecture ouverte vs historique restreint
    ├── test_blog.py                     # workflow publication, soft delete, accès PUBLIC
    ├── test_i18n.py                     # catalogues symétriques, précédence users.locale,
    │                                    #   vocabulaire traduit, correspondance 1:1 section/groupe,
    │                                    #   libellé de période, exports bilingues
    ├── test_translation.py              # blog/menus/rapports/diffusions/descriptions de livres traduits,
    │                                    #   correction `manual` jamais écrasée,
    │                                    #   contrat du moteur LibreTranslate (sans réseau),
    │                                    #   repli sur échec, mémoire de traduction (faux traducteur),
    │                                    #   correction de menu propagée à la semaine suivante,
    │                                    #   reprise planifiée (tâches Celery appelées directement)
    ├── test_library.py                  # catalogue, prêts/retours, rappels + granularité read/write/lend,
    │                                     #   borne de pagination alignée sur le reste de l'API,
    │                                     #   et l'anti-doublon des rappels PERSISTÉ quand c'est le
    │                                     #   beat qui déclenche (la tâche commite elle-même)
    ├── test_library_requests.py         # le parent RÉSERVE : une demande immobilise
    │                                    #   un exemplaire, l'annulation le rend, aucun
    │                                    #   rappel sur un livre jamais remis, les dates
    │                                    #   courent depuis la REMISE, un enfant n'a qu'un
    │                                    #   livre à la fois, et un livre d'une AUTRE
    │                                    #   section que la sienne est refusé
    ├── test_library_cover.py            # couverture d'un livre : QUI la voit — gestion,
    │                                    #   parent et éducatrice par trois portes, et
    │                                    #   personne d'autre ; vignette, remplacement qui
    │                                    #   efface l'ancien fichier, retrait idempotent,
    │                                    #   et le livre EMPRUNTÉ qui reste visible du
    │                                    #   parent après sa sortie du périmètre
    ├── test_messaging_scope_and_media.py # diffusions ciblées par départements, vidéo en conversations
    ├── test_message_email.py         # notification email d'un message privé :
    │                                 #   le CORPS ne voyage jamais, un échange ne
    │                                 #   fait qu'UN email, l'échec lève la
    │                                 #   temporisation, et le lien mène à LA
    │                                 #   conversation — pas au même écran des
    │                                 #   deux côtés
    ├── test_announcement_email.py    # notification email d'une diffusion :
    │                                 #   ciblage respecté, lien vers LA diffusion,
    │                                 #   échec SMTP non bloquant, langue du destinataire
    ├── test_announcement_signature.py # signature d'une diffusion : 409 sur une seconde
    │                                 #   signature, 422 sans drapeau, registre à trois états
    │                                 #   (le parent sans trace en tête), drapeau retiré sans
    │                                 #   effacer, compteur borné à l'audience courante
    ├── test_messaging_edit_delete.py # édition (15 min, auteur), suppression douce, lot + quota 15,
    │                                 #   retrait PJ, pagination curseur before_id
    ├── test_notifications.py            # abonnements push avec des clés de la VRAIE
    │                                    #   taille, publication qui n'attend pas les
    │                                    #   push, ménage des abonnements morts en fond,
    │                                    #   taille (65 et 16 octets), un appareil n'écrase
    │                                    #   pas l'autre, retrait idempotent borné au compte,
    │                                    #   410 purge / 503 conserve, diffusion poussée
    │                                    #   dans la langue du DESTINATAIRE
    ├── test_hardening.py                # rate limiting /auth/login ET /auth/password-reset
    │                                    #   (par email ET par IP, 429 invariant sur une
    │                                    #   adresse inconnue), format d'erreur uniforme
    ├── test_rbac.py                     # rôles & permissions : les deux MIROIRS du
    │                                    #   catalogue (enum ↔ table ↔ copie frontend),
    │                                    #   superadmin exclu, rôle désactivé inerte,
    │                                    #   404 inter-établissement, découpage présences
    │                                    #   (badges ≠ réglages), clé stable des rôles
    │                                    #   socles, et l'annuaire sur le cas signalé
    ├── test_schema_drift.py             # modèles ↔ schéma migré (cf. « Registre central »)
    └── test_seasonal_theme.py           # thèmes saisonniers : le décor de l'admin
                                         #   s'impose au personnel ET aux parents,
                                         #   aucune permission RBAC ne le délègue,
                                         #   la vitrine le lit SANS compte, et rien
                                         #   ne casse sur un code inconnu ou un
                                         #   établissement désactivé
```

`test_core_modules_smoke.py` couvre le **golden path** des modules construits
avant Rapports/Galerie/Menus/Blog (jamais portés en script E2E jusqu'ici) —
pas une couverture exhaustive des cas limites, qui existe déjà côté
rapports/galerie/menus/blog. À enrichir au fil de l'eau si des régressions y
apparaissent.

> Convention : `ck(label, got, exp)` (dans `tests/helpers.py`) reste utilisée
> à la place d'un `assert` nu — un test E2E enchaîne des dizaines de
> vérifications sur un même scénario monté une fois ; le libellé permet de
> voir immédiatement QUEL contrôle métier a échoué, sans relire tout le corps
> du test.

### Dates dans les tests

Jamais de date codée en dur pour une comparaison au « aujourd'hui » serveur
(ex: le module Menus compare `week_start` à la semaine en cours) — toujours
calculée par rapport à `date.today()` au moment de l'exécution (cf.
`test_menus.py`). Un test committé doit rester valide indéfiniment, contrairement
à un script manuel ponctuel où une date figée pour la session suffisait.

---

## ⚠️ Une fonctionnalité éteinte doit le DIRE au démarrage

**Deux variables seulement sont obligatoires** (`DATABASE_URL`, `SECRET_KEY`) ;
les quarante-six autres ont un défaut. Le backend démarre donc parfaitement avec
une fonctionnalité entière hors service, et ne le signale nulle part.

Ce n'est pas théorique. Découvert en production, par hasard, en cherchant autre
chose : **les clés VAPID n'y avaient jamais été posées**, donc aucune
notification push n'est jamais partie — ni « rapport validé », ni « nouveau
message », ni diffusion. Tout le travail sur les destinations de notification
(mener au bon rapport, au bon onglet de messagerie) n'a jamais rien produit en
vrai. L'envoi étant best-effort, l'échec est journalisé au fond du module et
n'atteint jamais un écran.

Deux raisons se cumulaient, et aucune ne se voyait :

1. **La commande de génération des clés vivait en commentaire, en DEUX copies,
   toutes deux fausses** — `print(v)` affichait la représentation de l'objet
   dans `config.py`, et `.env.example` appelait `private_key_b64()`, une méthode
   qui n'existe pas dans `py_vapid`. Deux copies, deux erreurs différentes,
   aucune jamais exécutée. D'où `backend/scripts/generate_vapid_keys.py` : une
   commande qu'on exécute se fait démentir, un commentaire qu'on recopie non.
2. **Le développement local, lui, AVAIT des clés** — et c'est ce qui a fait
   croire que la fonctionnalité marchait quelque part. ⚠️ **Elles sont
   pourtant inutilisables** : vérifié le 12/10/2026, `VAPID_PUBLIC_KEY` du
   `backend/.env` de développement fait **44 caractères (33 octets, préfixe
   0x03)**, c'est-à-dire un point de courbe COMPRESSÉ. Le navigateur exige la
   forme non compressée (65 octets, préfixe 0x04, 87 caractères) pour
   `applicationServerKey` : `pushManager.subscribe()` y échoue donc toujours.
   La production, elle, porte bien une clé de 87 caractères.
   **À régénérer en local** avec `scripts/generate_vapid_keys.py`, qui produit
   la bonne forme — sans quoi la prochaine vérification locale conclura à tort
   que le correctif ne marche pas.

`_warn_dormant_features()` (`app/main.py`, appelé au `lifespan`) annonce donc au
démarrage ce qui dort — push sans clés VAPID, traduction inactive — en nommant
la commande qui répare. Un **avertissement, jamais une erreur** : ces
fonctionnalités sont facultatives, et refuser de démarrer serait une bien pire
panne. Même raisonnement que l'avertissement `pillow-heif` de `media.py` : une
dégradation CHOISIE se dit, une dégradation SUBIE se découvre trop tard.

⚠️ Le garde distingue « drapeau éteint » de « drapeau allumé mais sans clé » —
le second est le vrai piège, puisqu'on croit avoir activé la fonctionnalité. Et
une seule des deux clés VAPID ne vaut pas configuration.

⚠️ **Un couple de clés VAPID DIFFÉRENT par environnement** : partagées, un
abonnement pris en préprod resterait valide en production, et une notification
de test partirait à de vrais parents. Changer les clés d'une installation
existante invalide tous les abonnements déjà pris.

## Tâches planifiées — worker et beat

Deux services du compose, `worker` et `beat`, démarrés avec le reste
(`docker compose up`). Ils réutilisent l'image du backend mais **pas son
entrypoint**, qui migre, seede et lance uvicorn : `entrypoint: []` le neutralise
explicitement, sinon trois conteneurs migreraient la base en même temps.

| Tâche | Quand |
|---|---|
| `attendance.notify_expired_exemptions_all` | 06:00 UTC |
| `library.send_due_reminders_all` | 07:00 UTC |
| `blog.retry_missing_translations` | toutes les heures à :05 |
| `menus.retry_missing_translations` | :20 |
| `reports.retry_missing_translations` | :35 |
| `library.retry_missing_translations` | :50 |

⚠️ **`beat` est un service SÉPARÉ, jamais `worker --beat`.** Le beat est un
ordonnanceur : il ne doit exister qu'en un exemplaire. Fusionné au worker, il
repartirait avec chaque réplique, et passer les workers à deux doublerait chaque
rappel reçu par un parent. La séparation permet de monter les workers sans
jamais toucher au nombre d'ordonnanceurs.

⚠️ **`crontab()` et non un intervalle en secondes.** Le planning disait
`60*60*24` sous un commentaire annonçant « chaque matin à 07:00 » : un intervalle
part du DÉMARRAGE du beat, donc les rappels seraient tombés à l'heure du dernier
déploiement — 3 h du matin chez le parent si la mise en production avait eu lieu
à 3 h. Personne ne pouvait le voir tant que rien ne tournait. Les quatre
rattrapages sont décalés de quinze minutes : ils tapent le même fournisseur de
traduction, et un lot simultané est le moyen le plus sûr de s'y faire limiter.

Réglages du worker, et ce qu'ils supposent :
- `task_acks_late` + `worker_prefetch_multiplier=1` — un worker tué en plein
  envoi rend sa tâche à la file au lieu de la perdre. Tenable **parce que**
  toutes les tâches sont idempotentes par construction (anti-doublon journalier
  `last_reminded_on`, mémoire de traduction, balayages qui ne sélectionnent que
  ce qui manque). Une future tâche non idempotente devra le reconsidérer.
  ⚠️ Et une idempotence **non commitée n'existe pas** : `last_reminded_on` était
  posé puis annulé à la fermeture de la session de la tâche — cf. « Et elle
  COMMITE elle-même » ci-dessous. L'hypothèse de ces deux réglages reposait
  donc sur une garde qui ne tenait pas sur le chemin du beat.
- `task_soft_time_limit` 10 min / `task_time_limit` 12 min — un balayage parti
  en vrille ne doit pas occuper le worker ni retarder les rappels du matin.
- `broker_connection_retry_on_startup` — en conteneur, le worker démarre souvent
  avant que Redis accepte des connexions. Celery réessaie aujourd'hui par
  défaut, plus en 6.0 ; sans ce réglage, `restart: unless-stopped` masquerait en
  boucle un worker qui sort une seconde trop tôt.
- L'état du beat vit dans le volume `lprds_celery_beat` : sans lui, chaque
  redémarrage repart d'une ardoise vierge et refait tomber les échéances passées
  — inoffensif grâce à l'idempotence, mais un parent recevrait un second rappel
  à chaque déploiement. ⚠️ Cette idempotence n'était pas persistée jusqu'au
  26/10/2026 : le second rappel partait pour de bon.
- `worker` et `beat` attendent `backend: service_healthy` (healthcheck sur
  `/health/ready`), pas `service_started` : l'entrypoint du backend est le seul à
  migrer, et une tâche partie avant aurait un schéma d'avance sur elle.

## Téléversement de médias — une seule porte, `app/core/media.py`

**Cinq** modules acceptent des fichiers : rapports, messagerie, blog (+
galerie du site vitrine), le **dossier d'inscription enfant** et la
**couverture d'un livre**. Les quatre premiers appliquaient chacun leur
variante de la même règle, et tous sur **le MIME déclaré par le navigateur** —
c'est précisément ce qui a mené à la porte unique ci-dessous, par laquelle le
cinquième est entré sans rien réécrire.

⚠️ **Le type d'un fichier se lit dans son CONTENU.** Une photo parfaitement
valide arrivant en `application/octet-stream` ou sans type du tout était
refusée, alors que la même photo passait depuis un autre appareil : c'est le
« certains formats passent, d'autres non » remonté par l'établissement, et ça
ne dépendait pas du format mais du chemin par lequel le fichier arrivait
(gestionnaire de fichiers, re-partage depuis une messagerie, `.heic` d'iPhone).
`media.sniff()` lit les octets ; `media.accept_upload()` est le seul point
d'entrée des cinq modules.

⚠️ **Le dossier d'inscription était le plus strict des quatre** : une liste
blanche de MIME exacts, sans même le sur-ensemble `image/*` des autres. Une
photo d'iPhone y était refusée **même correctement nommée `image/heic`**, et un
scan TIFF aussi — alors qu'un document d'inscription est très majoritairement
une pièce d'identité photographiée au téléphone. C'était donc le chemin qui
refusait le plus, sur le cas d'usage le plus fréquent.

Deux effets, et le second compte autant :
- on cesse de refuser ce qui est valide ;
- on cesse d'accepter ce qui ment. Un **SVG annoncé `image/png` passait** —
  or le SVG est refusé partout précisément parce qu'il peut porter du script.

| Cas | Avant | Maintenant |
|---|---|---|
| JPEG sans MIME / `octet-stream` | refusé | accepté, stocké `image/jpeg` |
| HEIC d'iPhone | accepté puis **illisible hors Safari** | converti en JPEG |
| Image au-dessus du plafond | refusée | recompressée |
| Vidéo au-dessus du plafond | refusée (message vague) | refusée, message qui dit pourquoi |
| SVG déguisé en PNG | **accepté** | refusé |
| PDF (messagerie) | accepté | accepté, inchangé |

**La compression joue la QUALITÉ avant la DÉFINITION.** Ré-encoder en JPEG à
qualité 85 suffit presque toujours (une photo de téléphone pèse ~8 Mo en HEIC
et ~2 Mo en JPEG 85 à définition identique) ; la définition ne baisse que si la
qualité n'a pas suffi, et par paliers de 20 % — diviser par deux faisait passer
d'« un peu trop lourd » à huit fois plus léger que nécessaire, donc du flou
gratuit. L'orientation EXIF est **appliquée** avant ré-encodage, sinon une
photo prise à la verticale ressortirait couchée. Une **animation** n'est jamais
aplatie en silence : elle est refusée si elle dépasse, avec son motif.

⚠️ **Un document garde un PLANCHER de définition** (`min_image_long_side`,
1600 px pour le dossier d'inscription). Ailleurs, une photo réduite reste
utile ; une pièce d'identité devenue illisible, elle, ne se découvre qu'au
moment où l'établissement en a besoin. Sous le plancher, on refuse en
l'expliquant plutôt que de stocker un document inexploitable.

Deux pièges s'y sont succédé, et le second n'a été vu qu'en sabotant le test :
- le plancher était testé **après** l'encodage, donc il laissait passer un
  palier EN DESSOUS de lui (1536 px pour un plancher de 1600). Un plancher
  qu'on franchit d'un cran n'est pas un plancher ;
- la première version du test passait **même en retirant le plancher** : par
  l'API, le seul plafond hors cadre est 0 Mo, où la compression échoue de
  toute façon. Il faut un plafond atteignable en descendant sous le plancher,
  et ça se joue en kilooctets — d'où un test au ras du moteur, pas par HTTP.

⚠️ **La vidéo n'est pas transcodée.** Il faudrait ffmpeg sur le serveur
(dépendance système lourde, travail CPU long — à faire passer par le worker
Celery si le besoin se confirme). Le refus reste donc, mais le message
distingue explicitement photo et vidéo, pour que personne n'en reconclue que
« ça ne marche que pour certains fichiers ».

⚠️ **`pillow-heif`** apporte la lecture du HEIC. Absent, le module le dit au
démarrage et les HEIC sont refusés avec un message qui propose le repli
(enregistrer en JPEG depuis le téléphone) — jamais un échec muet.

⚠️ **Les listes blanches `*_ALLOWED_ATTACHMENT_TYPES` ne gouvernent plus
rien.** Elles filtraient le MIME déclaré, c'est-à-dire la cause du bug. Les
**quatre** champs restent déclarés dans `Settings` mais vides et sans lecteur :
les supprimer empêcherait l'application de démarrer sur toute installation dont
le `.env` les porte encore (Pydantic refuse les clés inconnues). Ils ont
disparu de `.env.example`.

**Côté navigateur, on ne refuse que ce dont on est sûr.** Les pré-filtres
testaient `file.type.startsWith('image/')` et rejetaient donc un fichier sans
type **avant tout envoi**. Ils ne rejettent plus que l'explicitement mauvais ;
le doute part au serveur, qui seul lit les octets. Les attributs `accept`
listent en plus des EXTENSIONS (`.heic`, `.mov`…) : sans elles, le sélecteur de
fichiers grise des photos parfaitement valides. Seule la taille des **vidéos**
est encore vérifiée côté client — inutile de téléverser 200 Mo sur une
connexion mobile pour un refus annoncé.

## ⚠️ Tâches Celery : jamais le moteur global

Une tâche Celery s'exécute par `asyncio.run(...)`, qui ouvre une boucle neuve
puis la ferme **à chaque passage**. Or une connexion asyncpg appartient à la
boucle qui l'a créée : réutiliser `AsyncSessionLocal` reviendrait, au deuxième
passage du beat, à piocher dans le pool une connexion rattachée à une boucle
fermée. Le premier passage marcherait, les suivants non — le pire profil de
panne qui soit, invisible en test comme au premier lancement.

Toute tâche passe donc par **`task_sessions()`** (`app/core/database.py`) :
moteur jetable, `NullPool`, refermé en sortie — **et un pool Redis propre à la
tâche** (cf. ci-dessous). Même raisonnement que le moteur jetable de
`tests/conftest.py`. Les cinq tâches (`library` ×2, `blog`, `menus`,
`reports`) l'utilisent.

### ⚠️ Et elle COMMITE elle-même — `task_sessions()` ne le fait pas

`task_sessions()` fabrique des sessions, rien de plus : **il ne commite pas en
sortie**, contrairement à `get_db`, qui commite en fin de requête HTTP. Toute
session de tâche qui ÉCRIT doit donc appeler `await db.commit()` elle-même ;
sans lui, la fermeture annule tout.

Le piège est qu'un service appelé depuis les deux côtés n'a aucune raison de
commiter lui-même — `send_due_reminders` se contente d'un `flush`, comme tout
le reste du projet. Le même code se comportait donc **différemment selon
l'appelant** : correct depuis `POST /library/reminders/run`, perdu depuis le
beat. Et ce qui se perdait était précisément **l'anti-doublon journalier**
(`last_reminded_on`) qui protège les deux chemins — plus le message injecté
dans la conversation du parent, qui partait avec le rollback. Le parent
recevait l'email (envoyé hors transaction, best-effort) sans la trace côté
messagerie, et un **second rappel à chaque passage**.

⚠️ C'est exactement le scénario que le volume `lprds_celery_beat` est censé
rendre inoffensif — « un redémarrage refait tomber les échéances passées,
inoffensif grâce à l'idempotence ». L'idempotence invoquée était justement
celle qui ne tenait pas. Une garde dont on documente qu'elle couvre un risque
mérite d'être vérifiée SUR LE CHEMIN qu'elle couvre.

Rien ne pouvait le signaler : la tâche renvoie son compte depuis l'objet
retourné par le service (valeurs déjà calculées), donc elle annonçait
fidèlement « 1 prêt rappelé » en n'en persistant aucun.

`tests/e2e/test_library.py::test_scheduled_reminders_persist_the_daily_guard`
appelle la tâche **deux fois de suite** et exige 0 au second passage — le
contrôle par HTTP (dans `test_library`) ne pouvait pas voir le défaut, puisque
c'est `get_db` qui le masquait. Prouvé par sabotage : commit retiré, le second
passage renvoie 1 et le message n'est plus en base.

⚠️ Les sessions **en lecture seule** d'une tâche (celles qui ne collectent que
des identifiants avant la boucle) n'ont, elles, rien à commiter — c'est la
forme des quatre autres tâches, et c'est pourquoi `grep -n "db.commit"` sur un
fichier de tâche ne suffit pas à juger : il faut regarder **chaque** session
qui écrit.

### ⚠️ Le client REDIS global avait le même mal, et personne ne l'avait vu

Tout ce qui précède vaut mot pour mot pour Redis : une connexion
`redis.asyncio` appartient elle aussi à la boucle qui l'a ouverte. Le moteur
SQLAlchemy avait été traité, le client Redis — un **singleton de module** —
était resté en arrière. Les rappels de bibliothèque injectent un message dans
la conversation du parent, donc **publient sur Redis** : dès le SECOND passage
dans la vie d'un worker, la publication piochait une connexion rattachée à une
boucle fermée (« got Future attached to a different loop »).

Le temps réel étant best-effort, `ws_manager` attrapait et journalisait : le
rappel partait quand même, mais un parent connecté ne voyait plus rien arriver
en direct, **et plus jamais**. Aucun écran ne montre ça.

`task_pool()` (`app/core/redis.py`) prête au client un pool valable pour la
boucle de la tâche, et `task_sessions()` l'ouvre pour elle — **une seule
porte** pour les deux, sinon la prochaine tâche écrite n'en franchira qu'une.

⚠️ **Il faut borner les DEUX côtés**, et le second n'est apparu qu'après avoir
corrigé le premier : un pool neuf à l'entrée ne suffit pas, car en sortie la
tâche rendrait au pool PARTAGÉ les connexions ouvertes dans sa boucle — que le
prochain venu paierait (« unable to perform operation on … the handler is
closed », levé côté HTTP dans la vérification de révocation de jeton, donc sur
un chemin qui n'a rien à voir). La tâche referme donc son pool **dans sa
propre boucle**, le seul endroit où ces connexions peuvent encore se fermer
proprement, puis repose celui qu'elle avait trouvé.

⚠️ On remplace le **pool**, jamais le client : les six consommateurs font
`from app.core.redis import redis_client`, donc importent l'objet par valeur —
réassigner le module ne les atteindrait pas.

Trouvé par le test ci-dessus, pas par relecture : c'est le seul test qui
appelle une tâche **deux fois de suite**, et la seconde exécution est
exactement ce qui réveille ce défaut. Les deux gardes sont prouvées par
sabotage.

---

## Docker — ⚠️ DEUX fichiers compose, et un seul est déployé

| Fichier | Rôle | Qui le lance |
|---|---|---|
| **`docker-compose.yml`** (racine) | **Préprod et production** | la CI, `docker compose up -d --build` |
| `backend/docker-compose.yml` | Développement local du backend seul | un humain, à la main |

⚠️ **Toute modification du déploiement doit passer par celui de la RACINE.**
Les services `worker` et `beat` ont d'abord été ajoutés au seul fichier
`backend/`, qui n'est jamais déployé : les rappels de bibliothèque et les
reprises de traduction ne tournaient donc ni en préprod ni en production,
alors que tout semblait en place — et un `docker compose up` local, lui,
fonctionnait parfaitement. Le piège se referme exactement parce que la
vérification locale réussit.

Le fichier racine porte aussi le **frontend** (absent du fichier backend), des
réseaux séparés (`internal` / `web`) et n'expose les ports que sur `127.0.0.1`
(un reverse proxy est devant). Le fichier backend, lui, publie sur toutes les
interfaces et surcharge `DATABASE_URL`/`REDIS_URL` vers les noms de service.

⚠️ **Tout réglage qui DIFFÈRE d'un environnement à l'autre appartient au `.env`
de la RACINE, jamais au compose.** Les ports publiés étaient codés en dur alors
que préprod et production tournent sur le même VPS depuis ce même fichier : la
production avait donc été modifiée À LA MAIN sur le serveur. Ça n'a rien cassé
pendant des semaines — jusqu'au jour où un déploiement a touché le compose
(ajout du `worker` et du `beat`), où `git pull` a refusé d'écraser la
modification locale : « Your local changes would be overwritten by merge…
Aborting ». Le script étant en `set -e`, plus rien ne s'est construit, et la
production est restée sur son ancienne version — bon mode d'échec, mais
déploiement bloqué.

⚠️ **La production ne tourne PAS sur les valeurs par défaut** : sa base est
`adminlprds` / `lprds_database`, celles du compose sont celles de la préprod.
Les omettre ne casse pas la base — Postgres ignore ces variables sur un volume
peuplé — mais met le service à terre par un autre chemin : le healthcheck lance
`pg_isready` avec ces mêmes valeurs, donc avec un rôle inexistant ; `db` ne
devient jamais sain, et `backend`, `worker` et `beat` l'attendent. Écarter la
modification locale du serveur SANS reporter ces deux variables dans le `.env`
aurait donc coupé la production.

`BACKEND_PORT` et `FRONTEND_PORT` sont donc paramétrables (défauts 8000 / 3000),
et `.env.example` à la racine documente enfin les six variables du compose —
il n'en existait aucun, ce qui est précisément ce qui pousse à éditer le fichier
suivi.

⚠️ **`POSTGRES_USER`/`POSTGRES_DB` sont paramétrables, défauts historiques
conservés.** Le même fichier servant aux deux environnements, la production
tournait avec une base nommée `lprds_preprod` — rien ne se mélangeait (volumes
et conteneurs distincts), mais lire « preprod » sur la base de production
trompe forcément quelqu'un un jour de diagnostic. Les surcharger ne suffit
cependant PAS à renommer une installation existante : Postgres ne lit ces
variables qu'à l'initialisation d'un volume VIDE. Sur un volume peuplé elles
sont ignorées, et l'application ne trouverait plus sa base. Un vrai renommage
demande `ALTER DATABASE` / `ALTER ROLE` à la main, puis `DATABASE_URL` aligné
dans `backend/.env`.

`Dockerfile` (image unique, `docker/entrypoint.sh` exécute `alembic upgrade
head` puis `python -m app.core.seed` avant `uvicorn`).

```bash
docker compose up --build
```

Un service `libretranslate` est derrière le **profil `translate`** : il ne
démarre pas par défaut (son image embarque les modèles de langue, plusieurs Go)
et n'a de sens que si `TRANSLATION_PROVIDER=libretranslate`.

⚠️ **Il n'existait que dans `backend/docker-compose.yml`** — le fichier qui
n'est jamais déployé. Deuxième occurrence EXACTE du piège du `worker` et du
`beat`, et la leçon écrite juste au-dessus n'a pas suffi à l'éviter. Sur le
serveur, `docker compose --profile translate up -d` n'aurait rien démarré (pas
de service de ce nom), `LIBRETRANSLATE_URL` aurait pointé vers le vide, et la
traduction étant best-effort, **aucune erreur n'aurait été visible** : du
contenu resté en français, sans explication, comme les notifications push qui
ne partaient pas.

Il est réseau `internal` uniquement, sans port publié : seul le backend
l'appelle, par son nom de service. L'exposer donnerait à n'importe qui une API
de traduction gratuite sur votre serveur. Son `start_period` de cinq minutes
couvre le TÉLÉCHARGEMENT des modèles au premier démarrage — sans cette fenêtre,
le conteneur serait déclaré malsain et redémarré en boucle, reprenant le
téléchargement à zéro à chaque fois.

```bash
docker compose --profile translate up -d
```

`DATABASE_URL`/`REDIS_URL` sont **surchargées** dans `docker-compose.yml` vers
les noms de service Docker (`db`, `redis`) quoi que dise le `.env` local (qui
pointe vers `localhost` pour un usage hors conteneur) — évite le piège
classique « ça marche en local mais pas en conteneur ».

Deux services supplémentaires, `worker` et `beat`, portent les tâches
planifiées — cf. § « Tâches planifiées ». Ils sont dans **les deux** fichiers
compose, et doivent le rester.

### ⚠️ Node compte les cœurs de l'HÔTE, pas ceux du conteneur

Un déploiement a été signalé en échec alors que rien n'était cassé : les deux
environnements tournaient, sur la version précédente. L'action SSH avait
simplement **coupé** la session au bout de ses dix minutes par défaut, laissant
le `docker compose up` inachevé — donc les anciens conteneurs en place. Bon mode
d'échec, diagnostic trompeur.

La lenteur venait du frontend. Le VPS a **2 cœurs et 4 Go**, et le journal
annonçait « using 31 workers » : Node lit `/proc/cpuinfo`, qui expose les cœurs
de la machine HÔTE, pas la part que le cgroup accorde au conteneur. Trente et un
processus chargeant chacun l'application sur 4 Go — la machine passait en swap,
et des pages qui se génèrent en une seconde en prenaient soixante. Le build ne
cassait pas, il n'aboutissait jamais.

`NEXT_BUILD_CPUS`, posé dans `frontend/Dockerfile` et lu par `next.config.ts`,
plafonne la concurrence. Mesuré : **31 workers → 2**, et les 102 pages générées
en moins d'une seconde. Non défini (poste de développement), Next décide seul —
là, son compte de cœurs est juste. Vérifié dans les deux sens : 15 workers sans
la variable, 2 avec.

⚠️ La valeur est dans le **Dockerfile**, pas dans le compose : elle doit valoir à
la COMPILATION, exactement comme `NEXT_PUBLIC_APP_VERSION`. Un réglage runtime
arriverait trop tard.

⚠️ **Ne jamais pousser `develop` et `main` coup sur coup.** Les deux workflows
déploient sur le MÊME VPS : deux builds complets se disputent alors deux cœurs.
Pousser `develop`, attendre la fin, puis merger.

`command_timeout: 40m` a été ajouté aux deux workflows — c'est une ceinture, pas
la correction : un build qui dure quarante minutes sur ce projet signale un
problème, il ne le résout pas.

### ⚠️ Le disque du VPS, et le conteneur sous PROFIL que la CI ne recrée jamais

Le 02/12/2026, la préprod **et** la production ont renvoyé **502** sur tout.
Le disque du VPS était **plein à 100 % (98 Go sur 98)** : le démon Docker a
refusé de démarrer, les treize conteneurs sont tombés, et nginx — déjà en
mémoire, donc seul rescapé — a servi la page d'erreur à sa place.

⚠️ **Ce que le symptôme avait de trompeur.** Du côté de la production,
l'établissement a signalé « impossible de joindre le serveur » **à la
connexion**, pas un 502 : le service worker servait la page de connexion
depuis son cache, et c'est l'appel à l'API qui prenait le 502. Deux
signalements de forme différente, une seule panne. Et les deux derniers
déploiements étaient en **succès**, ce qui écartait le pipeline : un
déploiement raté n'aurait touché qu'un environnement.

⚠️ **Ni la mémoire, ni Docker.** 204 Mo utilisés sur 4 Go, swap intacte — ce
n'était pas l'OOM killer, le suspect que la pression mémoire documentée plus
haut rendait pourtant naturel. Et `du /var/lib/docker` ne pèse que 4,7 Go : la
première hypothèse (images et cache de build jamais nettoyés) était **fausse
sur la localisation**, parce que ce Docker utilise le magasin d'images
containerd — les couches vivent dans `/var/lib/containerd`, que `du` sur le
dossier de Docker ne voit pas. C'est `docker system df` qui a nommé le
coupable, pas `du`.

| Poste | Taille | Cause |
|---|---|---|
| couche d'écriture de `lprds-prod-libretranslate-1` | **83,3 Go** | cf. ci-dessous |
| cache de build Docker | 10,9 Go | aucun ménage après les `--build` |
| journaux systemd | 1,8 Go | aucun plafond |
| chacun des **douze autres** conteneurs | 1,5 à 8 Mo | — |

**La cause tient à une ligne du compose : `profiles: ["translate"]`.** Un
`docker compose up -d` de déploiement **ignore les services sous profil**, donc
la CI n'a jamais recréé ce conteneur : il était resté tel qu'il avait été lancé
à la main, avec le compose de ce jour-là — antérieur au volume
`libretranslate:/home/libretranslate/.local` et au `LT_LOAD_ONLY: "fr,en"`. Il
téléchargeait donc **tous** les couples de langues dans sa propre couche
d'écriture au lieu de deux dans le volume, et comme le healthcheck le
redémarrait, chaque tentative reprenait le téléchargement **en accumulant**.

⚠️ C'est la troisième occurrence de la même famille de pièges que ce fichier
documente déjà deux fois (le `worker` et le `beat` absents du compose déployé,
puis `libretranslate` lui-même) : **un service qui existe dans le fichier ne
tourne pas forcément comme le fichier le dit.** Les deux premières fois, le
service ne tournait pas du tout ; ici il tournait, mais dans une version
vieille de plusieurs correctifs. Et comme la traduction est best-effort, rien
ne le signalait — jusqu'à ce que le disque soit plein.

Le correctif sur le serveur est un geste EXPLICITE, que `git pull` ne fera
jamais à votre place :

```bash
docker compose --profile translate up -d --force-recreate libretranslate
```

#### Les quatre gardes posées en réponse

1. **Ménage à la fin des deux workflows** (`docker image prune -f` puis
   `docker builder prune -f`). Sans `-a` et jamais `--volumes` : sans `-a`
   seules partent les images DEVENUES orphelines, et `--volumes` effacerait les
   bases Postgres et les médias téléversés. En `|| true`, parce qu'à ce stade le
   déploiement est terminé et réussi — un échec du ménage ne doit pas peindre le
   workflow en rouge et faire chercher une panne de déploiement inexistante.
2. **Garde d'espace AVANT le build**, dans les deux workflows : moins de 8 Go
   libres sur `/` interrompt le déploiement en le DISANT. Un build sur un disque
   presque plein échoue de façon illisible — pip, pnpm et Next s'arrêtent chacun
   à leur manière et aucun ne nomme l'espace disque.
3. **`ops/docker-daemon.json`** plafonne les journaux de conteneurs (10 Mo × 3),
   aujourd'hui sans aucune limite. ⚠️ Le plafond ne vaut que pour les conteneurs
   créés ENSUITE, et appliquer le fichier redémarre le démon, donc tous les
   conteneurs.
4. **`ops/disk-guard.sh`**, par cron : au-dessus de 85 %, purge des journaux
   systemd et du cache de build, trace dans syslog.

⚠️ **`libretranslate/libretranslate` était la SEULE image du dépôt sur
`:latest`** — épinglée en `v1.9.6`, comme tout le reste du projet.

⚠️ **Aucune de ces quatre gardes ne PRÉVIENT un humain**, et c'est leur limite
commune : elles réduisent la probabilité de la panne, elles ne la signalent pas.
Le VPS n'a pas de MTA et une trace syslog n'atteint personne. La pièce qui
manque reste **hors dépôt** : un moniteur externe sur
`/health/ready` des deux environnements — l'URL qui vérifie la base ET Redis,
là où la page d'accueil peut encore sortir d'un cache alors que l'API est à
terre. Sans elle, le prochain incident se découvrira comme celui-ci : par un
établissement qui ne peut plus se connecter. Mode d'emploi complet dans
`ops/README.md`.

### CI/CD — ce que le pipeline fait, et ce qu'il ne fait pas

`.github/workflows/deploy-{preprod,prod}.yml` : un push sur `develop` déploie
la préprod, un push sur `main` la production. Les deux font la même chose —
`git pull` puis `docker compose up -d --build` à la racine.

Sont donc pris en charge **sans aucune action sur le VPS** : les nouvelles
dépendances Python (l'image est rebâtie, `pip install -r requirements/base.txt`
rejoue), les **migrations Alembic** (l'entrypoint les applique au démarrage du
backend), et tout nouveau service du compose racine.

⚠️ **Sauf les services sous `profiles`**, et c'est la seule exception — donc
celle qu'on oublie. `docker compose up -d` ne les touche pas : `libretranslate`
n'a jamais été recréé par un déploiement depuis qu'il a été lancé à la main, et
a fini par remplir le disque du VPS (cf. « Le disque du VPS, et le conteneur
sous PROFIL que la CI ne recrée jamais »). Modifier son bloc dans le compose ne
change RIEN en production tant que personne n'a tapé
`docker compose --profile translate up -d --force-recreate libretranslate`.

⚠️ Et depuis le 02/12/2026, les deux workflows **refusent de déployer** s'il
reste moins de 8 Go libres sur `/`, et font le ménage des images orphelines et
du cache de build après le `up -d`.

⚠️ **`NEXT_PUBLIC_APP_VERSION` passe par un `ARG`, jamais par `env_file`.**
Une variable `NEXT_PUBLIC_*` est lue à la COMPILATION du bundle ; `env_file` ne
vaut qu'au runtime, donc elle arrivait trop tard. Résultat : le bundle
n'embarquait aucune version, le sondage de `/version.json` restait désactivé, et
**un navigateur déjà ouvert gardait l'ancien code après un déploiement**.

La chaîne tient en **trois** maillons, et il les faut tous :
1. `ARG NEXT_PUBLIC_APP_VERSION` + `ENV` dans `frontend/Dockerfile`, **avant**
   `pnpm run build` ;
2. `build.args` dans le compose racine, alimenté par `${APP_VERSION:-}` ;
3. `export APP_VERSION="$(git rev-parse --short HEAD)"` dans les deux workflows,
   après le `git pull` — la version est donc le SHA réellement déployé.

Vérifié sur une vraie image : `version.json` et le bundle compilé portent la
même valeur, ce que l'auto-update compare précisément. Un piège sournois s'y
cache : sans l'`ARG`, `stamp-version.mjs` retombe sur le SHA git (le `.git` est
copié dans l'image) et écrit un `version.json` d'apparence correcte — pendant
que le bundle, lui, n'a rien. Les deux valeurs diffèrent, le provider voit sa
propre version vide et se tait. Le fichier semble bon, le mécanisme est mort.

### La pile complète a été exécutée — et ce qu'elle a révélé

Un `docker compose up --build` COMPLET (Postgres et Redis réels) a été joué en
local sur le fichier de la RACINE. Tout l'enchaînement passe : 41 tables migrées
jusqu'à `head`, superadmin seedé, 22 permissions insérées par migration,
`/health/ready` qui répond `database: ok, redis: ok`, login du superadmin en
200, worker qui découvre ses 5 tâches, beat démarré, et le
`depends_on: service_healthy` qui tient bien worker et beat en attente jusqu'à
ce que le backend soit sain. `version.json` et le bundle compilé portent la même
valeur quand l'`ARG` est fourni.

⚠️ **Le compose RACINE ne surcharge PAS `DATABASE_URL`/`REDIS_URL`**, contrairement
à `backend/docker-compose.yml`. Il dépend donc entièrement du `backend/.env` du
serveur, qui doit viser les noms de service Docker (`db`, `redis`). Un
`backend/.env` de développement, qui vise `localhost`, ferait chercher le
conteneur lui-même. De même, `${DB_PASSWORD}` n'a pas de défaut et doit venir
d'un `.env` à la RACINE — et rester cohérent avec le mot de passe écrit dans
`DATABASE_URL`, qui est une seconde source de vérité pour la même valeur.

Pour rejouer la validation ailleurs : un override jetable fournissant ces deux
URL vers `db`/`redis`, plus `POSTGRES_USER`/`POSTGRES_DB`/`DB_PASSWORD` en
variables d'environnement, et un nom de projet distinct (`-p`) pour ne toucher
à aucun volume existant.

⚠️ **Ce que cette exécution a trouvé, et que rien d'autre n'aurait trouvé** :
les quatre captures du manifeste répondaient **404**. `screenshots` manquait à
la liste d'exclusion du matcher du middleware, donc ces fichiers passaient par
la détection de langue et étaient réécrits vers le segment `[locale]`, où
aucune route ne leur correspond. Le manifeste répondait 200 et déclarait bien
ses captures ; les fichiers étaient bien dans l'image ; `pnpm build` passait.
Seules les URL échouaient — et Chrome, ne pouvant les charger, retombait sur son
invite d'installation minimale, c'est-à-dire exactement ce que les captures
devaient éviter. `scripts/check-public-assets.mjs` referme la classe.

---

## `.env.example`

Gabarit de toutes les variables lues par `app/core/config.py`, à copier en
`.env` (jamais commité — `.gitignore`). Ajouter une variable à `Settings` sans
la documenter ici est considéré comme un oubli — c'est le seul point de
référence pour quiconque clone le repo (nouvelle recrue frontend comprise).

---

## ⚠️ Un téléchargement de blob se joue sur DEUX détails

Signalé par un parent, sur un PDF joint à une diffusion : « Impossible de
télécharger le fichier joint », avec un message qui s'affiche et disparaît —
**« seules les URL de type http ou https permettent le téléchargement »**.

Ce message n'est pas le nôtre : c'est le **gestionnaire de téléchargements
d'Android**, qui ne sait traiter que `http` et `https` et refuse tout le reste.
Nos médias passent forcément par un `blob:` — les endpoints sont authentifiés,
donc le fichier est récupéré par l'API puis remis au navigateur en mémoire. Il
n'y a pas d'URL publique à donner, et il ne doit pas y en avoir.

`lib/utils/download.ts` fabriquait ce blob correctement, et le perdait sur deux
détails :

1. **L'ancre n'était pas DANS le document.** Un élément détaché ne déclenche
   pas de téléchargement partout — Firefox l'exige depuis toujours.
2. **`URL.revokeObjectURL` était appelé dans la foulée du clic.** C'est une
   course : le navigateur n'a souvent pas encore commencé à lire le blob. L'URL
   morte retombe alors sur le gestionnaire du système, qui voit un schéma
   `blob:` et refuse — d'où le message ci-dessus.

⚠️ **Aucun `try/catch` ne pouvait l'attraper** : `a.click()` rend la main
normalement, et c'est le système, plus tard, qui renonce. L'application croit
avoir réussi. C'est aussi pourquoi le défaut favorisait les GROS fichiers, qui
mettent plus longtemps à être lus : les vignettes passaient, le document non.

Prouvé par sabotage dans un vrai navigateur, sur le vrai bouton : l'ancre est
dans le document au moment du clic et l'URL répond encore (300 622 octets
relus) quatre secondes après ; rejouée à l'identique, l'ancienne version laisse
une ancre détachée et une URL morte immédiatement.

⚠️ **Le correctif existait déjà, dans UNE copie.** `export-tab.tsx` avait sa
propre version avec le commentaire « révocation différée : synchrone juste
après click() course sur gros blobs » — la leçon avait été apprise là où le
défaut avait été vu, et nulle part ailleurs. Les trois copies (messagerie,
export présences, export enfants) passent désormais par le helper unique, qui
porte aussi `filenameFromDisposition()`.

### Un PDF se LIT — l'affichage suit

Un fichier joint était un bouton-trombone au texte souligné : rien n'y disait
qu'on avait affaire à un document, ni son poids, et il n'offrait qu'UN geste —
celui, précisément, qui a échoué chez ce parent.

`components/messaging/file-attachment-card.tsx` présente le document (icône,
nom, format, poids) et propose **Ouvrir**, **Enregistrer**, et **Partager**.
Même carte dans les diffusions et dans les conversations, côté admin comme côté
parent.

- **« Ouvrir » est le geste principal**, et c'est aussi la sortie de secours :
  un parent qui ne peut pas enregistrer peut au moins lire.
- ⚠️ **`<object>` et non `<iframe>`** : il rend SES ENFANTS quand le navigateur
  ne sait pas afficher le type. Avec un cadre, un navigateur sans lecteur PDF —
  Chrome sur Android — laisse un rectangle vide et sombre, qu'on lit comme une
  panne. Vu à l'écran, dans la vue intégrée, avant correction.
- **Les boutons sont répétés sous le cadre** : si rien ne s'affiche, le geste
  utile est sous les yeux plutôt qu'à chercher après avoir refermé.
- ⚠️ **« Partager » n'apparaît que sur un appareil TACTILE** capable de partager
  des fichiers (`canShareFilesHere`). Sur un poste de bureau il ferait doublon
  avec « Enregistrer », qui marche ; sur mobile c'est souvent le seul chemin qui
  aboutit, et il mène à « Enregistrer dans Fichiers ».
- ⚠️ **La croix de retrait est passée DANS la carte.** Posée en absolu — ce que
  fait l'aperçu d'un média, qui n'a ni cadre ni marge où la loger — elle
  recouvrait l'icône du document. Vu à l'écran.
- ⚠️ **Un libellé de bouton hérite de la couleur de la bulle.** Dans une bulle
  colorée, le texte est blanc : sur un bouton à fond blanc, les libellés
  disparaissaient purement et simplement. `text-foreground` explicite. Vu à
  l'écran, invisible au type-check.

Vérifié dans un vrai navigateur, en parent et en admin, en diffusion et en
conversation, à 375 px comme en grand : carte lisible, aucun débordement
horizontal, PDF affiché, et le téléchargement qui ne révoque plus son blob.

### Le NOM du fichier — `app/core/downloads.py`, et `expose_headers`

Trois endpoints construisaient `Content-Disposition` à la main, à l'identique
(`f'attachment; filename="{filename}"'`) : export des présences, export et
modèle des enfants, bulletin annuel du parent. Deux défauts s'y cachaient l'un
derrière l'autre, et c'est leur ORDRE qui compte — le premier rendait le second
inatteignable.

**1. `Content-Disposition` n'était pas exposé au CORS.** Un navigateur ne lit
d'une réponse cross-origin que sept en-têtes, et celui-là n'en fait pas partie.
`allow_headers=["*"]` n'y change rien : il porte sur les en-têtes de la
REQUÊTE, pas sur ce que la réponse laisse lire. D'où `expose_headers` dans
`app/main.py`.

⚠️ **La portée réelle est le DÉVELOPPEMENT, pas la production** — vérifié, et
contre l'intuition : `NEXT_PUBLIC_API_URL` vaut `https://lespetitsrayonsdesoleil.net`
en production comme en préprod, c'est-à-dire **l'origine de l'application
elle-même** (nginx sert `/api/v1` sur le même hôte). CORS ne s'y applique donc
jamais, et les exports y ont toujours porté le nom calculé par le serveur. En
local, en revanche, le frontend est sur `:3000` et l'API sur `:8000` : le nom
était invisible, et tout mettre à l'épreuve localement concluait à tort que le
mécanisme ne servait à rien. Ce qui le rend à corriger quand même : le jour où
l'API passe sur un sous-domaine, **quatre téléchargements se renomment tout
seuls**, sans qu'aucun test ni aucun build ne le signale.

**2. Un en-tête HTTP n'est pas de l'UTF-8**, et celui-là, lui, casse EN
PRODUCTION. Starlette encode les en-têtes en latin-1 :

| Nom de fichier | Avant |
|---|---|
| `bulletin-annuel-2026-Dupont.pdf` | correct |
| `…-Hervé.pdf` | octet latin-1 brut → nom illisible selon le navigateur |
| `…-Ọlábòdé.pdf` | **`UnicodeEncodeError` → 500** |

Le bulletin annuel nomme son fichier d'après le **nom de famille de l'enfant**
(`reports.pdf.filename`) : un parent dont le nom sort du latin-1 n'a jamais pu
télécharger le bulletin du sien. Ce n'est pas une curiosité dans l'aire
linguistique de l'établissement. `attachment_headers()` pose donc
`filename*=utf-8''…` (RFC 6266) dès qu'un caractère doit être encodé, et le
`filename="…"` nu sinon — un nom ASCII garde exactement sa forme historique.

⚠️ **La règle appliquée est celle de STARLETTE** (`FileResponse`), déjà en
service sur les onze endpoints de `media_serving.py`. Les deux portes doivent
dire la même chose, sinon un média et un export ne se téléchargeraient pas sous
la même forme de nom — et c'est `media_serving.py` qui avait raison depuis le
début, sans que les trois en-têtes écrits à la main n'en profitent.

⚠️ **Côté client, `filenameFromDisposition()` doit lire `filename*` D'ABORD**,
et il n'est pas entre guillemets. Ne lire que la forme entre guillemets ferait
retomber sur le repli local **exactement pour les noms que ce mécanisme sert à
transporter** : le correctif serveur serait annulé par le lecteur.

⚠️ **Le bulletin du parent n'essayait même pas de lire l'en-tête** : il nommait
le fichier `bulletin-<uuid>.pdf`, soit un identifiant interne dans le dossier de
téléchargements du parent, alors que le serveur annonce un nom lisible et
traduit. Quatrième chemin de téléchargement, le seul à n'avoir jamais appelé le
helper — et le seul des quatre que les parents utilisent.

`tests/e2e/test_download_filenames.py` verrouille les deux moitiés, et le
contrôle du nom hors latin-1 reproduit bien la **500** d'origine quand on
remet le `f`-string naïf. Quatre sabotages prouvés : `expose_headers` retiré,
`f`-string naïf (→ 500), nom encodé mais sous `filename=` nu (hors RFC), et
l'ancienne regex côté client (→ repli silencieux).

---

## ⚠️ Les filtres d'une liste vivent dans l'URL, jamais en `useState`

Signalé par un établissement, sur les enfants : ouvrir la fiche d'un enfant puis
revenir en arrière **rechargeait la liste à zéro** — recherche, département,
section, inactifs, page et mode d'affichage perdus. Il faut tout reposer, à
chaque fiche consultée, et on en consulte des dizaines à la suite.

C'est le MÊME défaut que celui des rapports (cf. « Après une validation, on
revient LÀ D'OÙ L'ON VIENT »), et sa cause n'est pas la navigation mais l'ÉTAT :
des filtres en `useState` ne survivent à AUCUNE navigation. Le cache de React
Query n'y change rien — il est bien là, mais la clé de requête est reconstruite
depuis des valeurs par défaut, donc on ne retrouve jamais la même entrée.

`lib/hooks/use-list-params.ts` porte la règle pour les listes d'administration
(enfants, parents, personnel) ; les rapports gardent leur propre copie validée,
leurs onglets étant typés. Trois choses en découlent, et la première est la
seule qu'on avait demandée :

1. le **retour arrière du navigateur** retrouve l'écran exact, sans qu'on écrive
   une ligne pour lui — c'est l'URL qui porte tout ;
2. le lien vers la fiche recopie la requête dans un paramètre `from`, et le
   « Retour à la liste » de la fiche y revient ;
3. le lien de liste devient **partageable** et se met en favori.

⚠️ **Les valeurs par défaut sont OMISES de l'URL.** Tout sérialiser donnerait
`?q=&dept=__all__&section=__all__&inactive=false&skip=0&view=cards` sur une
liste que personne n'a filtrée — illisible, et un sentinelle interne
(`__all__`) exposé dans une adresse qu'on partage.

⚠️ **`replace`, jamais `push`** : changer de filtre n'est pas une étape de
navigation. Empilées, trente frappes de recherche rendraient le bouton
« retour » inutilisable — il faudrait le cliquer trente fois pour quitter la
page.

⚠️ **`setParams` relit l'URL AU MOMENT du geste**, et non les filtres du rendu
qui a posé le gestionnaire. Deux gestes rapprochés — la recherche débouncée qui
se valide pendant qu'on bascule un sélecteur — partent sinon du même
instantané, et **le second efface le premier**. Observé à l'écran : la vue
tableau disparaissait de l'URL quand l'interrupteur « inactifs » était basculé
juste après. Rien ne casse, c'est le propre de ce défaut.

⚠️ **Le champ de recherche se synchronise dans les DEUX sens** (`useUrlSearch`).
La frappe reste locale et débouncée — sinon on écrirait dans l'URL trente fois
par mot — mais quand l'URL change sans passer par le clavier (retour arrière,
lien reçu), le champ doit SUIVRE, faute de quoi il afficherait un filtre qui
n'est plus appliqué.

⚠️ **Un filtre qui change remet la pagination à zéro** (`setFilter`). Rester
page 3 d'un résultat qui n'en a plus que deux afficherait une liste vide, qu'on
lirait comme « aucun résultat ».

⚠️ **`from` vient de la BARRE D'ADRESSE** : `listBackHref` ne l'honore que s'il
désigne bien CETTE liste. Un `startsWith` seul ne suffirait pas —
« /dashboard/admin/staffXYZ » le satisferait. Vérifié en navigateur sur les deux
formes piégées (hôte étranger, préfixe prolongé) : les deux retombent sur la
liste nue.

⚠️ **Les chemins de liste sont nommés dans `app/[locale]/dashboard/admin/list-paths.ts`**,
pas exportés depuis les pages : la fiche en a besoin pour valider son `from`, et
l'importer de la page de liste embarquerait tout cet écran dans son bundle.

Vérifié dans un vrai navigateur, et c'est le seul contrôle qui vaille ici — ni
le type-check ni le build ne voient un filtre perdu : enfants (département, page
2, vue tableau), parents et personnel (recherche, type, inactifs), puis les
trois types de rapports sur les **cinq** pastilles, date et recherche de « Non
soumis » comprises. Aller sur une fiche, revenir : tout est retrouvé, par le
bouton du navigateur comme par le lien « Retour ».

---

## Conventions de code

### Backend — règles absolues
- **📝 Tout nouveau module DOIT être documenté dans ce fichier**, dans le même
  passage que le code : structure des dossiers, endpoints, règles métier,
  variables d'env. Ce fichier est le contexte lu au début de chaque session —
  s'il diverge du code, les sessions suivantes travaillent sur une carte périmée.
- **Architecture modulaire** : un dossier par domaine métier dans `app/modules/`
- **Modèles ajoutés au registre** `app/core/models.py` (cf. section dédiée)
- **Séparation stricte** : `models.py` → `schemas.py` → `service.py` → `router.py`
- **Le router n'accède JAMAIS à la DB directement** — toujours via le service
- **Toujours async** : toutes les fonctions de service et router sont `async def`
- **`await db.flush()`** après les `db.add()` pour générer l'ID sans commit (le commit se fait dans `get_db`)
- **Messages d'erreur génériques** sur login (pas d'énumération d'emails)
- **🌍 Jamais de texte destiné à l'utilisateur écrit en dur** — `HTTPException.detail`,
  `ValueError` de validateur Pydantic, corps d'email, libellé de document :
  tout passe par `t()` et les catalogues `app/locales/` (cf. §
  Internationalisation). Locale **explicite** dès que la sortie quitte le
  cycle requête/réponse (email, PDF, push)
- **UUIDs** pour toutes les clés primaires
- **Timestamps** `created_at` / `updated_at` sur tous les modèles
- **Politique de mot de passe centralisée** : utiliser le type `StrongPassword`
  de `auth/schemas.py`, ne pas redéfinir de validator (min 8 + majuscule + chiffre).
  Son miroir frontend est `passwordField()` (`lib/validation/password.ts`) — les
  deux doivent dire la même chose, sinon l'API refuse un mot de passe que le
  formulaire venait d'accepter. Durcir la règle = toucher ces **deux** fichiers,
  et eux seuls.
- **Les invariants métier se vérifient dans le service**, jamais dans le schéma
  Pydantic — et pensez aux autres chemins qui pourraient les contourner
- **`HTTPException.detail` est toujours une chaîne**, jamais une liste/dict,
  sur toute erreur métier levée à la main (4xx applicatifs). Seules les 422
  générées automatiquement par FastAPI (corps de requête malformé, avant même
  d'entrer dans le service) gardent le format liste natif — hors du contrôle
  de l'application. Piège vécu : `reports/service.py` construisait `detail`
  directement depuis `ValidationError.errors()` (une liste) pour le contenu
  structuré des rapports — le seul endpoint qui dérogeait à la règle. Corrigé
  en aplatissant les erreurs Pydantic en un message texte unique, pour qu'un
  frontend affichant génériquement `error.detail` n'ait jamais à distinguer
  un cas particulier.

### Frontend — règles absolues
- **`'use client'`** uniquement sur les composants avec état ou événements
- **Jamais de `any`** TypeScript — `warn` dans ESLint, viser `error`
- **Toujours `cn()`** pour les classes Tailwind conditionnelles
- **Gestion d'erreur via `getApiErrorMessage()`** — jamais de `error.message` brut
- **Animations Framer Motion** : `initial={{ opacity: 0, y: 24 }}` + `animate={{ opacity: 1, y: 0 }}` pour les pages
- **Validation Zod** sur tous les formulaires via `zodResolver` — les messages
  d'erreur passent par une **fabrique de schéma** prenant le traducteur
  (`makeXSchema = (t) => z.object({...})`), jamais de message écrit en dur
- **🔒 Champ mot de passe : `passwordField(tAuth)`**, et pour un formulaire
  avec confirmation **`passwordConfirmation(tAuth)`** (qui porte déjà le
  `.refine()` de concordance, `path: ['confirm']`) — tous deux dans
  `lib/validation/password.ts`, jamais une chaîne de `.min(8).regex(…)`
  recopiée. La règle vivait en **huit** exemplaires identiques (création et
  réinitialisation du personnel, des parents, des administrateurs
  d'établissement, premier mot de passe, profil) : huit occasions de la durcir
  à sept endroits sur huit. Le helper attend le traducteur du domaine
  **`auth`**, seul foyer des trois libellés (`auth.validation.password{Min,
  Upper,Digit}`) — d'où le second traducteur passé aux fabriques concernées :
  `makeSchema(t, tAuth)`. Ne pas recréer de `password*` dans un autre domaine.
  Des champs en plus s'ajoutent par `.extend()` — ce que Zod 4 autorise après un
  `.refine()` **en conservant** le raffinement (Zod 3 le perdait sans erreur) ;
  `scripts/check-password-policy.mjs` le vérifie, et **fait partie de
  `pnpm lint`**. Il importe un module TypeScript, donc exige le retrait de types
  natif de Node (22.18+) : sur un Node plus ancien il l'annonce et sort en
  succès plutôt que de casser le contrôle. Une garde correcte que personne ne
  lance ne protège rien — cf. les trois faux « zéro » de
  `check-hardcoded-text.mjs`
- **Imports** : toujours via alias `@/` (ex: `@/components/ui/button`)
- **🌍 Jamais de texte visible écrit en dur** — ni dans le JSX, ni dans un
  message Zod, ni dans un `placeholder`/`title`/`alt`/`aria-label`. Toute
  chaîne passe par les catalogues (cf. § Internationalisation). Trois gardes
  de lint le vérifient ; aucune ne suffit seule, et **le défaut est
  silencieux** : rien ne casse, la page s'affiche, simplement en français au
  milieu d'une interface anglaise
- **🌍 `next/link` et `next/navigation` sont interdits** — importer
  `Link`/`useRouter`/`usePathname`/`redirect` depuis `@/i18n/navigation`,
  sinon les liens perdent le préfixe `/en` sans la moindre erreur
- **🔎 Les filtres d'une liste vont dans l'URL**, jamais en `useState` —
  `useListParams` / `useUrlSearch` (`lib/hooks/use-list-params.ts`), ou
  `list-params.ts` pour les rapports. Sans ça, revenir d'une fiche recharge la
  liste à zéro (cf. la section dédiée)

### Nommage
```
Backend  : snake_case pour tout (Python)
Frontend : camelCase variables/fonctions, PascalCase composants, kebab-case fichiers de routes
Types    : PascalCase interfaces, SCREAMING_SNAKE pour les constantes
```

---

## Points d'attention critiques

### Sécurité
- **Données d'enfants = données sensibles** soumises au RGPD
- **Row-Level Security** à activer sur PostgreSQL en production
- **Audit log** à implémenter sur toutes les actions sur les profils enfants
- **Révocation de tokens** active (blacklist `jti` dans Redis, fail-closed en 503)
- **Jamais de mot de passe en clair dans un email** — c'est pourquoi la création
  d'admin via établissement n'envoie pas d'email
- **Rate limiting** actif sur `/auth/login` (par (IP, email)), sur
  `/auth/password-reset` (par email ET par IP) et sur la relance d'invitation
  (temporisation par compte visé) — cf. les trois sections dédiées. Toujours
  absent sur l'envoi de messages/fichiers : à implémenter, Redis est déjà
  branché

### Performance
- Utiliser `select` SQLAlchemy pour les requêtes (pas `session.query()`)
- `lazy="selectin"` sur les relations pour éviter les N+1
- **`__mapper_args__ = {"eager_defaults": True}` sur tout modèle ayant un
  `onupdate=func.now()`** : sans ça, l'attribut est expiré après un UPDATE et sa
  lecture déclenche un lazy-load interdit en async (`MissingGreenlet` → 500).
  Les INSERT n'ont pas le problème (RETURNING automatique), les UPDATE si.
- **⚠️ `lazy="selectin"` sur une relation que PERSONNE ne lit se paie à chaque
  requête.** `Role.users` et `Role.establishment` n'étaient lues nulle part —
  `RoleResponse` ne porte que l'identifiant de l'établissement et les codes de
  permission — et coûtaient pourtant : mesuré, `GET /rbac/roles` émettait **12
  requêtes SQL**, dont l'hydratation de **tous les porteurs** du rôle *et de
  leurs enfants* (le socle éducatrice en compte autant que l'établissement a
  d'éducatrices), et `Role.establishment` ajoutait un SELECT sur **chaque
  requête authentifiée** d'un staff porteur d'un rôle, pour un établissement
  déjà chargé juste avant. Les deux sont passées à **`lazy="raise_on_sql"`** —
  et non `"select"`, qui retomberait sur le `MissingGreenlet` → 500 documenté
  ci-dessus : mieux vaut une erreur qui nomme la relation qu'un chargement
  paresseux interdit. `user.roles.append(role)` continue de fonctionner (la
  mutation par `back_populates` n'émet aucun SELECT), et c'est sous test.
- **`await db.refresh(obj)` après un flush si la réponse expose une relation
  renseignée par sa FK** : poser `child.department_id = x` ne charge PAS
  `child.department`, et `lazy="selectin"` ne joue qu'au chargement par requête,
  pas sur un objet fraîchement `add()`. Sans refresh → `MissingGreenlet` → 500.
  C'est le même symptôme que ci-dessus mais une cause différente.
- Partitionner la table `presences` par mois/année quand elle grossit
- Cache Redis pour les plannings et taux d'occupation

### Compatibilité
- Environnement de développement : **WSL2 Ubuntu** sur Windows
- PostgreSQL et Redis tournent dans WSL2
- Accès depuis Windows via `localhost`
- **Ne jamais travailler dans `/mnt/c/`** — performances I/O catastrophiques

---

## Phase 2 — Notifications Push (PWA)

### Contexte
La Phase 2 étend le PWA (Phase 1 complete) en ajoutant les notifications push Web pour deux types d'événements :
- **Messagerie** : nouveau message admin↔parent, nouvelle diffusion
- **Rapports** : rapport validé → notification aux parents

### Architecture technique
- **Clés VAPID** générées via `py_vapid`, stockées dans `backend/.env` (`VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`) et exposées via `GET /api/v1/notifications/vapid-public-key`
- **Bibliothèque** : `pywebpush 2.5.0` (dépendance `base` ajoutée à `requirements/base.txt`)
- **Modèle** : `push_subscriptions` table (migration `fe76c1320d23`) stockant l'endpoint, les clés p256dh/auth et l'associations user/établishment
- **Rate-limiting** : les tentatives de push échouent silencieusement (best-effort), jamais d'erreur HTTP remontée

### Module backend `app/modules/notifications/`
- `models.py` — `PushSubscription` (user_id FK, establishment_id, endpoint, p256dh, auth_key)
- `schemas.py` — `PushSubscriptionCreate` / `Delete` / `Response`
- `service.py` — `save_subscription()`, `delete_subscription()`,
  `list_user_subscriptions()`, `send_push_to_subscription()`,
  `send_push_to_establishment_parents()`, `send_push_to_establishment_admins()`
- `router.py` — `POST /subscriptions`, `POST /subscriptions/unsubscribe`,
  `GET /vapid-public-key`, `POST /test`

```
POST /api/v1/notifications/subscriptions              # abonne CET appareil — 201
POST /api/v1/notifications/subscriptions/unsubscribe  # {endpoint} — 204, idempotent
GET  /api/v1/notifications/vapid-public-key           # public ; 503 si non configurée
POST /api/v1/notifications/test                       # essai sur ses abonnements RÉELS
```

#### ⚠️ Un abonnement identifie un APPAREIL, pas un compte

La clé est le couple `(user_id, endpoint)` — contrainte unique
`uq_push_subscription_user_endpoint`. La première version remplaçait l'unique
ligne du compte : s'abonner sur son téléphone **désabonnait son ordinateur**,
en silence, et rien ne distinguait ce cas d'un abonnement qui n'avait jamais
marché. Un réabonnement du même endpoint (rotation de clés par le navigateur,
`pushsubscriptionchange`) met la ligne à jour au lieu d'en empiler une seconde,
qui doublerait chaque notification.

C'est aussi pourquoi le retrait désigne l'appareil par son **endpoint** et non
par un identifiant de ligne : l'endpoint est la seule valeur que le navigateur
sait toujours redonner (`pushManager.getSubscription()`), là où un identifiant
gardé côté client disparaît avec le stockage local. Et c'est un **POST**, pas un
DELETE : en paramètre d'URL l'endpoint entrerait dans les journaux d'accès du
reverse proxy, et un corps sur un DELETE n'est garanti par aucun intermédiaire.

#### ⚠️ Push : lecture DANS la requête, envoi EN FOND

Chaque push est un aller-retour HTTP vers le service du navigateur. Tenus par
la requête, 150 familles à deux appareils faisaient **trois cents**
allers-retours avant la réponse — au-delà de ce que le reverse proxy accepte
d'attendre, sur une diffusion pourtant déjà enregistrée. L'admin aurait vu une
erreur sur une publication réussie, exactement le défaut corrigé pour l'email.

`send_push_to_establishment_parents` et `..._admins` lisent donc ce qui exige
la base — destinataires, langues, abonnements — **pendant** la requête, puis
confient la liste à une tâche de fond (`_Envoi`, valeurs pures, plus aucune
session). Les tâches sont gardées dans un ensemble : `asyncio` ne retient
qu'une référence FAIBLE, et une tâche ramassée en plein vol ne laisserait
aucune trace.

- ⚠️ **Le compte retourné est celui des envois PROGRAMMÉS**, plus des aboutis.
  La requête ne peut plus connaître l'issue de ce qu'elle n'attend pas.
- ⚠️ **Le ménage des abonnements morts ouvre SA PROPRE session** : celle de la
  requête est fermée depuis longtemps quand la tâche tourne. Une seule session,
  un seul `DELETE` pour tout le lot.
- ⚠️ **`POST /notifications/test` reste synchrone**, et c'est tout son intérêt :
  le bouton « essai » existe pour dire si l'envoi marche.
- ⚠️ **Le rapport validé était resté synchrone — c'était une ERREUR, corrigée
  le 28/10/2026.** Le raisonnement tenait en une phrase (« il pousse aux
  parents d'UN enfant, deux comptes, pas cent cinquante : le coût est borné »)
  et il regardait la mauvaise grandeur. Ce qui décide n'est pas le NOMBRE de
  destinataires mais le PLAFOND PAR ENVOI : un seul suffit à dépasser ce que
  le navigateur attend. Cf. « Valider ne doit pas attendre le facteur ».
- Au passage, une requête d'abonnements au lieu d'une par destinataire — la
  version précédente faisait 150 allers-retours vers la base avant le premier
  push.

Trois contrôles, prouvés par sabotage : rendu synchrone, le test de latence
tombe (l'envoi est ralenti à deux secondes, la publication doit rendre la main
en moins de 1,5) ; ménage de fond supprimé, la ligne morte reste en base ;
suppression sur tout échec au lieu des seuls 404/410, la panne passagère
désabonne.

⚠️ **Le test du ménage lit la base DIRECTEMENT**, et c'est la seule forme
honnête : sa première version interrogeait `/notifications/test`, qui envoie
pour de vrai, rencontre le 410 et retire la ligne lui-même — il fabriquait donc
le résultat qu'il prétendait constater. Prouvé par sabotage : ménage retiré, il
passait quand même.

#### ⚠️ Un endpoint révoqué est RETIRÉ, une panne passagère ne l'est pas

`send_push_to_subscription` reçoit la session et supprime la ligne sur **404 ou
410** : ces deux codes sont définitifs (navigateur désinstallé, données du site
effacées) et la ligne ne recevra plus jamais rien — sans ce ménage, chaque
diffusion rejouerait l'appel indéfiniment et le compte paraîtrait abonné à
jamais. Tout autre code (503 du service de push, coupure réseau) est **passager**
et ne supprime rien : désabonner quelqu'un parce que Google a eu une mauvaise
minute serait pire que le problème. Les deux branches sont sous test.

L'envoi passe par `asyncio.to_thread` : `pywebpush` fait une requête HTTP
**bloquante**, donc une diffusion à trente parents tenait la boucle asyncio le
temps de trente allers-retours réseau.

### Intégration dans les modules existants
- **Messagerie** (`app/modules/messaging/service.py`) :
  - `send_message()` : push au DESTINATAIRE après publication — aux admins si
    l'expéditeur est le parent, au seul parent de la conversation
    (`parent_ids={...}`) si l'expéditeur est un admin (aperçu du texte, ou
    « Nouvelle pièce jointe » si corps vide)
  - `create_announcement()` : push à l'audience de la diffusion (tous les parents, ou parents des départements ciblés) après diffusion
- **Rapports** (`app/modules/reports/service.py`) :
  - `validate_report()` : push aux parents en plus des emails après validation
  - `submit_report` (admin) : push aux parents après validation immédiate
  - `_send_report_push_notifications()` : nouvelle fonction d'envoi push

### Intégration frontend
- `lib/api/notifications.api.ts` — les quatre appels, via **`apiClient`** et
  jamais `fetch` à la main. L'ancienne version posait elle-même l'en-tête
  `Authorization` depuis le store (donc aucun rafraîchissement de jeton) et
  surtout **ne lisait jamais `res.ok`** : un `await fetch(...)` sans contrôle
  fait passer un 422 pour un succès. Axios lève sur 4xx/5xx — l'erreur ne peut
  plus être ignorée par omission.
- `lib/push-subscription.ts` — hook `usePushSubscription` : état de l'appareil
  (support, permission, abonné), `subscribe()`, `unsubscribe()`, `sendTest()`.
- `components/dashboard/notifications-settings-card.tsx` — l'écran d'activation,
  monté dans `ProfileSettingsTab`, donc présent dans les **quatre** espaces, à
  côté du réglage de langue (l'un gouverne ce que les notifications DISENT,
  l'autre si elles arrivent).

⚠️ **Sans cet écran, le module restait inatteignable.** `usePushSubscription`
existait, documenté, exporté — et **appelé par rien**. C'est la raison de fond
pour laquelle neuf défauts de ce module ont vécu depuis la mise en service :
aucune interface ne tentait jamais de s'abonner, donc personne ne les
rencontrait. Un module sans point d'entrée ne tombe pas en panne, il n'existe
pas.

⚠️ **La permission n'est plus demandée au MONTAGE.** Un `useEffect` appelait
`Notification.requestPermission()` à chaque affichage : une demande sans geste
de l'utilisateur, que Chrome pénalise et que Safari ignore hors geste. Et le
coût d'un prompt mal placé est **définitif** — un refus accidentel ne se défait
que dans les réglages du navigateur. Au montage on se contente de LIRE l'état ;
la demande part du clic.

⚠️ **`btoa` produit du base64 STANDARD** (`+`, `/`, `=`), là où le protocole Web
Push attend du base64**url**. Les clés envoyées étaient donc illisibles pour le
service de push — défaut parfaitement invisible, puisque la réponse du backend
n'était de toute façon jamais vérifiée.

⚠️ **Le réglage est par APPAREIL, et le texte le DIT.** C'est contre-intuitif
pour qui pense régler « son compte » : un parent qui active les notifications
sur son téléphone n'en recevra pas sur son ordinateur, et sans cette phrase il
conclurait à une panne. C'est le navigateur qui détient l'abonnement, pas nous.

Le bouton d'essai n'est pas un gadget : un abonnement peut être révoqué côté
service de push sans que le navigateur en sache rien, et **il n'existe aucun
moyen de le détecter autrement qu'en envoyant**. Le serveur retire alors la
ligne morte (410), donc l'essai est aussi ce qui remet l'affichage d'accord avec
la réalité.
- `frontend/public/sw.js` — handlers `push` et `notificationclick` :
  - Sur `push` : montre une notification avec titre/corps/icône depuis le payload JSON
  - Sur `notificationclick` : focalise la fenêtre d'application existante ou ouvre `/`

### Événements push notifiés
- **Messagerie** : nouvel message (title/body avec noms), diffusion admin→parent
- **Rapports** : rapport validé (title/body avec nom de l'enfant, période)

Chaque envoi joint une **destination** (`data.url`) prise dans
`app/core/links.py` — et elle dépend du destinataire : un message poussé à
l'admin mène à l'écran d'administration, le même poussé au parent au sien. Sans
elle, le service worker ouvrait l'accueil.

⚠️ **Elle mène à l'ÉLÉMENT, pas seulement à l'écran.** L'identifiant du rapport
et celui de la conversation voyageaient déjà dans la charge utile, inutilisés :
un parent tapotait « rapport validé » et arrivait sur la LISTE de ses rapports,
à lui de retrouver lequel. Pire, **les deux écrans de messagerie ouvrent
l'onglet des diffusions par défaut** : une notification de message privé menait
donc à l'onglet d'à côté — défaut silencieux s'il en est, puisque la bonne page
s'ouvre.

| Événement | Destinataire | Destination |
|---|---|---|
| Rapport validé | Parent | `/dashboard/parent/reports/{id}` — le rapport lui-même |
| Message privé | Parent | `/dashboard/parent/messaging?tab=conversation` |
| Message privé | Admin | `/dashboard/admin/messaging?tab=conversations&conversation={id}` |
| Diffusion | Parent | `/dashboard/parent/messaging?tab=announcements&announcement={id}` |

Les trois valeurs d'onglet sont nommées dans `links.py` (`TAB_*`) et doivent
rester celles des `TabPanel` du frontend ; les deux pages les lisent via
`useSearchParams` (autorisé par la règle ESLint, contrairement à `useRouter`).
L'admin ayant PLUSIEURS conversations, il faut en plus désigner laquelle —
`ConversationsTab` accepte `initialConversationId`.

⚠️ **Une destination de push est un CHEMIN, jamais une URL absolue**
(`links.url_path`, à ne pas confondre avec `links.url` qui sert aux EMAILS et
porte l'hôte). Le service worker la résout contre sa propre origine et refuse ce
qui en sort : un chemin ne peut pas désigner un autre site, une URL absolue si —
elle ferait reposer cette garantie sur la seule justesse de `FRONTEND_URL`.

`tests/e2e/test_email_links.py` couvre les deux : la route dynamique est
cherchée dans l'arborescence réelle du frontend (n'importe quel dossier `[...]`
au bon niveau — c'est Next qui nomme le paramètre, pas nous), et les
destinations sont vérifiées relatives. Les onglets ont été contrôlés en
navigateur, sur les quatre cas : avec et sans paramètre, des deux côtés.

### Sécurité
- Les clés VAPID privées ne sont JAMAIS exposées au frontend (seule la clé publique l'est)
- Les abonnements sont associés à un `user_id` et `establishment_id`
- L'échec d'envoi push est journalisé, jamais bloquant (best-effort, comme les emails de rapport)
- Les permissions Notification sont demandées par l'utilisateur via l'interface

### Dépendances ajoutées
- `pywebpush==2.5.0` dans `requirements/base.txt`
- `py-vapid==1.9.4` (déjà présent, utilisé pour la génération des clés)
- Nouvelle table BDD : `push_subscriptions`
- Module `app/modules/notifications/` complet

### Tests
- Backend : `pytest` (les tests e2e ont des dépendances de configuration de serveur)
- Frontend : `pnpm lint && pnpm type-check && pnpm build`

---

## Dette identifiée — audit du 05/10/2026

Les deux points les plus lourds (module notifications push, absence de limite
de débit sur `/auth/password-reset`) ont été traités le **12/10/2026** ; le
reste de la liste est à jour de ce qui subsiste.

Audit complet du dépôt (63 000 lignes). Le projet est sain sur l'essentiel —
**aucune route sans garde d'authentification** (vérifié par analyse de l'arbre
syntaxique, les alias de dépendance rendant le grep trompeur), bornes de
pagination uniformes sur les 22 routes, aucun `HTTPException.detail` en dur,
aucun secret versionné, dépendances toutes épinglées, un seul `any` et aucun
`TODO` côté frontend.

### ✅ Le module notifications push — neuf défauts, corrigés le 12/10/2026

Il était INOPÉRANT depuis la mise en service : aucun abonnement n'a jamais pu
être enregistré, donc aucune notification n'est jamais partie. Constaté en
appelant l'endpoint, pas en lisant le code :

```
[corps réel envoyé par le frontend]   422  auth_key: Field required
[noms corrigés + user_id]             422  auth_key: String should have at least 44 characters
[contrainte contournée]               500  value too long for varchar(44)
```

| # | Défaut | Correction |
|---|---|---|
| 1 | `_to_response` **n'existait nulle part**, appelé 3 fois | défini, et synchrone (il n'avait rien d'asynchrone) |
| 2 | `datetime` / `timezone` utilisés sans import | `updated_at` est laissé à l'`onupdate` du modèle |
| 3 | `p256dh` en `VARCHAR(44)`, la vraie clé fait **87** caractères | `String(128)` + migration `a3f70c91d8be` |
| 4 | `min_length=44` sur `auth_key`, dont la vraie valeur fait **22** | bornes 16–32 et 80–128, encadrant les tailles réelles |
| 5 | Le frontend envoyait `auth`, le schéma attendait `auth_key` | `auth_key` des deux côtés |
| 6 | Le frontend n'envoyait pas `user_id`, que le schéma EXIGEAIT | champ supprimé : le compte vient du JETON |
| 7 | La réponse n'était **jamais vérifiée** : tout échec passait pour un succès | `apiClient` (axios lève sur 4xx/5xx) |
| 8 | Désabonnement : le frontend appelait `/subscriptions`, la route était `/subscriptions/{id}` → 405 | `POST /subscriptions/unsubscribe` par endpoint |
| 9 | `btoa` produisait du base64 **standard**, pas du base64url | `toBase64Url()` |

Le n°7 explique pourquoi personne n'a rien vu : l'interface annonçait
« notifications activées » pendant que le serveur renvoyait 422.

Quatre défauts supplémentaires, trouvés en reprenant le module — et aucun n'est
mineur :

- **Rien n'appelait `usePushSubscription`.** Le hook était exporté et utilisé
  nulle part : il n'existait AUCUN écran d'activation. C'est la cause de fond —
  un module sans point d'entrée ne tombe pas en panne, il n'existe pas, et
  personne ne rencontre jamais ses neuf défauts.
- **Un abonnement écrasait l'autre** : la ligne était unique par COMPTE, donc
  s'abonner sur son téléphone désabonnait son ordinateur (cf. la section
  dédiée).
- **`updated_at` sans `eager_defaults`** : le modèle porte `onupdate=func.now()`,
  donc la mise à jour d'un abonnement existant tombait sur le
  `MissingGreenlet` → 500 documenté au § Performance. Le seul chemin qui y
  menait était justement celui qui ne marchait pas.
- **`GET /notifications/test` ÉCRIVAIT une fausse souscription** en base
  (endpoint factice, clés bricolées) quand le compte n'en avait pas, puis
  tentait de pousser dessus — laissant derrière lui une ligne vouée à l'échec,
  et répondant « envoyé : faux » sans dire si le problème venait des clés, de
  l'abonnement ou du service de push. Un outil de diagnostic qui salit la base
  qu'il diagnostique n'en est pas un. Il était en outre déclaré en **GET** tout
  en écrivant : une requête que n'importe quel préchargeur peut émettre. C'est
  désormais un POST, qui n'écrit rien et envoie sur les abonnements réels (404
  s'il n'y en a pas).

`establishment_id`, annoncé par un commentaire et jamais renseigné, l'est
maintenant depuis le compte.

⚠️ **Cause racine unique : aucun test ne touchait `/notifications`** — le seul
module dans ce cas. Le code avait été écrit, jamais EXÉCUTÉ.
`tests/e2e/test_notifications.py` (9 tests) part de là, avec deux partis pris
sans lesquels il ne prouverait rien :

1. **des clés de la VRAIE taille** — `p256dh` est un point de courbe non
   compressé de 65 octets (87 caractères en base64url), `auth` un secret de
   16 octets (22 caractères). Des clés « plausibles » de longueur arbitraire
   passeraient à côté des défauts 3 et 4, qui sont précisément des erreurs de
   TAILLE : l'ancien plancher de validation tombait ENTRE les deux valeurs
   légitimes ;
2. **seul `pywebpush` est substitué** — aucun service de push n'est joignable
   depuis un test, mais la validation, la base, le scope par compte et le rendu
   par langue sont ceux de production.

Vérifié en vrai navigateur, sur l'écran : la carte s'affiche dans les
paramètres, la branche « activé/désactivé » comme la branche « bloqué par le
navigateur », et un refus de permission bascule l'affichage sans rien casser.
Le chemin restant — un abonnement RÉUSSI de bout en bout — demande un
navigateur qui accorde la permission et joigne un service de push ; il n'a pas
été rejoué ici.

Les cinq gardes ont été prouvées par sabotage (cf.
[[lint-guards-must-fail-first]]) : plancher d'`auth_key` remis à 44 → 8 tests
sur 9 tombent ; colonne `p256dh` remise à `varchar(44)` → le 500 d'origine
reparaît à l'identique ; clé d'unicité réduite au compte → le test des deux
appareils tombe ; suppression sur tout échec au lieu des seuls 404/410 → le
test de la panne passagère tombe ; retrait non borné au compte appelant → le
test d'isolation tombe.

### ✅ Audit du module Rôles & permissions — 16/10/2026

Dix défauts, tous **prouvés par exécution** avant correction (sondes jetées
après coup), tous **verrouillés par `tests/e2e/test_rbac.py`** dont les gardes
sont prouvées par sabotage. Le module qui gouverne l'accès de tous les autres
n'avait jusque-là que six lignes de chemin heureux dans le smoke test.

| # | Défaut | Correction |
|---|---|---|
| 1 | `attendance:write` couvrait les badges QR et la rectification d'un pointage en plus des réglages — une assistante de direction devait recevoir la configuration de l'établissement pour imprimer une carte | `attendance:qrcode` + `attendance:correct` (migration `a7e3c91f4d22`, reprise des rôles existants) |
| 2 | Neuf écrans remplissaient leurs sélecteurs via le module voisin, donc exigeaient SA permission ; l'onglet QR téléchargeait la fiche médicale pour imprimer un nom | § Module Annuaire |
| 3 | Le rôle socle était retrouvé **par son nom**, éditable : renommé, il se dupliquait, et une rétrogradation laissait les droits en place | `roles.baseline_kind` |
| 4 | Un socle désactivé était silencieusement réactivé par une embauche, pour tout le monde | `ensure_baseline_role` ne réactive plus |
| 5 | Socle attribué à la main + promotion → **500** (`user_roles_pkey`) | `_link_baseline`, `ON CONFLICT DO NOTHING` |
| 6 | `permissions.has('…')` acceptait n'importe quelle chaîne : une faute de frappe masquait un bouton pour toujours | `Set<PermissionCode>` |
| 7 | Six pages de module sans garde anti deep-link : « aucun rôle » au lieu d'un refus | `<ModuleGuard>`, qui NOMME le droit manquant |
| 8 | « Paramètres bibliothèque » offert au bibliothécaire, refusé par le serveur, et affichant des valeurs inventées | admin seul, des deux côtés |
| 9 | `Role.users` / `Role.establishment` en `selectin` sans aucun lecteur : 12 requêtes SQL sur `GET /rbac/roles` | `lazy="raise_on_sql"` |
| 10 | Deux miroirs du catalogue sans garde (enum ↔ table, enum ↔ frontend) | `test_rbac.py` les compare aux sources RÉELLES |

Ce que l'audit a confirmé de sain : **206 endpoints, aucun sans garde** (hors
routes publiques assumées), les 22 — désormais 24 — codes tous réellement
appliqués, le superadmin exclu par le RÔLE et pas seulement par
`establishment_id`, la discipline 404-plutôt-que-403, et un rôle désactivé qui
ne confère rien.

### 🟠 Points à traiter

- ✅ **Limite de débit sur `/auth/password-reset`** — faite le 12/10/2026, cf. la
  section dédiée ci-dessous.
- ✅ **`endpoint` en `VARCHAR(500)`** — passé en `Text` dans la migration
  `a3f70c91d8be`, avec les deux colonnes de clés.
- ✅ **`middleware.ts` → `proxy.ts`** — fait le 15/10/2026, cf. ci-dessous.
- ✅ **Imports inutilisés** (`ruff --select F401,F811`) — dépôt entier propre
  depuis le 15/10/2026 (18 occurrences). ⚠️ **Deux n'étaient PAS des résidus**,
  et un `--fix` aveugle aurait cassé le registre central : `app/main.py`
  importe `Base` uniquement pour enregistrer TOUS les modèles avant la première
  résolution de mapper (marqué `# noqa: F401`, avec la raison), et
  `BlogGalleryCategory` manquait simplement à `__all__` de
  `app/core/models.py` — le défaut INVERSE de celui de `WeeklyMenu`, déjà vécu
  ici. C'est exactement le bruit qui avait laissé passer les neuf imports
  manquants de `notifications/service.py` : une liste courte se relit, une
  liste de dix-huit non.
- **Pression mémoire du VPS** : 1,8 Go de swap sur 4 Go, deux environnements
  complets plus LibreTranslate.

Connus et documentés ailleurs, non traités : pas de RLS PostgreSQL, pas de
journal d'audit sur les fiches enfants, pas de calendrier de jours fériés.

## URLs de développement

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health check (liveness) | http://localhost:8000/health/live |
| Health check (readiness — vérifie DB + Redis) | http://localhost:8000/health/ready |

---

## Compte de test — et le piège du seed

```
Email    : tech@lespetitsrayonsdesoleil.fr
Password : Geek-Ot@ku#2002
Rôle     : superadmin
```

⚠️ **Ce mot de passe est PUBLIÉ dans le dépôt.** C'est celui du compte le plus
privilégié de la plateforme : quiconque lit ce fichier peut ouvrir une session
superadmin sur toute installation qui ne l'a pas changé. Le seed le vérifie
désormais à CHAQUE démarrage (`_warn_if_default_password`) et l'écrit dans les
journaux tant qu'il n'a pas bougé — un avertissement, jamais un refus :
verrouiller l'accès au démarrage transformerait un risque en panne certaine.

⚠️ **Le domaine `.fr` n'est pas celui de la plateforme** (le site, les
certificats et l'adresse d'envoi sont en `.net`). Un lien de réinitialisation
pour ce compte partirait donc vers une boîte que personne ne relève.

### Renommer le superadmin — l'ordre n'est plus piégé

`SUPERADMIN_EMAIL` était une constante de `seed.py`, et le seed s'identifiait
**par email** alors que l'entrypoint le rejoue à CHAQUE démarrage. Conséquence :
renommer le compte en base créait un SECOND superadmin au redémarrage suivant,
et changer la constante en créait un autre encore. **Toute tentative de
correction dupliquait le compte le plus privilégié, silencieusement.**

Le seed s'identifie maintenant sur l'EXISTENCE d'un superadmin, quel que soit
son email : son rôle est d'amorcer une installation vierge, pas de maintenir une
adresse. Les identifiants sont par ailleurs configurables
(`SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD`), les anciennes valeurs restant les
défauts pour ne rien casser en développement.

Le renommage se fait donc en base, et dans cet ordre :

```bash
# 1. D'ABORD déployer la correction du seed (sinon l'étape 2 créera un doublon
#    au redémarrage suivant). Vérifier qu'elle est en place :
docker compose exec -T backend grep -c "User.role == UserRole.SUPERADMIN" app/core/seed.py

# 2. Renommer, en nommant le RÔLE et non l'ancienne adresse.
docker compose exec -T db psql -U <user> -d <base> \
  -c "UPDATE users SET email='tech@lespetitsrayonsdesoleil.net' WHERE role='superadmin';"

# 3. Contrôler qu'il n'y en a toujours qu'UN.
docker compose exec -T db psql -U <user> -d <base> \
  -c "SELECT email FROM users WHERE role='superadmin';"
```

`tests/e2e/test_seed.py` verrouille le scénario exact — renommage puis
redémarrage — et a été prouvé par sabotage : rétabli sur l'email, il échoue.

---
