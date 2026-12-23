# 46: `lh submit` calls a saved answer different when it has images

Status: resolved
Blocked by: 41
Risk: pre-release
Gate: none
Host: ATHENA
Touches: src/core/answer-submit.ts (planSubmit), tests for it

From interrogate round 1 of ticket 41 (seat A, 2026-12-23). The fault is older than ticket 41: `src/core/answer-submit.ts` is the same at 13c22d04, and ticket 41 does not change it.

The learner answers on the lesson page and attaches an image. The bot then sends `lh submit` with the same answer and the same `--after`. The reply is `"code":"answered"` with `"saved":{}`. It must be `"repeat":true`, as it is for an answer with no image, or `saved` must show the real answer.

Cause: `nativeAnswerContent` (src/core/native-messages.ts) adds an `Answer images:` text block after the JSON of the answer. `show` joins the text blocks, so `JSON.parse(result.text)` in `planSubmit` fails and `saved` stays `{}`.

The effect is small. The answer is safe, nothing is saved again, and `items` in the same reply has the full answer with `images`.

- [x] Find the saved answer's own JSON when image labels follow it. Do it at the source of the text, or in `planSubmit`, whichever is smaller.
- [x] Decide what a retry with the same text means when the saved answer has images: `repeat`, or `answered` with the real `saved`.
- [x] Test it with images on each channel: `answer`, `thinking`, `readingThinking`.

## Repro

On a server with throwaway data: ask a `recall`. Post the answer through `/api/chat` with `images: {"answer": [<png>]}` and the question's `occurrence`. Then run `lh submit "$L" --after "$C" <<<'{"text":"<the same text>"}'`. Seen on ATHENA on 2026-12-23, 1 run:

```
{"ok":false,"code":"answered","error":"the question already has a different answer or skip, shown in saved",...,"saved":{},...,"items":[{"type":"answer",...,"text":"mine","images":1,...}]}
```

## Check

The command in docs/agents/check.md, compared with check-baseline.txt.

## Comments

### Decision 2026-12-23, parent: a retry after an answer with images

The same text is `"repeat": true`, as for an answer with no image. A different text is `answered`, and `saved` shows the real answer. The images are not compared, because `lh submit` cannot send them. `items` says that images exist.

### Shipped 2026-12-23
Completed:
- `planSubmit` (src/core/answer-submit.ts) parses the first line of the saved answer's text. That line is the full JSON: `JSON.stringify` writes no raw newline, and the image labels come after it. `planSubmit` reads the reply of `lh show`, which has no `details`. To read the structured record, the reply would need a new field.
- Tests in tests/lh-submit.test.ts, through the page's own route and a real `lh` process: images on `answer`, on `thinking`, on `readingThinking`, and on all three. Each case has the same answer, a different answer and a skip as the retry. The learner's text holds a newline and the words of a label. One more test sends an answer after a skip.

Deferred: none. Follow-up numbers 47 and 48 are not used. docs/external-teacher-reference.md says nothing wrong about this case, so it did not change.

Verified, on ATHENA, one run each unless a line says otherwise:
- Before the fix, the 4 image tests failed (exit 1 in place of 0). After it, tests/lh-submit.test.ts passes, 24 of 24.
- Typecheck and lint pass at 2a5d4ba6, with aaf3d154 merged.
- Full suite at 2a5d4ba6: 7304 tests, 7186 pass, 102 fail, 16 skipped, in 36 min. 99 failing rows have a name in check-baseline.txt. 3 do not: "failed auth publication retains old matching setup...", "clear/disconnect half commits stay closed..." and "successful keyless checks only binding...". All 3 are in custom-provider-restart.test.ts. Each is a 15 s child process timeout (`spawnSync ETIMEDOUT`). That file run alone passes, 8 of 8.
- phase-c-smoke.sh at 2a5d4ba6: PASS. Its port is free after it.
- Code-review and interrogate: skipped under the small-diff rule. The risk is pre-release, 4 lines changed outside tests and .scratch (3 added, 1 removed), and no public interface is new or changed.
- Blast radius: skipped, because the risk is pre-release.
- No clean clone and no CI runner repeated these runs.
