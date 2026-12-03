import React from 'react'
import { Clock, Database, Layers, Zap } from 'lucide-react'

export default function MetricsFooter({ triageResult, sessionStats }) {
  if (!triageResult) return null

  const secs = (triageResult.timings.total_ms / 1000).toFixed(2)

  return (
    <footer className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600 shadow-xs dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
      <div className="flex flex-wrap items-center gap-4">
        <span className="inline-flex items-center gap-1.5 font-medium">
          <Layers className="h-3.5 w-3.5 text-indigo-500" />
          Sources searched: <strong className="text-slate-900 dark:text-slate-100">{triageResult.sources_searched}</strong>
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium">
          <Database className="h-3.5 w-3.5 text-emerald-500" />
          Candidates scanned: <strong className="text-slate-900 dark:text-slate-100">{triageResult.candidates_scanned}</strong>
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium">
          <Zap className="h-3.5 w-3.5 text-amber-500" />
          Time: <strong className="font-mono text-slate-900 dark:text-slate-100">{secs}s</strong>
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium">
          <Clock className="h-3.5 w-3.5 text-sky-500" />
          Est. triage time saved:{' '}
          <strong className="text-emerald-600 dark:text-emerald-400">
            ~{triageResult.est_triage_time_saved_minutes} min
          </strong>{' '}
          <span className="text-[11px] opacity-75">(vs. manual 4-tool search)</span>
        </span>
        {sessionStats && sessionStats.count > 0 && (
          <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
            Session: {sessionStats.count} triage(s) · ~{sessionStats.minutesSaved} min saved
          </span>
        )}
      </div>
      <div className="font-mono text-[11px] text-slate-400">
        Extract {triageResult.timings.signal_extraction_ms.toFixed(0)}ms · Retrieve{' '}
        {triageResult.timings.retrieval_ms.toFixed(0)}ms · Rank{' '}
        {triageResult.timings.ranking_ms.toFixed(0)}ms · Synth{' '}
        {triageResult.timings.synthesis_ms.toFixed(0)}ms
      </div>
    </footer>
  )
}
