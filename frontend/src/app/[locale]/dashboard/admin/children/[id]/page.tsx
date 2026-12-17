'use client'

import { useTranslations } from 'next-intl'

import { useRef, useState } from 'react'
import { intlLocale } from '@/lib/utils/locale-format'
import { useParams, useSearchParams } from 'next/navigation'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, useFieldArray, Controller } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { toast } from 'sonner'
import { Download, FileUp, Loader2, Plus, Trash2, UserPlus } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Card, CardContent } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useDirectoryUnits } from '@/lib/hooks/use-directory'
import { childrenApi } from '@/lib/api/children.api'
import { useMyPermissions } from '@/lib/hooks/use-my-permissions'
import { useUser } from '@/lib/stores/auth.store'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { uploadEachInTurn } from '@/lib/api/upload-many'
import { downloadBlob } from '@/lib/utils/download'
import { BackLink, PageMotion } from '@/components/dashboard/shared/page'
import { listBackHref } from '@/lib/hooks/use-list-params'
import { CHILDREN_LIST_PATH } from '../../list-paths'
import { DetailSkeleton, StatusPill } from '@/components/dashboard/shared/cards'
import { ConfirmDialog } from '@/components/dashboard/shared/dialogs'
import type { Child, ChildDocument } from '@/types/children'
import {
  ACCEPT_DOCUMENT,
  isObviouslyRejectedDocument,
  isPdfOverLimit,
} from '@/lib/utils/uploads'
import { formatBytes } from '@/lib/utils/locale-format'
import { ChildPhotoEditor } from '@/components/children/child-photo-editor'
import { GuardianInviteDialog } from '@/components/dashboard/children/guardian-invite-dialog'
import { AttendanceHistory } from '@/components/dashboard/children/attendance-history'

type T = (key: string) => string

const makeInfoSchema = (t: T) => z.object({
  last_name: z.string().min(1, t('validation.lastName')).max(100),
  first_names: z.string().min(1, t('validation.firstNames')).max(200),
  birth_date: z.string().min(1, t('validation.birthDate')),
  birth_place: z.string().max(200).optional().or(z.literal('')),
  admission_date: z.string().min(1, t('validation.admissionDate')),
  residence_address: z.string().min(1, t('validation.address')).max(500),
  department_id: z.string(),
  section_id: z.string(),
})
type InfoForm = z.infer<ReturnType<typeof makeInfoSchema>>

const behaviorSchema = z.object({
  behavioral_notes: z.string().max(2000).optional().or(z.literal('')),
  preferences: z.string().max(2000).optional().or(z.literal('')),
})
type BehaviorForm = z.infer<typeof behaviorSchema>

const medicalSchema = z.object({
  medical_notes: z.string().max(2000).optional().or(z.literal('')),
  dietary_restrictions: z.string().max(2000).optional().or(z.literal('')),
  medications: z.string().max(2000).optional().or(z.literal('')),
  doctor_name: z.string().max(150).optional().or(z.literal('')),
  doctor_phone: z.string().max(20).optional().or(z.literal('')),
})
type MedicalForm = z.infer<typeof medicalSchema>

const makeGuardianSchema = (t: T) => z.object({
  last_name: z.string().min(1, t('validation.lastName')).max(100),
  first_names: z.string().min(1, t('validation.firstNames')).max(200),
  phone: z.string().min(1, t('validation.phone')).max(20),
  email: z.string().email(t('validation.email')).optional().or(z.literal('')),
})
const makeAuthorizedPersonSchema = (t: T) => z.object({
  last_name: z.string().min(1, t('validation.lastName')).max(100),
  first_names: z.string().min(1, t('validation.firstNames')).max(200),
  phone: z.string().min(1, t('validation.phone')).max(20),
})
const makeContactsSchema = (t: T) => z.object({
  guardians: z.array(makeGuardianSchema(t)).min(1, t('validation.guardianRequired')),
  authorized_persons: z.array(makeAuthorizedPersonSchema(t)),
})
type ContactsForm = z.infer<ReturnType<typeof makeContactsSchema>>

export default function ChildDetailPage() {
  const t = useTranslations('children')
  const { id } = useParams<{ id: string }>()
  /* Le « retour » rejoue les filtres de la liste d'où l'on vient — sans
     quoi on retombe sur une liste remise à zéro. `from` vient de la barre
     d'adresse : `listBackHref` ne l'honore que s'il désigne bien la liste. */
  const backHref = listBackHref(CHILDREN_LIST_PATH, useSearchParams().get('from'))
  const queryClient = useQueryClient()
  const user = useUser()
  const { permissions } = useMyPermissions()
  const canWrite = user?.role === 'admin' || permissions.has('children:write')
  const canArchive = user?.role === 'admin' || permissions.has('children:archive')
  // ⚠️ L'onglet Historique lit des données de PRÉSENCE, gardées par
  // `attendance:read` côté serveur — pas par `children:read`, qui ouvre cette
  // fiche. Sans la permission, l'onglet n'est pas AFFICHÉ : le proposer pour
  // qu'il réponde 403 est le défaut déjà corrigé sur la carte des médias d'un
  // rapport et sur les paramètres de la bibliothèque.
  const canReadAttendance = user?.role === 'admin' || permissions.has('attendance:read')

  const { data: child, isLoading } = useQuery({
    queryKey: ['child', id],
    queryFn: () => childrenApi.get(id).then((r) => r.data),
  })

  const [confirmArchive, setConfirmArchive] = useState(false)

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['child', id] })

  const toggleActiveMutation = useMutation({
    mutationFn: () => childrenApi.setStatus(id, !child?.is_active),
    onSuccess: () => {
      toast.success(child?.is_active ? t('status.deactivated') : t('status.reactivated'))
      invalidate()
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  if (isLoading) {
    return <DetailSkeleton />
  }

  if (!child) {
    return <p className="text-muted-foreground">{t('detail.notFound')}</p>
  }

  return (
    <PageMotion className="max-w-3xl space-y-4">
      <BackLink href={backHref} label={t('form.back')} />

      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <ChildPhotoEditor
            childId={child.id}
            firstNames={child.first_names}
            lastName={child.last_name}
            hasPhoto={child.has_photo}
            /* Le backend tranche vraiment (l'éducatrice du groupe y a droit
               sans `children:write`) ; ici on évite seulement l'impasse d'un
               bouton voué à un 403 pour un staff sans lien avec l'enfant. */
            canEdit={canWrite}
            onChanged={invalidate}
            size="lg"
          />
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold">{child.first_names} {child.last_name}</h1>
              <StatusPill active={child.is_active} />
            </div>
            <p className="font-mono text-sm text-white">{child.matricule}</p>
          </div>
        </div>

        {canArchive && (
        <>
          <Button variant={child.is_active ? 'destructive' : 'outline'} onClick={() => setConfirmArchive(true)}>
            {child.is_active ? t('status.deactivate') : t('status.reactivate')}
          </Button>
          <ConfirmDialog
            open={confirmArchive}
            onOpenChange={setConfirmArchive}
            title={child.is_active ? t('status.confirmTitle') : t('detail.reactivateTitle')}
            description={
              child.is_active
                ? t('detail.deactivateBody')
                : t('detail.reactivateBody')
            }
            confirmLabel={t('detail.confirm')}
            onConfirm={() => {
              setConfirmArchive(false)
              toggleActiveMutation.mutate()
            }}
          />
        </>
        )}
      </div>

      <Tabs defaultValue="infos">
        <TabsList>
          <TabsTrigger value="infos">{t('detail.tabs.infos')}</TabsTrigger>
          <TabsTrigger value="behavior">{t('detail.tabs.behavior')}</TabsTrigger>
          <TabsTrigger value="medical">{t('detail.tabs.medical')}</TabsTrigger>
          <TabsTrigger value="contacts">{t('detail.tabs.contacts', { count: child.guardians.length })}</TabsTrigger>
          <TabsTrigger value="documents">{t('detail.tabs.documents', { count: child.documents.length })}</TabsTrigger>
          {canReadAttendance && (
            <TabsTrigger value="history">{t('detail.tabs.history')}</TabsTrigger>
          )}
        </TabsList>

        <TabsContent value="infos">
          <InfoTab childId={id} child={child} onSaved={invalidate} canWrite={canWrite} />
        </TabsContent>
        <TabsContent value="behavior">
          <BehaviorTab childId={id} child={child} onSaved={invalidate} canWrite={canWrite} />
        </TabsContent>
        <TabsContent value="medical">
          <MedicalTab childId={id} child={child} onSaved={invalidate} canWrite={canWrite} />
        </TabsContent>
        <TabsContent value="contacts">
          <ContactsTab childId={id} child={child} onSaved={invalidate} canWrite={canWrite} />
        </TabsContent>
        <TabsContent value="documents">
          <DocumentsTab childId={id} child={child} onSaved={invalidate} canWrite={canWrite} />
        </TabsContent>
        {canReadAttendance && (
          <TabsContent value="history">
            <AttendanceHistory child={child} />
          </TabsContent>
        )}
      </Tabs>
    </PageMotion>
  )
}

type TabProps = { childId: string; child: Child; onSaved: () => void; canWrite: boolean }

function InfoTab({ childId, child, onSaved, canWrite }: TabProps) {
  const t = useTranslations('children')
  // ⚠️ Sélecteurs de périmètre : l'ANNUAIRE. `/departments` et `/sections`
  // exigent `organization:read` — un staff porteur de `children:read` seul
  // voyait des filtres vides, sans rien qui l'explique.
  const { departments, sectionsOf } = useDirectoryUnits()

  const { register, handleSubmit, control, watch, formState: { errors, isSubmitting } } = useForm<InfoForm>({
    resolver: zodResolver(makeInfoSchema(t)),
    defaultValues: {
      last_name: child.last_name,
      first_names: child.first_names,
      birth_date: child.birth_date,
      birth_place: child.birth_place ?? '',
      admission_date: child.admission_date,
      residence_address: child.residence_address,
      department_id: child.department?.id ?? '',
      section_id: child.section?.id ?? '',
    },
  })

  const departmentId = watch('department_id')

  const sections = sectionsOf(departmentId)

  const onSubmit = async (values: InfoForm) => {
    try {
      await childrenApi.update(childId, {
        last_name: values.last_name,
        first_names: values.first_names,
        birth_date: values.birth_date,
        // Vidé à l'écran = EFFACÉ en base : `null`, jamais une chaîne vide,
        // qu'on ne saurait plus distinguer d'un lieu réellement saisi.
        birth_place: values.birth_place || null,
        admission_date: values.admission_date,
        residence_address: values.residence_address,
        department_id: values.department_id || null,
        section_id: values.section_id || null,
      })
      toast.success(t('detail.updated'))
      onSaved()
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <Card>
      <CardContent className="pt-6">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="last_name">{t('fields.lastName')}</Label>
              <Input id="last_name" {...register('last_name')} aria-invalid={!!errors.last_name} />
              {errors.last_name && <p className="text-sm text-destructive">{errors.last_name.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="first_names">{t('fields.firstNames')}</Label>
              <Input id="first_names" {...register('first_names')} aria-invalid={!!errors.first_names} />
              {errors.first_names && <p className="text-sm text-destructive">{errors.first_names.message}</p>}
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="birth_date">{t('fields.birthDate')}</Label>
              <Input id="birth_date" type="date" {...register('birth_date')} aria-invalid={!!errors.birth_date} />
              {errors.birth_date && <p className="text-sm text-destructive">{errors.birth_date.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="admission_date">{t('fields.admissionDate')}</Label>
              <Input id="admission_date" type="date" {...register('admission_date')} aria-invalid={!!errors.admission_date} />
              {errors.admission_date && <p className="text-sm text-destructive">{errors.admission_date.message}</p>}
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="birth_place">{t('fields.birthPlace')}</Label>
            <Input id="birth_place" {...register('birth_place')} aria-invalid={!!errors.birth_place} />
            {errors.birth_place && <p className="text-sm text-destructive">{errors.birth_place.message}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="residence_address">{t('fields.address')}</Label>
            <Input id="residence_address" {...register('residence_address')} aria-invalid={!!errors.residence_address} />
            {errors.residence_address && <p className="text-sm text-destructive">{errors.residence_address.message}</p>}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="department_id">{t('detail.department')}</Label>
              <Controller
                control={control}
                name="department_id"
                render={({ field }) => (
                  <Select
                    items={Object.fromEntries((departments ?? []).map((d) => [d.id, d.name]))}
                    value={field.value}
                    onValueChange={field.onChange}
                  >
                    <SelectTrigger id="department_id" className="w-full">
                      <SelectValue placeholder={t('fields.noneM')} />
                    </SelectTrigger>
                    <SelectContent>
                      {departments?.map((d) => (
                        <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="section_id">{t('detail.section')}</Label>
              <Controller
                control={control}
                name="section_id"
                render={({ field }) => (
                  <Select
                    items={Object.fromEntries((sections ?? []).map((s) => [s.id, s.name]))}
                    value={field.value}
                    onValueChange={field.onChange}
                  >
                    <SelectTrigger id="section_id" className="w-full">
                      <SelectValue placeholder={t('fields.noneF')} />
                    </SelectTrigger>
                    <SelectContent>
                      {sections?.map((s) => (
                        <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </div>
          </div>
          <div className="flex justify-end">
            {canWrite && (
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <><Loader2 className="mr-2 size-4 animate-spin" /> {t('detail.saving')}</> : t('detail.save')}
            </Button>
          )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function BehaviorTab({ childId, child, onSaved, canWrite }: TabProps) {
  const t = useTranslations('children')
  const { register, handleSubmit, formState: { isSubmitting } } = useForm<BehaviorForm>({
    resolver: zodResolver(behaviorSchema),
    defaultValues: {
      behavioral_notes: child.behavioral_notes ?? '',
      preferences: child.preferences ?? '',
    },
  })

  const onSubmit = async (values: BehaviorForm) => {
    try {
      await childrenApi.update(childId, {
        behavioral_notes: values.behavioral_notes || null,
        preferences: values.preferences || null,
      })
      toast.success(t('detail.updated'))
      onSaved()
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <Card>
      <CardContent className="pt-6">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-2">
            <Label htmlFor="behavioral_notes">{t('detail.behavioralNotes')}</Label>
            <Textarea id="behavioral_notes" rows={4} {...register('behavioral_notes')} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="preferences">{t('detail.preferences')}</Label>
            <Textarea id="preferences" rows={4} {...register('preferences')} />
          </div>
          <div className="flex justify-end">
            {canWrite && (
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <><Loader2 className="mr-2 size-4 animate-spin" /> {t('detail.saving')}</> : t('detail.save')}
            </Button>
          )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function MedicalTab({ childId, child, onSaved, canWrite }: TabProps) {
  const t = useTranslations('children')
  const { register, handleSubmit, formState: { isSubmitting } } = useForm<MedicalForm>({
    resolver: zodResolver(medicalSchema),
    defaultValues: {
      medical_notes: child.medical_notes ?? '',
      dietary_restrictions: child.dietary_restrictions ?? '',
      medications: child.medications ?? '',
      doctor_name: child.doctor_name ?? '',
      doctor_phone: child.doctor_phone ?? '',
    },
  })

  const onSubmit = async (values: MedicalForm) => {
    try {
      await childrenApi.update(childId, {
        medical_notes: values.medical_notes || null,
        dietary_restrictions: values.dietary_restrictions || null,
        medications: values.medications || null,
        doctor_name: values.doctor_name || null,
        doctor_phone: values.doctor_phone || null,
      })
      toast.success(t('detail.updated'))
      onSaved()
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <Card>
      <CardContent className="pt-6">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-2">
            <Label htmlFor="medical_notes">{t('fields.medicalNotes')}</Label>
            <Textarea id="medical_notes" rows={3} {...register('medical_notes')} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="dietary_restrictions">{t('fields.dietaryRestrictions')}</Label>
            <Textarea id="dietary_restrictions" rows={3} {...register('dietary_restrictions')} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="medications">{t('fields.medications')}</Label>
            <Textarea id="medications" rows={3} {...register('medications')} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="doctor_name">{t('fields.doctorName')}</Label>
              <Input id="doctor_name" {...register('doctor_name')} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="doctor_phone">{t('fields.doctorPhone')}</Label>
              <Input id="doctor_phone" {...register('doctor_phone')} />
            </div>
          </div>
          <div className="flex justify-end">
            {canWrite && (
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <><Loader2 className="mr-2 size-4 animate-spin" /> {t('detail.saving')}</> : t('detail.save')}
            </Button>
          )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function ContactsTab({ childId, child, onSaved, canWrite }: TabProps) {
  const t = useTranslations('children')
  const user = useUser()
  const { permissions } = useMyPermissions()
  /** ⚠️ `parents:write`, et PAS `children:write` : le geste ouvre un compte de
   *  connexion, c'est la permission des comptes parents qui en décide — comme
   *  côté serveur. Réutiliser `canWrite` ici afficherait le bouton à un
   *  porteur de `children:write` seul, pour un 403 au clic : le défaut
   *  « bouton visible qui échoue » que le projet s'interdit ailleurs. */
  const canInvite = user?.role === 'admin' || permissions.has('parents:write')
  /** Le tuteur dont on est en train d'ouvrir le compte. Jamais un simple
   *  booléen : le dialogue a besoin de SAVOIR lequel (email, nom affichés). */
  const [invite, setInvite] = useState<Child['guardians'][number] | null>(null)
  const { register, handleSubmit, control, formState: { errors, isSubmitting } } = useForm<ContactsForm>({
    resolver: zodResolver(makeContactsSchema(t)),
    defaultValues: {
      guardians: child.guardians.map((g) => ({ ...g, email: g.email ?? '' })),
      authorized_persons: child.authorized_persons,
    },
  })

  const guardianFields = useFieldArray({ control, name: 'guardians' })
  const authorizedFields = useFieldArray({ control, name: 'authorized_persons' })

  const onSubmit = async (values: ContactsForm) => {
    try {
      await childrenApi.update(childId, {
        guardians: values.guardians.map((g) => ({ ...g, email: g.email || undefined })),
        authorized_persons: values.authorized_persons,
      })
      toast.success(t('detail.contactsUpdated'))
      onSaved()
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <Card>
      <CardContent className="space-y-6 pt-6">
        {invite && (
          <GuardianInviteDialog
            guardian={invite}
            open
            onOpenChange={(ouvert) => { if (!ouvert) setInvite(null) }}
            onInvited={onSaved}
          />
        )}
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">{t('form.guardiansHeading')}</h3>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => guardianFields.append({ last_name: '', first_names: '', phone: '', email: '' })}
              >
                <Plus className="mr-1.5 size-4" />
                {t('form.addGuardian')}
              </Button>
            </div>
            {errors.guardians?.message && (
              <p className="text-sm text-destructive">{errors.guardians.message}</p>
            )}
            <div className="space-y-4">
              {guardianFields.fields.map((field, index) => {
                /** La ligne telle qu'elle est ENREGISTRÉE, ou `undefined` pour
                 *  une ligne qu'on vient d'ajouter — elle n'a pas encore
                 *  d'identifiant, donc rien à inviter. */
                const persiste = child.guardians[index]
                return (
                <div key={field.id} className="space-y-3 rounded-md border border-border p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-medium text-muted-foreground">{t('form.guardianIndex', { index: index + 1 })}</p>
                    <div className="flex items-center gap-1">
                      {/* ⚠️ Seulement pour un tuteur DÉJÀ enregistré : une
                          ligne qu'on vient d'ajouter n'a pas encore
                          d'identifiant, donc rien à inviter. Et le drapeau
                          `has_account` vient du serveur : sans lui, on
                          proposerait d'ouvrir un second compte au même
                          tuteur. */}
                      {persiste && (
                        persiste.has_account ? (
                          <span className="rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
                            {t('invite.hasAccount')}
                          </span>
                        ) : !canInvite ? null : !persiste.email ? (
                          // ⚠️ Un compte s'identifie par son email : sans lui,
                          // le serveur refuse (422). Proposer le bouton quand
                          // même serait le défaut « bouton visible qui
                          // échoue » que le projet s'interdit ailleurs — et
                          // masquer sans rien dire laisserait l'admin se
                          // demander pourquoi ce tuteur-là n'a pas l'option.
                          // On nomme donc le champ à remplir.
                          <span className="text-xs text-muted-foreground">
                            {t('invite.needsEmail')}
                          </span>
                        ) : (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setInvite(persiste)}
                          >
                            <UserPlus className="mr-1.5 size-4" />
                            {t('invite.open')}
                          </Button>
                        )
                      )}
                    {guardianFields.fields.length > 1 && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        onClick={() => guardianFields.remove(index)}
                        aria-label={t('form.removeGuardian', { n: index + 1 })}
                      >
                        <Trash2 className="size-4 text-destructive" />
                      </Button>
                    )}
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor={`guardians.${index}.last_name`}>{t('fields.lastName')}</Label>
                      <Input id={`guardians.${index}.last_name`} {...register(`guardians.${index}.last_name`)} />
                      {errors.guardians?.[index]?.last_name && (
                        <p className="text-sm text-destructive">{errors.guardians[index]?.last_name?.message}</p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor={`guardians.${index}.first_names`}>{t('fields.firstNames')}</Label>
                      <Input id={`guardians.${index}.first_names`} {...register(`guardians.${index}.first_names`)} />
                      {errors.guardians?.[index]?.first_names && (
                        <p className="text-sm text-destructive">{errors.guardians[index]?.first_names?.message}</p>
                      )}
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor={`guardians.${index}.phone`}>{t('fields.phone')}</Label>
                      <Input id={`guardians.${index}.phone`} {...register(`guardians.${index}.phone`)} />
                      {errors.guardians?.[index]?.phone && (
                        <p className="text-sm text-destructive">{errors.guardians[index]?.phone?.message}</p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor={`guardians.${index}.email`}>{t('fields.email')}</Label>
                      <Input id={`guardians.${index}.email`} type="email" {...register(`guardians.${index}.email`)} />
                      {errors.guardians?.[index]?.email && (
                        <p className="text-sm text-destructive">{errors.guardians[index]?.email?.message}</p>
                      )}
                    </div>
                  </div>
                </div>
                )
              })}
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">{t('detail.authorizedHeading')}</h3>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => authorizedFields.append({ last_name: '', first_names: '', phone: '' })}
              >
                <Plus className="mr-1.5 size-4" />
                {t('form.add')}
              </Button>
            </div>
            <div className="space-y-4">
              {authorizedFields.fields.map((field, index) => (
                <div key={field.id} className="space-y-3 rounded-md border border-border p-3">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-medium text-muted-foreground">{t('form.authorizedIndex', { index: index + 1 })}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      onClick={() => authorizedFields.remove(index)}
                      aria-label={t('form.removePerson', { n: index + 1 })}
                    >
                      <Trash2 className="size-4 text-destructive" />
                    </Button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <Label htmlFor={`authorized_persons.${index}.last_name`}>{t('fields.lastName')}</Label>
                      <Input id={`authorized_persons.${index}.last_name`} {...register(`authorized_persons.${index}.last_name`)} />
                      {errors.authorized_persons?.[index]?.last_name && (
                        <p className="text-sm text-destructive">{errors.authorized_persons[index]?.last_name?.message}</p>
                      )}
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor={`authorized_persons.${index}.first_names`}>{t('fields.firstNames')}</Label>
                      <Input id={`authorized_persons.${index}.first_names`} {...register(`authorized_persons.${index}.first_names`)} />
                      {errors.authorized_persons?.[index]?.first_names && (
                        <p className="text-sm text-destructive">{errors.authorized_persons[index]?.first_names?.message}</p>
                      )}
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor={`authorized_persons.${index}.phone`}>{t('fields.phone')}</Label>
                    <Input id={`authorized_persons.${index}.phone`} {...register(`authorized_persons.${index}.phone`)} />
                    {errors.authorized_persons?.[index]?.phone && (
                      <p className="text-sm text-destructive">{errors.authorized_persons[index]?.phone?.message}</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end">
            {canWrite && (
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? <><Loader2 className="mr-2 size-4 animate-spin" /> {t('detail.saving')}</> : t('detail.save')}
            </Button>
          )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

const DOCUMENT_MAX_MB = 10

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString(intlLocale())
}

function DocumentsTab({ childId, child, onSaved, canWrite }: TabProps) {
  const t = useTranslations('children')
  const tCommon = useTranslations('common')
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [docToDelete, setDocToDelete] = useState<ChildDocument | null>(null)

  // Un dossier d'inscription arrive en LOT — pièce d'identité, justificatif,
  // carnet de santé — pas une pièce par passage. L'étape 3 de la création
  // l'acceptait déjà ; cette carte, qui complète le même dossier, non.
  const uploadMutation = useMutation({
    mutationFn: (files: File[]) =>
      uploadEachInTurn(files, (file) => childrenApi.uploadDocument(childId, file)),
    onSuccess: ({ sent, failed, firstError }, files) => {
      if (sent > 0) {
        toast.success(sent === 1 ? t('detail.docAdded') : tCommon('uploads.added', { count: sent }))
      }
      if (failed > 0) {
        toast.error(`${tCommon('uploads.partial', { failed, total: files.length })} ${getApiErrorMessage(firstError)}`)
      }
      onSaved()
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  const removeMutation = useMutation({
    mutationFn: (documentId: string) => childrenApi.removeDocument(childId, documentId),
    onSuccess: () => {
      toast.success(t('detail.docDeleted'))
      onSaved()
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  const onFileSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const chosen = Array.from(e.target.files ?? [])
    e.target.value = ''
    if (chosen.length === 0) return
    // Seul le PDF est arrêté sur la taille : une image trop lourde sera allégée
    // par le serveur, la refuser ici serait un faux refus.
    const tooBig = chosen.filter((f) => isPdfOverLimit(f, DOCUMENT_MAX_MB))
    const wrongType = chosen.filter((f) => !isPdfOverLimit(f, DOCUMENT_MAX_MB) && isObviouslyRejectedDocument(f))
    // Les fichiers écartés le sont un par un : un intrus dans la sélection ne
    // doit pas faire reprendre tous les autres à la main.
    if (tooBig.length > 0) toast.error(t('detail.fileTooBig', { max: DOCUMENT_MAX_MB }))
    if (wrongType.length > 0) toast.error(t('detail.badFileType'))
    const keep = chosen.filter((f) => !tooBig.includes(f) && !wrongType.includes(f))
    if (keep.length > 0) uploadMutation.mutate(keep)
  }

  const onDownload = async (doc: ChildDocument) => {
    try {
      const res = await childrenApi.downloadDocument(childId, doc.id)
      downloadBlob(res.data, doc.filename)
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }

  return (
    <Card>
      <CardContent className="space-y-4 pt-6">
        {canWrite && (
        <div className="rounded-md border border-dashed border-border p-6 text-center">
          <FileUp className="mx-auto mb-2 size-6 text-muted-foreground" />
          <Label htmlFor="document" className="cursor-pointer text-sm font-medium text-primary">
            {t('detail.addDocument')}
          </Label>
          {/* `multiple` : voir `onFileSelected` — un dossier arrive en lot. */}
          <input
            ref={fileInputRef}
            id="document"
            type="file"
            multiple
            accept={ACCEPT_DOCUMENT}
            className="hidden"
            onChange={onFileSelected}
          />
          <p className="mt-1 text-xs text-muted-foreground">
            {t('detail.documentHint', { max: DOCUMENT_MAX_MB })}
          </p>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="mt-2"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadMutation.isPending}
          >
            {uploadMutation.isPending ? <Loader2 className="mr-1.5 size-4 animate-spin" /> : <FileUp className="mr-1.5 size-4" />}
            {t('detail.chooseFile')}
          </Button>
        </div>
        )}

        {child.documents.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t('detail.noDocument')}</p>
        ) : (
          <ul className="space-y-2">
            {child.documents.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-2 rounded-md border border-border px-3 py-2 text-sm">
                <div className="min-w-0">
                  <p className="truncate font-medium">{doc.filename}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatBytes(doc.size_bytes)} · {formatDate(doc.created_at)}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  <Button type="button" variant="outline" size="sm" onClick={() => onDownload(doc)}>
                    <Download className="mr-1.5 size-3.5" />
                    {t('detail.download')}
                  </Button>
                  {canWrite && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    aria-label={t('detail.deleteDoc', { name: doc.filename })}
                    onClick={() => setDocToDelete(doc)}
                  >
                    <Trash2 className="size-4 text-destructive" />
                  </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}

        <ConfirmDialog
          open={!!docToDelete}
          onOpenChange={(open) => !open && setDocToDelete(null)}
          title={t('detail.deleteDocTitle')}
          description={t('detail.deleteDocBody', { name: docToDelete?.filename ?? '' })}
          confirmLabel={t('detail.delete')}
          destructive
          onConfirm={() => {
            if (docToDelete) removeMutation.mutate(docToDelete.id)
            setDocToDelete(null)
          }}
        />
      </CardContent>
    </Card>
  )
}
