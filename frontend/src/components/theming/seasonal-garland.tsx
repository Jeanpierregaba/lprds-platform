'use client'

import { cn } from '@/lib/utils/cn'
import { SEASON_DECOR, garlandBackground } from '@/lib/theming/seasons'
import { useSeason } from './seasonal-provider'

/**
 * La guirlande qui pend sous un en-tête.
 *
 * ⚠️ Elle est posée À L'INTÉRIEUR de son en-tête (`absolute inset-x-0
 * bottom-0`), jamais en débordement sous lui. Un décor qui déborde passe
 * par-dessus la zone de contenu — laquelle a son propre défilement et sa
 * propre image de fond — et se fait soit couper, soit poser sur le premier
 * bouton de la page. L'en-tête fait 56 px, la guirlande 20 : elle tient.
 *
 * ⚠️ Le parent doit être `relative`. C'est le seul couplage de ce composant,
 * et il est nommé ici parce qu'un oubli ne casse rien visiblement : la
 * guirlande se raccroche alors au premier ancêtre positionné, c'est-à-dire
 * n'importe où.
 */
export function SeasonalGarland({ className }: { className?: string }) {
  const { season } = useSeason()
  if (!season) return null

  return (
    <div
      aria-hidden="true"
      className={cn(
        'pointer-events-none absolute inset-x-0 bottom-0 print:hidden',
        className,
      )}
      style={{
        height: SEASON_DECOR[season].garlandHeight,
        backgroundImage: garlandBackground(season),
        backgroundRepeat: 'repeat-x',
        backgroundPosition: 'center top',
      }}
    />
  )
}
