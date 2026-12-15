import type { SeasonalTheme } from '@/types/theming'

/**
 * Le DÉCOR de chaque thème : ce qui pend sous les en-têtes, ce qui tombe à
 * l'écran, et l'ornement posé sur le logo.
 *
 * ⚠️ Les COULEURS ne sont pas ici — elles vivent dans `globals.css`, sous
 * `:root[data-season="…"]`, parce qu'elles redéfinissent les variables du
 * système de design (`--primary`, `--accent`, `--ring`…). Les poser en
 * JavaScript obligerait chaque composant à les lire, alors que toute
 * l'application les consomme déjà par Tailwind. Un thème ne touche donc à
 * AUCUN composant existant : il change les variables sous leurs pieds.
 *
 * ⚠️ Conséquence à ne pas perdre de vue : chaque thème doit redéfinir ses
 * variables DEUX fois, en clair et en sombre. L'oublier donne un rouge de
 * Noël illisible sur fond nuit — et personne ne le voit, puisque le mode
 * sombre est minoritaire.
 */
export type ParticleShape = 'snow' | 'petal' | 'confetti' | 'bubble'

export interface SeasonDecor {
  /** Forme de ce qui flotte à l'écran. */
  particle: ParticleShape
  /** Combien. Volontairement bas : c'est une décoration, pas une tempête. */
  particleCount: number
  /** Le motif qui pend sous les en-têtes, répété horizontalement. */
  garland: string
  /** Hauteur de ce motif, en pixels. */
  garlandHeight: number
  /**
   * Trois couleurs qui résument le thème, pour l'APERÇU de l'écran de
   * réglages.
   *
   * ⚠️ Elles vivent ici et pas dans l'écran : un aperçu qui recopie les
   * couleurs est une seconde source de vérité, et le jour où le rouge de
   * Noël change, c'est la pastille qui ment — en promettant à l'admin une
   * apparence qu'il n'obtiendra pas.
   */
  swatch: readonly [string, string, string]
}

/**
 * Chaque guirlande est une tuile SVG répétée en `repeat-x`.
 *
 * ⚠️ Une tuile répétée, et pas N éléments rendus en boucle : la largeur d'un
 * en-tête va de 320 px à 2 000 px, donc un nombre fixe d'ampoules serait soit
 * tassé sur mobile, soit clairsemé sur grand écran. Le navigateur, lui, pave
 * sans rien calculer et sans un nœud de DOM de plus.
 */
const GUIRLANDE_NOEL = `
<svg xmlns='http://www.w3.org/2000/svg' width='64' height='20' viewBox='0 0 64 20'>
  <path d='M0 1 Q16 13 32 1 Q48 13 64 1' fill='none' stroke='#14532d' stroke-width='2'/>
  <g fill='#14532d'><rect x='14.2' y='8.4' width='2.6' height='2.4' rx='.6'/><rect x='46.2' y='8.4' width='2.6' height='2.4' rx='.6'/></g>
  <ellipse cx='15.5' cy='14' rx='3.6' ry='4.6' fill='#dc2626'/>
  <ellipse cx='47.5' cy='14' rx='3.6' ry='4.6' fill='#f5aa2d'/>
  <ellipse cx='14.3' cy='12.6' rx='1' ry='1.5' fill='#ffffff' opacity='.55'/>
  <ellipse cx='46.3' cy='12.6' rx='1' ry='1.5' fill='#ffffff' opacity='.55'/>
</svg>`

const GUIRLANDE_PAQUES = `
<svg xmlns='http://www.w3.org/2000/svg' width='56' height='20' viewBox='0 0 56 20'>
  <path d='M0 1.5 Q14 10 28 1.5 Q42 10 56 1.5' fill='none' stroke='#a78bfa' stroke-width='1.6'/>
  <ellipse cx='14' cy='12.5' rx='4' ry='5.2' fill='#f9a8d4'/>
  <ellipse cx='42' cy='12.5' rx='4' ry='5.2' fill='#7dd3fc'/>
  <path d='M10.4 12.2h7.2M10.6 14.6h6.8' stroke='#ffffff' stroke-width='1.1' opacity='.8'/>
  <path d='M38.4 12.2h7.2M38.6 14.6h6.8' stroke='#ffffff' stroke-width='1.1' opacity='.8'/>
</svg>`

const GUIRLANDE_FIN_ANNEE = `
<svg xmlns='http://www.w3.org/2000/svg' width='48' height='20' viewBox='0 0 48 20'>
  <path d='M0 2 Q12 7 24 2 Q36 7 48 2' fill='none' stroke='#1e3a8a' stroke-width='1.6'/>
  <path d='M6 4.2 L18 4.2 L12 17 Z' fill='#1d4ed8'/>
  <path d='M30 4.2 L42 4.2 L36 17 Z' fill='#f5aa2d'/>
</svg>`

const GUIRLANDE_VACANCES = `
<svg xmlns='http://www.w3.org/2000/svg' width='52' height='20' viewBox='0 0 52 20'>
  <path d='M0 2 Q13 8 26 2 Q39 8 52 2' fill='none' stroke='#0e7490' stroke-width='1.6'/>
  <path d='M8 4 a5 5 0 0 1 10 0 v4 a5 5 0 0 1 -10 0 z' fill='#06b6d4'/>
  <path d='M34 4 a5 5 0 0 1 10 0 v4 a5 5 0 0 1 -10 0 z' fill='#fbbf24'/>
  <circle cx='13' cy='15' r='2.2' fill='#fb7185'/>
  <circle cx='39' cy='15' r='2.2' fill='#34d399'/>
</svg>`

export const SEASON_DECOR: Record<SeasonalTheme, SeasonDecor> = {
  noel: {
    particle: 'snow', particleCount: 18,
    garland: GUIRLANDE_NOEL, garlandHeight: 20,
    swatch: ['#b91c3c', '#14532d', '#f8fafc'],
  },
  paques: {
    particle: 'petal', particleCount: 14,
    garland: GUIRLANDE_PAQUES, garlandHeight: 20,
    swatch: ['#a855c7', '#f472b6', '#fde68a'],
  },
  fin_annee: {
    particle: 'confetti', particleCount: 20,
    garland: GUIRLANDE_FIN_ANNEE, garlandHeight: 20,
    swatch: ['#2563eb', '#f5aa2d', '#1e3a8a'],
  },
  vacances: {
    particle: 'bubble', particleCount: 12,
    garland: GUIRLANDE_VACANCES, garlandHeight: 20,
    swatch: ['#0e9bb8', '#f97316', '#fcd34d'],
  },
}

/**
 * La tuile, prête à poser en `background-image`.
 *
 * ⚠️ `encodeURIComponent` et pas `btoa` : le SVG contient des accents et des
 * caractères que base64 n'accepte qu'en UTF-8 réencodé à la main — et une
 * data-URI mal encodée ne lève aucune erreur, elle n'affiche simplement
 * rien. Le `#` des couleurs, lui, DOIT être encodé : non échappé, il coupe
 * l'URI et la guirlande disparaît en silence.
 */
export function garlandBackground(theme: SeasonalTheme): string {
  const svg = SEASON_DECOR[theme].garland.replace(/\s+/g, ' ').trim()
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`
}
