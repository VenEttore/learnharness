/**
 * BOT-RUN JOBS (fork, ADR 0001; external-teacher ticket 37): the page's job
 * poll and activity feed recover work that a restart lost. On an ordinary
 * lesson that re-runs a sub-agent or wakes the teacher; on a bot-run lesson
 * both would call a LearnHarness model, so the recovery passes it by. Each
 * case runs beside an ordinary lesson in the same state, which must recover.
 * Runs under an isolated LH_DATA_DIR; every app-module import is dynamic so
 * the seam is set before config.ts loads.
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { after, describe, it } from "node:test";

const TMP_DATA = fs.mkdtempSync(path.join(os.tmpdir(), "lh-bot-run-jobs-"));
process.env.LH_DATA_DIR = TMP_DATA;

const { listJobs, recoverStaleJobs, setJobRespawn, setTurnRunner } = await import("../src/server/jobs.ts");
const { chatStore } = await import("../src/store/chats.ts");
const { jobStore } = await import("../src/store/jobs.ts");
const { probeDoneSuccessResult } = await import("../src/core/teaching-tool-results.ts");
type LhMessage = import("../src/core/native-messages.ts").LhMessage;

after(() => {
	fs.rmSync(TMP_DATA, { recursive: true, force: true });
});

const DONE = probeDoneSuccessResult();
/** A concluded probe whose handoff marker never saved. */
const CONCLUDED = [
	{ id: "u1", role: "user", content: "teach me calc", timestamp: 1 },
	{ id: "a1", role: "assistant", content: [{ type: "toolCall", id: "call-pd", name: "probe_done", arguments: {} }], timestamp: 2 },
	{ id: "r1", role: "toolResult", toolCallId: "call-pd", toolName: "probe_done", isError: false, content: [{ type: "text", text: DONE.text }], details: DONE.details, timestamp: 3 },
] as unknown as LhMessage[];

function lesson(title: string, botRun: boolean): string {
	if (botRun) return chatStore.createChat(title, undefined, { driver: "external", externalKey: title, messages: CONCLUDED }).id;
	const chat = chatStore.createChat(title);
	chatStore.saveMessages(chat.id, CONCLUDED);
	return chat.id;
}

async function until(check: () => boolean, what: string): Promise<void> {
	const end = Date.now() + 10_000;
	while (!check()) {
		assert.ok(Date.now() < end, `timed out: ${what}`);
		await new Promise((resolve) => setTimeout(resolve, 50));
	}
}

describe("job recovery on a bot-run lesson", () => {
	it("the job poll never wakes a teacher for a lost probe handoff", async () => {
		const woken: string[] = [];
		setTurnRunner(async (chatId) => {
			woken.push(chatId);
			return 200;
		});
		const bot = lesson("bot-handoff", true);
		const ordinary = lesson("ordinary-handoff", false);
		listJobs(bot); // first, so its wake would come no later than the other
		listJobs(ordinary);
		await until(() => woken.includes(ordinary), "the ordinary lesson's wake");
		assert.deepEqual(woken, [ordinary]);
	});

	it("the stale-job sweep never re-runs a sub-agent or wakes a teacher", async () => {
		const respawned: string[] = [];
		const woken: string[] = [];
		setJobRespawn((jobId) => respawned.push(jobId));
		setTurnRunner(async (chatId) => {
			woken.push(chatId);
			return 200;
		});
		const orphan = (chatId: string) => jobStore.createJob({ kind: "research", chatId, toolCallId: "call-r" }).id;
		const undelivered = (chatId: string) => {
			const { id } = jobStore.createJob({ kind: "research", chatId, toolCallId: "call-u" });
			jobStore.updateJob(id, { result: { brief: "Found it.", sources: [] }, status: "done", delivery: { kind: "result", status: "pending" } });
		};
		const bot = [lesson("bot-orphan", true), lesson("bot-undelivered", true)] as const;
		const ordinary = [lesson("ordinary-orphan", false), lesson("ordinary-undelivered", false)] as const;
		orphan(bot[0]);
		undelivered(bot[1]);
		const expected = orphan(ordinary[0]);
		undelivered(ordinary[1]);
		recoverStaleJobs();
		await until(() => woken.includes(ordinary[1]), "the ordinary lesson's delivery");
		assert.deepEqual(respawned, [expected]);
		assert.deepEqual(woken, [ordinary[1]]);
	});
});
