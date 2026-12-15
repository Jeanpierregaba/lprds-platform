'use client'

import { useEffect, useState } from 'react'
import { useTranslations } from 'next-intl'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import { Eye, EyeOff, Loader2 } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { CredentialsDialog } from '@/components/dashboard/shared/credentials-dialog'
import { parentsApi } from '@/lib/api/parents.api'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { passwordField } from '@/lib/validation/password'

type T = (key: string) => string

const makeSchema = (t: T, tAuth: T) => z.object({
  nickname: z.string().min(1, t('validation.nickname')).max(100),
  password: passwordField(tAuth),
})
type Form = z.infer<ReturnType<typeof makeSchema>>

/**
 * Ouvrir un compte parent à un tuteur DÉJÀ saisi sur une fiche enfant.
 *
 * Demandé par l'établissement : les parents sont saisis à l'inscription, en
 * fiches de contact. Leur ouvrir un compte obligeait ensuite à rouvrir l'écran
 * des parents et à retaper les mêmes informations — donc à risquer de ne pas
 * écrire deux fois la même chose, et en pratique à ne jamais le faire.
 *
 * ⚠️ **Seuls le surnom et le mot de passe sont demandés.** Tout le reste vient
 * de la fiche : la redemander ici en ferait une seconde source de vérité pour
 * l'état civil d'une même personne. Le surnom, lui, est le nom AFFICHÉ partout
 * sur la plateforme et n'existe sur aucune fiche de tuteur.
 *
 * ⚠️ **Le dialogue des accès ne s'ouvre que si un compte a été CRÉÉ.** Quand
 * l'email est déjà celui d'un compte — le second enfant d'une famille, cas le
 * plus courant d'une crèche — le serveur rattache l'enfant au compte existant
 * sans rien envoyer : le mot de passe saisi ne vaut alors rien, et proposer de
 * le transmettre donnerait des accès qui ne marchent pas.
 */
export function GuardianInviteDialog({
  guardian, open, onOpenChange, onInvited,
}: {
  guardian: { id: string; first_names: string; last_name: string; email: string | null }
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Appelé après une invitation réussie — l'appelant recharge la fiche pour
   *  que le tuteur porte désormais « compte ouvert » (`has_account`). */
  onInvited: () => void
}) {
  const t = useTranslations('children')
  const tAuth = useTranslations('auth')
  const [showPassword, setShowPassword] = useState(false)
  /** Accès à transmettre. Le mot de passe vient du FORMULAIRE, jamais d'une
   *  réponse d'API : l'admin vient de le saisir, donc la règle « aucun mot de
   *  passe dans une réponse HTTP » reste entière. */
  const [acces, setAcces] = useState<{ name: string; email: string; password: string } | null>(null)

  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } =
    useForm<Form>({ resolver: zodResolver(makeSchema(t, tAuth)) })

  // Le formulaire repart vierge à chaque ouverture : un mot de passe resté
  // dans le champ serait réutilisé pour le tuteur suivant sans qu'on le voie.
  useEffect(() => {
    if (open) { reset({ nickname: '', password: '' }); setShowPassword(false) }
  }, [open, reset])

  const onSubmit = async (values: Form) => {
    try {
      const { data } = await parentsApi.inviteGuardian({
        guardian_id: guardian.id,
        nickname: values.nickname,
        password: values.password,
      })
      if (data.created) {
        toast.success(t('invite.created'))
        // ⚠️ Le surnom est le nom affiché : le message d'accès est le seul
        // texte de la plateforme ADRESSÉ au destinataire, et « Bonjour Anaïs »
        // à quelqu'un que tout l'établissement appelle « Papa Anaïs » sonne
        // comme un message qui ne lui est pas destiné.
        //
        // ⚠️ On ne referme PAS ici, et `onInvited` attend : l'appelant retire
        // ce dialogue dès qu'on lui dit « fermé », donc le message d'accès
        // serait démonté avant d'avoir été lu — et ce mot de passe ne se
        // réaffiche jamais (rien n'est persisté, le serveur n'en rend aucun).
        // Le formulaire s'efface, le composant reste.
        setAcces({
          name: values.nickname,
          email: data.parent.email,
          password: values.password,
        })
      } else {
        toast.success(t('invite.attached'))
        onOpenChange(false)
        onInvited()
      }
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <>
      {acces && (
        <CredentialsDialog
          open
          onOpenChange={(ouvert) => {
            if (ouvert) return
            setAcces(null)
            onOpenChange(false)
            // Le rechargement de la fiche vient en DERNIER : il fait
            // réapparaître le tuteur avec « compte ouvert », et rien ne doit
            // bouger sous les yeux de qui lit encore le mot de passe.
            onInvited()
          }}
          {...acces}
        />
      )}

      {/* `!acces` : le formulaire s'efface pendant qu'on lit les accès, sans
          que le composant soit démonté pour autant. */}
      <Dialog open={open && !acces} onOpenChange={onOpenChange}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t('invite.title')}</DialogTitle>
            <DialogDescription>
              {t('invite.description', {
                name: `${guardian.first_names} ${guardian.last_name}`,
                email: guardian.email ?? '',
              })}
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-2">
              <Label htmlFor="invite_nickname">{t('invite.nickname')}</Label>
              <Input
                id="invite_nickname"
                placeholder={t('invite.nicknamePlaceholder')}
                {...register('nickname')}
                aria-invalid={!!errors.nickname}
              />
              {errors.nickname && <p className="text-sm text-destructive">{errors.nickname.message}</p>}
              <p className="text-xs text-muted-foreground">{t('invite.nicknameHint')}</p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="invite_password">{t('invite.password')}</Label>
              <div className="relative">
                <Input
                  id="invite_password"
                  type={showPassword ? 'text' : 'password'}
                  {...register('password')}
                  aria-invalid={!!errors.password}
                  className="pr-10"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? t('invite.hidePassword') : t('invite.showPassword')}
                  className="absolute right-1 top-1/2 -translate-y-1/2"
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </Button>
              </div>
              {errors.password && <p className="text-sm text-destructive">{errors.password.message}</p>}
              <p className="text-xs text-muted-foreground">{t('invite.passwordHint')}</p>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
                {t('invite.cancel')}
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting
                  ? <><Loader2 className="mr-2 size-4 animate-spin" /> {t('invite.submitting')}</>
                  : t('invite.submit')}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  )
}
