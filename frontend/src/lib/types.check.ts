// A "test" that runs at compile time: if the types in types.ts are wrong,
// `npx tsc --noEmit` fails. Nothing here runs in the browser.
import type { ChatRequest, ChatResponse, ChatSource } from "./types";

const source: ChatSource = {
  document: "contract_002",
  section_number: 6,
  title: "ימי מחלה",
  text: "העובד יצבור 1.5 ימי מחלה בגין כל חודש עבודה.",
  similarity: 0.774,
};

export const response: ChatResponse = {
  answer: "לפי סעיף 6 בחוזה, נצברים 1.5 ימי מחלה בחודש.",
  sources: [source],
  tools_used: ["search_documents"],
};

export const request: ChatRequest = {
  document: "contract_002",
  question: "כמה ימי מחלה מגיעים לי?",
};

// Each line below must NOT compile. If it does, the type is too loose.

// @ts-expect-error - similarity is a number, not a string
export const wrongSimilarity: ChatSource = { ...source, similarity: "0.77" };

// @ts-expect-error - section_number is required
export const missingSection: ChatSource = { document: "x", title: "x", text: "x", similarity: 1 };

// @ts-expect-error - sources is a list of ChatSource, not of strings
export const wrongSources: ChatResponse = { answer: "x", sources: ["סעיף 6"], tools_used: [] };

// @ts-expect-error - a request needs a question
export const missingQuestion: ChatRequest = { document: "contract_002" };
