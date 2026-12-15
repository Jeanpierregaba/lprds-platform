/**
 * Catalogue anglais — même découpage que le français.
 *
 * L'annotation `satisfies Messages` est le filet de sécurité du projet : elle
 * casse la compilation dès qu'une clé présente en français manque ici. Sans
 * elle, une clé oubliée ne se verrait qu'à l'exécution, sous la forme du chemin
 * de la clé affiché tel quel à l'utilisateur.
 */
import type { Messages } from '../fr'

import admin from './admin.json'
import attendance from './attendance.json'
import auth from './auth.json'
import blog from './blog.json'
import children from './children.json'
import common from './common.json'
import enums from './enums.json'
import errors from './errors.json'
import gallery from './gallery.json'
import library from './library.json'
import marketing from './marketing.json'
import menus from './menus.json'
import messaging from './messaging.json'
import nav from './nav.json'
import organization from './organization.json'
import parents from './parents.json'
import pwa from './pwa.json'
import rbac from './rbac.json'
import reports from './reports.json'
import staff from './staff.json'
import theming from './theming.json'

export const messages = { admin, attendance, auth, blog, children, common, enums, errors, gallery, library, marketing, menus, messaging, nav, organization, parents, pwa, rbac, reports, staff, theming } satisfies Messages

export default messages
