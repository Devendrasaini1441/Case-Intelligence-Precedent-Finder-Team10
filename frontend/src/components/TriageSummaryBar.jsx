import React, { useState } from 'react'
import {
  Zap,
  Send,
  Clock,
  Copy,
  Check,
  Users,
  HelpCircle,
  AlertOctagon,
  ChevronDown,
  ChevronUp,
} from 'lucide-react'

export default function TriageSummaryBar({ triageResult, onJoinCluster }) {
  const [tab, setTab] = useState('summary')
  const [copiedEsc, setCopiedEsc] = useState(false)
  const [copiedGap, setCopiedGap] = useState(false)

  if (!triageResult || !triageResult.triage_summary) return null

  const sum = triageResult.triage_summary
  const confExp = triageResult.confidence_explanation || {}
  const esc = triageResult.escalation_draft
  const timeline = triageResult.timeline_utc || []
  const clusters = triageResult.cluster_groups || []
  const gaps = triageResult.info_gap_checklist || []
  const recurringGap = triageResult.recurring_gap_alert

  return (
    <div className="mb-4 rounded-xl border border-indigo-200 bg-white p-4 shadow-sm dark:border-indigo-900/70 dark:bg-slate-900">
      {/* Header + Sub-View Pills */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Zap className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-indigo-900 dark:text-indigo-200">
            Triage Summary &amp; TSR Workspace
          </h2>
        </div>

        <div className="flex flex-wrap gap-1">
          {[
            { id: 'summary', label: 'TL;DR' },
            { id: 'timeline', label: `UTC Timeline (${timeline.length})` },
            { id: 'gaps', label: `Info Gaps (${gaps.length})` },
            ...(clusters.length > 0 ? [{ id: 'clusters', label: `Clusters (${clusters.length})` }] : []),
            ...(esc ? [{ id: 'escalation', label: 'Escalation Draft' }] : []),
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                tab === item.id
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* 6.9 Recurring Unmatched Gap Alert */}
      {recurringGap && (
        <div className="mb-3 rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 font-bold">
              <AlertOctagon className="h-4 w-4 text-amber-600" />
              {recurringGap.title}
            </div>
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(recurringGap.draft_request)
                setCopiedGap(true)
                setTimeout(() => setCopiedGap(false), 1500)
              }}
              className="rounded bg-amber-600 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-amber-700"
            >
              {copiedGap ? 'Copied Draft' : 'Copy Bug/Gap Draft'}
            </button>
          </div>
        </div>
      )}

      {/* 6.1 4-line TL;DR + 6.8 Confidence Explanation */}
      {tab === 'summary' && (
        <div className="space-y-2.5">
          <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-950">
              <div className="text-[10px] font-semibold uppercase text-slate-400">Probable Category</div>
              <div className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">{sum.probable_category}</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-950">
              <div className="text-[10px] font-semibold uppercase text-slate-400">Probable Cause</div>
              <div className="mt-0.5 font-medium text-slate-800 dark:text-slate-200">{sum.probable_cause}</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-950">
              <div className="text-[10px] font-semibold uppercase text-slate-400">Best Next Action</div>
              <div className="mt-0.5 font-medium text-indigo-700 dark:text-indigo-300">{sum.best_next_action}</div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-950">
              <div className="text-[10px] font-semibold uppercase text-slate-400">Escalation Recommendation</div>
              <div className="mt-0.5 font-medium text-slate-800 dark:text-slate-200">{sum.escalation_recommendation}</div>
            </div>
          </div>

          {/* 6.8 Why I'm confident / not confident */}
          {confExp.factors && confExp.factors.length > 0 && (
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 text-[11px] dark:border-slate-800 dark:bg-slate-950">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-slate-700 dark:text-slate-300">
                  Confidence Rationale: <span className="font-normal">{confExp.summary}</span>
                </span>
              </div>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {confExp.factors.map((f) => (
                  <span key={f.name} className="rounded bg-white px-2 py-0.5 font-mono text-[10px] text-slate-700 shadow-2xs dark:bg-slate-900 dark:text-slate-300">
                    {f.name}: {Math.round(f.value * 100)}%
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 6.5 UTC Case Timeline */}
      {tab === 'timeline' && (
        <div className="space-y-1.5">
          {timeline.map((ev, i) => (
            <div key={i} className="flex items-start gap-2.5 rounded-lg bg-slate-50 px-3 py-1.5 text-xs dark:bg-slate-950">
              <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" />
              <span className="shrink-0 font-mono text-[11px] font-bold text-slate-700 dark:text-slate-300">
                {ev.timestamp_utc}
              </span>
              <span className="text-slate-600 dark:text-slate-400">{ev.label}</span>
            </div>
          ))}
        </div>
      )}

      {/* 6.4 Prioritized Info-Gap Checklist */}
      {tab === 'gaps' && (
        <div className="space-y-1.5">
          {gaps.length === 0 ? (
            <div className="text-xs text-slate-500">All high-priority diagnostic fields are populated.</div>
          ) : (
            gaps.map((g, i) => (
              <div key={i} className="flex items-start justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs dark:bg-slate-950">
                <div className="flex items-start gap-2">
                  <HelpCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
                  <div>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">{g.field}: </span>
                    <span className="text-slate-600 dark:text-slate-400">{g.question}</span>
                  </div>
                </div>
                <span
                  className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold ${
                    g.priority === 'High'
                      ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                      : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                  }`}
                >
                  {g.priority}
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {/* 6.6 Duplicate & Cluster View */}
      {tab === 'clusters' && (
        <div className="space-y-2">
          {clusters.map((cl, i) => (
            <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-rose-500" />
                <div>
                  <span className="font-semibold text-slate-900 dark:text-slate-100">
                    {cl.component} · {cl.version} · {cl.region}
                  </span>
                  <div className="text-[11px] text-slate-500">
                    {cl.case_count} active customer(s): {cl.case_ids.join(', ')} · TSRs: {cl.tsrs.join(', ')}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => onJoinCluster(cl.case_ids[0])}
                className="rounded-md bg-rose-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-rose-700"
              >
                Join / Coordinate
              </button>
            </div>
          ))}
        </div>
      )}

      {/* 6.2 Escalation Assistant */}
      {tab === 'escalation' && esc && (
        <div>
          <div className="mb-2 rounded-md border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
            {esc.watermark}
          </div>
          <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
            {esc.draft}
          </pre>
          <button
            type="button"
            onClick={() => {
              navigator.clipboard?.writeText(esc.draft)
              setCopiedEsc(true)
              setTimeout(() => setCopiedEsc(false), 1500)
            }}
            className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            {copiedEsc ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedEsc ? 'Copied Escalation Note' : 'Copy Escalation Draft'}
          </button>
        </div>
      )}
    </div>
  )
}
