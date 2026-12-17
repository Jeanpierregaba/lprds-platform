'use client'

import { useTranslations } from 'next-intl'

import { useEffect, useState } from 'react'
import { intlLocale } from '@/lib/utils/locale-format'
import { useLabel, useLabelMap } from '@/lib/i18n/labels'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowLeftRight, BookMarked, Check, Loader2, RotateCcw, X } from 'lucide-react'
import { toast } from 'sonner'
import { z } from 'zod'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { TableBody, TableRow } from '@/components/ui/table'
import { directoryApi } from '@/lib/api/directory.api'
import { libraryApi } from '@/lib/api/library.api'
import { useMyPermissions } from '@/lib/hooks/use-my-permissions'
import { useUser } from '@/lib/stores/auth.store'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { cn } from '@/lib/utils/cn'
import { DataTable, DataTableHead, TableSkeletonRows, Td, Th } from '@/components/dashboard/shared/table'
import { BookCoverViewer } from '@/components/library/book-cover-viewer'
import { LENDING_STATUSES, type LendingStatus } from '@/types/library'

const PAGE_SIZE = 20
const ALL = '__all__'

const STATUS_PILLS: Record<LendingStatus, string> = {
  // Une demande ATTEND un geste de l'établissement : elle se repère à
  // l'ambre, la couleur des choses à traiter, jamais au bleu d'un prêt en
  // cours — c'est tout l'intérêt de la distinguer.
  requested: 'bg-amber-500 text-white',
  active: 'bg-sky text-white',
  overdue: 'bg-destructive text-white',
  returned: 'bg-muted text-muted-foreground',
  cancelled: 'bg-muted text-muted-foreground',
}

function formatDate(iso: string) {
  return new Date(iso + 'T00:00:00').toLocaleDateString(intlLocale())
}

type T = (key: string) => string

const makeLendingFormSchema = (t: T) => z.object({
  book_id: z.string().min(1, t('lendings.bookRequired')),
  child_id: z.string().min(1, t('lendings.childRequired')),
  borrowed_at: z.string().optional(),
  due_date: z.string().optional(),
})

type LendingFormValues = z.infer<ReturnType<typeof makeLendingFormSchema>>

function CreateLendingDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const t = useTranslations('library')
  const tCommon = useTranslations('common')
  const queryClient = useQueryClient()

  const { data: books } = useQuery({
    queryKey: ['library-books', 'available'],
    queryFn: () => libraryApi.listBooks({ include_inactive: false, limit: 100 }).then((r) => r.data),
    enabled: open,
  })

  const { data: children } = useQuery({
    queryKey: ['children', 'for-lending'],
    // Enregistrer un prêt désigne un enfant ; ça n'ouvre pas son dossier.
    queryFn: () => directoryApi.listChildren({ limit: 100 }).then((r) => r.data),
    enabled: open,
  })

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LendingFormValues>({
    resolver: zodResolver(makeLendingFormSchema(t)),
    defaultValues: { book_id: '', child_id: '', borrowed_at: '', due_date: '' },
  })

  useEffect(() => {
    if (open) reset({ book_id: '', child_id: '', borrowed_at: '', due_date: '' })
  }, [open, reset])

  const bookId = watch('book_id')
  const childId = watch('child_id')

  const availableBooks = (books?.items ?? []).filter((b) => b.available_quantity > 0)
  const childrenItems = children?.items ?? []

  const bookItems = Object.fromEntries(
    availableBooks.map((b) => [b.id, `${b.title} — ${b.author} (${b.available_quantity} dispo)`])
  )
  const childItems = Object.fromEntries(
    childrenItems.map((c) => [c.id, `${c.first_names} ${c.last_name} (${c.matricule})`])
  )

  const mutation = useMutation({
    mutationFn: (values: LendingFormValues) =>
      libraryApi.createLending({
        book_id: values.book_id,
        child_id: values.child_id,
        borrowed_at: values.borrowed_at || undefined,
        due_date: values.due_date || undefined,
      }),
    onSuccess: () => {
      toast.success(t('lendings.created'))
      queryClient.invalidateQueries({ queryKey: ['library-lendings'] })
      queryClient.invalidateQueries({ queryKey: ['library-books'] })
      onOpenChange(false)
    },
    onError: (error) => toast.error(getApiErrorMessage(error)),
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t('lendings.newTitle')}</DialogTitle>
          <DialogDescription>{t('dueDateHint')}</DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit((values) => mutation.mutate(values))} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="lending-book">{t('lendings.book')}</Label>
            <Select items={bookItems} value={bookId} onValueChange={(v) => setValue('book_id', v ?? '')}>
              <SelectTrigger id="lending-book" className="w-full">
                <SelectValue placeholder={t('lendings.chooseBook')} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">{t('lendings.chooseBook')}</SelectItem>
                {Object.entries(bookItems).map(([id, label]) => (
                  <SelectItem key={id} value={id}>{label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            {errors.book_id && <p className="text-xs text-destructive">{errors.book_id.message}</p>}
            {availableBooks.length === 0 && (
              <p className="text-xs text-muted-foreground">
                {t('lendings.noBookAvailable')}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="lending-child">{t('lendings.child')}</Label>
            <Select items={childItems} value={childId} onValueChange={(v) => setValue('child_id', v ?? '')}>
              <SelectTrigger id="lending-child" className="w-full">
                <SelectValue placeholder={t('lendings.chooseChild')} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">{t('lendings.chooseChild')}</SelectItem>
                {Object.entries(childItems).map(([id, label]) => (
                  <SelectItem key={id} value={id}>{label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            {errors.child_id && <p className="text-xs text-destructive">{errors.child_id.message}</p>}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="lending-borrowed">{t('lendings.borrowedAt')}</Label>
              <Input id="lending-borrowed" type="date" {...register('borrowed_at')} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="lending-due">{t('lendings.dueDate')}</Label>
              <Input id="lending-due" type="date" {...register('due_date')} />
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              {tCommon('actions.cancel')}
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting && <Loader2 className="mr-1.5 size-4 animate-spin" />}
              {t('lendings.submit')}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function LendingsTab() {
  const lendingStatusLabel = useLabel('lendingStatus')
  const t = useTranslations('library')
  const tCommon = useTranslations('common')
  const lendingStatusLabels = useLabelMap('lendingStatus', LENDING_STATUSES)
  const user = useUser()
  const { permissions } = useMyPermissions()
  const canLend = user?.role === 'admin' || permissions.has('library:lend')
  const [statusFilter, setStatusFilter] = useState<string>(ALL)
  const [skip, setSkip] = useState(0)
  const [dialogOpen, setDialogOpen] = useState(false)

  useEffect(() => setSkip(0), [statusFilter])

  const queryClient = useQueryClient()

  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['library-lendings', { statusFilter, skip }],
    queryFn: () =>
      libraryApi
        .listLendings({
          status_filter: statusFilter === ALL ? undefined : statusFilter,
          skip,
          limit: PAGE_SIZE,
        })
        .then((r) => r.data),
  })

  const total = data?.total ?? 0
  const items = data?.items ?? []
  const hasNext = skip + PAGE_SIZE < total
  const hasPrev = skip > 0

  // ⚠️ Les trois gestes invalident les MÊMES clés : confirmer une demande
  // change la disponibilité du livre (l'exemplaire passe de réservé à prêté),
  // la refuser la rend au catalogue. Oublier `library-books` laisserait le
  // catalogue annoncer un stock faux jusqu'au prochain rechargement.
  const afterChange = (message: string) => {
    toast.success(message)
    queryClient.invalidateQueries({ queryKey: ['library-lendings'] })
    queryClient.invalidateQueries({ queryKey: ['library-books'] })
  }

  const confirmMutation = useMutation({
    mutationFn: (id: string) => libraryApi.confirmLending(id),
    onSuccess: () => afterChange(t('request.confirmed')),
    onError: (error) => toast.error(getApiErrorMessage(error)),
  })

  const declineMutation = useMutation({
    mutationFn: (id: string) => libraryApi.declineLendingRequest(id),
    onSuccess: () => afterChange(t('request.declined')),
    onError: (error) => toast.error(getApiErrorMessage(error)),
  })

  const returnMutation = useMutation({
    mutationFn: (id: string) => libraryApi.returnLending(id),
    onSuccess: () => {
      toast.success(t('lendings.returned'))
      queryClient.invalidateQueries({ queryKey: ['library-lendings'] })
      queryClient.invalidateQueries({ queryKey: ['library-books'] })
    },
    onError: (error) => toast.error(getApiErrorMessage(error)),
  })

  return (
    <div className="space-y-4 pt-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Select
          items={{ [ALL]: t('lendings.allStatuses'), ...lendingStatusLabels }}
          value={statusFilter}
          onValueChange={(v) => setStatusFilter(v ?? ALL)}
        >
          <SelectTrigger className="h-9 w-full sm:w-44">
            <SelectValue placeholder={t('lendings.allStatuses')} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>{t('lendings.allStatuses')}</SelectItem>
            {Object.entries(lendingStatusLabels).map(([value, label]) => (
              <SelectItem key={value} value={value}>{label}</SelectItem>
            ))}
          </SelectContent>
        </Select>

{canLend && (
        <Button onClick={() => setDialogOpen(true)}>
          <ArrowLeftRight className="mr-1.5 size-4" />
          {t('lendings.new')}
        </Button>
        )}
      </div>

      <DataTable>
        <DataTableHead>
          <Th>{t('lendings.columns.book')}</Th>
          <Th>{t('lendings.columns.child')}</Th>
          <Th>{t('lendings.columns.borrowedAt')}</Th>
          <Th>{t('lendings.columns.dueDate')}</Th>
          <Th>{t('lendings.columns.status')}</Th>
          <Th />
        </DataTableHead>
        <TableBody>
          {isLoading ? (
            <TableSkeletonRows
              widths={['h-14 w-48', 'h-4 w-36', 'h-4 w-24', 'h-4 w-24', 'h-5 w-20 rounded-full', '']}
            />
          ) : items.length === 0 ? (
            <TableRow className="hover:bg-transparent">
              <Td colSpan={6} className="h-48 text-center">
                <div className="flex flex-col items-center gap-3 text-muted-foreground">
                  <div className="flex size-12 items-center justify-center rounded-full bg-muted">
                    <BookMarked className="size-5" />
                  </div>
                  <p className="font-medium text-foreground">{t('lendings.empty')}</p>
                </div>
              </Td>
            </TableRow>
          ) : (
            items.map((lending) => (
              <TableRow key={lending.id}>
                <Td>
                  {/* La couverture en petit : une ligne de tableau se parcourt
                      à l'œil, et c'est l'image qu'on reconnaît avant le titre. */}
                  <div className="flex items-center gap-2.5">
                    <BookCoverViewer
                      bookId={lending.book_id}
                      title={lending.book_title}
                      hasCover={lending.book_has_cover}
                      size="sm"
                    />
                    <div className="min-w-0">
                      <div className="font-medium">{lending.book_title}</div>
                      <div className="text-xs text-muted-foreground">{lending.author}</div>
                    </div>
                  </div>
                </Td>
                <Td>
                  <div className="font-medium">{lending.child_name}</div>
                  <div className="text-xs text-muted-foreground">{lending.child_matricule}</div>
                </Td>
                {/* ⚠️ Les dates d'une DEMANDE sont provisoires et seront
                    recalculées à la remise : les afficher annoncerait une
                    échéance pour un livre qui n'a pas quitté l'étagère. */}
                <Td className="text-muted-foreground">
                  {lending.status === 'requested' ? '—' : formatDate(lending.borrowed_at)}
                </Td>
                <Td className="text-muted-foreground">
                  {lending.status === 'requested' ? '—' : formatDate(lending.due_date)}
                </Td>
                <Td>
                  <span className={cn('inline-block rounded-full px-3 py-1 text-xs font-semibold', STATUS_PILLS[lending.status])}>
                    {lendingStatusLabel(lending.status)}
                  </span>
                  {lending.overdue_days != null && (
                    <div className="mt-0.5 text-xs text-destructive">
                      {t('lendings.overdue', { count: lending.overdue_days })}
                    </div>
                  )}
                </Td>
                <Td>
                  {/* ⚠️ « Retourner » ne s'affiche plus que sur un prêt
                      RÉELLEMENT en cours. Le test portait sur `!== 'returned'`,
                      écrit quand il n'existait que trois statuts : il
                      proposait donc de rendre un livre jamais remis (demande
                      en attente) ou refusé. Le serveur l'aurait accepté — la
                      ligne n'est ni rendue, ni annulée —, et le livre serait
                      sorti du catalogue puis « rendu » sans avoir bougé. */}
                  {canLend && (lending.status === 'requested' ? (
                    // ⚠️ Des icônes SEULES, et le libellé en `title`/`aria-label` :
                    // « Livre remis » + « Refuser » côte à côte poussaient le
                    // tableau à 884 px dans une carte de 720 — les deux boutons
                    // passaient derrière un défilement horizontal que rien
                    // n'annonce, c'est-à-dire exactement les gestes qu'on vient
                    // ouvrir faire. Mesuré à l'écran.
                    <div className="flex gap-1.5">
                      <Button
                        size="icon"
                        className="size-8"
                        title={t('request.confirm')}
                        aria-label={t('request.confirm')}
                        disabled={confirmMutation.isPending}
                        onClick={() => confirmMutation.mutate(lending.id)}
                      >
                        <Check className="size-4" />
                      </Button>
                      <Button
                        variant="outline"
                        size="icon"
                        className="size-8"
                        title={t('request.decline')}
                        aria-label={t('request.decline')}
                        disabled={declineMutation.isPending}
                        onClick={() => declineMutation.mutate(lending.id)}
                      >
                        <X className="size-4" />
                      </Button>
                    </div>
                  ) : (lending.status === 'active' || lending.status === 'overdue') ? (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={returnMutation.isPending}
                      onClick={() => returnMutation.mutate(lending.id)}
                    >
                      <RotateCcw className="mr-1.5 size-4" />
                      {t('lendings.return')}
                    </Button>
                  ) : null)}
                </Td>
              </TableRow>
            ))
          )}
        </TableBody>
      </DataTable>

      {!isLoading && total > 0 && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>{t('lendings.count', { count: total })}</span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={!hasPrev || isFetching} onClick={() => setSkip(Math.max(0, skip - PAGE_SIZE))}>
              {tCommon('actions.previous')}
            </Button>
            <Button variant="outline" size="sm" disabled={!hasNext || isFetching} onClick={() => setSkip(skip + PAGE_SIZE)}>
              {tCommon('actions.next')}
            </Button>
          </div>
        </div>
      )}

      <CreateLendingDialog open={dialogOpen} onOpenChange={setDialogOpen} />
    </div>
  )
}
