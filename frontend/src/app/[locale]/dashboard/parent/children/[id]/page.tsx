'use client'

import { use } from 'react'
import { useFormatter, useTranslations } from 'next-intl'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { CalendarClock, Download, FileText, LogIn, LogOut } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ChildAvatar } from '@/components/children/child-avatar'
import { StatusBadge } from '@/components/attendance/status-badge'
import { AttendanceHistory } from '@/components/dashboard/children/attendance-history'
import { BackLink, PageMotion } from '@/components/dashboard/shared/page'
import { attendanceApi } from '@/lib/api/attendance.api'
import { parentsApi } from '@/lib/api/parents.api'
import { formatTimeIn, todayLocalIso } from '@/lib/utils/dates'
import { downloadBlob } from '@/lib/utils/download'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { intlLocale } from '@/lib/utils/locale-format'
import type { Child } from '@/types/children'

/**
 * La fiche d'un enfant, vue par son parent — LECTURE SEULE.
 *
 * ⚠️ Aucun formulaire, et pas non plus des champs désactivés : une fiche
 * enfant est une donnée de l'établissement, écrite à l'inscription et tenue
 * par lui. Un parent qui constate un écart le signale par la messagerie, qui
 * existe déjà et laisse une trace de qui a demandé quoi — là où un chemin
 * d'écriture ouvert sur du médical n'en laisserait aucune. Le serveur n'offre
 * d'ailleurs aucun `PATCH` en face de cette route.
 *
 * ⚠️ Le parent voit TOUT, observations internes comprises : décision
 * explicite, verrouillée côté serveur par
 * `test_parent_child_portal.py::test_le_parent_voit_la_fiche_entiere_de_son_enfant`.
 *
 * ⚠️ Les sous-composants vivent au niveau du MODULE, jamais dans le corps de
 * la page : une fonction définie à l'intérieur change d'identité à chaque
 * rendu, donc React démonte et remonte tout son sous-arbre — `TodayCard`
 * perdrait son état de requête et relancerait son appel au moindre rendu du
 * parent. Rien ne le signalerait : l'écran s'afficherait correctement.
 */
export default function ParentChildPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)
  const t = useTranslations('children')
  const tp = useTranslations('children.parentPortal')

  const { data: child, isLoading, isError, error } = useQuery({
    queryKey: ['parent', 'my-child', id],
    queryFn: () => parentsApi.getMyChild(id).then((r) => r.data),
  })

  if (isLoading) {
    return (
      <PageMotion>
        <Skeleton className="h-28 rounded-2xl" />
        <Skeleton className="h-64 rounded-2xl" />
      </PageMotion>
    )
  }

  // Un enfant qui n'est pas le sien renvoie 404 : on affiche « introuvable »
  // plutôt qu'« interdit », exactement ce que le serveur dit.
  if (isError || !child) {
    return (
      <PageMotion>
        <BackLink href="/dashboard/parent/children" label={tp('back')} />
        <p className="text-sm text-destructive">
          {isError ? getApiErrorMessage(error) : t('detail.notFound')}
        </p>
      </PageMotion>
    )
  }

  const date = (iso: string | null) =>
    iso ? new Date(iso).toLocaleDateString(intlLocale(), {
      day: 'numeric', month: 'long', year: 'numeric',
    }) : '—'

  return (
    <PageMotion>
      <BackLink href="/dashboard/parent/children" label={tp('back')} />

      {/* ⚠️ L'en-tête n'est PAS dans une carte, et ce n'est pas un choix
          d'esthétique : `.dashboard-view h1` est blanc (globals.css), parce
          que le titre d'une page est posé SUR l'image hero. Dans une carte
          crème, le nom de l'enfant devenait blanc sur crème — un rapport de
          contraste de 1,06, donc illisible. Vu à l'écran ; ni le type-check,
          ni le lint, ni le build ne voient une couleur. C'est le montage de
          la fiche de l'établissement, à l'identique. */}
      <div className="flex flex-wrap items-center gap-4">
        <ChildAvatar
          childId={child.id}
          firstNames={child.first_names}
          lastName={child.last_name}
          hasPhoto={child.has_photo}
          size="lg"
          className="size-16 rounded-2xl shadow-sm"
        />
        <div className="min-w-0">
          <h1 className="text-2xl font-bold">
            {child.first_names} {child.last_name}
          </h1>
          <p className="font-mono text-sm text-white/85">{child.matricule}</p>
        </div>
        <div className="ms-auto flex flex-wrap gap-2">
          {child.section && (
            <Badge variant="outline" className="border-white/40 text-white">
              {child.section.name}
            </Badge>
          )}
          {!child.is_active && (
            <Badge variant="outline" className="border-white/40 text-white">
              {tp('inactive')}
            </Badge>
          )}
        </div>
      </div>

      <Tabs defaultValue="infos">
        {/* ⚠️ `min-w-0` + défilement horizontal : six pastilles insécables ne
            tiennent pas sur 375 px, et sans cela c'est la PAGE qui déborde —
            le piège déjà vécu sur le registre d'une diffusion. */}
        <TabsList className="min-w-0 max-w-full overflow-x-auto">
          <TabsTrigger value="infos">{t('detail.tabs.infos')}</TabsTrigger>
          <TabsTrigger value="attendance">{tp('tabs.attendance')}</TabsTrigger>
          <TabsTrigger value="behavior">{t('detail.tabs.behavior')}</TabsTrigger>
          <TabsTrigger value="medical">{t('detail.tabs.medical')}</TabsTrigger>
          <TabsTrigger value="contacts">
            {t('detail.tabs.contacts', { count: child.guardians.length })}
          </TabsTrigger>
          <TabsTrigger value="documents">
            {t('detail.tabs.documents', { count: child.documents.length })}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="infos">
          <Card>
            <CardContent className="grid gap-x-8 gap-y-4 pt-6 sm:grid-cols-2">
              <Field label={tp('fields.birthDate')} value={date(child.birth_date)} />
              <Field label={tp('fields.birthPlace')} value={child.birth_place} />
              <Field label={tp('fields.admissionDate')} value={date(child.admission_date)} />
              <Field label={tp('fields.address')} value={child.residence_address} />
              <Field label={t('detail.department')} value={child.department?.name} />
              <Field label={t('detail.section')} value={child.section?.name} />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="attendance">
          <div className="space-y-4">
            <TodayCard childId={child.id} />
            {/* Le MÊME composant que la fiche de l'établissement : le parent et
                l'admin doivent lire le même total pour la même période. */}
            <AttendanceHistory child={child} variant="parent" />
          </div>
        </TabsContent>

        <TabsContent value="behavior">
          <Card>
            <CardContent className="space-y-4 pt-6">
              <Field label={t('detail.behavioralNotes')} value={child.behavioral_notes} prose />
              <Field label={t('detail.preferences')} value={child.preferences} prose />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="medical">
          <Card>
            <CardContent className="space-y-4 pt-6">
              <Field label={tp('fields.medicalNotes')} value={child.medical_notes} prose />
              <Field label={tp('fields.dietaryRestrictions')} value={child.dietary_restrictions} prose />
              <Field label={tp('fields.medications')} value={child.medications} prose />
              <div className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
                <Field label={tp('fields.doctorName')} value={child.doctor_name} />
                <Field label={tp('fields.doctorPhone')} value={child.doctor_phone} />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="contacts">
          <div className="space-y-4">
            <PeopleCard
              title={t('form.guardiansHeading')}
              empty={tp('noGuardian')}
              people={child.guardians.map((g) => ({
                id: g.id,
                name: `${g.first_names} ${g.last_name}`,
                lines: [g.phone, g.email ?? undefined],
              }))}
            />
            <PeopleCard
              title={t('detail.authorizedHeading')}
              empty={tp('noAuthorized')}
              people={child.authorized_persons.map((p) => ({
                id: p.id,
                name: `${p.first_names} ${p.last_name}`,
                lines: [p.phone],
              }))}
            />
          </div>
        </TabsContent>

        <TabsContent value="documents">
          <DocumentsCard child={child} />
        </TabsContent>
      </Tabs>
    </PageMotion>
  )
}

function Field({ label, value, prose }: { label: string; value?: string | null; prose?: boolean }) {
  return (
    <div className="space-y-1">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      {/* ⚠️ `whitespace-pre-wrap` sur la prose : ces champs portent du texte
          saisi à la main, et un navigateur rend un saut de ligne comme une
          simple espace — trois paragraphes arriveraient recollés bout à bout.
          C'est le défaut déjà corrigé sur la lecture d'un rapport. */}
      <p className={prose ? 'whitespace-pre-wrap text-sm' : 'text-sm'}>
        {value?.trim() ? value : <span className="text-muted-foreground">—</span>}
      </p>
    </div>
  )
}

function PeopleCard({
  title, people, empty,
}: {
  title: string
  empty: string
  people: { id: string; name: string; lines: (string | undefined)[] }[]
}) {
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {people.length === 0 && <p className="text-sm text-muted-foreground">{empty}</p>}
        {people.map((p) => (
          <div key={p.id} className="rounded-xl border bg-card px-4 py-3">
            <p className="font-medium">{p.name}</p>
            {p.lines.filter(Boolean).map((line) => (
              <p key={line} className="text-sm text-muted-foreground">{line}</p>
            ))}
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

function DocumentsCard({ child }: { child: Child }) {
  const t = useTranslations('children')
  const download = async (documentId: string, filename: string) => {
    try {
      const res = await parentsApi.downloadMyChildDocument(child.id, documentId)
      downloadBlob(res.data as Blob, filename)
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    }
  }
  return (
    <Card>
      <CardContent className="space-y-3 pt-6">
        {child.documents.length === 0 && (
          <p className="text-sm text-muted-foreground">{t('detail.noDocument')}</p>
        )}
        {child.documents.map((doc) => (
          <div key={doc.id} className="flex flex-wrap items-center gap-3 rounded-xl border bg-card px-4 py-3">
            <FileText className="size-5 shrink-0 text-muted-foreground" />
            <span className="min-w-0 flex-1 truncate text-sm font-medium">{doc.filename}</span>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => download(doc.id, doc.filename)}
            >
              <Download className="size-4" />
              {t('detail.download')}
            </Button>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

/** « Est-il bien arrivé ce matin ? » — la question du jour, à laquelle un
 *  historique ne répond pas.
 *
 *  ⚠️ La requête porte sur TOUS ses enfants (une seule route, un seul appel)
 *  et on y pioche la ligne voulue : deux enfants ouverts l'un après l'autre
 *  partagent donc la même entrée de cache au lieu d'en créer une chacun. */
function TodayCard({ childId }: { childId: string }) {
  const tp = useTranslations('children.parentPortal')
  const format = useFormatter()
  const today = todayLocalIso()
  const { data, isLoading } = useQuery({
    queryKey: ['attendance', 'mine-today', today],
    queryFn: () => attendanceApi.getMyChildrenDaily({ date: today }).then((r) => r.data),
  })
  const line = data?.items.find((i) => i.child.id === childId)
  const tz = data?.timezone ?? 'UTC'

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <CalendarClock className="size-4 text-muted-foreground" />
          {tp('today', {
            date: format.dateTime(new Date(), { day: 'numeric', month: 'long' }),
          })}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-wrap items-center gap-x-8 gap-y-3">
        {isLoading && <Skeleton className="h-6 w-40" />}
        {!isLoading && !line && (
          <p className="text-sm text-muted-foreground">{tp('noneToday')}</p>
        )}
        {line && (
          <>
            <StatusBadge status={line.status} />
            <span className="flex items-center gap-2 text-sm">
              <LogIn className="size-4 text-muted-foreground" />
              {tp('arrival')} <strong>{formatTimeIn(line.arrival_time, tz)}</strong>
            </span>
            <span className="flex items-center gap-2 text-sm">
              <LogOut className="size-4 text-muted-foreground" />
              {tp('departure')} <strong>{formatTimeIn(line.departure_time, tz)}</strong>
            </span>
          </>
        )}
      </CardContent>
    </Card>
  )
}
