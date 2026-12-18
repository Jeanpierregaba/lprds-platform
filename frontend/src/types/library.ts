export interface SectionBrief {
  id:   string
  name: string
}

export interface Book {
  id:                 string
  establishment_id:   string
  title:              string
  author:             string
  description:        string | null
  /**
   * Version anglaise de la description — `null` sur les portails parent et
   * éducateur, qui reçoivent `description` DÉJÀ dans la langue du lecteur.
   * N'a de sens que sur l'écran de gestion, pour corriger l'anglais à côté du
   * français sans les confondre.
   */
  description_en:     string | null
  total_quantity:     number
  available_quantity: number
  is_active:          boolean
  /**
   * Drapeau, jamais une URL — la couverture passe par un endpoint
   * authentifié. Sans lui, chaque case d'une grille de catalogue lancerait
   * une requête vouée à une 404.
   */
  has_cover:          boolean
  sections:           SectionBrief[]
  created_at:         string
  updated_at:         string
}

export interface BookListResponse {
  total: number
  items: Book[]
}

export interface BookCreatePayload {
  title:          string
  author:         string
  description?:    string | null
  description_en?: string | null
  total_quantity:  number
  section_ids:    string[]
}

export interface BookUpdatePayload {
  title?:          string
  author?:         string
  description?:    string | null
  description_en?: string | null
  total_quantity?: number
  section_ids?:    string[]
  is_active?:      boolean
}

export type LendingStatus =
  | 'requested'  // demande d'un parent, livre pas encore remis
  | 'active'
  | 'overdue'
  | 'returned'
  | 'cancelled'  // demande retirée par le parent, ou refusée

/** Libellés dans les catalogues (`enums.lendingStatus`). */
export const LENDING_STATUSES = [
  'requested', 'active', 'overdue', 'returned', 'cancelled',
] as const

export interface Lending {
  id:               string
  establishment_id: string
  book_id:          string
  book_title:       string
  author:           string
  /** Même drapeau que sur `Book` : la liste des prêts montre les mêmes
   *  livres, elle doit pouvoir les reconnaître à leur couverture. */
  book_has_cover:   boolean
  child_id:         string
  child_name:       string
  child_matricule:  string
  /** Nuls tant que personne n'a remis le livre (demande en attente). */
  lent_by_id:       string | null
  lent_by_name:     string | null
  borrowed_at:      string
  due_date:         string
  returned_at:      string | null
  status:           LendingStatus
  overdue_days:     number | null
  requested_at:       string | null
  requested_by_name:  string | null
  confirmed_at:       string | null
  cancelled_at:       string | null
}

/** Ce qu'un PARENT pose : un livre, pour un de SES enfants. Ni date de prêt
 *  ni échéance — elles n'existent qu'au moment de la remise. */
export interface LendingRequestPayload {
  book_id:  string
  child_id: string
}

export interface LendingListResponse {
  total: number
  items: Lending[]
}

export interface LendingCreatePayload {
  book_id:     string
  child_id:    string
  borrowed_at?: string
  due_date?:    string
}

export interface LibrarySettings {
  reminders_enabled:    boolean
  reminder_days_before: number
  default_loan_days:    number
}

export interface LibrarySettingsUpdatePayload {
  reminders_enabled?:    boolean
  reminder_days_before?: number
  default_loan_days?:    number
}

export interface ReminderResult {
  reminded_parents:  number
  reminded_lendings: number
}
