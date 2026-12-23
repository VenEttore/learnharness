# Ticket 37, round 1 findings and dispositions

Code-review pass 1 at c28cd013 (passed):

1. Standards, judgement: the bot-run check was written out twice in `src/server/jobs.ts`. Fixed: it calls `isBotRun`.
2. Standards, judgement: `startExtraction` returns `nothing_uncovered` for a bot-run lesson with unread text. Declined: a new status needs edits to upstream's type and route.
3. Spec: none.

Interrogate round 1 at 8e7bb9e1. Counts: real-use 0, edge 2, doc 0, self-inflicted 0. Cuts 0. Seats not run: B (it ran on its fallback).

4. Seat B, edge, below the bar: no test failed when the bot-run gate on `selectedModelUnavailable` (`components/chat.tsx`) was removed. Fixed: `tests/render-bot-run-gates.test.tsx`.
5. Seat B, edge, below the bar: no test failed when the bot-run gate on `sideActions` (`components/chat.tsx`) was removed. The server refuses the side question in all cases. Fixed: the same new file.

Seats A, C and D: 0 findings.
