import type { DataClass, JobItem } from "@/lib/types";

const DATA_CLASS_STYLE: Record<DataClass, string> = {
  synthetic: "bg-indigo-100 text-indigo-800 border-indigo-200",
  real: "bg-amber-100 text-amber-800 border-amber-200",
  unknown: "bg-slate-100 text-slate-700 border-slate-200",
};

const JOB_STATUS_STYLE: Record<JobItem["status"], string> = {
  queued: "bg-slate-100 text-slate-700 border-slate-200",
  running: "bg-sky-100 text-sky-800 border-sky-200",
  done: "bg-emerald-100 text-emerald-800 border-emerald-200",
  retry: "bg-amber-100 text-amber-800 border-amber-200",
  failed: "bg-rose-100 text-rose-800 border-rose-200",
};

export function DataClassBadge({ value }: { value: DataClass }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${DATA_CLASS_STYLE[value]}`}
    >
      {value}
    </span>
  );
}

export function JobStatusBadge({ value }: { value: JobItem["status"] }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium uppercase ${JOB_STATUS_STYLE[value]}`}
    >
      {value}
    </span>
  );
}

export function formatTimestamp(iso: string, timeZone?: string): string {
  try {
    return new Intl.DateTimeFormat("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: timeZone || "Asia/Kolkata",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}
