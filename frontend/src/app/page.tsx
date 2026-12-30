import { AudioUploader } from "@/components/AudioUploader";
import { AudioWaveform, BrainCircuit, ShieldCheck } from "lucide-react";

const FEATURES = [
  {
    icon: <AudioWaveform className="w-4 h-4 text-indigo-600" />,
    title: "Whisper Transcription",
    description: "Accurate speech-to-text conversion for calls and voice notes.",
  },
  {
    icon: <BrainCircuit className="w-4 h-4 text-indigo-600" />,
    title: "LLM Triage & Routing",
    description: "Extracts product, category, concise summary, and priority level.",
  },
  {
    icon: <ShieldCheck className="w-4 h-4 text-indigo-600" />,
    title: "End-to-End Tracking",
    description: "Persisted with original audio for admin review and resolution.",
  },
];

export default function HomePage() {
  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <section className="text-center space-y-3 pt-2">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 ring-1 ring-inset ring-indigo-200">
          AI-Powered Voice Triage
        </span>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
          Submit a Customer Complaint Recording
        </h1>
        <p className="text-sm sm:text-base text-slate-600 max-w-2xl mx-auto leading-relaxed">
          Upload a call recording or record directly from your microphone. Our AI pipeline transcribes the audio, identifies the affected product, classifies the issue, assigns priority, and routes it to the admin queue.
        </p>
      </section>

      <AudioUploader />

      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
        {FEATURES.map((f) => (
          <div
            key={f.title}
            className="rounded-xl border border-slate-200 bg-white p-4 flex items-start gap-3"
          >
            <div className="w-9 h-9 rounded-lg bg-indigo-50 flex items-center justify-center shrink-0">
              {f.icon}
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                {f.title}
              </h2>
              <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">
                {f.description}
              </p>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
