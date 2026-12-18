'use client'

import { useTranslations } from 'next-intl'
import { useState } from 'react'

import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { AuthMedia } from '@/components/media/auth-media'
import { libraryApi } from '@/lib/api/library.api'
import { BookCover } from '@/components/library/book-cover'
import { cn } from '@/lib/utils/cn'

/**
 * Couverture qu'on peut ouvrir en grand.
 *
 * ⚠️ La visionneuse demande l'ORIGINAL, jamais la vignette : c'est la règle
 * déjà posée pour les médias d'un rapport (« les grilles demandent `thumb`,
 * les visionneuses plein écran gardent l'original »). Une vignette agrandie
 * est floue, et c'est précisément ce qu'on vient ouvrir pour mieux voir.
 *
 * ⚠️ Sans couverture, AUCUN bouton : la case teintée reste un simple repli.
 * Un bouton qui ouvre un agrandissement du repli est une impasse — le défaut
 * du « bouton visible qui échoue », sous une autre forme.
 *
 * ⚠️ Le bouton porte un nom accessible (« Agrandir la couverture de <titre> »).
 * L'image elle-même reste `aria-hidden` : elle n'ajoute rien à un titre déjà
 * écrit à côté, et deux annonces pour la même chose encombrent un lecteur
 * d'écran.
 */
export function BookCoverViewer({
  bookId, title, hasCover, size = 'md', className,
}: {
  bookId: string
  title: string
  hasCover: boolean
  size?: 'sm' | 'md' | 'lg'
  className?: string
}) {
  const tl = useTranslations('library')
  const [open, setOpen] = useState(false)

  if (!hasCover) {
    return <BookCover bookId={bookId} title={title} hasCover={false} size={size} className={className} />
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={tl('cover.zoom', { title })}
        className={cn(
          'shrink-0 cursor-zoom-in rounded-lg transition',
          'hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        )}
      >
        <BookCover bookId={bookId} title={title} hasCover size={size} className={className} />
      </button>

      {open && (
        <Dialog open onOpenChange={setOpen}>
          <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
            <DialogHeader>
              <DialogTitle className="break-words">{title}</DialogTitle>
              <DialogDescription>{tl('cover.dialogHint')}</DialogDescription>
            </DialogHeader>
            <AuthMedia
              queryKey={['library', 'cover-full', bookId]}
              fetchBlob={() => libraryApi.downloadCover(bookId, false).then((r) => r.data)}
              contentType="image/jpeg"
              alt={title}
              className="mx-auto max-h-[70dvh] w-auto rounded-xl object-contain"
            />
          </DialogContent>
        </Dialog>
      )}
    </>
  )
}
