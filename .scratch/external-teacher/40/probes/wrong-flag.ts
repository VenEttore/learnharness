/** Ticket 43 (from seat B of ticket 40's interrogate round 1): what each
 *  reader says for a stored quiz answer whose flag is a string. Run:
 *  NODE_ENV=test node node_modules/tsx/dist/cli.mjs .scratch/external-teacher/40/probes/wrong-flag.ts */
import React from "react";
(globalThis as Record<string, unknown>).React = React;
import { renderToStaticMarkup } from "react-dom/server";
import { AnsweredCard } from "../../../../components/answered-card.tsx";
import { sideChatLessonDocument, sessionMarkdown } from "../../../../src/core/index.ts";
import { withAuthoredText } from "../../../../src/core/answer-authored-text.ts";
import { compactAnswerForModel } from "../../../../src/core/question-core.ts";

// HEAD's page path passes a stored record through readableAnswer; the base
// page has no such module and reads the record as stored.
let readable: ((a: never) => never) | undefined;
try { readable = (await import("../../../../src/core/answer-shape.ts")).readableAnswer as never; } catch { readable = undefined; }
console.log(readable ? "# HEAD: the page reads through readableAnswer" : "# BASE: the page reads the record as stored");

const PROBE = { question: "Which one is prime?", options: [{ label: "Nine", value: "9" }, { label: "Seven", value: "7" }], correctAnswer: "7", explanation: "Seven has no divisors." };
const stored = { kind: "quiz", tool: "probe", questionText: PROBE.question, dontKnow: false, answers: [{ index: 2, label: "Seven", value: "7" }], correct: "true", correctIndices: [2], options: [{ index: 1, label: "Nine" }, { index: 2, label: "Seven" }], answeredAt: "2026-11-20T10:00:00.000Z" };

// 1. The old server stored it: neither the save guard nor the compact form throws.
withAuthoredText(stored as never, { tool: "probe", input: PROBE });
compactAnswerForModel(stored as never);
console.log("the save path accepts this record (so the old server stored it)");
console.log("the record holds:  correct = " + JSON.stringify(stored.correct));

// 2. What the page's card says.
const card = (answer: unknown) => renderToStaticMarkup(React.createElement(AnsweredCard, { answer: (readable ? readable(answer as never) : answer) as never, input: PROBE, toolCallId: "q1", toolName: "probe" }));
const told = (html: string) => [html.includes(">correct<") ? "correct" : "", html.includes(">incorrect<") ? "incorrect" : "",
	(html.includes("Didn&#x27;t know") || html.includes("Didn't know")) ? "didn't-know" : "",
	html.includes('data-testid="dismissed-question-card"') ? "dismissed-card" : "",
	html.includes('data-testid="answered-card"') ? "answered-card" : ""].filter(Boolean).join("+") || "(nothing)";

console.log("\n--- the page's card ---");
console.log(`correct: "true"     -> ${told(card(stored))}`);
console.log(`dontKnow: "true"     -> ${told(card({ ...stored, correct: false, dontKnow: "true" }))}`);
console.log(`dismissed: "true"    -> ${told(card({ ...stored, dismissed: "true" }))}`);

// 3. The other readers, for contrast.
const messages = [
	{ id: "u1", role: "user", content: "Teach me primes", timestamp: 0 },
	{ id: "a1", role: "assistant", content: [{ type: "toolCall", id: "q1", name: "probe", arguments: PROBE }], api: "faux", stopReason: "toolUse", usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } }, timestamp: 0, provider: "external", model: "bot-teacher" },
	{ id: "r1", role: "toolResult", toolCallId: "q1", toolName: "probe", content: [{ type: "text", text: "{}" }], details: stored, isError: false, timestamp: 0 },
] as never;
const doc = sideChatLessonDocument(messages);
console.log("\n--- the other readers ---");
console.log("the side document says:   " + (doc.match(/Verdict: [a-z]+\./) ?? ["(no verdict line)"])[0]);
const md = sessionMarkdown(messages, { title: "T", anchors: false, learnerRecord: true, createdAt: "2026-12-23T00:00:00Z" });
console.log("the Markdown export says: " + ((md.match(/The learner answered (in)?correctly\./) ?? ["(no verdict line)"])[0]));
