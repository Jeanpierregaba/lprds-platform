/**
 * Thèmes de personnalisation saisonnière — miroir de `SeasonalTheme`
 * (`backend/app/modules/establishments/models.py`).
 *
 * ⚠️ Des CODES, jamais des libellés : « Noël » et « Christmas » sont deux
 * affichages du même thème `noel`. Les libellés vivent dans
 * `messages/{fr,en}/theming.json`, comme toutes les énumérations du projet.
 *
 * ⚠️ Ajouter un thème demande QUATRE gestes, et il faut les quatre, sans quoi
 * le thème existe sans pouvoir être ni choisi, ni nommé, ni décoré :
 *   1. la valeur dans `SeasonalTheme` (backend) ;
 *   2. la valeur ici ;
 *   3. son décor dans `SEASON_DECOR` + ses couleurs dans `globals.css` ;
 *   4. son libellé ET son explication dans les deux catalogues.
 *
 * Trois gardes les couvrent, et aucune n'est humaine : le type
 * `Record<SeasonalTheme, SeasonDecor>` impose (3), `ENUM_GROUPS` de
 * `scripts/check-messages.mjs` impose (4), et
 * `test_seasonal_theme.py::test_les_quatre_themes_sont_les_memes_des_deux_cotes`
 * compare (1) à (2) sur les sources réelles. Les couleurs en mode SOMBRE
 * restent à la charge du relecteur — c'est le seul angle mort, et c'est celui
 * qui ne se voit pas si on développe en clair.
 */
export const SEASONAL_THEMES = ['noel', 'paques', 'fin_annee', 'vacances'] as const

export type SeasonalTheme = (typeof SEASONAL_THEMES)[number]

/** `theme: null` = apparence habituelle. Ce n'est pas une absence de réponse. */
export interface SeasonalThemeResponse {
  theme: SeasonalTheme | null
}

export function isSeasonalTheme(value: unknown): value is SeasonalTheme {
  return typeof value === 'string' && (SEASONAL_THEMES as readonly string[]).includes(value)
}
