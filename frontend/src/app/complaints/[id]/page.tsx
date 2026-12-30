"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  Check,
  Copy,
  FileAudio,
  Loader2,
  Package,
  Save,
  Trash2,
  User,
  Volume2,
} from "lucide-react";
import {
  deleteComplaint,
  fetchComplaintById,
  getAudioSrc,
  updateComplaintStatus,
} from "@/lib/api";
import { formatDateTime, formatFileSize } from "@/lib/format";
import {
  COMPLAINT_STATUSES,
  type Complaint,
  type ComplaintStatus,
} from "@/lib/types";
import { CategoryBadge } from "@/components/CategoryBadge";
import { PriorityBadge } from "@/components/PriorityBadge";
import { StatusBadge } from "@/components/StatusBadge";

export default function ComplaintDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;

  const [complaint, setComplaint] = useState<Complaint | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [status, setStatus] = useState<ComplaintStatus>("Pending");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    fetchComplaintById(id)
      .then((data) => {
        setComplaint(data);
        setStatus(data.status);
        setNotes(data.admin_notes || "");
        setError(null);
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Complaint not found.")
      )
      .finally(() => setLoading(false));
  }, [id]);

  const handleSave = async () => {
    if (!complaint) return;
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      const updated = await updateComplaintStatus(complaint.id, status, notes);
      setComplaint(updated);
      setSavedMsg("Changes saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save changes.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!complaint) return;
    if (!window.confirm("Permanently delete this complaint and audio file?")) {
      return;
    }
    try {
      await deleteComplaint(complaint.id);
      router.push("/admin");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete complaint.");
    }
  };

  const handleCopy = async () => {
    if (!complaint) return;
    try {
      await navigator.clipboard.writeText(complaint.transcript);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore
    }
  };

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto py-20 text-center text-slate-500">
        <Loader2 className="w-7 h-7 animate-spin mx-auto text-indigo-600 mb-3" />
        <p className="text-sm font-medium">Loading complaint record…</p>
      </div>
    );
  }

  if (error && !complaint) {
    return (
      <div className="max-w-2xl mx-auto py-16 text-center space-y-4">
        <div className="w-12 h-12 rounded-2xl bg-red-50 text-red-600 flex items-center justify-center mx-auto">
          <AlertCircle className="w-6 h-6" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">
          Could not load complaint
        </h1>
        <p className="text-sm text-slate-600">{error}</p>
        <Link
          href="/admin"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Admin Dashboard
        </Link>
      </div>
    );
  }

  if (!complaint) return null;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/admin"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-indigo-700 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Admin Dashboard</span>
        </Link>
        <button
          type="button"
          onClick={handleDelete}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-red-600 hover:bg-red-50 transition-colors"
        >
          <Trash2 className="w-3.5 h-3.5" />
          <span>Delete Record</span>
        </button>
      </div>

      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-6 sm:p-8 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 border-b border-slate-100 pb-5">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 text-indigo-700 text-xs font-semibold uppercase tracking-wide">
              <Package className="w-4 h-4" />
              <span>Identified Product</span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900">
              {complaint.product}
            </h1>
            <p className="text-xs text-slate-500">
              ID: <code className="font-mono">{complaint.id}</code> · Submitted{" "}
              {formatDateTime(complaint.created_at)}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <CategoryBadge category={complaint.category} size="md" />
            <PriorityBadge priority={complaint.priority} size="md" />
            <StatusBadge status={complaint.status} size="md" />
          </div>
        </div>

        {/* Summary */}
        <div className="rounded-xl bg-indigo-50/50 border border-indigo-100 p-5 space-y-2">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-indigo-700">
            Complaint Summary
          </h2>
          <p className="text-sm sm:text-base text-slate-800 leading-relaxed">
            {complaint.summary}
          </p>
          {complaint.priority_reason && (
            <p className="text-xs text-slate-600 pt-2 border-t border-indigo-100">
              <strong>Priority rationale:</strong> {complaint.priority_reason}
            </p>
          )}
        </div>

        {/* Audio Player */}
        <div className="rounded-xl border border-slate-200 p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 text-sm">
            <div className="flex items-center gap-2 font-semibold text-slate-900 min-w-0">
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
        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Full Speech-to-Text Transcript
              </h2>
              <p className="text-xs text-slate-500">
                STT: {complaint.stt_provider}
                {complaint.detected_language
                  ? ` (${complaint.detected_language.toUpperCase()})`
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
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700 leading-relaxed whitespace-pre-wrap">
            {complaint.transcript}
          </div>
        </div>

        {/* Customer info */}
        {(complaint.customer_name ||
          complaint.customer_email ||
          complaint.order_reference) && (
          <div className="rounded-xl border border-slate-200 p-5">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">
              <User className="w-3.5 h-3.5" />
              <span>Customer Context</span>
            </div>
            <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Name</dt>
                <dd className="font-medium text-slate-900">
                  {complaint.customer_name || "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Email</dt>
                <dd className="font-medium text-slate-900">
                  {complaint.customer_email || "—"}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Order Reference</dt>
                <dd className="font-mono text-xs font-medium text-slate-900">
                  {complaint.order_reference || "—"}
                </dd>
              </div>
            </dl>
          </div>
        )}

        {/* Status update */}
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">
            Admin Resolution Controls
          </h2>
          <div className="flex flex-wrap gap-2">
            {COMPLAINT_STATUSES.map((option) => (
              <button
                key={option}
                type="button"
                onClick={() => setStatus(option)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                  status === option
                    ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                    : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                }`}
              >
                {option}
              </button>
            ))}
          </div>
          <textarea
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Internal admin notes or resolution details…"
            className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
          <div className="flex items-center justify-between gap-3">
            <div className="text-xs">
              {savedMsg && (
                <span className="text-emerald-700 font-medium">{savedMsg}</span>
              )}
              {error && (
                <span className="text-red-700 font-medium">{error}</span>
              )}
            </div>
            <button
              type="button"
              onClick={handleSave}
              disabled={saving}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 shadow-sm transition-colors"
            >
              {saving ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              <span>Save Status</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
