import FindingsPanel from "@/components/FindingsPanel";
import { formatDate, formatMoney, formatNumber } from "@/lib/format";
import type { PayslipAnalysis } from "@/lib/types";

/** One line in a section: label on the right, amount on the left, optional detail under the label. */
function Row({ label, detail, value, strong }: { label: string; detail?: string; value: string; strong?: boolean }) {
  return (
    <div className="flex items-baseline justify-between py-3">
      <div>
        <div className={strong ? "font-semibold" : ""}>{label}</div>
        {detail && <div className="mt-0.5 text-sm text-stone-500">{detail}</div>}
      </div>
      <div className={`tabular-nums ${strong ? "font-semibold" : ""}`}>{value}</div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-stone-200 bg-white px-6 py-4">
      <h3 className="mb-1 text-sm font-medium text-stone-500">{title}</h3>
      <div className="divide-y divide-stone-100">{children}</div>
    </section>
  );
}

function Stat({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`rounded-2xl px-6 py-5 ${highlight ? "bg-teal-700 text-white" : "border border-stone-200 bg-white"}`}>
      <div className={`text-sm ${highlight ? "text-teal-100" : "text-stone-500"}`}>{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
    </div>
  );
}

export default function PayslipView({ analysis }: { analysis: PayslipAnalysis }) {
  const p = analysis.payslip;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-2xl font-semibold tracking-tight">
          תלוש שכר {String(p.period_month).padStart(2, "0")}/{p.period_year}
        </h2>
        <div className="text-sm text-stone-500">
          תחילת עבודה {formatDate(p.employment_start_date)} · {formatNumber(p.job_percentage)}% משרה ·{" "}
          {formatNumber(p.tax_credit_points)} נקודות זיכוי
        </div>
      </div>

      <FindingsPanel findings={analysis.findings} />

      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="ברוטו" value={formatMoney(p.gross_total)} />
        <Stat label="ניכויים" value={formatMoney(p.total_deductions)} />
        <Stat label="נטו לתשלום" value={formatMoney(p.net_pay)} highlight />
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Section title="תשלומים">
          <Row label="שכר בסיס" detail={`${formatNumber(p.regular_hours)} שעות · ${formatMoney(p.hourly_rate)} לשעה`} value={formatMoney(p.base_salary)} />
          <Row label="שעות נוספות 125%" detail={`${formatNumber(p.overtime_125_hours)} שעות`} value={formatMoney(p.overtime_125_amount)} />
          <Row label="שעות נוספות 150%" detail={`${formatNumber(p.overtime_150_hours)} שעות`} value={formatMoney(p.overtime_150_amount)} />
          <Row label="החזר נסיעות" value={formatMoney(p.travel_allowance)} />
          <Row label="סה״כ ברוטו" value={formatMoney(p.gross_total)} strong />
        </Section>

        <Section title="ניכויים">
          <Row label="מס הכנסה" value={formatMoney(p.income_tax)} />
          <Row label="ביטוח לאומי" value={formatMoney(p.national_insurance)} />
          <Row label="מס בריאות" value={formatMoney(p.health_tax)} />
          <Row label="פנסיה, חלק העובד" value={formatMoney(p.pension_employee)} />
          <Row label="סה״כ ניכויים" value={formatMoney(p.total_deductions)} strong />
        </Section>

        <Section title="הפרשות המעסיק (מעבר לשכר)">
          <Row label="שכר מבוטח" value={formatMoney(p.pensionable_salary)} />
          <Row label="פנסיה, חלק המעסיק" value={formatMoney(p.pension_employer)} />
          <Row label="פיצויים" value={formatMoney(p.severance_employer)} />
        </Section>

        <Section title="ימי חופשה ומחלה">
          <Row
            label="חופשה"
            detail={`${formatNumber(p.vacation_days_previous_balance)} + ${formatNumber(p.vacation_days_accrued)} נצברו − ${formatNumber(p.vacation_days_used)} נוצלו`}
            value={`${formatNumber(p.vacation_days_balance)} ימים`}
          />
          <Row
            label="מחלה"
            detail={`${formatNumber(p.sick_days_previous_balance)} + ${formatNumber(p.sick_days_accrued)} נצברו − ${formatNumber(p.sick_days_used)} נוצלו`}
            value={`${formatNumber(p.sick_days_balance)} ימים`}
          />
          <Row label="ימי עבודה החודש" value={String(p.work_days)} />
        </Section>
      </div>

      <details className="rounded-2xl border border-stone-200 bg-white px-6 py-4 text-sm">
        <summary className="cursor-pointer text-stone-600">
          {analysis.hidden_fields.length} פרטים מזהים הוסתרו לפני השליחה למודל השפה · הצגת הטקסט שנשלח
        </summary>
        <pre className="mt-4 whitespace-pre-wrap font-sans leading-7 text-stone-600">{analysis.redacted_text}</pre>
      </details>
    </div>
  );
}
