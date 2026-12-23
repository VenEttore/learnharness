/**
 * BOT-RUN LESSON VIEW (fork, ADR 0001; external-teacher ticket 04): the
 * full chat view mounted on a keyless install. A bot-run lesson sends what
 * the owner types and shows no "add a key" prompt; the same keyless view
 * on an ordinary lesson still opens setup instead (the control).
 *
 * linkedom as the DOM, as in render-update-banner.test.tsx.
 */
import React from "react";
(globalThis as Record<string, unknown>).React = React;

import assert from "node:assert/strict";
import { describe, it, before, after } from "node:test";
import * as ReactDOMClient from "react-dom/client";
import { act } from "react";
import { parseHTML } from "linkedom";
import { ServerEventsProvider, type NotifySource } from "../components/server-events.tsx";
import { InteractionLayersProvider } from "../components/interaction-layers.tsx";
import { AppRouterContext } from "next/dist/shared/lib/app-router-context.shared-runtime";
import { PathnameContext } from "next/dist/shared/lib/hooks-client-context.shared-runtime";

const dom = parseHTML("<!doctype html><html><head></head><body></body></html>");
const g = globalThis as Record<string, unknown>;
for (const k of ["window", "document", "HTMLElement", "Element", "Node", "MutationObserver"]) {
	if (g[k] === undefined) g[k] = (dom as unknown as Record<string, unknown>)[k];
}
// The view dispatches events on linkedom's window: Node's own Event and
// CustomEvent classes are not accepted there.
g.Event = dom.Event;
g.CustomEvent = dom.CustomEvent;
g.IS_REACT_ACT_ENVIRONMENT = true;
// Browser APIs the chat view's layout hooks call that linkedom lacks.
g.requestAnimationFrame ??= (cb: (t: number) => void) => setTimeout(() => cb(Date.now()), 0);
g.cancelAnimationFrame ??= (id: number) => clearTimeout(id);
g.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
g.IntersectionObserver ??= class { observe() {} unobserve() {} disconnect() {} };
(dom.window as unknown as Record<string, unknown>).matchMedia ??= () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
g.matchMedia ??= (dom.window as unknown as Record<string, unknown>).matchMedia;
g.getComputedStyle ??= () => ({ getPropertyValue: () => "", overflow: "auto" });
(dom.window as unknown as Record<string, unknown>).getComputedStyle ??= g.getComputedStyle;
((dom.window as unknown as { HTMLElement: { prototype: Record<string, unknown> } }).HTMLElement.prototype).getAnimations ??= () => [];
(dom.window as unknown as Record<string, unknown>).location ??= new URL("http://localhost/chat/chat_x");
g.location ??= (dom.window as unknown as Record<string, unknown>).location;

/** POSTs to /api/chat this test saw, by input type; "steer" for a steer,
 *  "abort" for a turn abort. */
const posts: string[] = [];
/** The text of each "text" POST, in order. */
const postedTexts: string[] = [];
/** Holds the stream attach open, so the view stays busy after a send. */
let streamDelayMs = 0;
/** The record the page refetches after a send (e.g. a question the bot
 *  wrote meanwhile); absent = an empty answer. */
let recordAfterSend: unknown[] | undefined;
const realFetch = globalThis.fetch;

before(() => {
	globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
		const url = String(input);
		if (url === "/api/chat") {
			const input = JSON.parse(String(init?.body)).input;
			posts.push(input.type);
			if (input.type === "text") postedTexts.push(input.text);
			return Response.json({ ok: true });
		}
		if (url === "/api/chats/chat_x" && recordAfterSend && posts.length > 0) return Response.json({ messages: recordAfterSend });
		if (url === "/api/activity/abort") {
			posts.push("abort");
			return Response.json({ error: "not_running" }, { status: 409 });
		}
		// Faithful to the steer route: a bot-run lesson has no live turn.
		if (url.endsWith("/steer")) {
			posts.push("steer");
			return Response.json({ error: "no live turn to steer" }, { status: 409 });
		}
		// Faithful to the side-chat list route: no side threads yet.
		if (url.endsWith("/side-chats")) return Response.json({ threads: [], answering: {} });
		if (url.endsWith("/stream") && streamDelayMs) await new Promise((r) => setTimeout(r, streamDelayMs));
		// A keyless install: the catalog says no provider has a key.
		if (url.startsWith("/api/models")) return Response.json({ providers: [{ id: "openrouter", keyPresent: false }], models: [], slots: {} });
		return Response.json({});
	}) as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = realFetch;
});

/** No server pushes in this test. */
const quietSource = (): NotifySource => ({ close() {}, onOpen() {}, onEvent() {} });

const noop = () => {};
const stubRouter = { push: noop, replace: noop, refresh: noop, prefetch: noop, back: noop, forward: noop } as unknown as React.ContextType<typeof AppRouterContext>;

async function mount(botRun: boolean, initialMessages: unknown[] = []) {
	const { Chat } = await import("../components/chat.tsx");
	const host = document.createElement("div");
	document.body.appendChild(host);
	const root = ReactDOMClient.createRoot(host);
	await act(async () => {
		root.render(
			<ServerEventsProvider connect={quietSource}>
				{/* Since upstream 0.6.0 the view reads the app router, its own
				    pathname (input is live only on /chat/<id>) and AppShell's
				    interaction layers. Navigation is never exercised here. */}
				<AppRouterContext.Provider value={stubRouter}>
					<PathnameContext.Provider value="/chat/chat_x">
						<InteractionLayersProvider>
							<Chat chatId="chat_x" title="Lesson" initialMessages={initialMessages as never} botRun={botRun} />
						</InteractionLayersProvider>
					</PathnameContext.Provider>
				</AppRouterContext.Provider>
			</ServerEventsProvider>,
		);
	});
	await act(async () => {
		await new Promise((r) => setTimeout(r, 20));
	});
	return { host, root };
}

/** Type into the composer the way React sees it, then click Send. */
async function typeAndSend(host: HTMLElement, text: string) {
	const box = host.querySelector('[data-testid="composer"] [role="textbox"]');
	assert.ok(box, "the composer renders");
	await act(async () => {
		box.textContent = text;
		box.dispatchEvent(new Event("input", { bubbles: true }));
	});
	const form = host.querySelector('[data-testid="composer"]')!;
	assert.ok(form?.querySelector('button[aria-label="Send"]'), "the send button renders");
	await act(async () => {
		// The Send button submits the composer form; linkedom does not run
		// a button's default action, so submit the form directly.
		form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
		await new Promise((r) => setTimeout(r, 20));
	});
}

function testIds(): string[] {
	return [...document.querySelectorAll("[data-testid]")].map((e) => e.getAttribute("data-testid")!);
}

// The control runs first: it also proves the keyless catalog has loaded
// (the catalog is a module-level cache), so the bot-run case below sees
// the same zero-keys truth an ordinary lesson does.
describe("keyless install: the chat view", () => {
	it("control: an ordinary lesson shows the add-key prompt and opens setup instead of sending", async () => {
		posts.length = 0;
		const { host, root } = await mount(false);
		assert.ok(testIds().includes("setup-cta-keys"), "the add-key prompt rides the composer");
		await typeAndSend(host, "hello");
		assert.deepEqual(posts, []);
		assert.ok(testIds().includes("setup-dialog"), "send opens the setup dialog");
		await act(async () => root.unmount());
		host.remove();
	});

	it("a bot-run lesson sends typed text and shows no add-key prompt", async () => {
		posts.length = 0;
		const { host, root } = await mount(true);
		assert.ok(!testIds().includes("setup-cta-keys"), "no add-key prompt");
		assert.ok(!testIds().includes("setup-cta"), "no set-up-models prompt");
		await typeAndSend(host, "my answer");
		assert.deepEqual(posts, ["text"], "the typed text is posted, and nothing else");
		assert.ok(!testIds().includes("setup-dialog"), "send never opens setup");
		assert.ok(testIds().includes("user-message"), "the sent text shows in the transcript");
		await act(async () => root.unmount());
		host.remove();
	});

	// Upstream 0.6.0's send path sends text typed while a send settles (an
	// ordinary lesson steers it instead). A bot-run lesson has no turn to
	// steer, so the second message is saved as text, after the first.
	it("a bot-run lesson sends a second message typed while the first send settles, in order", async () => {
		posts.length = 0;
		postedTexts.length = 0;
		streamDelayMs = 300;
		const { host, root } = await mount(true);
		await typeAndSend(host, "first");
		await typeAndSend(host, "second");
		const box = host.querySelector('[data-testid="composer"] [role="textbox"]');
		assert.ok(!posts.includes("steer"), "no steer: a bot-run lesson has no live turn to take one");
		assert.deepEqual(postedTexts, ["first", "second"], "both messages are posted as text, in order");
		assert.equal(box?.textContent, "", "the composer empties once the second is accepted");
		streamDelayMs = 0;
		await act(async () => {
			await new Promise((r) => setTimeout(r, 400));
		});
		await act(async () => root.unmount());
		host.remove();
	});

	it("a bot-run lesson offers no Stop and aborts nothing while a send settles", async () => {
		posts.length = 0;
		streamDelayMs = 300;
		const { host, root } = await mount(true);
		await typeAndSend(host, "first");
		const form = host.querySelector('[data-testid="composer"]')!;
		assert.ok(!form.querySelector('button[aria-label="Stop"]'), "no Stop button: there is no turn to stop");
		await act(async () => {
			// Enter on the empty composer, then Esc.
			form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
			window.dispatchEvent(new CustomEvent("lh:kbd-abort-turn"));
			await new Promise((r) => setTimeout(r, 20));
		});
		assert.deepEqual(posts, ["text"], "no turn abort is posted");
		assert.ok(!testIds().includes("abort-turn-dialog"), "Esc offers no turn abort");
		streamDelayMs = 0;
		await act(async () => {
			await new Promise((r) => setTimeout(r, 400));
		});
		await act(async () => root.unmount());
		host.remove();
	});

	it("a bot-run lesson's question dismissal promises no turn stop while a send settles", async () => {
		posts.length = 0;
		streamDelayMs = 300;
		// The bot asked a question while the owner's send was settling. A
		// complete quiz: since upstream 0.4.1 an incomplete one is
		// "malformed", not a question the learner can answer or dismiss.
		recordAfterSend = [{
			id: "a1",
			role: "assistant",
			content: [{ type: "toolCall", id: "q1", name: "quiz", arguments: {
				question: "Q?", options: [{ label: "Yes", value: "yes" }, { label: "No", value: "no" }], correctAnswer: "yes", explanation: "Yes is correct.",
			} }],
			stopReason: "toolUse",
			usage: { input: 0, output: 0, total: 0, cacheReads: 0, cacheWrites: 0 },
			timestamp: 0,
			provider: "external",
			model: "bot",
		}];
		const { host, root } = await mount(true);
		await typeAndSend(host, "first");
		await act(async () => {
			window.dispatchEvent(new CustomEvent("lh:kbd-abort-turn"));
			await new Promise((r) => setTimeout(r, 20));
		});
		assert.ok(testIds().includes("abort-turn-dialog"), "Esc opens the question dismissal");
		const copy = document.querySelector('[data-testid="abort-turn-line"]')?.textContent ?? "";
		assert.doesNotMatch(copy, /working turn stops/, "a bot-run lesson has no turn to stop");
		await act(async () => {
			document.querySelector<HTMLButtonElement>('[data-testid="abort-turn-confirm"]')?.click();
			await new Promise((r) => setTimeout(r, 20));
		});
		assert.ok(!posts.includes("abort"), "confirming posts no turn abort");
		streamDelayMs = 0;
		recordAfterSend = undefined;
		await act(async () => {
			await new Promise((r) => setTimeout(r, 400));
		});
		await act(async () => root.unmount());
		host.remove();
	});
});

// Side questions (upstream 0.6.0) are answered by LearnHarness's model, so a
// bot-run page offers none (ADR 0001, external-teacher 36); the server refuses
// them too (bot-run-side-questions.test.ts).
describe("side questions on the lesson page", () => {
	const lessonSoFar = [
		{ id: "u1", role: "user", content: "Teach me limits", timestamp: 0 },
		{
			id: "a1",
			role: "assistant",
			content: [{ type: "text", text: "A limit is the value a function approaches." }],
			api: "faux",
			stopReason: "stop",
			usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
			timestamp: 0,
			provider: "external",
			model: "bot-teacher",
		},
	];
	const sideButtons = () => document.querySelectorAll('[data-testid="side-conversation-button"]').length;

	it("control: an ordinary lesson offers a side question on teacher text", async () => {
		const { host, root } = await mount(false, lessonSoFar);
		assert.ok(sideButtons() > 0, "the side-question button renders");
		await act(async () => root.unmount());
		host.remove();
	});

	it("a bot-run lesson offers no side question, and the shortcut opens nothing", async () => {
		posts.length = 0;
		const { host, root } = await mount(true, lessonSoFar);
		assert.equal(sideButtons(), 0, "no side-question button");
		await act(async () => {
			window.dispatchEvent(new CustomEvent("lh:kbd-toggle-question-thread"));
			await new Promise((r) => setTimeout(r, 20));
		});
		assert.equal(document.querySelectorAll('[data-testid^="side-thread"]').length, 0, "no side thread opens");
		await act(async () => root.unmount());
		host.remove();
	});
});

// External-teacher 40: two bench lessons hold a probe answer whose `options`
// is the string "oops" (built by hand, saved before the server refused it).
// One such record must not take the whole page down.
describe("a lesson with one wrongly shaped answer record", () => {
	const usage = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } };
	const bot = (id: string, content: unknown[], stopReason: string) => ({ id, role: "assistant", content, api: "faux", stopReason, usage, timestamp: 0, provider: "external", model: "bot-teacher" });
	const PROBE = { question: "Which one is prime?", options: [{ label: "Nine", value: "9" }, { label: "Seven", value: "7" }], correctAnswer: "7", explanation: "Seven has no divisors." };
	const answered = { kind: "quiz", tool: "probe", questionText: PROBE.question, dontKnow: false, answers: [{ index: 2, label: "Seven", value: "7" }], correctIndices: [2], correct: true, answeredAt: "2026-11-20T10:00:00.000Z" };
	const lesson = (details: Record<string, unknown>) => [
		{ id: "u1", role: "user", content: "Teach me primes", timestamp: 0 },
		bot("a1", [{ type: "toolCall", id: "p1", name: "probe", arguments: PROBE }], "toolUse"),
		{ id: "r1", role: "toolResult", toolCallId: "p1", toolName: "probe", content: [{ type: "text", text: "{}" }], details, isError: false, timestamp: 0 },
		bot("a2", [{ type: "text", text: "Good. Next, composites." }], "stop"),
	];
	const textOf = async (messages: unknown[]) => {
		const { host, root } = await mount(true, messages);
		const text = host.textContent ?? "";
		await act(async () => root.unmount());
		host.remove();
		return text;
	};

	it("control: a well-formed record shows its options", async () => {
		const text = await textOf(lesson({ ...answered, options: [{ index: 1, label: "Nine" }, { index: 2, label: "Seven" }] }));
		assert.match(text, /Nine/);
		assert.match(text, /composites/);
	});

	const wrong: [string, Record<string, unknown>][] = [
		["options is a string", { options: "oops" }],
		["an option row is null", { options: [null, { index: 2, label: "Seven" }] }],
		["answers is missing", { answers: undefined }],
		["answers is a string", { answers: "7" }],
		["correctIndices is a number", { correctIndices: 2 }],
		["the thinking is an object", { thinking: { en: "hm" }, readingThinking: { en: "hm" } }],
	];
	for (const [name, fields] of wrong) {
		it(`shows the question, the verdict and the rest of the lesson when ${name}`, async () => {
			const text = await textOf(lesson({ ...answered, ...fields }));
			assert.match(text, /Which one is prime\?/);
			assert.match(text, /(?<!in)correct/);
			assert.match(text, /Good\. Next, composites\./);
		});
	}
});

// The chat-first loop puts the feedback and the teaching text in a question's
// `text` field instead of a separate `say` (external-teacher 41), so the page
// must draw that text the same whichever command carried it.
describe("teaching text beside a question", () => {
	const TEXT = "**Right**: each comparison halves $n$.\n\nAfter $k$ halvings:\n\n$$n/2^k = 1$$\n\n- so $k = \\log_2 n$\n- `lo = mid + 1` drops the half\n\n| n | steps |\n|---|---|\n| 8 | 3 |";
	const question = {
		quiz: { type: "check", nodeId: "halving", question: "How many halvings for 16?", options: [{ label: "4", value: "a" }, { label: "8", value: "b" }], explanation: "2^4 = 16.", correctAnswer: "a" },
		explain: { type: "check", nodeId: "halving", question: "Why log2 n?", correctAnswer: "Halving n down to 1 takes log2 n steps." },
		ask_user_question: { question: "Shall we go on?", options: [{ label: "Yes", value: "yes" }, { label: "Later", value: "later" }] },
	};
	/** The teaching text as the page draws it, when `calls` follow it. */
	async function drawn(calls: unknown[]): Promise<string> {
		const turn = {
			id: "a1", role: "assistant", content: [{ type: "text", text: TEXT }, ...calls], api: "faux", provider: "external", model: "bot-teacher", stopReason: "stop", timestamp: 0,
			usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
		};
		const { host, root } = await mount(true, [{ id: "u1", role: "user", content: "Teach me", timestamp: 0 }, turn]);
		const passages = [...host.querySelectorAll('[data-source-message-id="a1"]')].map((e) => e.innerHTML).join("");
		await act(async () => root.unmount());
		host.remove();
		return passages;
	}

	it("reads the same in a say and in a quiz, explain or ask", async () => {
		const said = await drawn([]);
		for (const part of ["<strong", "<table", "lo = mid + 1", 'data-tex="n/2^k = 1"', "<li"]) assert.ok(said.includes(part), `the say draws ${part}: ${said}`);
		for (const [name, input] of Object.entries(question)) assert.equal(await drawn([{ type: "toolCall", id: `call_${name}`, name, arguments: input }]), said, name);
	});
});
