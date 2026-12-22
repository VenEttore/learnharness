/**
 * COVERAGE RING REFRESH (fork, external-teacher ticket 30): the lesson page's
 * coverage ring redraws after a graph write that has no run row, such as a
 * Bot Teacher's `lh findings`. Since upstream 0.9 the ring re-reads coverage
 * on every activity refresh, so the fork has no code of its own here; this
 * test keeps that promise. The ring is mounted under the app's events and
 * activity providers with a fake source and a fake server behind fetch. An
 * activity-changed frame, or a reconnect after a missed one, must redraw it
 * although the feed lists no run.
 *
 * linkedom as the DOM, as in card-live-refresh.test.tsx.
 */
import React, { act } from "react";
(globalThis as Record<string, unknown>).React = React;

import assert from "node:assert/strict";
import { after, describe, it } from "node:test";
import * as ReactDOMClient from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { parseHTML } from "linkedom";
import { ServerEventsProvider, type NotifySource } from "../components/server-events.tsx";
// AppShell provides interaction layers since upstream 0.6.0.
import { InteractionLayersProvider } from "../components/interaction-layers.tsx";
import { ActivityProvider } from "../components/activity-dock.tsx";
import { CoverageRing, CoverageRingGlyph, type SessionCoverage } from "../components/extraction-coverage.tsx";

const dom = parseHTML("<!doctype html><html><head></head><body></body></html>");
const g = globalThis as Record<string, unknown>;
for (const k of ["window", "document", "HTMLElement", "Element", "Node"]) {
	if (g[k] === undefined) g[k] = (dom as unknown as Record<string, unknown>)[k];
}
g.IS_REACT_ACT_ENVIRONMENT = true;

/** A source the test drives: open() and frame(name, payload). */
function fakeSource() {
	const handlers = new Map<string, (data: string) => void>();
	let opened = () => {};
	const source: NotifySource = {
		close() {},
		onOpen(cb) { opened = cb; },
		onEvent(name, cb) { handlers.set(name, cb); },
	};
	return {
		connect: () => source,
		open: () => opened(),
		frame: (name: string, payload: unknown) => handlers.get(name)?.(JSON.stringify(payload)),
	};
}

const coverage = (uncoveredTokens: number, uncoveredCount: number): SessionCoverage => ({
	totalMessages: 6,
	coveredCount: 6 - uncoveredCount,
	uncoveredCount,
	coveredTokens: 500,
	uncoveredTokens,
	running: false,
	lastFoldedAt: null,
});

/** The server as the ring sees it, behind a fetch stub. The activity feed
 *  never lists a run: a bot's findings have none. */
const server = { coverage: coverage(2048, 3) };
const realFetch = globalThis.fetch;
globalThis.fetch = (async (input: RequestInfo | URL) => {
	const url = String(input);
	if (url === "/api/settings") return Response.json({ settings: null }); // factory: graph on, 4096-token batches
	if (url === "/api/chats/chat_ring") return Response.json({ coverage: server.coverage });
	if (url === "/api/activity") return Response.json({ jobs: [], pluginWorkers: [], extractions: [] });
	throw new Error(`unexpected fetch ${url}`);
}) as typeof fetch;
after(() => {
	globalThis.fetch = realFetch;
});

/** The fill arc's dash, the part of the ring that shows how much is unread. */
const dashOf = (html: string) => /stroke-dasharray="([^"]+)"/.exec(html)?.[1];
const glyph = (fill: number) => dashOf(renderToStaticMarkup(<CoverageRingGlyph fill={fill} running={false} />));
/** Lets fetches settle and the 250 ms event debounce run. */
const settle = (ms = 0) => act(() => new Promise<void>((resolve) => setTimeout(resolve, ms)));

describe("coverage ring refresh", () => {
	it("redraws after a bot merge with no run row, and after a reconnect that missed one", async () => {
		const src = fakeSource();
		const host = dom.document.createElement("div");
		dom.document.body.appendChild(host);
		const root = ReactDOMClient.createRoot(host as unknown as Element);
		await act(async () => {
			root.render(
				<ServerEventsProvider connect={src.connect}>
					<InteractionLayersProvider>
						<ActivityProvider>
							<CoverageRing chatId="chat_ring" />
						</ActivityProvider>
					</InteractionLayersProvider>
				</ServerEventsProvider>,
			);
		});
		await settle(10);
		assert.equal(dashOf(host.innerHTML), glyph(0.5), "the ring starts half full: 2048 of 4096 tokens unread");

		server.coverage = coverage(0, 0);
		await act(async () => src.frame("activity-changed", {}));
		await settle(400);
		assert.equal(dashOf(host.innerHTML), glyph(0), "the ring drained");

		server.coverage = coverage(1024, 1);
		await act(async () => src.open());
		await settle(10);
		assert.equal(dashOf(host.innerHTML), glyph(0.25), "a reconnect redraws a missed write");
		await act(async () => root.unmount());
	});
});
