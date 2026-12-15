'use client'

import { SEASON_DECOR } from '@/lib/theming/seasons'
import { useSeason } from './seasonal-provider'

/**
 * Suite pseudo-aléatoire DÉTERMINISTE.
 *
 * ⚠️ Surtout pas `Math.random()` : deux rendus successifs donneraient deux
 * dispositions, donc un avertissement d'hydratation et des flocons qui
 * sautent au premier rendu client. Ici, le flocon n° 7 est toujours au même
 * endroit — ce qui est invisible à l'œil, chaque flocon ayant sa propre
 * position, sa propre vitesse et son propre décalage.
 */
function pseudo(index: number, graine: number): number {
  const x = Math.sin(index * 12.9898 + graine * 78.233) * 43758.5453
  return x - Math.floor(x)
}

/**
 * Ce qui flotte à l'écran : neige, pétales, confettis, bulles.
 *
 * ⚠️ Rien n'est rendu si le visiteur a coupé les animations, et `globals.css`
 * les arrête AUSSI sous `prefers-reduced-motion`. Les deux gardes sont
 * nécessaires : la préférence système protège les personnes sensibles au
 * mouvement sans qu'elles aient à découvrir un réglage, et l'interrupteur
 * sert à celles que ça distrait simplement — une éducatrice passe huit
 * heures par jour dans cet outil.
 *
 * ⚠️ `fixed` et `pointer-events-none` : le décor ne doit jamais intercepter
 * un clic. Et `z-30`, donc SOUS les dialogues (`z-50`) : de la neige
 * par-dessus une confirmation de suppression serait exactement le genre de
 * détail qu'on ne voit qu'en production.
 */
export function SeasonalParticles() {
  const { season, motionOn } = useSeason()
  if (!season || !motionOn) return null

  const decor = SEASON_DECOR[season]

  return (
    <div
      aria-hidden="true"
      className="season-particles pointer-events-none fixed inset-0 z-30 overflow-hidden print:hidden"
    >
      {Array.from({ length: decor.particleCount }, (_, i) => (
        <span
          key={i}
          className={`season-particle season-particle--${decor.particle}`}
          style={
            {
              left: `${pseudo(i, 1) * 100}%`,
              animationDuration: `${9 + pseudo(i, 2) * 11}s`,
              // Décalage NÉGATIF : l'animation démarre déjà entamée, donc
              // l'écran est peuplé dès la première image au lieu de se
              // remplir lentement par le haut pendant dix secondes.
              animationDelay: `${-pseudo(i, 3) * 20}s`,
              opacity: 0.45 + pseudo(i, 5) * 0.45,
              // ⚠️ Taille, dérive et rotation passent par des VARIABLES, pas
              // par `transform` : les images-clés animent `transform`, donc
              // une valeur posée ici serait écrasée dès la première image et
              // toutes les particules seraient identiques.
              '--s': 0.6 + pseudo(i, 4) * 0.8,
              '--dx': `${(pseudo(i, 6) - 0.5) * 18}vw`,
              '--rot': `${(pseudo(i, 7) - 0.5) * 720}deg`,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  )
}
