import type { ChatSource } from "@/lib/types";

/**
 * The sections an answer is based on, shown under the answer as citations.
 * Contract sections and labor-law sections get a different label.
 */
export default function SourceList({ sources }: { sources: ChatSource[] }) {
  if (sources.length === 0) return null;
  return (
    <div className="space-y-2 border-t border-stone-100 pt-4">
      <div className="text-sm text-stone-500">מקורות</div>
      {sources.map((source) => (
        <div key={`${source.document}-${source.section_number}`} className="rounded-xl bg-stone-50 px-4 py-3 text-sm">
          <div className="font-medium">
          {source.document === "labor_law" ? "דיני עבודה" : "החוזה"} · סעיף {source.section_number} · {source.title}
          </div>
          <div className="mt-1 leading-6 text-stone-600">{source.text}</div>
        </div>
      ))}
    </div>
  )
}
