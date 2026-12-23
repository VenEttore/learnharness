/**
 * BOT-RUN LESSON VIEW, gates that need a loaded model catalog (fork, ADR
 * 0001; external-teacher ticket 37). The catalog is a module-level cache, so
 * this file is separate from render-bot-run-lesson.test.tsx, which mounts a
 * keyless install. Each case has an ordinary-lesson control.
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
const win = dom.window as unknown as Record<string, unknown>;
for (const k of ["window", "document", "HTMLElement", "Element", "Node", "MutationObserver"]) {
	if (g[k] === undefined) g[k] = (dom as unknown as Record<string, unknown>)[k];
}
g.Event = dom.Event;
g.CustomEvent = dom.CustomEvent;
g.IS_REACT_ACT_ENVIRONMENT = true;
g.requestAnimationFrame ??= (cb: (t: number) => void) => setTimeout(() => cb(Date.now()), 0);
g.cancelAnimationFrame ??= (id: number) => clearTimeout(id);
g.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
g.IntersectionObserver ??= class { observe() {} unobserve() {} disconnect() {} };
win.matchMedia ??= () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
g.matchMedia ??= win.matchMedia;
g.getComputedStyle ??= () => ({ getPropertyValue: () => "", overflow: "auto", overflowX: "visible", overflowY: "visible", userSelect: "text" });
win.getComputedStyle ??= g.getComputedStyle;
((dom.window as unknown as { HTMLElement: { prototype: Record<string, unknown> } }).HTMLElement.prototype).getAnimations ??= () => [];
win.location ??= new URL("http://localhost/chat/chat_x");
g.location ??= win.location;
g.NodeFilter = { ...(g.NodeFilter as object | undefined), SHOW_TEXT: 4 };

/** A selection inside one text node, as in selection-toolbar-integration.test.tsx. */
const rect = { left: 4, top: 4, right: 20, bottom: 16, width: 16, height: 12, x: 4, y: 4, toJSON() {} };
const range = (start?: Node, from = 0, end = start, to = from) => ({
	startContainer: start!, startOffset: from, endContainer: end!, endOffset: to,
	get commonAncestorContainer() { return this.startContainer === this.endContainer ? this.startContainer : dom.document.body; },
	cloneRange() { return range(this.startContainer, this.startOffset, this.endContainer, this.endOffset); },
	intersectsNode(node: Node) { return [this.startContainer, this.endContainer].some((p) => node === p || node.contains(p)); },
	setStart(node: Node, offset: number) { this.startContainer = node; this.startOffset = offset; },
	setEnd(node: Node, offset: number) { this.endContainer = node; this.endOffset = offset; },
	setStartBefore(node: Node) { this.setStart(node.parentNode!, Array.from(node.parentNode!.childNodes).indexOf(node as ChildNode)); },
	selectNodeContents(node: Node) { this.setStart(node, 0); this.setEnd(node, node.textContent?.length ?? 0); },
	toString() { return this.startContainer.textContent?.slice(this.startOffset, this.endOffset) ?? ""; },
	getBoundingClientRect() { return rect; }, getClientRects() { return [rect]; },
});
// linkedom has no layout: every element is on screen and as large as the page.
const page = { left: 0, top: 0, right: 900, bottom: 700, width: 900, height: 700, x: 0, y: 0, toJSON() {} };
Object.assign(dom.window.HTMLElement.prototype, { getBoundingClientRect: () => page });
win.innerWidth ??= 900;
win.innerHeight ??= 700;
let selected: ReturnType<typeof range> | null = null;
Object.assign(dom.window, { getSelection: () => ({
	get rangeCount() { return selected ? 1 : 0; }, get isCollapsed() { return !selected; },
	getRangeAt() { return selected!; }, removeAllRanges() { selected = null; },
}) });
Object.assign(dom.document, { createRange: () => range() });

const lessonSoFar = [
	{ id: "u1", role: "user", content: "Teach me limits", timestamp: 0 },
	{
		id: "a1", role: "assistant", content: [{ type: "text", text: "A limit is the value a function approaches." }],
		api: "faux", stopReason: "stop",
		usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
		timestamp: 0, provider: "external", model: "bot-teacher",
	},
];

/** The input type of each POST to /api/chat. */
const posts: string[] = [];
let pickerOpened = 0;
const realFetch = globalThis.fetch;
const gone = { provider: "openrouter", id: "gone-model" };

before(() => {
	// One provider has a key, but the catalog no longer lists the lesson's model.
	globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
		const url = String(input);
		if (url === "/api/chat") {
			posts.push(JSON.parse(String(init?.body)).input.type);
			return Response.json({ ok: true });
		}
		if (url === "/api/chats/chat_x") return Response.json({ messages: lessonSoFar, settings: { model: gone } });
		if (url === "/api/settings") return Response.json({ settings: { models: { strong: { model: gone } } } });
		if (url.startsWith("/api/models")) return Response.json({ providers: [{ id: "anthropic", keyPresent: true }], models: [], slots: {} });
		if (url.endsWith("/side-chats")) return Response.json({ threads: [], answering: {} });
		return Response.json({});
	}) as typeof globalThis.fetch;
	dom.window.addEventListener("lh:kbd-open-model-picker", () => { pickerOpened++; });
});
after(() => { globalThis.fetch = realFetch; });

const quietSource = (): NotifySource => ({ close() {}, onOpen() {}, onEvent() {} });
const noop = () => {};
const stubRouter = { push: noop, replace: noop, refresh: noop, prefetch: noop, back: noop, forward: noop } as unknown as React.ContextType<typeof AppRouterContext>;
const settle = () => new Promise((r) => setTimeout(r, 60));

async function withLesson(botRun: boolean, run: (host: HTMLElement) => Promise<void>) {
	const { Chat } = await import("../components/chat.tsx");
	const host = document.createElement("div");
	document.body.appendChild(host);
	const root = ReactDOMClient.createRoot(host);
	await act(async () => {
		root.render(
			<ServerEventsProvider connect={quietSource}>
				<AppRouterContext.Provider value={stubRouter}>
					<PathnameContext.Provider value="/chat/chat_x">
						<InteractionLayersProvider>
							<Chat chatId="chat_x" title="Lesson" initialMessages={lessonSoFar as never} botRun={botRun} />
						</InteractionLayersProvider>
					</PathnameContext.Provider>
				</AppRouterContext.Provider>
			</ServerEventsProvider>,
		);
	});
	await act(settle);
	try {
		await run(host);
	} finally {
		selected = null;
		await act(async () => root.unmount());
		host.remove();
	}
}

async function send(host: HTMLElement, text: string) {
	posts.length = 0;
	pickerOpened = 0;
	const form = host.querySelector('[data-testid="composer"]')!;
	const box = form.querySelector('[role="textbox"]')!;
	await act(async () => {
		box.textContent = text;
		box.dispatchEvent(new Event("input", { bubbles: true }));
	});
	await act(async () => {
		form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
		await settle();
	});
}

/** The accessible names in the selection toolbar after teacher text is selected. */
async function selectTeacherText(host: HTMLElement): Promise<string[]> {
	let text: Node | null | undefined = host.querySelector("[data-source-message-id]");
	while (text && text.nodeType !== 3) text = [...text.childNodes].find((n) => n.textContent?.includes("A limit"));
	assert.ok(text, "the teacher text renders");
	await act(async () => {
		selected = range(text, 0, text, 20);
		document.dispatchEvent(new Event("selectionchange"));
		await settle();
	});
	const buttons = document.querySelectorAll('[data-testid="selection-toolbar"] button');
	return [...buttons].map((b) => b.getAttribute("aria-label") ?? b.textContent ?? "");
}

describe("the lesson's model is no longer available", () => {
	it("control: an ordinary lesson opens the model picker instead of sending", async () => {
		await withLesson(false, async (host) => {
			await send(host, "hello");
			assert.deepEqual(posts, []);
			assert.equal(pickerOpened, 1);
		});
	});

	it("a bot-run lesson sends the text: it needs no model", async () => {
		await withLesson(true, async (host) => {
			await send(host, "my answer");
			assert.deepEqual(posts, ["text"]);
			assert.equal(pickerOpened, 0);
		});
	});
});

describe("the toolbar on selected teacher text", () => {
	const sideQuestion = /side question/i;

	it("control: an ordinary lesson offers a side question", async () => {
		await withLesson(false, async (host) => {
			const names = await selectTeacherText(host);
			assert.ok(names.some((n) => sideQuestion.test(n)), `toolbar: ${names.join(", ")}`);
		});
	});

	it("a bot-run lesson offers the other actions, but no side question", async () => {
		await withLesson(true, async (host) => {
			const names = await selectTeacherText(host);
			assert.ok(names.length > 0, "the toolbar still opens");
			assert.ok(!names.some((n) => sideQuestion.test(n)), `toolbar: ${names.join(", ")}`);
		});
	});
});
