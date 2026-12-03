import React from 'react'
import { Sparkles, RotateCcw, Search, FileText } from 'lucide-react'

const COMPONENTS = ['', 'Gateway', 'Batch Sync', 'Reporting', 'Auth']
const VERSIONS = ['', 'v3.4', 'v3.6', 'v3.8', 'v4.0', 'v4.1', 'v4.2', 'v4.3']
const SEVERITIES = ['Sev-1', 'Sev-2', 'Sev-3', 'Sev-4']
const REGIONS = ['', 'NA', 'EMEA', 'APAC', 'LATAM']

export default function IntakePanel({
  demoTickets,
  selectedDemoId,
  onSelectDemo,
  ticketText,
  setTicketText,
  metadata,
  setMetadata,
  onAnalyze,
  onClear,
  loading,
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
            New-Case Intake
          </h2>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
        >
          <RotateCcw className="h-3 w-3" />
          Clear
        </button>
      </div>

      {/* Demo Ticket Dropdown */}
      <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
        Load Demo Scenario
      </label>
      <select
        value={selectedDemoId}
        onChange={(e) => onSelectDemo(e.target.value)}
        className="mb-3 w-full rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-2 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
      >
        <option value="">— Select a pre-built triage scenario —</option>
        {demoTickets.map((t) => (
          <option key={t.id} value={t.id}>
            {t.id} · {t.label}
          </option>
        ))}
      </select>

      {/* Free-text Customer Description */}
      <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
        Customer Problem Description
      </label>
      <textarea
        rows={5}
        value={ticketText}
        onChange={(e) => setTicketText(e.target.value)}
        onKeyDown={(e) => {
          if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && ticketText.trim() && !loading) {
            onAnalyze()
          }
        }}
        placeholder="Paste customer ticket text, symptoms, error codes, or recent upgrade notes... (Ctrl+Enter to analyze)"
        className="mb-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs leading-relaxed text-slate-800 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:placeholder-slate-500"
      />

      {/* Metadata Fields */}
      <div className="mb-3 grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Case ID
          </label>
          <input
            type="text"
            value={metadata.case_id || ''}
            onChange={(e) => setMetadata({ ...metadata, case_id: e.target.value })}
            placeholder="CASE-9104"
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 font-mono text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          />
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Severity
          </label>
          <select
            value={metadata.severity || 'Sev-2'}
            onChange={(e) => setMetadata({ ...metadata, severity: e.target.value })}
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Version
          </label>
          <select
            value={metadata.version || ''}
            onChange={(e) => setMetadata({ ...metadata, version: e.target.value })}
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 font-mono text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="">Auto-detect</option>
            {VERSIONS.filter(Boolean).map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Component
          </label>
          <select
            value={metadata.component || ''}
            onChange={(e) => setMetadata({ ...metadata, component: e.target.value })}
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="">Auto-detect</option>
            {COMPONENTS.filter(Boolean).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Region
          </label>
          <select
            value={metadata.region || ''}
            onChange={(e) => setMetadata({ ...metadata, region: e.target.value })}
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          >
            <option value="">Auto-detect / Any</option>
            {REGIONS.filter(Boolean).map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-500 dark:text-slate-400">
            Customer ID
          </label>
          <input
            type="text"
            value={metadata.customer_id || ''}
            onChange={(e) => setMetadata({ ...metadata, customer_id: e.target.value })}
            placeholder="e.g. CUST-1042"
            className="w-full rounded-md border border-slate-300 bg-slate-50 px-2 py-1.5 font-mono text-xs text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
          />
        </div>
      </div>

      <button
        type="button"
        disabled={loading || !ticketText.trim()}
        onClick={onAnalyze}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? (
          <>
            <Sparkles className="h-4 w-4 animate-spin" />
            Searching 4 Knowledge Sources...
          </>
        ) : (
          <>
            <Search className="h-4 w-4" />
            Analyze Ticket
          </>
        )}
      </button>
    </div>
  )
}
