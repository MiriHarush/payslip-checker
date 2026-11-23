"use client";

import { useEffect, useState } from "react";
import PayslipView from "@/components/PayslipView";
import { analyzePayslip, analyzeSample, listSamples } from "@/lib/api";
import { GITHUB_URL } from "@/lib/constants";
import { useConfig } from "@/lib/useConfig";
import type { PayslipAnalysis } from "@/lib/types";

export default function UploadPage() {
  const [samples, setSamples] = useState<string[]>([]);
  const [analysis, setAnalysis] = useState<PayslipAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { demo_mode } = useConfig();

  useEffect(() => {
    listSamples().then(setSamples).catch(() => setSamples([]));
  }, []);

  // Shared by both buttons: run the request, show loading, then the result or an error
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

  function onFileChosen(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) run(() => analyzePayslip(file));
    event.target.value = ""; // allow choosing the same file again
  }

  return (
    <div className="space-y-10">
      <div className="max-w-xl">
        <h1 className="text-4xl font-semibold tracking-tight">בדיקת תלוש שכר</h1>
        <p className="mt-3 text-lg leading-8 text-stone-600">
          הסבר ברור על כל שורה בתלוש. פרטים מזהים מוסתרים לפני שמשהו נשלח למודל השפה.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-stone-200 bg-white p-6">
          <h2 className="font-medium">תלושים לדוגמה</h2>
          <p className="mt-1 text-sm text-stone-500">עובדים ונתונים מומצאים, בלי להעלות שום מידע.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            {samples.map((id, index) => (
              <button
                key={id}
                onClick={() => run(() => analyzeSample(id))}
                disabled={loading}
                className="rounded-full border border-stone-200 px-4 py-2 text-sm transition hover:border-teal-700 hover:text-teal-700 disabled:opacity-40"
              >
                עובד {index + 1}
              </button>
            ))}
          </div>
        </div>

        {demo_mode ? (
          <div className="rounded-2xl border border-stone-200 bg-white p-6">
            <h2 className="font-medium">רוצים לבדוק תלוש אמיתי?</h2>
            <p className="mt-1 text-sm leading-6 text-stone-500">
              כדי לשמור על פרטיות, באתר ההדגמה אי אפשר להעלות מסמכים. אפשר להוריד את הפרויקט ולהריץ אותו על
              המחשב, עם מודל שפה שתבחרו, כך שהמסמכים לא יוצאים מהמחשב.
            </p>
            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="mt-4 inline-block rounded-full border border-stone-200 px-4 py-2 text-sm transition hover:border-teal-700 hover:text-teal-700"
            >
              הקוד ב-GitHub
            </a>
          </div>
        ) : (
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-stone-300 bg-white p-6 text-center transition hover:border-teal-700">
            <span className="font-medium">העלאת תלוש</span>
            <span className="mt-1 text-sm text-stone-500">קובץ PDF עד 5MB</span>
            <span className="mt-4 rounded-full bg-teal-700 px-5 py-2 text-sm text-white">בחירת קובץ</span>
            <input type="file" accept="application/pdf" className="hidden" onChange={onFileChosen} disabled={loading} />
          </label>
        )}
      </div>

      {loading && (
        <div className="flex items-center gap-3 text-stone-500">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-teal-700" />
          מנתחים את התלוש…
        </div>
      )}

      {error && <div className="rounded-2xl border border-red-200 bg-red-50 px-6 py-4 text-red-700">{error}</div>}

      {analysis && <PayslipView analysis={analysis} />}
    </div>
  );
}
