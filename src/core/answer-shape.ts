/** The shape of a question's answer (fork; external-teacher ticket 40).
 *
 * An answer request carries the whole answer record. All of it but the
 * question's own text (answer-authored-text.ts) is stored as sent. A bench
 * that built requests by hand stored `options: "oops"`, and the lesson page
 * then failed on every load. So the two sides share one list of what each
 * field must be: the request parsers (input-events.ts) refuse a wrong
 * field, and the readers of stored answers drop it, for the records saved
 * before the refusal.
 *
 * An absent or null field is fine on both sides: older records are partial.
 * Whether an answer fits its question is not checked here. For `images` this
 * is only what a reader needs; the parsers also run its full validator
 * (validatePluginSubmissionImages). */
import type { QuestionAnswerData } from "./question-core.ts";

type Check = (value: unknown) => boolean;
/** What a field must be. A list field names its items' check instead, so a
 *  reader can keep the good items. */
type Field = { wants: string } & ({ is: Check } | { each: Check });

const isText: Check = (v) => typeof v === "string";
const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const isRow = (v: unknown): v is Record<string, unknown> => isObject(v) && Number.isInteger(v.index) && isText(v.label);
/** Older picks can be plain strings. */
const isPick: Check = (v) => isText(v) || (isRow(v) && isText(v.value ?? ""));

const text: Field = { is: isText, wants: "a string" };
const flag: Field = { is: (v) => typeof v === "boolean", wants: "a boolean" };
const FIELDS: Record<keyof QuestionAnswerData, Field> = {
	kind: text, tool: text, questionType: text, questionText: text, answeredAt: text,
	other: text, text, thinking: text, note: text, readingThinking: text, committed: text, explanation: text,
	dontKnow: flag, correct: flag, dismissed: flag,
	confidence: { is: (v) => typeof v === "number", wants: "a number" },
	options: { each: isRow, wants: "a list of { index, label } rows" },
	answers: { each: isPick, wants: "a list of { index, label } picks (value: text, optional) or plain texts" },
	correctIndices: { each: Number.isInteger, wants: "a list of whole numbers" },
	optionOrder: { is: (v) => isObject(v) && Object.values(v).every(Number.isInteger), wants: "an object whose values are whole numbers" },
	images: { is: (v) => isObject(v) && Object.values(v).every((list) => Array.isArray(list) && list.every(isObject)), wants: "a map of channels to image lists" },
};

const fits = (field: Field, value: unknown) => value === undefined || value === null ||
	("is" in field ? field.is(value) : Array.isArray(value) && value.every(field.each));

/** The first field with a wrong shape, in words, or undefined. */
export function answerShapeProblem(answer: object): string | undefined {
	const wrong = Object.entries(FIELDS).find(([name, field]) => !fits(field, (answer as Record<string, unknown>)[name]));
	return wrong && `answer.${wrong[0]} must be ${wrong[1].wants}`;
}

/** A stored answer without what cannot be read: a wrong field reads as
 *  undefined, a wrong row is left out of its list, and `answers` is always a
 *  list. A record that needs none of this is returned itself. For display
 *  only; never save the result. */
export function readableAnswer(stored: QuestionAnswerData): QuestionAnswerData {
	if (Array.isArray(stored.answers) && answerShapeProblem(stored) === undefined) return stored;
	const out: Record<string, unknown> = { ...stored };
	for (const [name, field] of Object.entries(FIELDS)) {
		const value = out[name];
		if (!fits(field, value)) out[name] = "each" in field && Array.isArray(value) ? value.filter(field.each) : undefined;
	}
	return { ...out, answers: out.answers ?? [] } as unknown as QuestionAnswerData;
}
