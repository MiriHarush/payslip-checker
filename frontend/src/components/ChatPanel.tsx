"use client";

import { useState } from "react";
import SourceList from "@/components/SourceList";
import { askQuestion } from "@/lib/api";
import { GITHUB_URL } from "@/lib/constants";
import type { ChatResponse } from "@/lib/types";

// Starting points for a local run, where free text is allowed too
const SUGGESTED_QUESTIONS = [
  "יש בעיה בתלוש שלי?",
  "שילמו לי את כל השעות הנוספות?",
  "כמה ימי מחלה מגיעים לי?",
  "כמה זמן מראש צריך להודיע לפני התפטרות?",
];

// What each tool did, in words the user understands
const TOOL_LABELS: Record<string, string> = {
  search_documents: "חיפוש בחוזה ובחוק",
  get_payslip_findings: "בדיקות התלוש",
};

interface Message {
  question: string;
  response?: ChatResponse;
  error?: string;
}

/**
 * Questions and answers about one employee. In the public demo only the
 * ready-made questions exist; in a local run a free-text box is shown too.
 * The parent remounts it (key) when the employee changes, so the conversation starts fresh.
 */
export default function ChatPanel({
  document,
  demoMode,
  demoQuestions,
}: {
  document: string;
  demoMode: boolean;
  demoQuestions: string[];
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const questions = demoMode ? demoQuestions : SUGGESTED_QUESTIONS;
  const asked = new Set(messages.map((message) => message.question));

  async function ask(question: string) {
    if (!question.trim() || loading) return;
    setInput("");
    setLoading(true);
    setMessages((previous) => [...previous, { question }]);

    let message: Message;
    try {
      message = { question, response: await askQuestion({ document, question }) };
    } catch (e) {
      message = { question, error: e instanceof Error ? e.message : "משהו השתבש." };
    }
    // Replace the pending last message with the answered one
    setMessages((previous) => [...previous.slice(0, -1), message]);
    setLoading(false);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-2">
        {questions.map((question) => (
          <button
            key={question}
            onClick={() => ask(question)}
            disabled={loading || asked.has(question)}
            className="rounded-full border border-stone-200 bg-white px-4 py-2 text-sm text-stone-700 transition hover:border-teal-700 hover:text-teal-700 disabled:opacity-40 disabled:hover:border-stone-200 disabled:hover:text-stone-700"
          >
            {question}
          </button>
        ))}
      </div>

      {messages.map((message, index) => (
        <div key={index} className="space-y-3">
          <div className="mr-auto w-fit max-w-[80%] rounded-2xl bg-stone-200/70 px-5 py-3">{message.question}</div>

          {!message.response && !message.error && (
            <div className="flex items-center gap-3 text-stone-500">
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-teal-700" />
              מחפשים בתלוש, בחוזה ובחוק…
            </div>
          )}

          {message.error && (
            <div className="rounded-2xl border border-red-200 bg-red-50 px-5 py-3 text-red-700">{message.error}</div>
          )}

          {message.response && (
            <div className="max-w-[90%] space-y-4 rounded-2xl border border-stone-200 bg-white px-6 py-5">
              <p className="leading-8">{message.response.answer}</p>
              {message.response.tools_used.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {[...new Set(message.response.tools_used)].map((tool) => (
                    <span key={tool} className="rounded-full bg-teal-50 px-3 py-1 text-xs text-teal-800">
                      {TOOL_LABELS[tool] ?? tool}
                    </span>
                  ))}
                </div>
              )}
              <SourceList sources={message.response.sources} />
            </div>
          )}
        </div>
      ))}

      {demoMode ? (
        <p className="text-sm leading-6 text-stone-500">
          באתר ההדגמה אין שאלות חופשיות, כדי שאף אחד לא יקליד בטעות מידע אישי. שאלות חופשיות זמינות בהרצה
          מקומית של{" "}
          <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="underline hover:text-teal-700">
            הפרויקט
          </a>
          .
        </p>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            ask(input);
          }}
          className="sticky bottom-6 flex gap-2 rounded-2xl border border-stone-200 bg-white p-2 shadow-sm"
        >
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="למשל: מתי משלמים את המשכורת?"
            maxLength={500}
            className="flex-1 bg-transparent px-4 outline-none placeholder:text-stone-400"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-xl bg-teal-700 px-5 py-2 text-sm text-white transition disabled:opacity-40"
          >
            שליחה
          </button>
        </form>
      )}
    </div>
  );
}
