'use client'

import { useTranslations } from 'next-intl'
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Label } from '@/components/ui/label'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select'
import { BookCoverViewer } from '@/components/library/book-cover-viewer'
import { libraryApi } from '@/lib/api/library.api'
import { parentsApi } from '@/lib/api/parents.api'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import type { Book, Lending } from '@/types/library'

/**
 * Fiche d'un livre, côté PARENT — et le geste de réservation.
 *
 * Demandé par l'utilisateur : les cartes du catalogue ne devaient pas rester
 * inertes. Une carte montre un titre, un auteur et deux lignes de
 * description tronquées ; la fiche montre le texte entier, la couverture
 * qu'on peut agrandir, et c'est le seul endroit d'où l'on réserve.
 *
 * ⚠️ **Le bouton ne s'affiche que s'il peut aboutir.** Un enfant qui a déjà
 * un livre, un exemplaire déjà pris : le serveur répond 409, et le projet
 * s'interdit ailleurs le « bouton visible qui échoue » (carte des médias
 * d'un rapport, onglet des paramètres de bibliothèque). La raison est
 * ÉCRITE à la place du bouton — masquer sans expliquer laisse la même
 * question sans réponse.
 */
export function BookDetailDialog({
  book, myLendings, onClose,
}: {
  book: Book
  /** Les prêts et demandes déjà connus du parent — sert à savoir quel enfant
   *  a encore sa place, SANS requête supplémentaire. */
  myLendings: Lending[]
  onClose: () => void
}) {
  const tl = useTranslations('library')
  const tc = useTranslations('common')
  const qc = useQueryClient()

  const { data: children } = useQuery({
    queryKey: ['parent', 'my-children'],
    queryFn: () => parentsApi.listMyChildren().then((r) => r.data),
    staleTime: 5 * 60_000,
  })

  // Un enfant « occupé » = un livre en cours OU une demande en attente. Même
  // règle que le serveur (`_holds_a_copy`), appliquée aux lignes qu'on a
  // déjà sous la main.
  const busy = new Set(
    myLendings
      .filter((l) => l.status === 'requested' || l.status === 'active' || l.status === 'overdue')
      .map((l) => l.child_id),
  )
  const kids = children ?? []
  const free = kids.filter((c) => !busy.has(c.id))
  const [childId, setChildId] = useState<string>('')
  const chosen = childId || (free.length === 1 ? (free[0]?.id ?? '') : '')

  const request = useMutation({
    mutationFn: () => libraryApi.requestLending({ book_id: book.id, child_id: chosen }),
    onSuccess: () => {
      toast.success(tl('request.done'))
      qc.invalidateQueries({ queryKey: ['library', 'mine'] })
      onClose()
    },
    onError: (err) => toast.error(getApiErrorMessage(err)),
  })

  const noCopy = book.available_quantity === 0
  const allBusy = kids.length > 0 && free.length === 0

  return (
    <Dialog open onOpenChange={(o) => { if (!o) onClose() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="break-words">{book.title}</DialogTitle>
          <DialogDescription>{book.author}</DialogDescription>
        </DialogHeader>

        <div className="flex flex-col gap-4 sm:flex-row">
          <BookCoverViewer
            bookId={book.id} title={book.title} hasCover={book.has_cover} size="lg"
          />
          <div className="min-w-0 flex-1 space-y-3">
            {book.description && (
              // `pre-wrap` comme partout où la plateforme affiche de la prose
              // saisie : l'établissement rédige en paragraphes.
              <p className="whitespace-pre-wrap text-sm text-muted-foreground">
                {book.description}
              </p>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={noCopy ? 'destructive' : 'default'}>
                {noCopy
                  ? tl('book.unavailable')
                  : tl('book.available', { count: book.available_quantity })}
              </Badge>
              {book.sections.map((s) => (
                <Badge key={s.id} variant="outline">{s.name}</Badge>
              ))}
            </div>
          </div>
        </div>

        {/* ── Réserver ───────────────────────────────────────── */}
        <div className="space-y-3 rounded-xl border bg-muted/30 p-4">
          <p className="text-sm font-medium">{tl('request.title')}</p>
          <p className="text-sm text-muted-foreground">{tl('request.hint')}</p>

          {noCopy ? (
            <p className="text-sm text-destructive">{tl('request.noCopy')}</p>
          ) : allBusy ? (
            <p className="text-sm text-muted-foreground">{tl('request.allBusy')}</p>
          ) : (
            <>
              {/* Le sélecteur ne s'affiche qu'à partir de DEUX enfants
                  disponibles : en demander un seul choix possible est un clic
                  pour rien. */}
              {free.length > 1 && (
                <div className="space-y-1.5">
                  <Label htmlFor="request-child">{tl('request.childLabel')}</Label>
                  <Select value={chosen} onValueChange={(v) => setChildId(v ?? '')}>
                    <SelectTrigger id="request-child">
                      <SelectValue placeholder={tl('request.childPlaceholder')} />
                    </SelectTrigger>
                    <SelectContent>
                      {free.map((c) => (
                        <SelectItem key={c.id} value={c.id}>
                          {c.first_names} {c.last_name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              )}
              <Button
                onClick={() => request.mutate()}
                disabled={!chosen || request.isPending}
              >
                {tl('request.submit')}
              </Button>
            </>
          )}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>{tc('actions.close')}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
