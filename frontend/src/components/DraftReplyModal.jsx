import React, { useState } from 'react'
import { X, Copy, Check, ShieldCheck } from 'lucide-react'

export default function DraftReplyModal({ draftData, onClose }) {
  const [copied, setCopied] = useState(false)
  const [reviewed, setReviewed] = useState(false)
  const [text, setText] = useState(draftData?.draft || '')

  if (!draftData) return null

  const copyDraft = () => {
    navigator.clipboard?.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">
              Suggested Customer Reply (TSR Review Required)
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5">
          <div className="mb-3 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-bold tracking-wide text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
            {draftData.watermark}
          </div>

          <textarea
            rows={10}
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="w-full rounded-xl border border-slate-300 bg-slate-50 p-3 text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />

          <label className="mt-3 flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={reviewed}
              onChange={(e) => setReviewed(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            I have reviewed and verified these grounded steps before sending manually.
          </label>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Grounded in:{' '}
              <span className="font-mono font-semibold text-slate-700 dark:text-slate-300">
                {draftData.grounded_sources?.length ? draftData.grounded_sources.join(', ') : 'Missing-info checklist'}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={!reviewed}
                onClick={copyDraft}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? 'Copied Draft' : 'Copy Draft for Manual Review'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
