/** Writes two bot-run lessons into LH_DATA_DIR and prints their ids: one
 *  with the stored `options: "oops"` answer, one with the probe still open. */
import { fauxAssistantMessage, fauxText, fauxToolCall } from "@earendil-works/pi-ai";
import { newUserMessage, type LhMessage } from "../../../src/core/index.ts";
import { chatStore } from "../../../src/store/chats.ts";

const PROBE = { question: "Which one is prime?", options: [{ label: "Nine", value: "9" }, { label: "Seven", value: "7" }], correctAnswer: "7", explanation: "Seven has no divisors." };
const probe = { ...fauxAssistantMessage([fauxToolCall("probe", PROBE, { id: "p1" })], { stopReason: "toolUse" }), id: "a1" } as LhMessage;
const details = { kind: "quiz", tool: "probe", questionText: PROBE.question, options: "oops", dontKnow: false, answers: [{ index: 2, label: "Seven", value: "7" }], correct: true, correctIndices: [2], answeredAt: "2026-11-20T10:00:00.000Z" };
const answer = { id: "r1", role: "toolResult", toolCallId: "p1", toolName: "probe", content: [{ type: "text", text: "{}" }], details, isError: false, timestamp: Date.now() } as LhMessage;
const next = { ...fauxAssistantMessage([fauxText("Good. Next, composites.")]), id: "a2" } as LhMessage;

const bad = chatStore.createChat("Bad answer", undefined, { driver: "external", externalKey: "bad" });
chatStore.saveMessages(bad.id, [newUserMessage("Teach me primes"), probe, answer, next]);
const open = chatStore.createChat("Open probe", undefined, { driver: "external", externalKey: "open" });
chatStore.saveMessages(open.id, [newUserMessage("Teach me primes"), probe]);
console.log(bad.id, open.id);
