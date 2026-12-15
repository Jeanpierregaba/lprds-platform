import { apiClient } from './client'
import type { SeasonalTheme, SeasonalThemeResponse } from '@/types/theming'

export const themingApi = {
  /** Thème de l'établissement de l'appelant — tout compte authentifié. */
  current: () => apiClient.get<SeasonalThemeResponse>('/api/v1/theming/current'),

  /** Change ou ÉTEINT (`null`) le thème — admin uniquement côté serveur. */
  update: (theme: SeasonalTheme | null) =>
    apiClient.put<SeasonalThemeResponse>('/api/v1/theming/current', { theme }),

  /**
   * Thème du site vitrine, sans authentification, scopé par le CODE de
   * l'établissement — jamais son UUID, qui n'a rien à faire dans une URL
   * publique (même règle que le blog public).
   */
  public: (establishmentCode: string) =>
    apiClient.get<SeasonalThemeResponse>(
      `/api/v1/public/theming/${encodeURIComponent(establishmentCode)}`,
    ),
}
