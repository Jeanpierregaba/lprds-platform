'use client'

import { useTranslations } from 'next-intl'
import { motion } from 'framer-motion'
import { ArrowRight, Baby } from 'lucide-react'

import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { ChildAvatar } from '@/components/children/child-avatar'
import { PageHeader, PageMotion } from '@/components/dashboard/shared/page'
import { CardsEmptyState } from '@/components/dashboard/shared/cards'
import { Link } from '@/i18n/navigation'
import { cn } from '@/lib/utils/cn'
import { useMyChildren } from '../use-my-children'

/** Une teinte par enfant, dans l'ordre de la liste — la même convention que
 *  les cartes du tableau de bord, pour qu'un parent retrouve « la carte
 *  verte » d'un écran à l'autre. */
const TINTS = ['bg-primary', 'bg-teal', 'bg-sky', 'bg-orange', 'bg-navy'] as const

export default function ParentChildrenPage() {
  const t = useTranslations('children.parentPortal')
  const { children, isLoading } = useMyChildren()

  return (
    <PageMotion>
      <PageHeader title={t('title')} description={t('subtitle')} />

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1].map((i) => <Skeleton key={i} className="h-24 rounded-2xl" />)}
        </div>
      ) : children.length === 0 ? (
        <CardsEmptyState icon={Baby} title={t('empty')} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {children.map((child, i) => (
            <motion.div
              key={child.id}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.06 }}
            >
              <Link href={`/dashboard/parent/children/${child.id}`}>
                <Card className="group relative overflow-hidden transition hover:-translate-y-0.5 hover:shadow-soft">
                  <div className={cn('pointer-events-none absolute inset-x-0 top-0 h-1.5', TINTS[i % TINTS.length])} />
                  <CardContent className="flex items-center gap-4 pt-6">
                    <ChildAvatar
                      childId={child.id}
                      firstNames={child.first_names}
                      lastName={child.last_name}
                      hasPhoto={child.has_photo}
                      size="lg"
                      className="size-12 rounded-2xl shadow-sm"
                    />
                    <span className="min-w-0">
                      <span className="block truncate font-display text-xl font-semibold leading-tight">
                        {child.first_names} {child.last_name}
                      </span>
                      <span className="text-sm text-muted-foreground">{child.matricule}</span>
                    </span>
                    <ArrowRight className="ml-auto size-5 shrink-0 text-muted-foreground transition group-hover:translate-x-1 group-hover:text-primary" />
                  </CardContent>
                </Card>
              </Link>
            </motion.div>
          ))}
        </div>
      )}
    </PageMotion>
  )
}
