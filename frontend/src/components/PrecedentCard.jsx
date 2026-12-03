import React, { useState } from 'react'
import {
  Activity,
  BookOpen,
  Bug,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Check,
  ExternalLink,
  Flag,
  History,
  Link2,
  ShieldAlert,
  SlidersHorizontal,
  ThumbsUp,
  AlertCircle,
} from 'lucide-react'

const SOURCE_META = {
  open_cases: { label: 'Active Case', Icon: Activity, color: 'text-rose-600 dark:text-rose-400', bg: 'bg-rose-50 dark:bg-rose-950/50' },
  bugs: { label: 'Known Bug', Icon: Bug, color: 'text-amber-600 dark:text-amber-400', bg: 'bg-amber-50 dark:bg-amber-950/50' },
  playbooks: { label: 'Playbook', Icon: BookOpen, color: 'text-indigo-600 dark:text-indigo-400', bg: 'bg-indigo-50 dark:bg-indigo-950/50' },
  resolved_cases: { label: 'Resolved Case', Icon: History, color: 'text-emerald-600 dark:text-emerald-400', bg: 'bg-emerald-50 dark:bg-emerald-950/50' },
}

function highlightTerms(text, terms) {
  if (!text || !terms || terms.length === 0) return text
  const cleanTerms = terms
    .filter((t) => t && t.length >= 3)
    .slice(0, 8)
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  if (cleanTerms.length === 0) return text

  const regex = new RegExp(`(${cleanTerms.join('|')})`, 'gi')
  const parts = text.split(regex)
  return parts.map((part, idx) =>
    regex.test(part) ? (
      <mark
        key={idx}
        className="rounded bg-indigo-100 px-1 py-0.5 font-medium text-indigo-900 dark:bg-indigo-900/70 dark:text-indigo-200"
      >
        {part}
      </mark>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    ),
  )
}

function ScoreBar({ label, value, negative = false }) {
  const pct = Math.round(Math.min(100, Math.max(0, value * 100)))
  return (
    <div className="flex items-center gap-2 text-[11px]">
      <span className="w-28 shrink-0 text-slate-500 dark:text-slate-400">{label}</span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div
          className={`h-full rounded-full ${negative ? 'bg-rose-500' : 'bg-indigo-500'}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="w-10 text-right font-mono text-slate-700 dark:text-slate-300">
        {negative ? `-${value.toFixed(2)}` : value.toFixed(2)}
      </span>
    </div>
  )
}

export default function PrecedentCard({
  card,
  onFeedback,
  onInspectCitation,
  feedbackState,
  defaultStepsExpanded = false,
}) {
  const [stepsOpen, setStepsOpen] = useState(defaultStepsExpanded)
  const [scoresOpen, setScoresOpen] = useState(false)
  const [whyExpanded, setWhyExpanded] = useState(false)
  const [checkedSteps, setCheckedSteps] = useState({})
  const [copiedIdx, setCopiedIdx] = useState(null)

  const srcInfo = SOURCE_META[card.source_type] || SOURCE_META.resolved_cases
  const SourceIcon = srcInfo.Icon
  const confPct = Math.round(card.confidence * 100)

  const confBadgeClass =
    card.confidence_label === 'High'
      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
      : card.confidence_label === 'Medium'
        ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
        : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'

  const verBadgeClass =
    card.version_compatibility === 'exact'
      ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300'
      : card.version_compatibility === 'mismatch'
        ? 'border-rose-300 bg-rose-100 text-rose-800 dark:border-rose-800 dark:bg-rose-950/70 dark:text-rose-200'
        : 'border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'

  const regBadgeClass =
    card.region_match === 'same'
      ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300'
      : card.region_match === 'adjacent' || card.region_match === 'global'
        ? 'border-sky-200 bg-sky-50 text-sky-700 dark:border-sky-900 dark:bg-sky-950/50 dark:text-sky-300'
        : 'border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'

  const validityBadgeClass = card.unverified_warning
    ? 'border-amber-300 bg-amber-100 text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200'
    : 'border-indigo-200 bg-indigo-50 text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-300'

  const handleCopy = (txt, idx) => {
    navigator.clipboard?.writeText(txt)
    setCopiedIdx(idx)
    setTimeout(() => setCopiedIdx(null), 1500)
  }

  const toggleStep = (idx) => {
    setCheckedSteps((prev) => ({ ...prev, [idx]: !prev[idx] }))
  }

  const sb = card.score_breakdown

  return (
    <div
      className={`rounded-xl border bg-white p-4 shadow-sm transition hover:shadow-md dark:bg-slate-900 ${
        card.version_compatibility === 'mismatch'
          ? 'border-rose-300 dark:border-rose-800/80'
          : card.unverified_warning
            ? 'border-amber-200 dark:border-amber-900/70'
            : 'border-slate-200 dark:border-slate-800'
      }`}
    >
      {/* Header Row */}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-start gap-2.5">
          <div className={`mt-0.5 rounded-lg p-1.5 ${srcInfo.bg} ${srcInfo.color}`}>
            <SourceIcon className="h-4 w-4" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => onInspectCitation(card.source_type, card.id)}
                className="font-mono text-xs font-bold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                {card.id}
              </button>
              <span className="text-[11px] font-medium text-slate-400">•</span>
              <span className="text-[11px] font-medium text-slate-600 dark:text-slate-400">
                {card.component}
              </span>
              {card.source_type === 'open_cases' && card.metadata?.assigned_tsr && (
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  TSR: {card.metadata.assigned_tsr}
                </span>
              )}
            </div>
            <h4 className="mt-0.5 text-sm font-semibold leading-snug text-slate-900 dark:text-slate-100">
              {card.title}
            </h4>
          </div>
        </div>

        {/* Confidence Badge + Bar */}
        <div className="flex flex-col items-end gap-1">
          <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${confBadgeClass}`}>
            {confPct}% · {card.confidence_label}
          </span>
          <div className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              className={`h-full rounded-full ${
                card.confidence_label === 'High'
                  ? 'bg-emerald-500'
                  : card.confidence_label === 'Medium'
                    ? 'bg-amber-500'
                    : 'bg-slate-400'
              }`}
              style={{ width: `${confPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Status & Version Badges */}
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <span className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${validityBadgeClass}`}>
          {card.resolution_validity_label}
        </span>

        <span className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium ${verBadgeClass}`}>
          {card.version_compatibility === 'exact' && `Exact Version (${card.applicable_versions.join(', ')})`}
          {card.version_compatibility === 'compatible' && `Compatible (${card.applicable_versions.join(', ')})`}
          {card.version_compatibility === 'mismatch' && `VERSION MISMATCH (${card.applicable_versions.join(', ')})`}
          {card.version_compatibility === 'unknown' && `Versions: ${card.applicable_versions.join(', ') || 'Unspecified'}`}
        </span>

        {card.fixed_in_version && (
          <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
            Fixed in {card.fixed_in_version}
          </span>
        )}

        <span className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${regBadgeClass}`}>
          {card.region_match === 'same' && `Same region ✔ (${card.region})`}
          {card.region_match === 'adjacent' && `Adjacent region (${card.region})`}
          {card.region_match === 'global' && 'Global'}
          {card.region_match === 'different' && `Different region (${card.region})`}
          {card.region_match === 'unknown' && `Region: ${card.region || 'GLOBAL'}`}
        </span>

        {card.customer_rating != null && (
          <span className="rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300">
            Resolved {card.fix_reused_count || 0}× · avg ⭐{card.customer_rating.toFixed(1)}
          </span>
        )}

        {card.quality_badge && (
          <span
            className={`rounded-md border px-2 py-0.5 text-[11px] font-semibold ${
              card.quality_badge === 'Proven fix'
                ? 'border-emerald-300 bg-emerald-100 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300'
                : 'border-amber-300 bg-amber-100 text-amber-900 dark:border-amber-800 dark:bg-amber-950/70 dark:text-amber-200'
            }`}
          >
            {card.quality_badge}
          </span>
        )}

        {card.metadata?.linked_bug && (
          <button
            type="button"
            onClick={() => onInspectCitation('bugs', card.metadata.linked_bug)}
            className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-indigo-600 hover:bg-indigo-50 dark:border-slate-700 dark:bg-slate-800 dark:text-indigo-400"
          >
            Linked: {card.metadata.linked_bug}
          </button>
        )}
      </div>

      {/* Explicit Guardrail Warnings */}
      {card.version_warning && (
        <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-2 text-xs text-rose-900 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400" />
          <span>{card.version_warning}</span>
        </div>
      )}

      {card.unverified_warning && (
        <div className="mt-2 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-900 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
          <span>{card.unverified_warning}</span>
        </div>
      )}

      {card.safety_flags && card.safety_flags.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {card.safety_flags.map((flag, i) => (
            <span
              key={i}
              className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200"
            >
              ⚠ {flag}
            </span>
          ))}
        </div>
      )}

      {/* Why Matched */}
      <div className="mt-3">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Why This Matched
        </div>
        <p
          onClick={() => setWhyExpanded(!whyExpanded)}
          className={`mt-1 cursor-pointer text-xs leading-relaxed text-slate-700 dark:text-slate-300 ${
            whyExpanded ? '' : 'line-clamp-3-custom'
          }`}
          title="Click to expand/collapse"
        >
          {highlightTerms(card.why_matched, card.matched_terms)}
        </p>
      </div>

      {/* Differences to Watch */}
      {card.key_differences_to_watch && card.key_differences_to_watch.length > 0 && (
        <div className="mt-2.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Differences to Watch
          </div>
          <ul className="mt-1 space-y-0.5 text-xs text-slate-600 dark:text-slate-400">
            {card.key_differences_to_watch.slice(0, 2).map((d, i) => (
              <li key={i} className="leading-snug">• {d}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Collapsible Next Steps Checklist */}
      {card.next_steps && card.next_steps.length > 0 && (
        <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/60">
          <button
            type="button"
            onClick={() => setStepsOpen(!stepsOpen)}
            className="flex w-full items-center justify-between px-3 py-2 text-xs font-semibold text-slate-800 dark:text-slate-200"
          >
            <span>Next Steps Checklist ({card.next_steps.length})</span>
            {stepsOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
          {stepsOpen && (
            <div className="space-y-2 border-t border-slate-200 px-3 py-2.5 dark:border-slate-800">
              {card.next_steps.map((step, i) => {
                const isCmd = /nexusctl|nexus-cli|nexus-auth|nexus-diag|systemctl|chronyc|tcpdump|grep|journalctl|=/.test(step)
                return (
                  <div key={i} className="flex items-start justify-between gap-2 text-xs">
                    <label className="flex cursor-pointer items-start gap-2">
                      <input
                        type="checkbox"
                        checked={!!checkedSteps[i]}
                        onChange={() => toggleStep(i)}
                        className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span
                        className={`${
                          checkedSteps[i] ? 'line-through opacity-50' : ''
                        } ${isCmd ? 'font-mono text-[11px] text-slate-800 dark:text-slate-200' : 'text-slate-700 dark:text-slate-300'}`}
                      >
                        {step}
                      </span>
                    </label>
                    {isCmd && (
                      <button
                        type="button"
                        onClick={() => handleCopy(step, i)}
                        className="shrink-0 rounded p-1 text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                        title="Copy step/command"
                      >
                        {copiedIdx === i ? (
                          <Check className="h-3.5 w-3.5 text-emerald-500" />
                        ) : (
                          <Copy className="h-3.5 w-3.5" />
                        )}
                      </button>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* Citations + Score Breakdown Toggle */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-1.5">
          {card.citations.map((cit, idx) => (
            <button
              key={`${cit.source_id}-${idx}`}
              type="button"
              onClick={() => onInspectCitation(cit.source_type, cit.source_id)}
              className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-medium text-slate-700 hover:bg-indigo-100 hover:text-indigo-800 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-indigo-950 dark:hover:text-indigo-300"
            >
              {cit.source_id} · {cit.field}
              <ExternalLink className="h-2.5 w-2.5" />
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setScoresOpen(!scoresOpen)}
          className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-indigo-600 dark:text-slate-400 dark:hover:text-indigo-400"
        >
          <SlidersHorizontal className="h-3 w-3" />
          Score breakdown
        </button>
      </div>

      {scoresOpen && (
        <div className="mt-2 space-y-1.5 rounded-lg border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-950">
          <ScoreBar label="Semantic" value={sb.semantic} />
          <ScoreBar label="Lexical / Error" value={sb.lexical} />
          <ScoreBar label="Version Fit" value={sb.version_alignment} />
          <ScoreBar label="Validity" value={sb.resolution_validity} />
          <ScoreBar label="Quality / CSAT" value={sb.resolution_quality || 0} />
          <ScoreBar label="Region Match" value={sb.region_alignment || 0} />
          {card.source_type === 'open_cases' && <ScoreBar label="Recency" value={sb.recency} />}
          {sb.component_boost > 0 && <ScoreBar label="Component Boost" value={sb.component_boost} />}
          {sb.category_boost > 0 && <ScoreBar label="Category Boost" value={sb.category_boost} />}
          {sb.log_signature_boost > 0 && <ScoreBar label="Log Signature" value={sb.log_signature_boost} />}
          {sb.feedback_boost > 0 && <ScoreBar label="Feedback Boost" value={sb.feedback_boost} />}
          {sb.bridge_boost > 0 && <ScoreBar label="Case->Bug Bridge" value={sb.bridge_boost} />}
          {sb.learned_boost > 0 && <ScoreBar label="Learned Boost" value={sb.learned_boost} />}
          {sb.version_penalty > 0 && <ScoreBar label="Version Penalty" value={sb.version_penalty} negative />}
          <div className="flex justify-between border-t border-slate-200 pt-1 text-[11px] font-bold text-slate-800 dark:border-slate-800 dark:text-slate-200">
            <span>Final Hybrid Score</span>
            <span className="font-mono">{sb.final_score.toFixed(4)}</span>
          </div>
        </div>
      )}

      {/* Action Buttons */}
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => onFeedback(card, 'helpful')}
          className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
            feedbackState?.[card.id]?.helpful
              ? 'border-indigo-400 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300'
              : 'border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800'
          }`}
        >
          <ThumbsUp className="h-3 w-3" /> Helpful
        </button>
        <button
          type="button"
          onClick={() => onFeedback(card, 'confirmed_fix')}
          className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
            feedbackState?.[card.id]?.confirmed_fix
              ? 'border-emerald-400 bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
              : 'border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800'
          }`}
        >
          <CheckCircle2 className="h-3 w-3" /> Confirmed Fix
        </button>
        <button
          type="button"
          onClick={() => onFeedback(card, 'duplicate')}
          className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
            feedbackState?.[card.id]?.duplicate
              ? 'border-sky-400 bg-sky-50 text-sky-700 dark:bg-sky-950 dark:text-sky-300'
              : 'border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800'
          }`}
        >
          <Link2 className="h-3 w-3" /> Link Duplicate
        </button>
        <button
          type="button"
          onClick={() => onFeedback(card, 'gap')}
          className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
            feedbackState?.[card.id]?.gap
              ? 'border-amber-400 bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
              : 'border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800'
          }`}
        >
          <Flag className="h-3 w-3" /> Flag Gap
        </button>
      </div>
    </div>
  )
}
