import { Clock, type LucideIcon } from "lucide-react";

interface PhasePlaceholderPageProps {
  title: string;
  phaseLabel: string;
  description: string;
  plannedCapabilities: string[];
  icon: LucideIcon;
}

export function PhasePlaceholderPage({
  title,
  phaseLabel,
  description,
  plannedCapabilities,
  icon: Icon,
}: PhasePlaceholderPageProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
            <Icon className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
            <p className="text-sm text-slate-600">{description}</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
          <Clock className="h-3.5 w-3.5" />
          {phaseLabel}
        </span>
      </div>

      <div className="mt-6 rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Scheduled Capabilities (Not Yet Connected)
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600">
          {plannedCapabilities.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
