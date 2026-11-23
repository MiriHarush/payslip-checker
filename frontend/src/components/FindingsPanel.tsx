import { formatMoney, formatNumber } from "@/lib/format";
import type { Finding } from "@/lib/types";

/** "9 שעות", "2 ימים" or "₪ 1,875.00" */
function formatValue(value: string, unit: string): string {
  return unit === "₪" ? formatMoney(value) : `${formatNumber(value)} ${unit}`;
}

function Gap({ finding }: { finding: Finding }) {
  return (
    <div className="border-r-4 border-amber-500 py-1 pr-4">
      <div className="font-medium">{finding.title}</div>
      <div className="mt-1 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        <span>
          <span className="text-stone-500">צפוי: </span>
          <span className="tabular-nums">{formatValue(finding.expected, finding.unit)}</span>
        </span>
        <span>
          <span className="text-stone-500">בתלוש: </span>
          <span className="tabular-nums font-medium text-amber-700">{formatValue(finding.actual, finding.unit)}</span>
        </span>
      </div>
      <div className="mt-1 text-xs text-stone-500">מקור: {finding.sources.join(" · ")}</div>
    </div>
  );
}

export default function FindingsPanel({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) {
    return null;
  }

  const gaps = findings.filter((finding) => !finding.ok);
  const passed = findings.filter((finding) => finding.ok);

  return (
    <section className="rounded-2xl border border-stone-200 bg-white">
      <div
        className={`flex items-center gap-3 rounded-t-2xl px-6 py-4 ${gaps.length ? "bg-amber-50" : "bg-teal-50"}`}
      >
        <span
          className={`flex h-7 w-7 items-center justify-center rounded-full text-sm font-bold text-white ${
            gaps.length ? "bg-amber-500" : "bg-teal-700"
          }`}
        >
          {gaps.length ? "!" : "✓"}
        </span>
        <h3 className="font-semibold">
          {gaps.length === 0 && "כל הבדיקות תקינות"}
          {gaps.length === 1 && "נמצא פער אחד בתלוש"}
          {gaps.length > 1 && `נמצאו ${gaps.length} פערים בתלוש`}
        </h3>
      </div>

      <div className="space-y-5 px-6 py-5">
        {gaps.map((finding) => (
          <Gap key={finding.check} finding={finding} />
        ))}

        {passed.length > 0 && (
          <div className="text-sm text-stone-500">
            <span className="text-teal-700">✓</span> נבדקו ותקינים: {passed.map((f) => f.title).join(" · ")}
          </div>
        )}
      </div>
    </section>
  );
}
