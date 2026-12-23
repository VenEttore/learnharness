# 46: `lh submit` calls a saved answer different when it has images

Status: claimed
Blocked by: 41
Risk: pre-release
Gate: none
Host: ATHENA
Touches: src/core/answer-submit.ts (planSubmit), tests for it

From interrogate round 1 of ticket 41 (seat A, 2026-12-23). The fault is older than ticket 41: `src/core/answer-submit.ts` is the same at 13c22d04, and ticket 41 does not change it.

The learner answers on the lesson page and attaches an image. The bot then sends `lh submit` with the same answer and the same `--after`. The reply is `"code":"answered"` with `"saved":{}`. It must be `"repeat":true`, as it is for an answer with no image, or `saved` must show the real answer.

Cause: `nativeAnswerContent` (src/core/native-messages.ts) adds an `Answer images:` text block after the JSON of the answer. `show` joins the text blocks, so `JSON.parse(result.text)` in `planSubmit` fails and `saved` stays `{}`.

The effect is small. The answer is safe, nothing is saved again, and `items` in the same reply has the full answer with `images`.

- [ ] Find the saved answer's own JSON when image labels follow it. Do it at the source of the text, or in `planSubmit`, whichever is smaller.
- [ ] Decide what a retry with the same text means when the saved answer has images: `repeat`, or `answered` with the real `saved`.
- [ ] Test it with images on each channel: `answer`, `thinking`, `readingThinking`.

## Repro

On a server with throwaway data: ask a `recall`. Post the answer through `/api/chat` with `images: {"answer": [<png>]}` and the question's `occurrence`. Then run `lh submit "$L" --after "$C" <<<'{"text":"<the same text>"}'`. Seen on ATHENA on 2026-12-23, 1 run:

```
{"ok":false,"code":"answered","error":"the question already has a different answer or skip, shown in saved",...,"saved":{},...,"items":[{"type":"answer",...,"text":"mine","images":1,...}]}
```

## Check

The command in docs/agents/check.md, compared with check-baseline.txt.

## Comments
