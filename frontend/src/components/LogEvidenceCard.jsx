import React, { useState } from 'react'
import { Terminal, Clock, AlertTriangle, ChevronDown, ChevronUp, Copy, Check, GitCommit } from 'lucide-react'

export default function LogEvidenceCard({ logCorrelation }) {
  const [rawOpen, setRawOpen] = useState(false)
  const [copied, setCopied] = useState(false)

  if (!logCorrelation || !logCorrelation.sources_queried) return null

  const snippets = (logCorrelation.raw_snippets || []).slice(0, 20)
  const rawText = snippets
    .map((l) => `[${l.log_id}] ${l.timestamp_utc} ${l.severity} (${l.component}) ${l.error_signature}: ${l.message}`)
    .join('\n')

  const copyLogs = () => {
    navigator.clipboard?.writeText(rawText)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="mb-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800 dark:text-slate-200">
            Log Evidence &amp; UTC Correlation
          </h3>
        </div>
        <span className="font-mono text-[11px] text-slate-500">
          Sources: {logCorrelation.sources_queried.join(', ')} · Window:{' '}
          {logCorrelation.window_utc?.start_utc?.slice(11, 16)}–{logCorrelation.window_utc?.end_utc?.slice(11, 16)} UTC
        </span>
      </div>

      {/* Discrepancy / Empty Guardrail Note */}
      {logCorrelation.time_discrepancy_note && (
        <div
          className={`mt-2.5 flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
            logCorrelation.time_discrepancy_flagged || !logCorrelation.found
              ? 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200'
              : 'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200'
          }`}
        >
          {logCorrelation.time_discrepancy_flagged || !logCorrelation.found ? (
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <Clock className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{logCorrelation.time_discrepancy_note}</span>
        </div>
      )}

      {/* Correlated Change Events */}
      {logCorrelation.change_events && logCorrelation.change_events.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-2">
          {logCorrelation.change_events.map((ev) => (
            <div
              key={ev.event_id}
              className="inline-flex items-center gap-1.5 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-[11px] text-sky-900 dark:border-sky-900 dark:bg-sky-950/50 dark:text-sky-200"
            >
              <GitCommit className="h-3.5 w-3.5 shrink-0" />
              <span className="font-mono font-bold">{ev.event_id}</span>
              <span>({ev.timestamp_utc.slice(11, 16)} UTC): {ev.summary}</span>
            </div>
          ))}
        </div>
      )}

      {/* Deduplicated Top Error Signatures */}
      {logCorrelation.signatures && logCorrelation.signatures.length > 0 && (
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {logCorrelation.signatures.map((sig) => (
            <div
              key={sig.signature}
              className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-950"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-bold text-rose-700 dark:text-rose-400">
                  {sig.signature}
                </span>
                <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-800 dark:bg-slate-800 dark:text-slate-200">
                  {sig.count}×
                </span>
              </div>
              <div className="mt-1 font-mono text-[10px] text-slate-500">
                First: {sig.first_seen_utc} · Last: {sig.last_seen_utc}
              </div>
              <p className="mt-1 line-clamp-2 text-[11px] text-slate-600 dark:text-slate-400">
                {sig.sample_message}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Expandable Raw Log Snippet (max 20 lines, PII redacted) */}
      {snippets.length > 0 && (
        <div className="mt-3 rounded-lg border border-slate-200 bg-slate-950 text-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between px-3 py-1.5">
            <button
              type="button"
              onClick={() => setRawOpen(!rawOpen)}
              className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-200"
            >
              {rawOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              Raw Redacted Log Lines ({snippets.length})
            </button>
            <button
              type="button"
              onClick={copyLogs}
              className="inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] text-slate-300 hover:bg-slate-800"
            >
              {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
          {rawOpen && (
            <pre className="max-h-60 overflow-y-auto border-t border-slate-800 p-3 font-mono text-[10px] leading-relaxed text-emerald-300">
              {rawText}
            </pre>
          )}
        </div>
      )}
    </div>
  )
}
