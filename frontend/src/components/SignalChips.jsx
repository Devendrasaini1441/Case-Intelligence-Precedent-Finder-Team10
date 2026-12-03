import React, { useState } from 'react'
import { Cpu, Plus, RefreshCw, X, HelpCircle } from 'lucide-react'

const COMPONENTS = ['Gateway', 'Batch Sync', 'Reporting', 'Auth', 'Unknown']
const VERSIONS = ['', 'v3.4', 'v3.6', 'v3.8', 'v4.0', 'v4.1', 'v4.2', 'v4.3']
const REGIONS = ['', 'NA', 'EMEA', 'APAC', 'LATAM']

export default function SignalChips({ signals, setSignals, onRerun, loading }) {
  const [newError, setNewError] = useState('')
  const [newSymptom, setNewSymptom] = useState('')

  if (!signals) return null

  const removeItem = (field, idx) => {
    setSignals({
      ...signals,
      [field]: signals[field].filter((_, i) => i !== idx),
    })
  }

  const addError = () => {
    const val = newError.trim()
    if (!val) return
    setSignals({
      ...signals,
      error_signatures: [...(signals.error_signatures || []), val],
    })
    setNewError('')
  }

  const addSymptom = () => {
    const val = newSymptom.trim()
    if (!val) return
    setSignals({
      ...signals,
      symptoms: [...(signals.symptoms || []), val],
    })
    setNewSymptom('')
  }

  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          <h3 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            Extracted Signals
          </h3>
        </div>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
          Editable Chips
        </span>
      </div>

      {/* Component & Version editable selectors */}
      <div className="mb-3 grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Component
          </label>
          <select
            value={signals.component || 'Unknown'}
            onChange={(e) => setSignals({ ...signals, component: e.target.value })}
            className="w-full rounded-md border border-indigo-200 bg-indigo-50/70 px-2 py-1 text-xs font-semibold text-indigo-800 focus:outline-none dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-300"
          >
            {COMPONENTS.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Product Version
          </label>
          <select
            value={signals.product_version || ''}
            onChange={(e) => setSignals({ ...signals, product_version: e.target.value })}
            className="w-full rounded-md border border-emerald-200 bg-emerald-50/70 px-2 py-1 font-mono text-xs font-semibold text-emerald-800 focus:outline-none dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
          >
            <option value="">Unknown / Missing</option>
            {VERSIONS.filter(Boolean).map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        </div>
        <div className="col-span-2">
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Region
          </label>
          <select
            value={signals.region || ''}
            onChange={(e) => setSignals({ ...signals, region: e.target.value })}
            className="w-full rounded-md border border-sky-200 bg-sky-50/70 px-2 py-1 text-xs font-semibold text-sky-800 focus:outline-none dark:border-sky-900 dark:bg-sky-950/60 dark:text-sky-300"
          >
            <option value="">Unspecified / Global</option>
            {REGIONS.filter(Boolean).map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
        </div>
        <div className="col-span-2">
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Issue Category &amp; Start Time (UTC)
          </label>
          <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
            <span className="rounded bg-indigo-100 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
              {signals.primary_category || 'OTHER'}
            </span>
            {signals.timezone_assumed && (
              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                TZ assumed UTC
              </span>
            )}
          </div>
          <input
            type="text"
            value={signals.issue_started_at_utc || ''}
            onChange={(e) => setSignals({ ...signals, issue_started_at_utc: e.target.value })}
            placeholder="YYYY-MM-DDTHH:MM:SSZ"
            className="w-full rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-mono text-[11px] text-slate-800 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          />
          {signals.timestamp_raw_phrase && (
            <div className="mt-0.5 text-[10px] text-slate-500">
              Issue started: {signals.issue_started_at_utc} UTC (from &lsquo;{signals.timestamp_raw_phrase}&rsquo;)
            </div>
          )}
        </div>
      </div>

      {/* Error Signatures */}
      <div className="mb-3">
        <span className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
          Error Signatures
        </span>
        <div className="flex flex-wrap gap-1.5">
          {(signals.error_signatures || []).map((err, i) => (
            <span
              key={`${err}-${i}`}
              className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 font-mono text-[11px] font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-300"
            >
              {err}
              <button type="button" onClick={() => removeItem('error_signatures', i)} aria-label="Remove error">
                <X className="h-3 w-3 opacity-70 hover:opacity-100" />
              </button>
            </span>
          ))}
          {(!signals.error_signatures || signals.error_signatures.length === 0) && (
            <span className="text-[11px] italic text-slate-400">None detected</span>
          )}
        </div>
        <div className="mt-1.5 flex gap-1">
          <input
            type="text"
            value={newError}
            onChange={(e) => setNewError(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addError()}
            placeholder="Add error code (e.g. ERR_...)"
            className="flex-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 font-mono text-[11px] text-slate-700 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          />
          <button
            type="button"
            onClick={addError}
            className="rounded-md bg-slate-100 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Symptoms */}
      <div className="mb-3">
        <span className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
          Symptoms &amp; Resource State
        </span>
        <div className="flex flex-wrap gap-1.5">
          {(signals.symptoms || []).map((sym, i) => (
            <span
              key={`${sym}-${i}`}
              className="inline-flex items-center gap-1 rounded-md border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-800 dark:border-sky-900/70 dark:bg-sky-950/50 dark:text-sky-300"
            >
              {sym}
              <button type="button" onClick={() => removeItem('symptoms', i)} aria-label="Remove symptom">
                <X className="h-3 w-3 opacity-70 hover:opacity-100" />
              </button>
            </span>
          ))}
          {signals.resource_state && signals.resource_state !== 'unknown' && (
            <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
              {signals.resource_state}
            </span>
          )}
        </div>
        <div className="mt-1.5 flex gap-1">
          <input
            type="text"
            value={newSymptom}
            onChange={(e) => setNewSymptom(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addSymptom()}
            placeholder="Add symptom keyword..."
            className="flex-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-700 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          />
          <button
            type="button"
            onClick={addSymptom}
            className="rounded-md bg-slate-100 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Re-run Search Button */}
      <button
        type="button"
        disabled={loading}
        onClick={onRerun}
        className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-indigo-600 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-500 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-950"
      >
        <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
        Re-run Search with Edited Signals
      </button>

      {/* Missing Info Prompts */}
      {signals.missing_info && signals.missing_info.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 p-2.5 dark:border-amber-900/60 dark:bg-amber-950/30">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-amber-800 dark:text-amber-300">
            <HelpCircle className="h-3.5 w-3.5" />
            Missing Info to Ask Customer
          </div>
          <ul className="space-y-1 text-[11px] text-amber-900 dark:text-amber-200">
            {signals.missing_info.map((q, idx) => (
              <li key={idx} className="leading-snug">• {q}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
