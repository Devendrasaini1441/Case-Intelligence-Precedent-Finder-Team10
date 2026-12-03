import React from 'react'
import { X, FileCode2 } from 'lucide-react'

export default function RecordDrawer({ recordData, onClose }) {
  if (!recordData) return null

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <FileCode2 className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <div>
              <h3 className="font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                {recordData.record?.id}
              </h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Source Repository: {recordData.source_type}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">
          <pre className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
            {JSON.stringify(recordData.record, null, 2)}
          </pre>
        </div>
      </div>
    </div>
  )
}
