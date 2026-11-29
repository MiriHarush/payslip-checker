// All calls to the backend. "/api/..." is forwarded to FastAPI (see next.config.ts).
//
// Static demo (NEXT_PUBLIC_STATIC_DEMO=true): the public site has no backend at all.
// Every result it can show was precomputed into /demo/*.json (scripts/build_static_demo.py),
// so the same functions read those files instead.
import type { AppConfig, ChatRequest, ChatResponse, PayslipAnalysis, SampleEmployee } from "./types";

const STATIC_DEMO = process.env.NEXT_PUBLIC_STATIC_DEMO === "true";

// The backend's error codes, as messages for the user
const ERROR_MESSAGES: Record<number, string> = {
  400: "אפשר להעלות רק קובץ PDF של תלוש שכר.",
  403: "באתר ההדגמה האפשרות הזו סגורה, כדי לשמור על פרטיות. היא זמינה בהרצה מקומית.",
  404: "הקובץ המבוקש לא נמצא.",
  413: "הקובץ גדול מדי. הגודל המרבי הוא 5MB.",
  422: "לא נמצא טקסט בקובץ. תלושים סרוקים עדיין לא נתמכים.",
  // 500/504: the analysis took too long - usually the language model is overloaded
  500: "שירות הניתוח עמוס כרגע. כדאי לנסות שוב בעוד דקה.",
  502: "שירות הניתוח לא זמין כרגע. כדאי לנסות שוב בעוד רגע.",
  504: "שירות הניתוח עמוס כרגע. כדאי לנסות שוב בעוד דקה.",
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) {
    throw new Error(ERROR_MESSAGES[response.status] ?? "משהו השתבש. כדאי לנסות שוב.");
  }
  return response.json() as Promise<T>;
}

/** Read a precomputed file of the static demo, e.g. "/demo/samples.json". */
async function staticFile<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(ERROR_MESSAGES[404]);
  }
  return response.json() as Promise<T>;
}

export function listSamples(): Promise<SampleEmployee[]> {
  if (STATIC_DEMO) return staticFile<SampleEmployee[]>("/demo/samples.json");
  return request<SampleEmployee[]>("/samples");
}

export function analyzeSample(sampleId: string): Promise<PayslipAnalysis> {
  if (STATIC_DEMO) return staticFile<PayslipAnalysis>(`/demo/samples/${sampleId}.json`);
  return request<PayslipAnalysis>(`/samples/${sampleId}`, { method: "POST" });
}

export function analyzePayslip(file: File): Promise<PayslipAnalysis> {
  if (STATIC_DEMO) return Promise.reject(new Error(ERROR_MESSAGES[403]));
  const body = new FormData();
  body.append("file", file);
  return request<PayslipAnalysis>("/payslips", { method: "POST", body });
}

export function listDocuments(): Promise<string[]> {
  return request<string[]>("/documents");
}

export async function askQuestion(chatRequest: ChatRequest): Promise<ChatResponse> {
  if (STATIC_DEMO) {
    // Answers are stored by the question's position in the ready-made list
    const config = await getConfig();
    const number = config.demo_questions.indexOf(chatRequest.question);
    if (number === -1) throw new Error(ERROR_MESSAGES[403]);
    return staticFile<ChatResponse>(`/demo/chat/${chatRequest.document}/${number}.json`);
  }
  return request<ChatResponse>("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(chatRequest),
  });
}

export function getConfig(): Promise<AppConfig> {
  if (STATIC_DEMO) return staticFile<AppConfig>("/demo/config.json");
  return request<AppConfig>("/config");
}
