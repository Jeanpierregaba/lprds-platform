'use client'

import { useMemo, useState } from 'react'
import { useFormatter, useTranslations } from 'next-intl'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { AlarmClock, CalendarCheck, Download, Loader2, ShieldCheck, UserCheck, UserX } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { TableRow } from '@/components/ui/table'
import { DataTable, DataTableHead, Td, TableBody, TableSkeletonRows, Th } from '@/components/dashboard/shared/table'
import { StatusBadge } from '@/components/attendance/status-badge'
import { attendanceApi } from '@/lib/api/attendance.api'
import { addDays, formatTimeIn, parseIsoDate, toIsoDate, todayLocalIso } from '@/lib/utils/dates'
import { downloadBlob, filenameFromDisposition } from '@/lib/utils/download'
import { getApiErrorMessage } from '@/lib/utils/api-error'
import { cn } from '@/lib/utils/cn'
import type { Child } from '@/types/children'

/** Durées de période proposées, en jours. 366 est le plafond du serveur
 *  (`_ensure_range`) : ne rien offrir au-delà évite de faire découvrir la
 *  borne par un 422. */
const PRESETS = [
  { days: 30, key: 'last30' },
  { days: 90, key: 'last90' },
  { days: 365, key: 'last365' },
] as const

/**
 * Historique des absences et des retards d'UN enfant.
 *
 * ⚠️ Les compteurs et la liste viennent du MÊME appel, donc du même calcul que
 * l'export PDF/Excel (le serveur réutilise `_build_export_rows`). Un écran qui
 * recompterait les absences à partir du journal des scans finirait par
 * contredire le document que l'établissement imprime pour la même période —
 * la journée locale, la tolérance de retard et les dispenses sont trop
 * subtiles pour être rejouées de mémoire.
 */
/** D'où vient l'historique, et ce que l'écran a le droit d'en faire.
 *
 *  ⚠️ Un `variant` plutôt que deux copies du composant : les deux appelants
 *  affichent EXACTEMENT les mêmes compteurs, et le serveur leur sert la même
 *  réponse — un parent qui demande des comptes et l'admin qui lui répond ne
 *  doivent pas lire deux totaux différents. Deux composants finiraient par
 *  diverger sur un libellé, un arrondi ou une colonne, et la divergence se
 *  découvrirait dans une conversation avec une famille. */
export type AttendanceHistoryVariant = 'establishment' | 'parent'

export function AttendanceHistory({
  child,
  variant = 'establishment',
}: {
  child: Child
  variant?: AttendanceHistoryVariant
}) {
  const isParent = variant === 'parent'
  const t = useTranslations('children.history')
  const format = useFormatter()
  const [dateFrom, setDateFrom] = useState(() => toIsoDate(addDays(new Date(), -89)))
  const [dateTo, setDateTo] = useState(() => todayLocalIso())
  const [downloading, setDownloading] = useState(false)

  const rangeDays = useMemo(() => {
    const from = parseIsoDate(dateFrom).getTime()
    const to = parseIsoDate(dateTo).getTime()
    if (Number.isNaN(from) || Number.isNaN(to) || to < from) return null
    return Math.round((to - from) / 86_400_000) + 1
  }, [dateFrom, dateTo])
  // Période impossible : on n'interroge pas le serveur pour s'en faire
  // refuser la raison. Les deux bornes sont des champs libres, donc
  // l'utilisateur passe FORCÉMENT par des états incohérents en les tapant.
  const rangeValid = rangeDays !== null && rangeDays <= 366

  const { data, isLoading, isError, error } = useQuery({
    // ⚠️ `variant` entre dans la clé : les deux routes servent la même
    // réponse, mais pas au même périmètre — sans lui, un compte qui
    // changerait de rôle relirait l'entrée de l'autre.
    queryKey: ['attendance', 'child-history', variant, child.id, dateFrom, dateTo],
    queryFn: () => {
      const params = { date_from: dateFrom, date_to: dateTo }
      return (isParent
        ? attendanceApi.getMyChildHistory(child.id, params)
        : attendanceApi.getChildHistory(child.id, params)
      ).then((r) => r.data)
    },
    enabled: rangeValid,
  })

  const tz = data?.timezone ?? 'UTC'
  const day = (iso: string) => format.dateTime(parseIsoDate(iso), {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
  })
  const minutes = (count: number) =>
    count >= 60
      ? t('hoursMinutes', { hours: Math.floor(count / 60), minutes: count % 60 })
      : t('minutes', { count })

  const applyPreset = (days: number) => {
    const today = new Date()
    setDateFrom(toIsoDate(addDays(today, -(days - 1))))
    setDateTo(toIsoDate(today))
  }

  const download = async () => {
    setDownloading(true)
    try {
      // L'export accepte `child_id` depuis toujours : cet onglet n'a donc pas
      // de rendu à lui, il emprunte celui qui sert déjà à l'établissement.
      const res = await attendanceApi.exportAttendance({
        format: 'pdf',
        person_type: 'children',
        date_from: dateFrom,
        date_to: data?.date_to ?? dateTo,
        child_id: child.id,
      })
      const filename = filenameFromDisposition(
        res.headers['content-disposition'],
        `presences_${dateFrom}_${dateTo}.pdf`,
      )
      downloadBlob(res.data as Blob, filename)
      toast.success(t('downloaded', { filename }))
    } catch (err) {
      toast.error(getApiErrorMessage(err))
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="flex flex-wrap items-end gap-4">
          <div className="space-y-1.5">
            <Label className="text-xs text-muted-foreground">{t('period')}</Label>
            <div className="flex flex-wrap gap-2">
              {PRESETS.map(({ days, key }) => (
                <Button
                  key={key}
                  type="button"
                  size="sm"
                  variant={rangeDays === days ? 'default' : 'outline'}
                  onClick={() => applyPreset(days)}
                >
                  {t(key)}
                </Button>
              ))}
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="history-from" className="text-xs text-muted-foreground">{t('from')}</Label>
            <Input
              id="history-from"
              type="date"
              value={dateFrom}
              max={dateTo}
              onChange={(e) => setDateFrom(e.target.value)}
              className="w-auto"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="history-to" className="text-xs text-muted-foreground">{t('to')}</Label>
            <Input
              id="history-to"
              type="date"
              value={dateTo}
              min={dateFrom}
              onChange={(e) => setDateTo(e.target.value)}
              className="w-auto"
            />
          </div>
          {/* ⚠️ Pas d'export côté parent : `GET /attendance/export` est gardé
              par `attendance:read`, qu'un parent ne porte pas et ne portera
              jamais. Afficher le bouton donnerait le « bouton visible qui
              échoue » que le projet s'interdit ailleurs. */}
          {!isParent && (
          <Button
            type="button"
            variant="outline"
            onClick={download}
            disabled={downloading || !rangeValid || !data}
            className="ms-auto"
          >
            {downloading
              ? <Loader2 className="size-4 animate-spin" />
              : <Download className="size-4" />}
            {downloading ? t('exporting') : t('export')}
          </Button>
          )}
        </CardContent>
      </Card>

      {!rangeValid && (
        <p className="text-sm text-destructive">
          {rangeDays === null ? t('rangeInvalid') : t('rangeTooLong')}
        </p>
      )}
      {isError && (
        <p className="text-sm text-destructive">{getApiErrorMessage(error)}</p>
      )}

      {data && (
        <>
          {/* La fenêtre réellement couverte, quand elle est plus courte que
              celle demandée : le serveur rabote à aujourd'hui, et un résumé
              qui tairait ce rabotage paraîtrait simplement faux. */}
          {data.date_to !== dateTo && (
            <p className="rounded-xl border bg-card px-4 py-2 text-sm text-muted-foreground">
              {t('covered', { date: day(data.date_to) })}
            </p>
          )}

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <Stat icon={CalendarCheck} tint="bg-sky text-white" label={t('expected')} value={data.expected_days} />
            <Stat icon={UserCheck} tint="bg-pale-green text-white" label={t('attended')} value={data.attended_days} />
            <Stat icon={UserX} tint="bg-destructive text-white" label={t('absent')} value={data.absent_days} />
            <Stat
              icon={AlarmClock}
              tint="bg-warning text-warning-foreground"
              label={t('late')}
              value={data.late_days}
              hint={data.total_late_minutes > 0
                ? t('totalLateValue', { value: minutes(data.total_late_minutes) })
                : undefined}
            />
            <Stat icon={ShieldCheck} tint="bg-teal text-white" label={t('exempt')} value={data.exempt_days} />
          </div>

          {/* ⚠️ Sans horaire d'arrivée, aucun retard n'est CALCULABLE : « 0
              retard » sur un enfant qui arrive à onze heures se lit comme une
              panne, alors que c'est un réglage manquant. */}
          {!data.schedule_configured && (
            <p className="rounded-xl border border-warning/40 bg-warning/[0.08] px-4 py-3 text-sm text-foreground">
              {child.department ? t('noSchedule') : t('noDepartment')}
            </p>
          )}
        </>
      )}

      <DataTable>
        <DataTableHead>
          <Th>{t('date')}</Th>
          <Th>{t('status')}</Th>
          <Th>{t('arrival')}</Th>
          <Th>{t('departure')}</Th>
          <Th>{t('lateColumn')}</Th>
        </DataTableHead>
        <TableBody>
          {isLoading && <TableSkeletonRows count={5} widths={['h-4 w-32', 'h-6 w-20', 'h-4 w-12', 'h-4 w-12', 'h-4 w-12']} />}
          {!isLoading && data?.items.length === 0 && (
            <TableRow>
              <Td colSpan={5} className="text-center text-sm text-muted-foreground">
                {t('empty')}
              </Td>
            </TableRow>
          )}
          {!isLoading && data?.items.map((item) => (
            <TableRow key={item.date}>
              <Td className="whitespace-nowrap font-medium">{day(item.date)}</Td>
              <Td><StatusBadge status={item.status} /></Td>
              <Td className="whitespace-nowrap">{formatTimeIn(item.arrival_time, tz)}</Td>
              <Td className="whitespace-nowrap">{formatTimeIn(item.departure_time, tz)}</Td>
              <Td className="whitespace-nowrap">
                {item.late_minutes != null ? minutes(item.late_minutes) : '—'}
              </Td>
            </TableRow>
          ))}
        </TableBody>
      </DataTable>
    </div>
  )
}

function Stat({
  icon: Icon, tint, label, value, hint,
}: {
  icon: typeof UserCheck
  tint: string
  label: string
  value: number
  hint?: string
}) {
  return (
    <Card className="py-0">
      {/* ⚠️ Le libellé prend TOUTE la largeur de la carte, sous la valeur : à
          côté de la pastille, cinq cartes sur une rangée ne lui laissent
          qu'une centaine de pixels et « Jours attendus » y était tronqué —
          mesuré à l'écran, invisible au type-check. */}
      <CardContent className="px-4 py-4">
        <div className="flex items-center gap-2">
          <span className={cn('grid size-8 shrink-0 place-items-center rounded-full', tint)}>
            <Icon className="size-4" />
          </span>
          <p className="text-2xl font-bold leading-none">{value}</p>
        </div>
        <p className="mt-2 text-xs font-medium text-muted-foreground">{label}</p>
        {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  )
}
