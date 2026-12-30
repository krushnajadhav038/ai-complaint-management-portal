"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Check,
  Copy,
  ExternalLink,
  FileAudio,
  Loader2,
  Package,
  Save,
  Trash2,
  User,
  Volume2,
  X,
} from "lucide-react";
import { deleteComplaint, getAudioSrc, updateComplaintStatus } from "@/lib/api";
import { formatDateTime, formatFileSize } from "@/lib/format";
import {
  COMPLAINT_STATUSES,
  type Complaint,
  type ComplaintStatus,
} from "@/lib/types";
import { CategoryBadge } from "./CategoryBadge";
import { PriorityBadge } from "./PriorityBadge";
import { StatusBadge } from "./StatusBadge";

export function ComplaintDrawer({
  complaint,
  onClose,
  onUpdated,
  onDeleted,
}: {
  complaint: Complaint | null;
  onClose: () => void;
  onUpdated: (updated: Complaint) => void;
  onDeleted: (deletedId: string) => void;
}) {
  const [status, setStatus] = useState<ComplaintStatus>("Pending");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [copied, setCopied] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (complaint) {
      setStatus(complaint.status);
      setNotes(complaint.admin_notes || "");
      setMessage(null);
      setError(null);
    }
  }, [complaint]);

  useEffect(() => {
    if (!complaint) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [complaint, onClose]);

  if (!complaint) return null;

  const handleSave = async () => {
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await updateComplaintStatus(complaint.id, status, notes);
      onUpdated(updated);
      setMessage("Saved successfully.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update complaint.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    const confirmed = window.confirm(
      `Delete complaint for "${complaint.product}" and its audio recording permanently?`
    );
    if (!confirmed) return;
    setDeleting(true);
    setError(null);
    try {
      await deleteComplaint(complaint.id);
      onDeleted(complaint.id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete complaint.");
    } finally {
      setDeleting(false);
    }
  };

  const handleCopyTranscript = async () => {
    try {
      await navigator.clipboard.writeText(complaint.transcript);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="fixed inset-0 bg-slate-900/40 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className="relative z-10 w-full max-w-xl bg-white h-full shadow-2xl flex flex-col border-l border-slate-200">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <Package className="w-4 h-4 text-indigo-600 shrink-0" />
              <h2 className="text-lg font-semibold text-slate-900 truncate">
                {complaint.product}
              </h2>
            </div>
            <p className="text-xs text-slate-500">
              ID: <code className="font-mono">{complaint.id}</code> ·{" "}
              {formatDateTime(complaint.created_at)}
            </p>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            <Link
              href={`/complaints/${complaint.id}`}
              className="p-2 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
              title="Open full page"
            >
              <ExternalLink className="w-4 h-4" />
            </Link>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors"
              aria-label="Close panel"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Scrollable body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Badges */}
          <div className="flex flex-wrap items-center gap-2">
            <CategoryBadge category={complaint.category} size="md" />
            <PriorityBadge priority={complaint.priority} size="md" />
            <StatusBadge status={complaint.status} size="md" />
          </div>

          {/* Summary */}
          <div className="rounded-xl bg-indigo-50/50 border border-indigo-100 p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-indigo-700">
              AI Summary
            </h3>
            <p className="text-sm text-slate-800 leading-relaxed">
              {complaint.summary}
            </p>
            {complaint.priority_reason && (
              <p className="text-xs text-slate-600 pt-1 border-t border-indigo-100/80">
                <strong className="font-semibold">Priority rationale:</strong>{" "}
                {complaint.priority_reason}
              </p>
            )}
          </div>

          {/* Audio Player */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800 min-w-0">
                <Volume2 className="w-4 h-4 text-indigo-600 shrink-0" />
                <span className="truncate">{complaint.original_filename}</span>
              </span>
              <span className="inline-flex items-center gap-1 text-slate-500 shrink-0">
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
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Original Transcript
              </h3>
              <button
                type="button"
                onClick={handleCopyTranscript}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium text-slate-600 bg-slate-100 hover:bg-slate-200 transition-colors"
              >
                {copied ? (
                  <>
                    <Check className="w-3.5 h-3.5 text-emerald-600" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </>
                )}
              </button>
            </div>
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-700 leading-relaxed whitespace-pre-wrap">
              {complaint.transcript}
            </div>
            <p className="text-[11px] text-slate-500">
              STT: {complaint.stt_provider}
              {complaint.detected_language
                ? ` (${complaint.detected_language.toUpperCase()})`
                : ""}
              {" · "}LLM: {complaint.llm_provider}
            </p>
          </div>

          {/* Customer Metadata */}
          {(complaint.customer_name ||
            complaint.customer_email ||
            complaint.order_reference) && (
            <div className="rounded-xl border border-slate-200 p-4 space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <User className="w-3.5 h-3.5" />
                <span>Customer Context</span>
              </div>
              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm">
                {complaint.customer_name && (
                  <div>
                    <dt className="text-xs text-slate-500">Name</dt>
                    <dd className="font-medium text-slate-800">
                      {complaint.customer_name}
                    </dd>
                  </div>
                )}
                {complaint.customer_email && (
                  <div>
                    <dt className="text-xs text-slate-500">Email</dt>
                    <dd className="font-medium text-slate-800">
                      {complaint.customer_email}
                    </dd>
                  </div>
                )}
                {complaint.order_reference && (
                  <div>
                    <dt className="text-xs text-slate-500">Order Ref</dt>
                    <dd className="font-mono text-xs font-medium text-slate-800">
                      {complaint.order_reference}
                    </dd>
                  </div>
                )}
              </dl>
            </div>
          )}

          {/* Workflow Status Editor */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Update Complaint Status
            </h3>
            <div className="grid grid-cols-3 gap-2">
              {COMPLAINT_STATUSES.map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setStatus(option)}
                  className={`px-3 py-2 rounded-lg text-xs font-semibold border transition-colors ${
                    status === option
                      ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                      : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  {option}
                </button>
              ))}
            </div>
            <div>
              <label
                htmlFor="drawer_admin_notes"
                className="block text-xs font-medium text-slate-600 mb-1"
              >
                Internal Admin Notes
              </label>
              <textarea
                id="drawer_admin_notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Add investigation updates, replacement tracking number, or resolution summary…"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            {message && (
              <p className="text-xs font-medium text-emerald-700">{message}</p>
            )}
            {error && (
              <p className="text-xs font-medium text-red-700">{error}</p>
            )}
          </div>
        </div>

        {/* Footer actions */}
        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleting || saving}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold text-red-600 hover:bg-red-50 disabled:opacity-50 transition-colors"
          >
            {deleting ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Trash2 className="w-3.5 h-3.5" />
            )}
            <span>Delete</span>
          </button>

          <button
            type="button"
            onClick={handleSave}
            disabled={saving || deleting}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 shadow-sm transition-colors"
          >
            {saving ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>Save Changes</span>
          </button>
        </div>
      </aside>
    </div>
  );
}
