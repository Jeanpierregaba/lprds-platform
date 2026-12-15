'use client'

import { useTranslations } from 'next-intl'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Check, Loader2, Sparkles } from 'lucide-react'
import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { Switch } from '@/components/ui/switch'
import { useSeason } from '@/components/theming/seasonal-provider'
import { themingApi } from '@/lib/api/theming.api'
import { SEASON_DECOR } from '@/lib/theming/seasons'
import { useUser } from '@/lib/stores/auth.store'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { cn } from '@/lib/utils/cn'
import { SEASONAL_THEMES, type SeasonalTheme } from '@/types/theming'

/**
 * Réglage du thème saisonnier, dans les paramètres des quatre espaces.
 *
 * ⚠️ **Deux réglages de portées différentes dans une seule carte**, et c'est
 * délibéré : le CHOIX du thème engage tout l'établissement (il se voit jusque
 * sur le site vitrine), l'ANIMATION n'engage que celui qui la coupe, sur
 * l'appareil où il la coupe. Les séparer en deux cartes ferait chercher la
 * seconde ; les mélanger sans le dire ferait croire à un admin qu'éteindre la
 * neige l'éteint pour tout le monde. Chaque bloc porte donc sa portée en
 * toutes lettres.
 *
 * ⚠️ Le choix du thème est **réservé à l'admin**, côté écran comme côté
 * serveur. Le montrer à tous aurait produit exactement le « bouton visible
 * qui échoue » que le projet s'interdit ailleurs — une éducatrice choisit
 * Pâques, reçoit un 403, et conclut que son compte est cassé. L'interrupteur
 * d'animation, lui, est pour tout le monde : c'est son écran.
 */
export function SeasonalThemeCard() {
  const t = useTranslations('theming')
  const user = useUser()
  const { season, motionOn, setMotionOn } = useSeason()
  const queryClient = useQueryClient()

  const estAdmin = user?.role === 'admin'

  const { mutate, isPending, variables } = useMutation({
    mutationFn: (theme: SeasonalTheme | null) => themingApi.update(theme),
    onSuccess: () => {
      // Le provider lit cette clé : l'invalider suffit à repeindre toute
      // l'application, sans rechargement et sans second état à tenir ici.
      queryClient.invalidateQueries({ queryKey: ['theming'] })
      toast.success(t('card.saved'))
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  const choix: Array<SeasonalTheme | null> = [null, ...SEASONAL_THEMES]

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Sparkles className="size-4 text-muted-foreground" aria-hidden />
          {t('card.title')}
        </CardTitle>
        <CardDescription>{t('card.hint')}</CardDescription>
      </CardHeader>

      <CardContent className="space-y-4">
        {estAdmin ? (
          <div
            role="radiogroup"
            aria-label={t('card.title')}
            className="grid gap-2 sm:grid-cols-2"
          >
            {choix.map((valeur) => {
              const actif = season === valeur
              const enCours = isPending && variables === valeur
              return (
                <button
                  key={valeur ?? 'aucun'}
                  type="button"
                  role="radio"
                  aria-checked={actif}
                  disabled={isPending}
                  onClick={() => mutate(valeur)}
                  className={cn(
                    'flex items-center justify-between gap-3 rounded-lg border p-3 text-left transition-colors',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    actif ? 'border-primary bg-primary/5' : 'border-border hover:bg-muted',
                    isPending && 'cursor-not-allowed opacity-60',
                  )}
                >
                  <span className="min-w-0">
                    <span className="block text-sm font-medium">
                      {valeur ? t(`themes.${valeur}`) : t('card.none')}
                    </span>
                    <span className="block text-xs text-muted-foreground">
                      {valeur ? t(`hints.${valeur}`) : t('card.noneHint')}
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2">
                    {valeur && (
                      <span className="flex items-center -space-x-1" aria-hidden>
                        {SEASON_DECOR[valeur].swatch.map((couleur) => (
                          <span
                            key={couleur}
                            className="size-4 rounded-full border border-background"
                            style={{ backgroundColor: couleur }}
                          />
                        ))}
                      </span>
                    )}
                    {enCours ? (
                      <Loader2 className="size-4 animate-spin text-muted-foreground" aria-hidden />
                    ) : (
                      actif && <Check className="size-4 text-primary" aria-hidden />
                    )}
                  </span>
                </button>
              )
            })}
          </div>
        ) : (
          // Un non-admin ne CHOISIT pas, mais il doit pouvoir constater ce qui
          // s'applique : sans cette ligne, l'interrupteur d'animation juste
          // en dessous n'aurait aucun contexte quand aucun thème n'est actif.
          <p className="text-sm text-muted-foreground">
            {season ? (
              <Badge variant="secondary">{t(`themes.${season}`)}</Badge>
            ) : (
              t('card.noneHint')
            )}
          </p>
        )}

        {estAdmin && <p className="text-xs text-muted-foreground">{t('card.scope')}</p>}

        <Separator />

        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-sm font-medium">{t('motion.title')}</p>
            <p className="text-xs text-muted-foreground">{t('motion.hint')}</p>
          </div>
          <Switch
            checked={motionOn}
            onCheckedChange={setMotionOn}
            aria-label={t('motion.label')}
            className="mt-1 shrink-0"
          />
        </div>
      </CardContent>
    </Card>
  )
}
