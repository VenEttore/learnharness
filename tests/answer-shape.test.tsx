/**
 * A STORED ANSWER WITH A WRONG SHAPE (fork, external-teacher 40), read
 * outside the page: the side model's lesson document and the Markdown
 * export must still give the rest of the lesson. The page itself is in
 * render-bot-run-lesson.test.tsx, the refusal in bot-run-page-input.test.ts.
 * The last test puts every kind of wrong value in every answer field.
 */
import React from "react";
(globalThis as Record<string, unknown>).React = React;

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { fauxAssistantMessage, fauxText, fauxToolCall } from "@earendil-works/pi-ai";
import { AnsweredCard } from "../components/answered-card.tsx";
import { ThinkingBlock } from "../components/thinking-block.tsx";
import { ChatInputError, parseChatInput, parseDismissInput, readableAnswer, sessionMarkdown, sideChatLessonDocument, type LhMessage, type QuestionAnswerData } from "../src/core/index.ts";

const PROBE = { question: "Which one is prime?", options: [{ label: "Nine", value: "9" }, { label: "Seven", value: "7" }], correctAnswer: "7", explanation: "Seven has no divisors." };
const answered = {
	kind: "quiz", tool: "probe", questionText: PROBE.question, dontKnow: false, correct: true, correctIndices: [2],
	options: [{ index: 1, label: "Nine" }, { index: 2, label: "Seven" }], answers: [{ index: 2, label: "Seven", value: "7" }],
	answeredAt: "2026-11-20T10:00:00.000Z",
} satisfies QuestionAnswerData;

function lesson(details: unknown): LhMessage[] {
	return [
		{ ...fauxAssistantMessage([fauxToolCall("probe", PROBE, { id: "p1" })], { stopReason: "toolUse" }), id: "a1" },
		{ id: "r1", role: "toolResult", toolCallId: "p1", toolName: "probe", content: [{ type: "text", text: "{}" }], details, isError: false, timestamp: 0 },
		{ ...fauxAssistantMessage([fauxText("Good. Next, composites.")]), id: "a2" },
	] as LhMessage[];
}

describe("a stored answer whose options is a string", () => {
	for (const [name, render] of [["the side model's lesson document", sideChatLessonDocument], ["the Markdown export", (m: LhMessage[]) => sessionMarkdown(m, { learnerRecord: true })]] as const) {
		it(`${name} keeps the question, the verdict and the rest of the lesson`, () => {
			const text = render(lesson({ ...answered, options: "oops" }));
			assert.match(text, /Which one is prime\?/);
			assert.match(text, /correct/);
			assert.match(text, /Next, composites\./);
		});
	}
});

describe("readableAnswer", () => {
	it("returns a well-formed record itself, older partial forms included", () => {
		for (const saved of [answered, { ...answered, answers: ["Seven"] }, { ...answered, options: undefined, confidence: null }]) {
			assert.equal(readableAnswer(saved as never), saved);
		}
	});

	it("drops only what cannot be read", () => {
		const saved = { ...answered, options: [null, answered.options[1]], correctIndices: "2", thinking: "hm" };
		const { correctIndices: _dropped, ...rest } = answered;
		// Through JSON: an absent field and an undefined one are the same record.
		assert.deepEqual(JSON.parse(JSON.stringify(readableAnswer(saved as never))), { ...rest, options: [answered.options[1]], thinking: "hm" });
	});
});

// Two review rounds each found one more field that no check named, so this
// goes over all of them: a new field of the answer fails to compile here.
describe("any wrong value in any answer field", () => {
	const FIELDS = Object.keys({
		kind: 1, tool: 1, questionType: 1, questionText: 1, options: 1, optionOrder: 1, dontKnow: 1, answers: 1, other: 1, text: 1, thinking: 1, note: 1,
		readingThinking: 1, images: 1, confidence: 1, correct: 1, correctIndices: 1, committed: 1, explanation: 1, dismissed: 1, answeredAt: 1,
	} satisfies Record<keyof QuestionAnswerData, 1>);
	const WRONG = ["oops", 5, true, {}, { a: {} }, [], [null], [{}], ["oops"], [[1]], { answer: "oops" }, { answer: [null] }, { thinking: 5 }, { readingThinking: ["oops"] }];
	const cases = FIELDS.flatMap((field) => WRONG.map((value) => ({ field, value, label: `${field}=${JSON.stringify(value)}` })));

	for (const kind of ["quiz", "ask", "explain", "skip"]) {
		it(`is readable on the card and in the side model's document (${kind})`, () => {
			const base = { ...answered, kind: kind === "skip" ? "quiz" : kind, ...(kind === "skip" ? { dismissed: true } : {}) };
			for (const { field, value, label } of [...cases, ...FIELDS.map((field) => ({ field, value: null, label: `${field}=null` }))]) {
				const stored = { ...base, [field]: value } as never;
				const answer = readableAnswer(stored);
				// No call input: nothing but the record supplies the text.
				assert.doesNotThrow(() => renderToStaticMarkup(<>
					<AnsweredCard answer={answer} />
					<ThinkingBlock testId="reading" label="READING" text={answer.readingThinking ?? ""} images={answer.images?.readingThinking} />
				</>), label);
				assert.doesNotThrow(() => sideChatLessonDocument(lesson(stored)), label);
			}
		});
	}

	it("is refused by both input parsers, or is a value the readers return unchanged", () => {
		for (const { field, value, label } of cases) {
			const answer = { ...answered, dismissed: true, [field]: value };
			for (const parse of [() => parseChatInput({ type: "answer", toolCallId: "p1", answer }), () => parseDismissInput({ type: "dismiss", toolCallId: "p1", answer })]) {
				try { parse(); } catch (error) {
					assert.ok(error instanceof ChatInputError, label);
					continue;
				}
				assert.equal(readableAnswer(answer as never), answer, label);
			}
		}
	});
});
