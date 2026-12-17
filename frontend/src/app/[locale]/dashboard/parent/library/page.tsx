'use client'

import { useTranslations } from 'next-intl'

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { intlLocale } from '@/lib/utils/locale-format'
import { useLabel } from '@/lib/i18n/labels'
import { BookMarked, BookOpen, LibraryBig } from 'lucide-react'

import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/dashboard/shared/dialogs'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { Skeleton } from '@/components/ui/skeleton'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs } from '@/components/ui/tabs'
import { libraryApi } from '@/lib/api/library.api'
import { PageHeader, PageMotion } from '@/components/dashboard/shared/page'
import { BookCover } from '@/components/library/book-cover'
import { BookDetailDialog } from '@/components/library/book-detail-dialog'
import { PillsTabsList, PillsTrigger, TabPanel } from '@/components/dashboard/shared/tabs'
import { type Book, type LendingStatus } from '@/types/library'

const STATUS_BADGE_VARIANT: Record<LendingStatus, 'default' | 'outline' | 'destructive'> = {
  requested: 'outline',
  active: 'default',
  overdue: 'destructive',
  returned: 'outline',
  cancelled: 'outline',
}

function formatDate(iso: string) {
  return new Date(iso + 'T00:00:00').toLocaleDateString(intlLocale())
}

export default function ParentLibraryPage() {
  const t = useTranslations('admin')
  const tl = useTranslations('library')
  const lendingStatusLabel = useLabel('lendingStatus')
  const { data: books, isLoading: booksLoading } = useQuery({
    queryKey: ['library', 'mine', 'books'],
    queryFn: () => libraryApi.listMyBooks().then((r) => r.data),
  })

  const { data: lendings, isLoading: lendingsLoading } = useQuery({
    queryKey: ['library', 'mine', 'lendings'],
    queryFn: () => libraryApi.listMyLendings().then((r) => r.data),
  })

  const bookItems = books?.items ?? []
  const lendingItems = lendings?.items ?? []

  // La fiche ouverte. ⚠️ On garde le LIVRE, pas seulement son identifiant :
  // le catalogue est déjà chargé, donc la fiche s'ouvre sans une requête de
  // plus et sans écran d'attente.
  const [openBook, setOpenBook] = useState<Book | null>(null)
  // La demande que le parent s'apprête à retirer. Un retrait rend
  // l'exemplaire au catalogue : il se confirme, comme toute action qu'on ne
  // défait pas d'un clic.
  const [toCancel, setToCancel] = useState<string | null>(null)
  const qc = useQueryClient()

  const cancelRequest = useMutation({
    mutationFn: (id: string) => libraryApi.cancelMyLendingRequest(id),
    onSuccess: () => {
      toast.success(tl('request.cancelled'))
      qc.invalidateQueries({ queryKey: ['library', 'mine'] })
      setToCancel(null)
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  /** ⚠️ Les dates d'une DEMANDE sont provisoires : les afficher ferait lire
   *  « à rendre le 24 » à un parent qui n'a pas encore le livre. Elles ne
   *  deviennent vraies qu'à la remise (cf. le backend). */
  const dateCell = (lending: (typeof lendingItems)[number], iso: string) =>
    lending.status === 'requested' ? '—' : formatDate(iso)

  return (
    <PageMotion>
      <PageHeader
        title={t('portals.library')}
        description={t('portals.parentLibraryHint')}
      />

      <Tabs defaultValue="catalogue">
        <PillsTabsList>
          <PillsTrigger value="catalogue" active="primary" icon={BookOpen}>
            {tl('mine.catalogueTab')}
          </PillsTrigger>
          <PillsTrigger value="lendings" active="teal" icon={BookMarked}>
            {tl('mine.lendingsTab')}
          </PillsTrigger>
        </PillsTabsList>

        <TabPanel value="catalogue">
          {booksLoading ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-36" />
              ))}
            </div>
          ) : bookItems.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center gap-3 p-10 text-center text-muted-foreground">
                <div className="flex size-12 items-center justify-center rounded-full bg-muted">
                  <LibraryBig className="size-5" />
                </div>
                <p className="font-medium text-foreground">{t('catalogueEmpty')}</p>
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {bookItems.map((book) => (
                // ⚠️ La carte ENTIÈRE est le bouton, et c'en est un vrai
                // (`<button>`), pas une `<div onClick>` : au clavier on doit
                // pouvoir l'atteindre par tabulation et l'ouvrir par Entrée.
                // La couverture n'y est donc PAS cliquable séparément — deux
                // éléments interactifs imbriqués ne s'annoncent pas —, elle
                // s'agrandit depuis la fiche.
                <button
                  key={book.id}
                  type="button"
                  onClick={() => setOpenBook(book)}
                  className="rounded-xl text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <Card className="h-full cursor-pointer transition hover:border-primary/40 hover:shadow-md">
                  <CardContent className="space-y-2 p-4">
                    <div className="flex items-start gap-3">
                      <BookCover bookId={book.id} title={book.title} hasCover={book.has_cover} size="md" />
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="font-medium">{book.title}</div>
                        <div className="text-sm text-muted-foreground">{book.author}</div>
                        {book.description && (
                          <p className="line-clamp-2 text-sm text-muted-foreground">{book.description}</p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center justify-between gap-2 pt-1 text-sm">
                      <span className={book.available_quantity === 0 ? 'shrink-0 text-destructive' : 'shrink-0'}>
                        {book.available_quantity > 0
                          ? tl('book.available', { count: book.available_quantity })
                          : tl('book.unavailable')}
                      </span>
                      {book.sections.length > 0 && (
                        <span className="min-w-0 text-right text-xs text-muted-foreground">
                          {book.sections.map((s) => s.name).join(', ')}
                        </span>
                      )}
                    </div>
                  </CardContent>
                  </Card>
                </button>
              ))}
            </div>
          )}
        </TabPanel>

        <TabPanel value="lendings">
          {lendingsLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-12" />
              ))}
            </div>
          ) : lendingItems.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center gap-3 p-10 text-center text-muted-foreground">
                <div className="flex size-12 items-center justify-center rounded-full bg-muted">
                  <BookMarked className="size-5" />
                </div>
                <p className="font-medium text-foreground">{t('noLending')}</p>
              </CardContent>
            </Card>
          ) : (
            <>
              <div className="hidden sm:block">
                <Card>
                  <CardContent className="p-0">
                    <Table className="min-w-[640px]">
                      <TableHeader>
                        <TableRow>
                          <TableHead>{tl('lendings.columns.book')}</TableHead>
                          <TableHead>{tl('lendings.columns.child')}</TableHead>
                          <TableHead>{tl('lendings.columns.borrowedAt')}</TableHead>
                          <TableHead>{tl('lendings.columns.dueDate')}</TableHead>
                          <TableHead>{tl('lendings.columns.status')}</TableHead>
                        </TableRow>
                      </TableHeader>
                  <TableBody>
                    {lendingItems.map((lending) => (
                      <TableRow key={lending.id}>
                        <TableCell>
                          <div className="flex items-center gap-2.5">
                            <BookCover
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
                        </TableCell>
                        <TableCell>{lending.child_name}</TableCell>
                        <TableCell>{dateCell(lending, lending.borrowed_at)}</TableCell>
                        <TableCell>{dateCell(lending, lending.due_date)}</TableCell>
                        <TableCell>
                          <Badge variant={STATUS_BADGE_VARIANT[lending.status]}>
                            {lendingStatusLabel(lending.status)}
                          </Badge>
                          {lending.overdue_days != null && (
                            <div className="mt-0.5 text-xs text-destructive">
                              {tl('lendings.overdue', { count: lending.overdue_days })}
                            </div>
                          )}
                          {/* ⚠️ Le retrait vit DANS la cellule du statut, pas
                              dans une colonne à lui : mesuré à l'écran, une
                              sixième colonne poussait le tableau à 783 px dans
                              une carte de 720 — il défilait horizontalement et
                              c'est justement ce bouton qui se retrouvait hors
                              champ, derrière un défilement que rien n'annonce. */}
                          {lending.status === 'requested' && (
                            // ⚠️ Un VERBE seul ici, la phrase entière ailleurs :
                            // « Retirer ma demande » élargit la colonne de 75 px
                            // et fait déborder le tableau de sa carte à 1024 px.
                            // Dans un tableau, la ligne donne déjà le contexte —
                            // c'est la convention de l'écran voisin (« Retourner »).
                            <Button variant="outline" size="sm" className="mt-1.5"
                                    onClick={() => setToCancel(lending.id)}>
                              {tl('request.cancelShort')}
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </div>
          <div className="space-y-3 sm:hidden">
            {lendingItems.map((lending) => (
              <Card key={lending.id}>
                <CardContent className="space-y-1.5 p-4">
                  <div className="flex items-start gap-2.5">
                    <BookCover
                      bookId={lending.book_id}
                      title={lending.book_title}
                      hasCover={lending.book_has_cover}
                      size="sm"
                    />
                    <div className="flex min-w-0 flex-1 items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate font-medium">{lending.book_title}</p>
                        <p className="truncate text-xs text-muted-foreground">{lending.author}</p>
                      </div>
                      <Badge variant={STATUS_BADGE_VARIANT[lending.status]} className="shrink-0">
                        {lendingStatusLabel(lending.status)}
                      </Badge>
                    </div>
                  </div>
                  {lending.overdue_days != null && (
                    <p className="text-xs text-destructive">{tl('lendings.overdue', { count: lending.overdue_days })}</p>
                  )}
                  <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span className="min-w-0 truncate">{lending.child_name}</span>
                    {/* Une demande n'a pas encore de dates vraies : on annonce
                        ce qu'elle attend, pas une échéance inventée. */}
                    {lending.status !== 'requested' && (
                      <span className="shrink-0">{tl('lendings.borrowedOn', { date: formatDate(lending.borrowed_at) })}</span>
                    )}
                  </div>
                  {lending.status === 'requested' ? (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-xs text-muted-foreground">{tl('request.pending')}</p>
                      <Button variant="outline" size="sm"
                              onClick={() => setToCancel(lending.id)}>
                        {tl('request.cancel')}
                      </Button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">{tl('lendings.dueOn', { date: formatDate(lending.due_date) })}</p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
            </>
          )}
        </TabPanel>
      </Tabs>

      {toCancel && (
        <ConfirmDialog
          open
          onOpenChange={(o) => { if (!o) setToCancel(null) }}
          title={tl('request.cancelConfirm')}
          description={tl('request.cancelBody')}
          confirmLabel={tl('request.cancel')}
          confirmDisabled={cancelRequest.isPending}
          onConfirm={() => cancelRequest.mutate(toCancel)}
        />
      )}

      {openBook && (
        <BookDetailDialog
          book={openBook}
          myLendings={lendingItems}
          onClose={() => setOpenBook(null)}
        />
      )}
    </PageMotion>
  )
}