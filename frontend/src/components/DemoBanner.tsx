"use client";

import { useConfig } from "@/lib/useConfig";

/** A permanent notice on every page of the public demo. */
export default function DemoBanner() {
  const { demo_mode } = useConfig();
  if (!demo_mode) {
    return null;
  }

  return (
    <div className="bg-stone-900 px-6 py-2 text-center text-sm text-stone-100">
      אתר הדגמה · כל העובדים, התלושים והחוזים מומצאים · אין להזין מידע אישי אמיתי
    </div>
  );
}
