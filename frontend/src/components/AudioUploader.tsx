"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  FileAudio,
  Loader2,
  Mic,
  Sparkles,
  Square,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { ApiError, fetchHealth, uploadComplaintAudio } from "@/lib/api";
import { formatDuration, formatFileSize } from "@/lib/format";
import type { Complaint, HealthResponse } from "@/lib/types";
import { AnalysisResultCard } from "./AnalysisResultCard";

const ACCEPTED_AUDIO = ".mp3,.wav,.m4a,.ogg,.webm,.flac,.mp4,.mpeg,.mpga";

const PIPELINE_STEPS = [
  "Uploading audio recording securely",
  "Transcribing voice to text via Whisper / STT",
  "Extracting product, category, priority & summary with LLM",
  "Saving complaint record to PostgreSQL",
];

export function AudioUploader() {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const [isRecording, setIsRecording] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);

  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [orderReference, setOrderReference] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Complaint | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
    };
  }, []);

  const selectFile = (candidate: File | null) => {
    setError(null);
    if (!candidate) {
      setFile(null);
      return;
    }
    if (candidate.size > 25 * 1024 * 1024) {
      setError("Audio file exceeds the 25 MB upload limit.");
      return;
    }
    setFile(candidate);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) selectFile(dropped);
  };

  const startRecording = async () => {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Browser microphone recording is not supported in this browser. Please upload an audio file instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t)) || "";
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        const resolvedType = recorder.mimeType || "audio/webm";
        const ext = resolvedType.includes("mp4") ? "m4a" : "webm";
        const blob = new Blob(chunksRef.current, { type: resolvedType });
        const recordedFile = new File(
          [blob],
          `voice-complaint-${Date.now()}.${ext}`,
          { type: resolvedType }
        );
        selectFile(recordedFile);
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      setRecordSeconds(0);
      timerRef.current = setInterval(() => {
        setRecordSeconds((prev) => prev + 1);
      }, 1000);
    } catch {
      setError("Microphone access was denied. Please grant permission or upload an audio file.");
    }
  };

  const stopRecording = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    setIsRecording(false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please upload or record a customer audio complaint first.");
      return;
    }
    setError(null);
    setSubmitting(true);
    setStepIndex(0);

    const stepTimer = setInterval(() => {
      setStepIndex((prev) => Math.min(prev + 1, PIPELINE_STEPS.length - 1));
    }, 2200);

    try {
      const complaint = await uploadComplaintAudio(file, {
        customer_name: customerName,
        customer_email: customerEmail,
        order_reference: orderReference,
      });
      setResult(complaint);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError(
          "Could not reach the backend API. Make sure FastAPI is running and CORS is configured."
        );
      }
    } finally {
      clearInterval(stepTimer);
      setSubmitting(false);
    }
  };

  const resetForm = () => {
    setResult(null);
    setFile(null);
    setCustomerName("");
    setCustomerEmail("");
    setOrderReference("");
    setError(null);
    setStepIndex(0);
  };

  if (result) {
    return <AnalysisResultCard complaint={result} onSubmitAnother={resetForm} />;
  }

  const aiNotConfigured =
    health && (!health.stt.configured || !health.llm.configured);

  return (
    <form
      onSubmit={handleSubmit}
      className="bg-white border border-slate-200 rounded-2xl shadow-sm p-6 sm:p-8 space-y-6"
    >
      {aiNotConfigured && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 flex items-start gap-3 text-sm text-amber-900">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold">AI Provider Configuration Required</p>
            <p className="text-xs text-amber-800 leading-relaxed">
              {!health.stt.configured && (
                <span className="block">STT ({health.stt.provider}): {health.stt.detail}</span>
              )}
              {!health.llm.configured && (
                <span className="block">LLM ({health.llm.provider}): {health.llm.detail}</span>
              )}
              Configure the matching API key in <code className="font-mono bg-amber-100 px-1 rounded">backend/.env</code> to enable live audio analysis.
            </p>
          </div>
        </div>
      )}

      {/* Dropzone & Recorder */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="text-sm font-semibold text-slate-900">
            Voice Recording / Customer Call Audio
          </label>
          <div className="flex items-center gap-2">
            {isRecording ? (
              <button
                type="button"
                onClick={stopRecording}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold hover:bg-red-700 transition-colors"
              >
                <span className="w-2 h-2 rounded-full bg-white animate-pulse" />
                <Square className="w-3.5 h-3.5 fill-current" />
                <span>Stop ({formatDuration(recordSeconds)})</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={startRecording}
                disabled={submitting}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 transition-colors"
              >
                <Mic className="w-3.5 h-3.5 text-indigo-600" />
                <span>Record from Mic</span>
              </button>
            )}
          </div>
        </div>

        {!file ? (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => inputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                inputRef.current?.click();
              }
            }}
            className={`group cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition-all ${
              isDragging
                ? "border-indigo-500 bg-indigo-50/70"
                : "border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-indigo-50/30"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept={ACCEPTED_AUDIO}
              className="hidden"
              onChange={(e) => selectFile(e.target.files?.[0] || null)}
            />
            <div className="mx-auto w-14 h-14 rounded-2xl bg-indigo-100 text-indigo-600 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
              <UploadCloud className="w-7 h-7" />
            </div>
            <p className="text-base font-semibold text-slate-900">
              Drop your audio file here, or{" "}
              <span className="text-indigo-600">browse</span>
            </p>
            <p className="mt-1.5 text-xs text-slate-500">
              Supports MP3, WAV, M4A, OGG, WebM, FLAC, MP4 · Max 25 MB
            </p>
          </div>
        ) : (
          <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-4 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                  <FileAudio className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-slate-900 truncate">
                    {file.name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {formatFileSize(file.size)} · {file.type || "audio"}
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={submitting}
                onClick={() => setFile(null)}
                className="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 disabled:opacity-40 transition-colors"
                title="Remove recording"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
            {previewUrl && (
              <audio controls src={previewUrl} className="w-full" />
            )}
          </div>
        )}
      </div>

      {/* Optional Metadata */}
      <div className="pt-2 border-t border-slate-100">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-3">
          Optional Customer Context
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label
              htmlFor="customer_name"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Customer Name
            </label>
            <input
              id="customer_name"
              type="text"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              disabled={submitting}
              placeholder="e.g. Priya Sharma"
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
            />
          </div>
          <div>
            <label
              htmlFor="customer_email"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Customer Email
            </label>
            <input
              id="customer_email"
              type="email"
              value={customerEmail}
              onChange={(e) => setCustomerEmail(e.target.value)}
              disabled={submitting}
              placeholder="priya@example.com"
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
            />
          </div>
          <div>
            <label
              htmlFor="order_reference"
              className="block text-xs font-medium text-slate-700 mb-1"
            >
              Order Reference
            </label>
            <input
              id="order_reference"
              type="text"
              value={orderReference}
              onChange={(e) => setOrderReference(e.target.value)}
              disabled={submitting}
              placeholder="e.g. ORD-48219"
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
            />
          </div>
        </div>
      </div>

      {/* Processing indicator */}
      {submitting && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 space-y-2.5">
          <div className="flex items-center gap-2 text-sm font-semibold text-indigo-900">
            <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
            <span>Running AI Complaint Analysis Pipeline…</span>
          </div>
          <ul className="space-y-1.5 pl-6">
            {PIPELINE_STEPS.map((label, idx) => (
              <li
                key={label}
                className={`text-xs transition-colors ${
                  idx < stepIndex
                    ? "text-emerald-700 font-medium"
                    : idx === stepIndex
                      ? "text-indigo-700 font-semibold"
                      : "text-slate-400"
                }`}
              >
                {idx < stepIndex ? "✓ " : idx === stepIndex ? "● " : "○ "}
                {label}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Submit */}
      <div className="flex items-center justify-end pt-1">
        <button
          type="submit"
          disabled={!file || submitting || isRecording}
          className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-indigo-600 text-white text-sm font-semibold shadow-sm hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors w-full sm:w-auto"
        >
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Analyzing Audio…</span>
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>Analyze &amp; Submit Complaint</span>
            </>
          )}
        </button>
      </div>
    </form>
  );
}
