'use client'

import { useTranslations } from 'next-intl'

import { LogOut } from 'lucide-react'
import { toast } from 'sonner'
import { useUser } from '@/lib/stores/auth.store'
import { logout } from '@/lib/auth/logout'
import { useMessagingUnread } from '@/lib/messaging/use-messaging-unread'
import { NavList } from './nav-list'
import { useNavItems } from './use-nav-items'
import { SeasonalGarland } from '@/components/theming/seasonal-garland'
import { SeasonalLogo } from '@/components/theming/seasonal-logo'
import { APP_NAME } from '@/lib/brand'

export function Sidebar() {
  const t = useTranslations('common')
  const user = useUser()
  const items = useNavItems()
  const unreadMessages = useMessagingUnread()

  if (!user) return null

  return (
    <aside className="hidden w-64 shrink-0 border-r border-border bg-accent md:flex md:flex-col">
      {/* `relative` : la guirlande se raccroche à CE bloc. Sans lui, elle
          irait chercher le premier ancêtre positionné, donc n'importe où. */}
      <div className="relative flex h-14 items-center border-b border-border px-4">
        <SeasonalLogo alt={APP_NAME} className="h-9 w-auto" />
        <SeasonalGarland />
      </div>
      <NavList
        items={items}
        badges={
          unreadMessages > 0
            ? {
                '/dashboard/admin/messaging': unreadMessages,
                '/dashboard/parent/messaging': unreadMessages,
              }
            : undefined
        }
      />
      <div className="border-t border-border p-3">
        <button
          type="button"
          onClick={() => {
            logout().catch(() => toast.error(t('logoutError')))
          }}
          className="flex w-full items-center gap-2 rounded-md px-3 py-2.5 text-sm font-medium text-destructive transition-colors outline-none hover:bg-destructive/10 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
        >
          <LogOut className="size-4 shrink-0" />
          {t('signOut')}
        </button>
      </div>
    </aside>
  )
}
