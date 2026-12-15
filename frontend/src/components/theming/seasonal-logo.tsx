'use client'

import Image from 'next/image'

import { useSeason } from './seasonal-provider'
import { SeasonalOrnament } from './seasonal-ornament'

/**
 * Le logo de la plateforme, décoré quand un thème est actif.
 *
 * ⚠️ UN seul composant pour les QUATRE endroits qui affichaient le logo
 * (barre latérale, navigation mobile, en-tête du site vitrine, écran de
 * connexion). Les décorer un par un, c'était quatre occasions d'en oublier
 * un — et l'oublié aurait été l'écran de connexion, le seul que TOUT le monde
 * voit, y compris les parents qui n'ouvrent la plateforme que trois fois par
 * an.
 */
export function SeasonalLogo({
  alt,
  className,
  priority = false,
}: {
  alt: string
  /** Taille du logo lui-même (ex. `h-9 w-auto`) — l'ornement suit. */
  className?: string
  priority?: boolean
}) {
  const { season } = useSeason()

  return (
    <span className="relative inline-block shrink-0 leading-none">
      <Image
        src="/images/marketing/logo.png"
        alt={alt}
        width={148}
        height={90}
        priority={priority}
        className={className}
      />
      {season && (
        // Posé sur le coin supérieur GAUCHE, là où le logo est le plus
        // aéré (le texte est à droite), et débordant À PEINE.
        //
        // ⚠️ Mesuré à l'écran : à -22 % le bonnet sortait du haut de la
        // fenêtre dans la barre latérale (bord supérieur à y = -1,2 px),
        // donc coupé net. Un ornement qui sort franchement du cadre se fait
        // couper soit par la fenêtre, soit par le premier parent en
        // `overflow-hidden` — et personne ne le remarque avant de voir un
        // demi-bonnet.
        <SeasonalOrnament
          season={season}
          className="-left-[9%] -top-[10%] h-[58%] w-auto -rotate-12 drop-shadow-sm"
        />
      )}
    </span>
  )
}
