"use client";

import { useEffect, useState } from "react";
import SourceList from "@/components/SourceList";
import { askQuestion, listDocuments } from "@/lib/api";
import { GITHUB_URL } from "@/lib/constants";
import { useConfig } from "@/lib/useConfig";
import type { ChatResponse } from "@/lib/types";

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

export default function ChatPage() {
  const [documents, setDocuments] = useState<string[]>([]);
  const [document, setDocument] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const { demo_mode, demo_questions } = useConfig();
  // In the public demo only the ready-made questions exist - no free text at all
  const questions = demo_mode ? demo_questions : SUGGESTED_QUESTIONS;

  useEffect(() => {
    listDocuments()
      .then((docs) => {
        setDocuments(docs);
        setDocument(docs[0] ?? null);
      })
      .catch(() => setDocuments([]));
  }, []);

  function chooseDocument(doc: string) {
    setDocument(doc);
    setMessages([]); // a new contract starts a new conversation
  }

  async function ask(question: string) {
    if (!document || !question.trim() || loading) return;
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
    <div className="space-y-8">
      <div className="max-w-xl">
        <h1 className="text-4xl font-semibold tracking-tight">שאלות על החוזה</h1>
        <p className="mt-3 text-lg leading-8 text-stone-600">
          {demo_mode
            ? "בוחרים עובד ושאלה, והמערכת עונה מתוך בדיקות התלוש, החוזה וכללי דיני העבודה."
            : "שאלה חופשית על התלוש ועל תנאי העבודה. התשובות מבוססות על בדיקות התלוש, על החוזה ועל כללי דיני העבודה."}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="ml-2 text-sm text-stone-500">החוזה של:</span>
        {documents.map((doc, index) => (
          <button
            key={doc}
            onClick={() => chooseDocument(doc)}
            className={
              doc === document
                ? "rounded-full border border-teal-700 bg-teal-700 px-4 py-2 text-sm text-white"
                : "rounded-full border border-stone-200 bg-white px-4 py-2 text-sm transition hover:border-teal-700 hover:text-teal-700"
            }
          >
            עובד {index + 1}
          </button>
        ))}
      </div>

      <div className="space-y-6">
        {(demo_mode || messages.length === 0) && (
          <div className="rounded-2xl border border-stone-200 bg-white p-6">
            <h2 className="font-medium">{demo_mode ? "שאלות לדוגמה" : "אפשר להתחיל מאחת השאלות האלה"}</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              {questions.map((question) => (
                <button
                  key={question}
                  onClick={() => ask(question)}
                  disabled={loading}
                  className="rounded-full bg-stone-100 px-4 py-2 text-sm text-stone-700 transition hover:bg-stone-200 disabled:opacity-40"
                >
                  {question}
                </button>
              ))}
            </div>
            {demo_mode && (
              <p className="mt-4 text-sm leading-6 text-stone-500">
                באתר ההדגמה אין שאלות חופשיות, כדי שאף אחד לא יקליד בטעות מידע אישי. שאלות חופשיות זמינות בהרצה
                מקומית של{" "}
                <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="underline hover:text-teal-700">
                  הפרויקט
                </a>
                .
              </p>
            )}
          </div>
        )}

        {messages.map((message, index) => (
          <div key={index} className="space-y-3">
            <div className="mr-auto w-fit max-w-[80%] rounded-2xl bg-stone-200/70 px-5 py-3">{message.question}</div>

            {!message.response && !message.error && (
              <div className="flex items-center gap-3 text-stone-500">
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-teal-700" />
                מחפשים בחוזה ובחוק…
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
      </div>

      {!demo_mode && (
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
