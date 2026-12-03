import React from 'react'
import { AlertTriangle, Flame, Globe, Layers, ShieldAlert, Link2, Flag } from 'lucide-react'

export default function AlertBanners({ alerts, onLinkDuplicate, onFlagGap }) {
  if (!alerts || alerts.length === 0) return null

  return (
    <div className="mb-4 space-y-2.5">
      {alerts.map((alert, idx) => {
        const isCritical = alert.severity === 'critical'
        const Icon =
          alert.type === 'ACTIVE_INCIDENT'
            ? Flame
            : alert.type === 'EMERGING_CLUSTER'
              ? Layers
              : alert.type === 'REGIONAL_INCIDENT'
                ? Globe
                : alert.type === 'VERSION_MISMATCH'
                  ? ShieldAlert
                  : AlertTriangle

        return (
          <div
            key={`${alert.type}-${idx}`}
            className={`flex flex-col gap-2 rounded-xl border p-3.5 shadow-sm sm:flex-row sm:items-center sm:justify-between ${
              isCritical
                ? 'border-rose-300 bg-rose-50 text-rose-950 dark:border-rose-800/80 dark:bg-rose-950/50 dark:text-rose-100'
                : 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800/80 dark:bg-amber-950/40 dark:text-amber-100'
            }`}
          >
            <div className="flex items-start gap-3">
              <div
                className={`mt-0.5 rounded-lg p-1.5 ${
                  isCritical
                    ? 'bg-rose-200/80 text-rose-700 dark:bg-rose-900 dark:text-rose-200'
                    : 'bg-amber-200/80 text-amber-800 dark:bg-amber-900 dark:text-amber-200'
                }`}
              >
                <Icon className="h-4 w-4" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wide">
                    {alert.title}
                  </span>
                  {alert.type === 'ACTIVE_INCIDENT' && alert.details?.linked_bug && (
                    <span className="rounded bg-rose-200 px-1.5 py-0.5 font-mono text-[10px] font-bold text-rose-900 dark:bg-rose-900 dark:text-rose-100">
                      {alert.details.linked_bug} ({alert.details.linked_bug_status})
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs leading-relaxed opacity-90">{alert.message}</p>
              </div>
            </div>

            {alert.type === 'ACTIVE_INCIDENT' && alert.details?.primary_case_id && (
              <button
                type="button"
                onClick={() => onLinkDuplicate(alert.details.primary_case_id)}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-rose-700"
              >
                <Link2 className="h-3.5 w-3.5" />
                Link Duplicate / Coordinate
              </button>
            )}

            {alert.type === 'NOVEL_ISSUE' && (
              <button
                type="button"
                onClick={() => onFlagGap('NOVEL_GAP')}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-amber-700"
              >
                <Flag className="h-3.5 w-3.5" />
                Flag Knowledge Gap
              </button>
            )}
          </div>
        )
      })}
    </div>
  )
}
