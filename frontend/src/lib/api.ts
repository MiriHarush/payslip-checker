// All calls to the backend. "/api/..." is forwarded to FastAPI (see next.config.ts).
import type { AppConfig, ChatRequest, ChatResponse, PayslipAnalysis, SampleEmployee } from "./types";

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

export function listSamples(): Promise<SampleEmployee[]> {
  return request<SampleEmployee[]>("/samples");
}

export function analyzeSample(sampleId: string): Promise<PayslipAnalysis> {
  return request<PayslipAnalysis>(`/samples/${sampleId}`, { method: "POST" });
}

export function analyzePayslip(file: File): Promise<PayslipAnalysis> {
  const body = new FormData();
  body.append("file", file);
  return request<PayslipAnalysis>("/payslips", { method: "POST", body });
}

export function listDocuments(): Promise<string[]> {
  return request<string[]>("/documents");
}

export function askQuestion(chatRequest: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(chatRequest),
  });
}

export function getConfig(): Promise<AppConfig> {
  return request<AppConfig>("/config");
}
