"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Copy,
  FileAudio,
  Package,
  Sparkles,
  Volume2,
} from "lucide-react";
import { getAudioSrc } from "@/lib/api";
import { formatDateTime, formatFileSize } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { CategoryBadge } from "./CategoryBadge";
import { PriorityBadge } from "./PriorityBadge";
import { StatusBadge } from "./StatusBadge";

export function AnalysisResultCard({
  complaint,
  onSubmitAnother,
}: {
  complaint: Complaint;
  onSubmitAnother: () => void;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(complaint.transcript);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
      <div className="px-6 py-5 bg-emerald-50/70 border-b border-emerald-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0">
            <CheckCircle2 className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Complaint Analyzed &amp; Logged
            </h2>
            <p className="text-sm text-slate-600">
              Reference ID: <code className="font-mono text-xs bg-white px-1.5 py-0.5 rounded border border-emerald-200">{complaint.id.slice(0, 8)}</code>
              {" · "}
              {formatDateTime(complaint.created_at)}
            </p>
          </div>
        </div>
        <StatusBadge status={complaint.status} size="md" />
      </div>

      <div className="p-6 space-y-6">
        {/* Extracted Structured Classification */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500 uppercase tracking-wide mb-2">
              <Package className="w-3.5 h-3.5" />
              <span>Identified Product</span>
            </div>
            <p className="text-base font-semibold text-slate-900">
              {complaint.product}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500 uppercase tracking-wide mb-2">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Complaint Category</span>
            </div>
            <CategoryBadge category={complaint.category} size="md" />
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500 uppercase tracking-wide mb-2">
              <span>Assigned Priority</span>
            </div>
            <PriorityBadge priority={complaint.priority} size="md" />
            {complaint.priority_reason && (
              <p className="mt-2 text-xs text-slate-600 leading-relaxed">
                {complaint.priority_reason}
              </p>
            )}
          </div>
        </div>

        {/* Complaint Summary */}
        <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-indigo-700 mb-2">
            AI Complaint Summary
          </h3>
          <p className="text-sm sm:text-base text-slate-800 leading-relaxed">
            {complaint.summary}
          </p>
        </div>

        {/* Audio Player */}
        <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
          <div className="flex items-center justify-between gap-2 text-sm">
            <div className="flex items-center gap-2 font-medium text-slate-800 min-w-0">
              <Volume2 className="w-4 h-4 text-indigo-600 shrink-0" />
              <span className="truncate">{complaint.original_filename}</span>
            </div>
            <span className="inline-flex items-center gap-1 text-xs text-slate-500 shrink-0">
              <FileAudio className="w-3.5 h-3.5" />
              {formatFileSize(complaint.file_size_bytes)}
            </span>
          </div>
          <audio
            controls
            preload="metadata"
            src={getAudioSrc(complaint.audio_url)}
            className="w-full"
          />
        </div>

        {/* Transcript */}
        <div className="rounded-xl border border-slate-200 p-5">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Speech-to-Text Transcript
              </h3>
              <p className="text-xs text-slate-500">
                STT: {complaint.stt_provider}
                {complaint.detected_language
                  ? ` · Language: ${complaint.detected_language.toUpperCase()}`
                  : ""}
                {" · "}LLM: {complaint.llm_provider}
              </p>
            </div>
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-600 bg-slate-100 hover:bg-slate-200 transition-colors"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-600" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>Copy</span>
                </>
              )}
            </button>
          </div>
          <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-wrap bg-slate-50 border border-slate-100 rounded-lg p-4">
            {complaint.transcript}
          </p>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <button
            type="button"
            onClick={onSubmitAnother}
            className="px-4 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
          >
            Submit Another Recording
          </button>
          <div className="flex items-center gap-3">
            <Link
              href={`/complaints/${complaint.id}`}
              className="px-4 py-2.5 rounded-xl border border-indigo-200 bg-indigo-50 text-sm font-semibold text-indigo-700 hover:bg-indigo-100 transition-colors"
            >
              Open Full Record
            </Link>
            <Link
              href="/admin"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition-colors"
            >
              <span>View in Admin Dashboard</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
