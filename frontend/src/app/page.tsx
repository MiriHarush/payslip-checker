"use client";

import { useEffect, useState } from "react";
import ChatPanel from "@/components/ChatPanel";
import EmployeePicker from "@/components/EmployeePicker";
import PayslipView from "@/components/PayslipView";
import { analyzePayslip, analyzeSample, listSamples } from "@/lib/api";
import { GITHUB_URL } from "@/lib/constants";
import { formatMoney } from "@/lib/format";
import { useConfig } from "@/lib/useConfig";
import type { PayslipAnalysis, SampleEmployee } from "@/lib/types";

type Tab = "payslip" | "chat";

export default function Home() {
  const { demo_mode, demo_questions } = useConfig();
  const [employees, setEmployees] = useState<SampleEmployee[]>([]);
  const [selected, setSelected] = useState<SampleEmployee | null>(null);
  const [tab, setTab] = useState<Tab>("payslip");
  const [analysis, setAnalysis] = useState<PayslipAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listSamples().then(setEmployees).catch(() => setEmployees([]));
  }, []);

  // Shared by picking an employee and (in a local run) uploading a file
  async function run(analyze: () => Promise<PayslipAnalysis>) {
    setLoading(true);
    setError(null);
    setAnalysis(null);
    try {
      setAnalysis(await analyze());
    } catch (e) {
      setError(e instanceof Error ? e.message : "משהו השתבש.");
    } finally {
      setLoading(false);
    }
  }

  function selectEmployee(employee: SampleEmployee) {
    if (loading || employee.id === selected?.id) return;
    setSelected(employee);
    setTab("payslip");
    run(() => analyzeSample(employee.id));
  }

  function onFileChosen(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      setSelected(null);
      run(() => analyzePayslip(file));
    }
    event.target.value = ""; // allow choosing the same file again
  }

  return (
    <div className="space-y-10">
      <section className="max-w-2xl">
        <h1 className="text-4xl font-semibold tracking-tight">בודק תלושי שכר</h1>
        <p className="mt-3 text-lg leading-8 text-stone-600">
          המערכת קוראת את התלוש, החוזה ודוח הנוכחות של העובד, משווה ביניהם ומסמנת פערים. כל החישובים נעשים בקוד,
          ומודל השפה רק קורא ומסביר.
        </p>
      </section>

      <section className="space-y-4">
        <h2 className="text-sm font-medium text-stone-500">בחרו עובד (כל העובדים והמסמכים מומצאים)</h2>
        <EmployeePicker employees={employees} selectedId={selected?.id ?? null} onSelect={selectEmployee} />
        {demo_mode && (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200 bg-white px-6 py-4">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-stone-100 text-sm">
                🔒
              </span>
              <p className="text-sm leading-6 text-stone-600">
                <span className="font-medium text-stone-900">רוצים לבדוק תלוש משלכם, ולשאול כל שאלה?</span>
                <br />
                זה אפשרי כשמריצים את הפרויקט על המחשב ומחברים מודל שפה משלכם, למשל מודל מקומי, כך שהמסמכים לא
                יוצאים מהמחשב. באתר ההדגמה האפשרויות האלה סגורות, כדי לשמור על פרטיות.
              </p>
            </div>
            <a
              href={`${GITHUB_URL}/blob/main/docs/MODELS.md`}
              target="_blank"
              rel="noreferrer"
              className="shrink-0 rounded-full border border-stone-200 px-4 py-2 text-sm transition hover:border-teal-700 hover:text-teal-700"
            >
              איך מריצים
            </a>
          </div>
        )}
        {!demo_mode && (
          <label className="flex cursor-pointer items-center justify-between gap-4 rounded-2xl border border-dashed border-stone-300 bg-white px-6 py-4 transition hover:border-teal-700">
            <span>
              <span className="font-medium">או העלאת תלוש משלכם</span>
              <span className="mr-2 text-sm text-stone-500">קובץ PDF עד 5MB</span>
            </span>
            <span className="rounded-full bg-teal-700 px-5 py-2 text-sm text-white">בחירת קובץ</span>
            <input type="file" accept="application/pdf" className="hidden" onChange={onFileChosen} disabled={loading} />
          </label>
        )}
      </section>

      {(selected || analysis || loading || error) && (
        <section className="space-y-6 border-t border-stone-200 pt-8">
          {selected && (
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="text-2xl font-semibold tracking-tight">{selected.first_name}</h2>
                <p className="mt-1 text-sm text-stone-500">
                  ותק {selected.seniority_years} שנים · שכר בסיס {formatMoney(selected.base_salary)}
                </p>
              </div>
              <div className="flex rounded-full bg-stone-100 p-1 text-sm">
                {(
                  [
                    ["payslip", "ממצאים ותלוש"],
                    ["chat", "שאלות"],
                  ] as [Tab, string][]
                ).map(([value, label]) => (
                  <button
                    key={value}
                    onClick={() => setTab(value)}
                    className={`rounded-full px-4 py-1.5 transition ${
                      tab === value ? "bg-white font-medium shadow-sm" : "text-stone-500 hover:text-stone-900"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {(tab === "payslip" || !selected) && (
            <>
              {loading && (
                <div className="flex items-center gap-3 text-stone-500">
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-teal-700" />
                  קוראים את התלוש, החוזה ודוח הנוכחות ומריצים את הבדיקות…
                </div>
              )}
              {error && <div className="rounded-2xl border border-red-200 bg-red-50 px-6 py-4 text-red-700">{error}</div>}
              {analysis && <PayslipView analysis={analysis} />}
            </>
          )}

          {tab === "chat" && selected && (
            <ChatPanel
              key={selected.id}
              document={`contract_${selected.id}`}
              demoMode={demo_mode}
              demoQuestions={demo_questions}
            />
          )}
        </section>
      )}
    </div>
  );
}
