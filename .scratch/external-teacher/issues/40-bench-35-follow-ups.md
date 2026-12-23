# 40: Follow-ups from ticket 35's bench

Status: claimed
Blocked by: 37
Risk: pre-release
Gate: none
Host: ATHENA (Matt, 2026-12-23)
Touches: components/session-core.ts (error banner), the page's answer display (answer-presentation.ts or its caller), the boundary that stored the bad answer record, tests

From Ven's bench of ticket 35 (2026-11-26, via the Watcher). Blocked by 37 so the page edits land on the 0.9.3 code. On 2026-12-22 the two guide items moved to ticket 41, which rewrites the guide.

- [ ] Two old lessons (chat_mvzen211_0a859d0f, chat_mvzenc8e_74316c4b, Bench 2 tests) return 500: `TypeError: saved.map is not a function` at answer-presentation.ts:38, because a stored probe answer has `options` as the string "oops". Find how that record was written and whether any current path (`lh submit`, the page, the bot routes) can still write it; if one can, refuse it at that boundary. Then make the page show a lesson with one bad answer record instead of failing the whole page (a narrow guard where the stored answer is read). Test with a fixture like those records.
- [ ] From ticket 39: when the page gets 422 `bot_run_lesson` (for `continue`, `retry` or `retry-question`), the banner shows the raw JSON body, because components/session-core.ts unwraps the error text only for a 400. Show the plain error text for this 422 (option (a) in 39's comments; parent's pick, Matt can override). Test it.

## Check

The command in docs/agents/check.md, compared with check-baseline.txt, and the smoke PASS.

## Comments
