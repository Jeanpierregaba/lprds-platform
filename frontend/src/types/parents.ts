export interface ParentChildBrief {
  id: string
  matricule: string
  last_name: string
  first_names: string
  has_photo: boolean
}

export interface ParentListItem {
  id: string
  email: string
  first_name: string
  last_name: string
  nickname: string | null
  phone: string | null
  is_active: boolean
  children_count: number
}

export interface ParentListResponse {
  total: number
  items: ParentListItem[]
}

export interface Parent {
  id: string
  email: string
  first_name: string
  last_name: string
  nickname: string | null
  phone: string | null
  establishment_id: string | null
  is_active: boolean
  created_at: string
  last_login_at: string | null
  assigned_children: ParentChildBrief[]
}

export interface ParentCreatePayload {
  first_name: string
  last_name: string
  nickname: string
  phone: string
  email: string
  password: string
  child_ids: string[]
}

/** Inviter un tuteur déjà saisi sur une fiche enfant.
 *
 * Son état civil, son téléphone et son email viennent de la FICHE : les
 * retaper serait une seconde saisie des mêmes informations, donc une occasion
 * de les faire diverger. Ne restent que le surnom — le nom affiché partout,
 * qu'aucune fiche de contact ne porte — et le mot de passe temporaire. */
export interface GuardianInvitePayload {
  guardian_id: string
  nickname: string
  password: string
}

export interface GuardianInviteResponse {
  /** `false` quand le compte EXISTAIT déjà (second enfant d'une famille) : il a
   *  été rattaché au nouvel enfant, aucun email n'est parti et le mot de passe
   *  saisi n'a servi à rien — l'écran ne doit donc pas proposer des accès à
   *  transmettre qui ne marcheraient pas. */
  created: boolean
  parent: Parent
}

export interface ParentUpdatePayload {
  first_name?: string
  last_name?: string
  nickname?: string
  phone?: string
  email?: string
  is_active?: boolean
  child_ids?: string[]
}
