import React, { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  BookOpen,
  Bug,
  Compass,
  Globe,
  History,
  MessageSquareText,
  Moon,
  ShieldCheck,
  Sun,
  LayoutGrid,
  AlertCircle,
} from 'lucide-react'
import IntakePanel from './components/IntakePanel.jsx'
import CaseContextPanel from './components/CaseContextPanel.jsx'
import SignalChips from './components/SignalChips.jsx'
import AlertBanners from './components/AlertBanners.jsx'
import TriageSummaryBar from './components/TriageSummaryBar.jsx'
import LogEvidenceCard from './components/LogEvidenceCard.jsx'
import PrecedentCard from './components/PrecedentCard.jsx'
import RecordDrawer from './components/RecordDrawer.jsx'
import DraftReplyModal from './components/DraftReplyModal.jsx'
import MetricsFooter from './components/MetricsFooter.jsx'

const API_BASE = import.meta.env.VITE_API_URL || ''

export default function App() {
  const [darkMode, setDarkMode] = useState(false)
  const [health, setHealth] = useState(null)
  const [demoTickets, setDemoTickets] = useState([])
  const [selectedDemoId, setSelectedDemoId] = useState('')
  const [ticketText, setTicketText] = useState('')
  const [metadata, setMetadata] = useState({
    case_id: '',
    severity: 'Sev-2',
    product: 'NexusCore Platform',
    version: '',
    component: '',
    region: '',
    customer_id: '',
  })

  const [signals, setSignals] = useState(null)
  const [triageResult, setTriageResult] = useState(null)
  const [activeTab, setActiveTab] = useState('all')
  const [regionFilter, setRegionFilter] = useState('ALL')
  const [sameRegionOnly, setSameRegionOnly] = useState(false)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [toast, setToast] = useState('')
  const [feedbackState, setFeedbackState] = useState({})
  const [drawerRecord, setDrawerRecord] = useState(null)
  const [draftReply, setDraftReply] = useState(null)
  const [showHowMatched, setShowHowMatched] = useState(false)
  const [expandedSections, setExpandedSections] = useState({})
  const [sessionStats, setSessionStats] = useState({ count: 0, minutesSaved: 0 })

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode)
  }, [darkMode])

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => {})

    fetch(`${API_BASE}/api/demo-tickets`)
      .then((r) => r.json())
      .then((data) => {
        const list = data.tickets || []
        setDemoTickets(list)
        if (list.length > 0) {
          const first = list[0]
          setSelectedDemoId(first.id)
          setTicketText(first.ticket_text)
          setMetadata({
            case_id: first.ticket_id,
            severity: first.severity,
            product: first.product,
            version: first.version,
            component: first.component,
            region: first.region || '',
            customer_id: first.customer_id || '',
          })
        }
      })
      .catch(() => setErrorMsg('Could not reach backend API. Ensure FastAPI is running on port 8000.'))
  }, [])

  const showToast = (msg) => {
    setToast(msg)
    setTimeout(() => setToast(''), 3200)
  }

  const handleSelectDemo = (demoId) => {
    setSelectedDemoId(demoId)
    const found = demoTickets.find((t) => t.id === demoId)
    if (!found) return
    setTicketText(found.ticket_text)
    setMetadata({
      case_id: found.ticket_id,
      severity: found.severity,
      product: found.product,
      version: found.version,
      component: found.component,
      region: found.region || '',
      customer_id: found.customer_id || '',
    })
    setRegionFilter('ALL')
    setSameRegionOnly(false)
    setSignals(null)
    setTriageResult(null)
    setErrorMsg('')
  }

  const handleClear = () => {
    setSelectedDemoId('')
    setTicketText('')
    setMetadata({
      case_id: '',
      severity: 'Sev-2',
      product: 'NexusCore Platform',
      version: '',
      component: '',
      region: '',
      customer_id: '',
    })
    setRegionFilter('ALL')
    setSameRegionOnly(false)
    setSignals(null)
    setTriageResult(null)
    setErrorMsg('')
  }

  const runTriage = async (overrideSignals = null, nextRegionFilter = regionFilter, nextSameOnly = sameRegionOnly, nextMetadata = metadata) => {
    if (!ticketText.trim()) return
    setLoading(true)
    setErrorMsg('')
    try {
      const res = await fetch(`${API_BASE}/api/triage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticket: ticketText,
          metadata: nextMetadata,
          signals_override: overrideSignals,
          region_filter: nextRegionFilter === 'ALL' ? null : nextRegionFilter,
          same_region_only: nextSameOnly,
        }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setTriageResult(data)
      setSignals(data.signals)
      setActiveTab('all')
      setExpandedSections({})
      setSessionStats((prev) => ({
        count: prev.count + 1,
        minutesSaved: prev.minutesSaved + (data.est_triage_time_saved_minutes || 18),
      }))
    } catch (err) {
      setErrorMsg(`Triage request failed: ${err.message}`)
    } finally {
      setLoading(false)
    }
  }

  const handleResolveContextField = (field, value) => {
    const updatedMeta = {
      ...metadata,
      [field]: value,
      ...(field === 'source_version' ? { version: value } : {}),
    }
    setMetadata(updatedMeta)
    if (triageResult) {
      runTriage(null, regionFilter, sameRegionOnly, updatedMeta)
    }
  }

  const handleFeedback = async (card, action) => {
    try {
      const res = await fetch(`${API_BASE}/api/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticket_id: metadata.case_id || 'ADHOC',
          item_id: card.id,
          action,
          query_text: ticketText.slice(0, 140),
          component: signals?.component || card.component,
        }),
      })
      const data = await res.json()
      setFeedbackState((prev) => ({
        ...prev,
        [card.id]: { ...(prev[card.id] || {}), [action]: true },
      }))
      const boostTxt =
        data.new_validity_boost > 0
          ? ` (validity boost now +${data.new_validity_boost.toFixed(2)})`
          : ''
      showToast(`Recorded '${action}' for ${card.id}${boostTxt}`)
    } catch {
      showToast('Failed to save feedback')
    }
  }

  const handleLinkDuplicate = (caseId) => {
    handleFeedback({ id: caseId, component: signals?.component || '' }, 'duplicate')
  }

  const handleFlagGap = (itemId) => {
    handleFeedback({ id: itemId, component: signals?.component || '' }, 'gap')
  }

  const handleInspectCitation = async (sourceType, recordId) => {
    try {
      const res = await fetch(`${API_BASE}/api/records/${sourceType}/${recordId}`)
      if (!res.ok) throw new Error('Not found')
      const data = await res.json()
      setDrawerRecord(data)
    } catch {
      showToast(`Could not load record ${recordId}`)
    }
  }

  const handleDraftReply = async () => {
    if (!triageResult) return
    const allPrecedents = [
      ...triageResult.results.playbooks,
      ...triageResult.results.resolved_cases,
      ...triageResult.results.bugs,
    ]
    try {
      const res = await fetch(`${API_BASE}/api/draft-reply`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticket: ticketText,
          signals: triageResult.signals,
          precedents: allPrecedents,
        }),
      })
      const data = await res.json()
      setDraftReply(data)
    } catch {
      showToast('Could not generate draft reply')
    }
  }

  const counts = useMemo(() => {
    if (!triageResult) return { active: 0, bugs: 0, playbooks: 0, resolved: 0, total: 0 }
    const r = triageResult.results
    return {
      active: r.active_cases.length,
      bugs: r.bugs.length,
      playbooks: r.playbooks.length,
      resolved: r.resolved_cases.length,
      total: r.active_cases.length + r.bugs.length + r.playbooks.length + r.resolved_cases.length,
    }
  }, [triageResult])

  const tabs = [
    { id: 'all', label: 'All Briefing', count: counts.total, Icon: LayoutGrid },
    { id: 'active_cases', label: 'Active Current Cases', count: counts.active, Icon: Activity },
    { id: 'bugs', label: 'Known Bugs', count: counts.bugs, Icon: Bug },
    { id: 'playbooks', label: 'Recommended Playbooks', count: counts.playbooks, Icon: BookOpen },
    { id: 'resolved_cases', label: 'Past Resolved Cases', count: counts.resolved, Icon: History },
  ]

  const renderSection = (title, Icon, items, emptyText, defaultStepsExpanded = false) => {
    const isExpanded = !!expandedSections[title]
    const visibleItems = isExpanded ? items : items.slice(0, 2)
    const hiddenCount = Math.max(0, items.length - visibleItems.length)

    return (
      <section className="space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              {title} ({items.length})
            </h3>
          </div>
          {items.length > 2 && (
            <button
              type="button"
              onClick={() => setExpandedSections((p) => ({ ...p, [title]: !isExpanded }))}
              className="text-[11px] font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
            >
              {isExpanded ? 'Show top 2' : `Show ${hiddenCount} more`}
            </button>
          )}
        </div>
        {items.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-white/60 p-4 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-400">
            {emptyText}
          </div>
        ) : (
          <div className="space-y-3">
            {visibleItems.map((card, idx) => (
              <PrecedentCard
                key={card.id}
                card={card}
                onFeedback={handleFeedback}
                onInspectCitation={handleInspectCitation}
                feedbackState={feedbackState}
                defaultStepsExpanded={defaultStepsExpanded && idx === 0}
              />
            ))}
          </div>
        )}
      </section>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/90">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Compass className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-slate-900 dark:text-slate-100 sm:text-base">
                Case &amp; Precedent Finder Assistant
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                AI-Assisted TSR Triage Console · Grounded Multi-Source Retrieval
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {health && (
              <>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  LLM: {health.llm_mode} · {health.embedding_backend}
                </span>
                <span className="hidden rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 font-mono text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 md:inline-flex">
                  {Object.values(health.record_counts || {}).reduce((a, b) => a + b, 0)} records
                </span>
              </>
            )}

            {triageResult && (
              <button
                type="button"
                onClick={handleDraftReply}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300"
              >
                <MessageSquareText className="h-3.5 w-3.5" />
                Draft Customer Reply (TSR Approval)
              </button>
            )}

            <button
              type="button"
              onClick={() => setDarkMode(!darkMode)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              aria-label="Toggle dark mode"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl border border-emerald-300 bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* Main Split Workspace */}
      <main className="mx-auto grid max-w-[1440px] grid-cols-1 gap-6 px-4 py-5 sm:px-6 lg:grid-cols-12">
        {/* Left Panel: Intake + Editable Signal Chips */}
        <aside className="lg:col-span-4 xl:col-span-4">
          <IntakePanel
            demoTickets={demoTickets}
            selectedDemoId={selectedDemoId}
            onSelectDemo={handleSelectDemo}
            ticketText={ticketText}
            setTicketText={setTicketText}
            metadata={metadata}
            setMetadata={setMetadata}
            onAnalyze={() => runTriage(null)}
            onClear={handleClear}
            loading={loading}
          />
          <CaseContextPanel
            enrichment={triageResult?.enrichment}
            onResolveField={handleResolveContextField}
          />
          <SignalChips
            signals={signals}
            setSignals={setSignals}
            onRerun={() => runTriage(signals)}
            loading={loading}
          />
        </aside>

        {/* Main Panel: Guardrail Banners + Categorized Results */}
        <section className="lg:col-span-8 xl:col-span-8">
          {errorMsg && (
            <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-300 bg-rose-50 p-3 text-xs font-medium text-rose-800 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-200">
              <AlertCircle className="h-4 w-4 shrink-0" />
              {errorMsg}
            </div>
          )}

          {loading && (
            <div className="space-y-4">
              {[1, 2, 3].map((n) => (
                <div
                  key={n}
                  className="h-36 animate-pulse rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="h-4 w-1/3 rounded bg-slate-200 dark:bg-slate-800" />
                  <div className="mt-3 h-3 w-3/4 rounded bg-slate-100 dark:bg-slate-800/70" />
                  <div className="mt-2 h-3 w-2/3 rounded bg-slate-100 dark:bg-slate-800/70" />
                </div>
              ))}
            </div>
          )}

          {!loading && !triageResult && (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center dark:border-slate-800 dark:bg-slate-900/60">
              <Compass className="h-10 w-10 text-indigo-500 opacity-80" />
              <h2 className="mt-3 text-base font-bold text-slate-900 dark:text-slate-100">
                Ready for Multi-Source Triage
              </h2>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                Select a pre-loaded scenario from the left panel or paste a customer problem statement,
                then click <strong>Analyze Ticket</strong> to search active cases, known bugs,
                official playbooks, and historical resolutions simultaneously.
              </p>
            </div>
          )}

          {!loading && triageResult && (
            <>
              <TriageSummaryBar
                triageResult={triageResult}
                onJoinCluster={handleLinkDuplicate}
              />

              <AlertBanners
                alerts={triageResult.alerts}
                onLinkDuplicate={handleLinkDuplicate}
                onFlagGap={handleFlagGap}
              />

              <LogEvidenceCard logCorrelation={triageResult.log_correlation} />

              {/* Region Filter Bar + 7-Day Region Hotspot Mini-Panel */}
              <div className="mb-4 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-xs dark:border-slate-800 dark:bg-slate-900 md:grid-cols-12">
                <div className="flex flex-wrap items-center gap-3 md:col-span-6">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <Globe className="h-3.5 w-3.5 text-indigo-500" />
                    Region Filter:
                  </div>
                  <select
                    value={regionFilter}
                    onChange={(e) => {
                      const val = e.target.value
                      setRegionFilter(val)
                      runTriage(signals, val, sameRegionOnly)
                    }}
                    className="rounded-md border border-slate-300 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                  >
                    <option value="ALL">All Regions</option>
                    <option value="NA">NA</option>
                    <option value="EMEA">EMEA</option>
                    <option value="APAC">APAC</option>
                    <option value="LATAM">LATAM</option>
                  </select>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={sameRegionOnly}
                      onChange={(e) => {
                        const checked = e.target.checked
                        setSameRegionOnly(checked)
                        runTriage(signals, regionFilter, checked)
                      }}
                      className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                    Same region only
                  </label>
                </div>

                {triageResult.region_hotspots && (
                  <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2 text-[11px] text-slate-600 dark:border-slate-800 dark:text-slate-400 md:col-span-6 md:justify-end md:border-t-0 md:pt-0">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {triageResult.region_hotspots.region} 7d Hotspot ({triageResult.region_hotspots.total_recent_cases} cases):
                    </span>
                    {(triageResult.region_hotspots.top_components || []).slice(0, 3).map((c) => (
                      <span
                        key={c.component}
                        className="rounded bg-slate-100 px-1.5 py-0.5 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        {c.component}: {c.cases}
                      </span>
                    ))}
                    {(triageResult.region_hotspots.top_bugs || []).slice(0, 2).map((b) => (
                      <span
                        key={b.bug_id}
                        className="rounded bg-amber-50 px-1.5 py-0.5 font-mono text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                      >
                        {b.bug_id} ({b.cases})
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Enhancement 2: Layered Vocabulary-Gap "How We Matched" Debug Expander */}
              {triageResult.query_expansion_debug && triageResult.query_expansion_debug.length > 0 && (
                <div className="mb-4 rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
                  <button
                    type="button"
                    onClick={() => setShowHowMatched(!showHowMatched)}
                    className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    <span>How We Matched — Layered Vocabulary-Gap Debug ({triageResult.query_expansion_debug.length} layers)</span>
                    <span className="text-[11px] font-normal text-indigo-600 dark:text-indigo-400">
                      {showHowMatched ? 'Hide layers' : 'Inspect layers'}
                    </span>
                  </button>
                  {showHowMatched && (
                    <div className="grid grid-cols-1 gap-2 border-t border-slate-100 p-3 text-[11px] dark:border-slate-800 sm:grid-cols-2">
                      {triageResult.query_expansion_debug.map((item, i) => (
                        <div key={i} className="rounded-lg border border-slate-100 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950">
                          <div className="flex items-center justify-between font-semibold text-slate-800 dark:text-slate-200">
                            <span>{item.layer}</span>
                            <span className={item.enabled ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'}>
                              {item.enabled ? 'active' : 'skipped'}
                            </span>
                          </div>
                          {item.matched_phrases && item.matched_phrases.length > 0 && (
                            <div className="mt-1 text-slate-500">
                              Phrases: <span className="font-mono">{item.matched_phrases.join(', ')}</span>
                            </div>
                          )}
                          <div className="mt-1 font-mono text-[10px] text-slate-600 dark:text-slate-400">
                            {item.contributed && item.contributed.length > 0
                              ? item.contributed.join(' · ')
                              : 'No extra terms added'}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Confidence Header + Category Tabs */}
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                <div className="flex flex-wrap gap-1.5">
                  {tabs.map(({ id, label, count, Icon }) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setActiveTab(id)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        activeTab === id
                          ? 'bg-indigo-600 text-white shadow-xs'
                          : 'bg-white text-slate-600 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {label}
                      <span
                        className={`rounded-full px-1.5 py-0.2 text-[10px] font-bold ${
                          activeTab === id
                            ? 'bg-indigo-500 text-white'
                            : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                        }`}
                      >
                        {count}
                      </span>
                    </button>
                  ))}
                </div>

                <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  Overall Confidence:{' '}
                  <strong className="font-mono text-slate-900 dark:text-slate-100">
                    {Math.round(triageResult.overall_confidence * 100)}% ({triageResult.overall_confidence_label})
                  </strong>
                </div>
              </div>

              {/* Results Sections */}
              <div className="space-y-6">
                {(activeTab === 'all' || activeTab === 'active_cases') &&
                  (triageResult.results.active_cases.length > 0 || activeTab === 'active_cases') &&
                  renderSection(
                    'Active Current Cases',
                    Activity,
                    triageResult.results.active_cases,
                    'No concurrent open peer cases matched this issue.',
                  )}

                {(activeTab === 'all' || activeTab === 'bugs') &&
                  renderSection(
                    'Known Engineering Bugs',
                    Bug,
                    triageResult.results.bugs,
                    triageResult.is_novel_issue
                      ? 'Suppressed in Novel Issue mode (no confident matching bug; zero fabricated root causes).'
                      : 'No matching engineering bugs found above relevance threshold.',
                  )}

                {(activeTab === 'all' || activeTab === 'playbooks') &&
                  renderSection(
                    'Recommended Playbooks',
                    BookOpen,
                    triageResult.results.playbooks,
                    'No matching playbooks found.',
                    true,
                  )}

                {(activeTab === 'all' || activeTab === 'resolved_cases') &&
                  renderSection(
                    'Past Resolved Cases',
                    History,
                    triageResult.results.resolved_cases,
                    triageResult.is_novel_issue
                      ? 'Suppressed in Novel Issue mode (no confident historical precedent).'
                      : 'No matching historical cases found.',
                  )}
              </div>

              <MetricsFooter triageResult={triageResult} sessionStats={sessionStats} />
            </>
          )}
        </section>
      </main>

      <RecordDrawer recordData={drawerRecord} onClose={() => setDrawerRecord(null)} />
      <DraftReplyModal draftData={draftReply} onClose={() => setDraftReply(null)} />
    </div>
  )
}
