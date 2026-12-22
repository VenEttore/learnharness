# Ticket 37, round 1 findings and dispositions

Code-review pass 1 at c28cd013 (passed):

1. Standards, judgement: the bot-run check was written out twice in `src/server/jobs.ts`. Fixed: it calls `isBotRun`.
2. Standards, judgement: `startExtraction` returns `nothing_uncovered` for a bot-run lesson with unread text. Declined: a new status needs edits to upstream's type and route.
3. Spec: none.
