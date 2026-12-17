import { apiClient } from './client'
import { BLOB_REQUEST } from './file-transfer'
import type { Child } from '@/types/children'
import type {
  GuardianInvitePayload, GuardianInviteResponse,
  Parent, ParentChildBrief, ParentCreatePayload, ParentListResponse, ParentUpdatePayload,
} from '@/types/parents'

export const parentsApi = {
  // ── Portail parent ───────────────────────────────────────────
  listMyChildren: () => apiClient.get<ParentChildBrief[]>('/api/v1/parents/me/children'),

  /** La fiche COMPLÈTE d'un de ses enfants — la même que celle de
   *  l'établissement, médical et observations internes compris.
   *
   *  ⚠️ **Lecture seule** : aucun `PATCH` ne lui fait face côté serveur. Un
   *  parent qui constate un écart le signale par la messagerie, qui laisse
   *  une trace de qui a demandé quoi. Un enfant qui n'est pas le sien
   *  renvoie 404, jamais 403. */
  getMyChild: (childId: string) =>
    apiClient.get<Child>(`/api/v1/parents/me/children/${childId}`),

  /** Une pièce du dossier d'inscription de son enfant.
   *
   *  ⚠️ `BLOB_REQUEST` et non la configuration par défaut : le plafond de 10 s
   *  d'`apiClient` est juste pour un appel JSON et faux pour un fichier, dont
   *  la durée dépend de sa taille et du débit (cf. claude.md). */
  downloadMyChildDocument: (childId: string, documentId: string) =>
    apiClient.get<Blob>(
      `/api/v1/parents/me/children/${childId}/documents/${documentId}`,
      BLOB_REQUEST,
    ),

  list: (params?: {
    search?: string
    include_inactive?: boolean
    skip?: number
    limit?: number
  }) => apiClient.get<ParentListResponse>('/api/v1/parents', { params }),

  get: (id: string) => apiClient.get<Parent>(`/api/v1/parents/${id}`),

  create: (data: ParentCreatePayload) => apiClient.post<Parent>('/api/v1/parents', data),

  /** Ouvre un compte parent à un tuteur déjà saisi sur une fiche enfant.
   *
   * ⚠️ `created: false` dans la réponse n'est PAS un échec : l'email était
   * déjà celui d'un compte (second enfant d'une famille), qui a été rattaché
   * au nouvel enfant. Rien n'a été envoyé et le mot de passe saisi n'a servi
   * à rien — l'écran doit le dire plutôt que proposer une copie d'accès. */
  inviteGuardian: (data: GuardianInvitePayload) =>
    apiClient.post<GuardianInviteResponse>('/api/v1/parents/from-guardian', data),

  update: (id: string, data: ParentUpdatePayload) =>
    apiClient.patch<Parent>(`/api/v1/parents/${id}`, data),

  resetPassword: (id: string, newPassword: string) =>
    apiClient.post<void>(`/api/v1/parents/${id}/reset-password`, { new_password: newPassword }),

  /** Renvoie l'email de bienvenue avec un mot de passe NEUF.
   *
   * ⚠️ **Aucun mot de passe en réponse**, jamais : un secret généré par la
   * plateforme ne traverse pas une réponse HTTP, et celui d'origine est
   * irrécupérable (bcrypt côté serveur). `password` est donc le seul moyen de
   * pouvoir transmettre les accès autrement que par email — l'admin le
   * choisit, donc son écran peut le lui faire copier. Omis, un mot de passe
   * est généré et n'existera que dans l'email. */
  resendInvitation: (id: string, password?: string) =>
    apiClient.post<void>(
      `/api/v1/parents/${id}/resend-invitation`,
      password ? { password } : undefined,
    ),
}
