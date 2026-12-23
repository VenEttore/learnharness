/** The shape of a question's answer (fork; external-teacher ticket 40).
 *
 * An answer request carries the whole answer record, and the record is
 * stored as sent. A bench that built requests by hand stored
 * `options: "oops"`, and the lesson page then failed on every load. So the
 * two sides share one list of what each field must be: the request parsers
 * (input-events.ts) refuse a wrong field, and the readers of stored answers
 * drop it, for the records saved before the refusal.
 *
 * An absent or null field is fine on both sides: older records are partial.
 * Whether an answer fits its question is not checked here. */
import type { QuestionAnswerData } from "./question-core.ts";

const isRow = (v: unknown) => isObject(v) && Number.isInteger(v.index) && typeof v.label === "string";

/** List fields: what each item must be. Older picks can be plain strings. */
const LISTS = {
	options: { item: isRow, wants: "a list of { index, label } rows" },
	answers: { item: (v: unknown) => typeof v === "string" || isRow(v), wants: "a list of { index, label } picks" },
	correctIndices: { item: (v: unknown) => Number.isInteger(v), wants: "a list of whole numbers" },
} satisfies Partial<Record<keyof QuestionAnswerData, unknown>>;

const SCALARS = {
	kind: "string", tool: "string", questionType: "string", questionText: "string", answeredAt: "string",
	other: "string", text: "string", thinking: "string", note: "string", readingThinking: "string",
	committed: "string", explanation: "string", confidence: "number",
	dontKnow: "boolean", correct: "boolean", dismissed: "boolean", optionOrder: "object",
} satisfies Partial<Record<keyof QuestionAnswerData, string>>;

/** The first field with a wrong shape, in words, or undefined. */
export function answerShapeProblem(answer: object): string | undefined {
	const fields = answer as Record<string, unknown>;
	for (const [name, { item, wants }] of Object.entries(LISTS)) {
		const value = fields[name] ?? [];
		if (!Array.isArray(value) || !value.every(item)) return `answer.${name} must be ${wants}`;
	}
	for (const [name, type] of Object.entries(SCALARS)) {
		const value = fields[name] ?? undefined;
		if (value !== undefined && typeof value !== type) return `answer.${name} must be ${type === "object" ? "an" : "a"} ${type}`;
	}
	return undefined;
}

/** A stored answer without what cannot be read: a wrong field is absent, a
 *  wrong row is left out of its list. A well-formed record is returned
 *  itself. For display only; never save the result. */
export function readableAnswer(stored: QuestionAnswerData): QuestionAnswerData {
	if (Array.isArray(stored.answers) && answerShapeProblem(stored) === undefined) return stored;
	const out: Record<string, unknown> = { ...stored };
	for (const [name, { item }] of Object.entries(LISTS)) {
		const value = out[name];
		out[name] = Array.isArray(value) ? value.filter(item) : undefined;
	}
	for (const [name, type] of Object.entries(SCALARS)) {
		if (typeof out[name] !== type) out[name] = undefined;
	}
	return { ...out, answers: out.answers ?? [] } as unknown as QuestionAnswerData;
}

function isObject(value: unknown): value is Record<string, unknown> {
	return typeof value === "object" && value !== null;
}
