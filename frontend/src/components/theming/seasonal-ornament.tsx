'use client'

import { cn } from '@/lib/utils/cn'
import type { SeasonalTheme } from '@/types/theming'

/**
 * L'ornement posé sur le logo — bonnet, oreilles, chapeau de diplômé, chapeau
 * de paille.
 *
 * ⚠️ Dessiné en SVG plutôt que livré en image, et ce n'est pas un détail
 * technique : une image décorée est un fichier par thème ET par logo, donc
 * quatre fichiers à refaire le jour où l'établissement change de logo — ou
 * le jour où un SECOND établissement déploie la plateforme. Un ornement
 * vectoriel se pose sur n'importe quel logo, reste net à toute densité
 * d'écran, et n'a pas de fond : le fichier de Noël fourni était un JPEG sur
 * fond BLANC, donc inutilisable sur un en-tête coloré ou en mode sombre.
 */
export function SeasonalOrnament({
  season,
  className,
}: {
  season: SeasonalTheme
  className?: string
}) {
  return (
    <svg
      viewBox="0 0 100 80"
      aria-hidden="true"
      focusable="false"
      className={cn('pointer-events-none absolute select-none', className)}
    >
      {season === 'noel' && (
        <g>
          <path d="M86 58C86 28 60 8 34 10 14 12 6 26 12 38c6 12 34 20 54 22Z" fill="#dc2626" />
          <rect x="30" y="52" width="66" height="19" rx="9.5" fill="#ffffff" />
          <circle cx="11" cy="22" r="12" fill="#ffffff" />
          <path d="M30 56c14 5 34 6 48 3" stroke="#e5e7eb" strokeWidth="1.5" fill="none" />
        </g>
      )}

      {season === 'paques' && (
        <g>
          <g fill="#f8fafc" stroke="#cbd5e1" strokeWidth="2.5">
            <ellipse cx="34" cy="40" rx="13" ry="36" transform="rotate(-14 34 40)" />
            <ellipse cx="68" cy="40" rx="13" ry="36" transform="rotate(12 68 40)" />
          </g>
          <ellipse cx="34" cy="42" rx="6" ry="25" fill="#f9a8d4" transform="rotate(-14 34 42)" />
          <ellipse cx="68" cy="42" rx="6" ry="25" fill="#f9a8d4" transform="rotate(12 68 42)" />
        </g>
      )}

      {season === 'fin_annee' && (
        <g>
          <path d="M50 12 96 33 50 54 4 33Z" fill="#1e3a8a" />
          <path d="M26 41v15c0 9 48 9 48 0V41L50 51Z" fill="#2563eb" />
          <path d="M93 34v24" stroke="#f5aa2d" strokeWidth="4" fill="none" strokeLinecap="round" />
          <circle cx="93" cy="63" r="6" fill="#f5aa2d" />
        </g>
      )}

      {season === 'vacances' && (
        <g>
          <ellipse cx="50" cy="56" rx="47" ry="16" fill="#fcd34d" />
          <path d="M26 55C26 27 38 14 50 14s24 13 24 41Z" fill="#fbbf24" />
          <path d="M26 44h48v10H26Z" fill="#0ea5e9" />
          <ellipse cx="50" cy="56" rx="24" ry="6" fill="#f59e0b" opacity=".35" />
        </g>
      )}
    </svg>
  )
}
