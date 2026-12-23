/**
 * A STORED ANSWER WITH A WRONG SHAPE (fork, external-teacher 40), read
 * outside the page: the side model's lesson document and the Markdown
 * export must still give the rest of the lesson. The page itself is in
 * render-bot-run-lesson.test.tsx, the refusal in bot-run-page-input.test.ts.
 */
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { fauxAssistantMessage, fauxText, fauxToolCall } from "@earendil-works/pi-ai";
import { readableAnswer, sessionMarkdown, sideChatLessonDocument, type LhMessage, type QuestionAnswerData } from "../src/core/index.ts";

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
