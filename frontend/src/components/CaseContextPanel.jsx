import React from 'react'
import { CheckCircle2, AlertTriangle, RefreshCw, AlertOctagon, Database } from 'lucide-react'

const FIELD_LABELS = {
  customer_code: 'Customer Code',
  customer_id: 'Customer ID',
  region: 'Region',
  source_version: 'Source Version',
  source_url: 'Source URL',
  project_id: 'Project ID',
}

export default function CaseContextPanel({ enrichment, onResolveField }) {
  if (!enrichment || !enrichment.fields) return null

  const fields = enrichment.fields
  const errors = enrichment.errors || []

  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h3 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Case Context (Internal Enrichment)
          </h3>
        </div>
        <span className="font-mono text-[10px] text-slate-500">minime · c4 · malachite</span>
      </div>

      <div className="space-y-2">
        {Object.keys(FIELD_LABELS).map((key) => {
          const item = fields[key] || { status: 'missing', value: '' }
          const Icon =
            item.status === 'provided'
              ? CheckCircle2
              : item.status === 'auto_filled'
                ? RefreshCw
                : item.status === 'conflicting'
                  ? AlertOctagon
                  : AlertTriangle
          const colorCls =
            item.status === 'provided'
              ? 'text-emerald-600 dark:text-emerald-400'
              : item.status === 'auto_filled'
                ? 'text-sky-600 dark:text-sky-400'
                : item.status === 'conflicting'
                  ? 'text-rose-600 dark:text-rose-400'
                  : 'text-amber-600 dark:text-amber-400'

          return (
            <div
              key={key}
              className="rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-800 dark:bg-slate-950"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <Icon className={`h-3.5 w-3.5 shrink-0 ${colorCls}`} />
                  <span className="text-[11px] font-medium text-slate-600 dark:text-slate-400">
                    {FIELD_LABELS[key]}
                  </span>
                </div>
                <span className={`text-[10px] font-semibold uppercase ${colorCls}`}>
                  {item.status === 'auto_filled' ? `auto (${item.source})` : item.status}
                </span>
              </div>

              {item.status !== 'conflicting' ? (
                <div className="mt-1 flex items-center justify-between gap-2">
                  <input
                    type="text"
                    value={item.value || ''}
                    placeholder="Not resolved"
                    onChange={(e) => onResolveField(key, e.target.value)}
                    className="w-full rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  />
                </div>
              ) : (
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {(item.candidates || []).map((cand, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => onResolveField(key, cand.value)}
                      className="rounded border border-rose-300 bg-rose-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-800 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
                    >
                      Use {cand.value} ({cand.source})
                    </button>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {errors.length > 0 && (
        <div className="mt-2.5 rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          {errors.map((e, i) => (
            <div key={i}>• {e}</div>
          ))}
        </div>
      )}
    </div>
  )
}
