'use client'

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { themingApi } from '@/lib/api/theming.api'
import { useIsAuthenticated, useIsHydrated } from '@/lib/stores/auth.store'
import { isSeasonalTheme, type SeasonalTheme } from '@/types/theming'

const CLE_THEME = 'lprds-season'
const CLE_MOUVEMENT = 'lprds-season-motion'

interface SeasonContextValue {
  /** `null` = apparence habituelle. */
  season: SeasonalTheme | null
  /** Les animations sont-elles jouées POUR CE VISITEUR, sur CET appareil ? */
  motionOn: boolean
  setMotionOn: (valeur: boolean) => void
}

const SeasonContext = createContext<SeasonContextValue>({
  season: null,
  motionOn: true,
  setMotionOn: () => {},
})

export function useSeason(): SeasonContextValue {
  return useContext(SeasonContext)
}

/**
 * Lecture et écriture tolérantes du stockage local.
 *
 * ⚠️ Chaque accès est sous `try/catch` : en navigation privée, avec les
 * données de site bloquées, ou pendant la capture d'une vignette, l'accesseur
 * LÈVE au lieu de renvoyer `null`. Un thème décoratif n'a pas le droit de
 * faire tomber l'écran qu'il décore.
 */
function lire(cle: string): string | null {
  try {
    return window.localStorage.getItem(cle)
  } catch {
    return null
  }
}

function ecrire(cle: string, valeur: string): void {
  try {
    window.localStorage.setItem(cle, valeur)
  } catch {
    /* sans effet : la préférence ne survivra pas à la session, rien de plus */
  }
}

/**
 * Applique le thème saisonnier à TOUTE l'application.
 *
 * ⚠️ Monté **une seule fois**, dans `app/[locale]/layout.tsx`, et c'est ce qui
 * rend la fonctionnalité sûre : l'espace connecté, le site vitrine et l'écran
 * de connexion sont trois arbres de composants différents, et les décorer
 * chacun avec son provider aurait donné deux écrivains pour le même attribut
 * `data-season` sur `<html>` — celui qui se démonte en dernier efface le
 * thème de l'autre, au hasard de l'ordre des effets. Un seul provider, un
 * seul écrivain.
 *
 * La SOURCE se déduit de la session, elle ne se configure pas :
 * - connecté → le thème de SON établissement (route authentifiée) ;
 * - anonyme  → celui de l'établissement déployé (`NEXT_PUBLIC_ESTABLISHMENT_CODE`),
 *   par la route publique — un visiteur du site vitrine n'a aucun compte.
 * Se déconnecter bascule donc de l'une à l'autre sans rien à rebrancher.
 *
 * ⚠️ Le thème est posé en ATTRIBUT sur `<html>`, pas en classe : `.dark` y vit
 * déjà, et les deux doivent pouvoir coexister (`:root[data-season="noel"].dark`).
 * Les mélanger dans `class` invite à ce qu'un composant en efface un en
 * réécrivant l'autre.
 */
export function SeasonalThemeProvider({ children }: { children: React.ReactNode }) {
  const hydrate = useIsHydrated()
  const connecte = useIsAuthenticated()
  const source: 'account' | 'public' = connecte ? 'account' : 'public'

  // Le dernier thème vu est relu du stockage local : sans ça, chaque
  // navigation attendrait l'aller-retour réseau avant de se décorer.
  // ⚠️ Il reste UNE image sans décor au tout premier rendu — l'effet ne
  // s'exécute qu'après la première peinture. Supprimer même celle-là
  // demanderait un script bloquant dans le document, comme le fait le mode
  // sombre ; pour une guirlande, le jeu n'en vaut pas la chandelle.
  const [season, setSeason] = useState<SeasonalTheme | null>(null)
  const [motionOn, setMotionOnState] = useState(true)

  useEffect(() => {
    const memorise = lire(CLE_THEME)
    if (isSeasonalTheme(memorise)) setSeason(memorise)
    setMotionOnState(lire(CLE_MOUVEMENT) !== 'off')
  }, [])

  const code = process.env.NEXT_PUBLIC_ESTABLISHMENT_CODE ?? ''

  const { data } = useQuery({
    queryKey: ['theming', source, source === 'public' ? code : 'me'],
    queryFn: () =>
      (source === 'public' ? themingApi.public(code) : themingApi.current()).then(
        (r) => r.data,
      ),
    // ⚠️ On attend l'hydratation de la session : interroger avant, c'est
    // appeler la route PUBLIQUE pour quelqu'un qui est en fait connecté,
    // donc afficher brièvement le thème du site vitrine dans son tableau
    // de bord — puis le voir changer sous ses yeux.
    enabled: hydrate && (source === 'account' || code.length > 0),
    // Une décoration ne change pas trois fois par heure : on évite de
    // rappeler le serveur à chaque navigation, tout en restant capable de
    // refléter un changement sans rechargement (l'écran de réglages
    // invalide cette clé lui-même).
    staleTime: 10 * 60 * 1000,
    retry: false,
  })

  useEffect(() => {
    if (data === undefined) return
    const valeur = isSeasonalTheme(data.theme) ? data.theme : null
    setSeason(valeur)
    ecrire(CLE_THEME, valeur ?? '')
  }, [data])

  useEffect(() => {
    const racine = document.documentElement
    if (season) racine.dataset.season = season
    else delete racine.dataset.season
  }, [season])

  // L'attribut est retiré au démontage : `<html>` survit au provider (il
  // appartient au document, pas à React), donc personne d'autre ne le
  // nettoierait.
  useEffect(() => () => {
    delete document.documentElement.dataset.season
  }, [])

  const setMotionOn = useCallback((valeur: boolean) => {
    setMotionOnState(valeur)
    ecrire(CLE_MOUVEMENT, valeur ? 'on' : 'off')
  }, [])

  const valeur = useMemo(
    () => ({ season, motionOn, setMotionOn }),
    [season, motionOn, setMotionOn],
  )

  return <SeasonContext.Provider value={valeur}>{children}</SeasonContext.Provider>
}
