# Windows test baseline: v0.9.3 and e9976e66

This file records test results for two commits on ATHENA, a Windows machine.
Each check ran once per commit, in one worktree.
Each worktree used its own node_modules from npm ci.
No clean clone or CI runner has repeated these runs.

## Machine and tools

- Machine: ATHENA. Windows 10 Education, build 10.0.19045.
- Hardware: 16 CPU threads. 33.4 GB RAM.
- Node 22.23.4. npm 10.9.9. tsx 4.23.12.
- Shell: Git Bash.
- Heap for each check: NODE_OPTIONS=--max-old-space-size=4096.

## Commits

- A: v0.9.3, commit 0f4252e2. Upstream release tag, detached HEAD.
- B: e9976e66. Fork tip of feat/external-teacher. Branch external-teacher-windows-baseline.

## Method

- For each commit, run npm ci, then npm run plugins:setup. Both exit 0.
- Run A ran npm ci a second time before its solo reruns. Exit 0.
- Run typecheck, then lint, then the full suite. Each runs once per commit.
- Full suite command: NODE_ENV=test node node_modules/tsx/dist/cli.mjs --test --test-concurrency=2 tests/*.test.ts tests/*.test.tsx
- The first full-suite launch on A used npx. It stopped after 6 seconds with 'The command line is too long.' No test ran.
- Solo rerun: each test file with a failing test runs alone, once.
- A failing test is a leaf test. Parent suites are not counted in the fail totals.
- Logs are in two temp folders on ATHENA, outside the repo: tmp.CnMcMWFdZf (logs) and tmp.bWpWegZolB (scripts).

## Run A: v0.9.3

- Typecheck: exit 0, 40 s.
- Lint: exit 0, 45 s.
- Full suite: exit 1, because tests failed. Start 00:11:31 MST. Wall time 1282.75 s (21 min 23 s).
- Totals: 6933 tests. 6819 pass. 98 fail. 16 skipped. 0 cancelled. 755 suites.
- Failing rows: 98. Unique name and file pairs: 95. Failing parent suites: 8.
- Solo reruns: 24 files. 24 exit 1 alone. 0 exit 0 alone.
- Failing rows that pass alone: 0 of 98.

## Run B: e9976e66

- Typecheck: exit 0, 25 s.
- Lint: exit 0, 15 s.
- Full suite: exit 1, because tests failed. Start 00:42:13 MST. Wall time 2072 s (34 min 32 s).
- Totals: 7260 tests. 7141 pass. 103 fail. 16 skipped. 0 cancelled. 822 suites.
- Failing rows: 103. Unique names: 100. Unique name and file pairs: 100. Failing parent suites: 10.
- Solo reruns: 27 files. 26 exit 1 alone. 1 exit 0 alone: custom-provider-restart.test.ts.
- Failing rows that pass alone: 3 of 103. All of them are in custom-provider-restart.test.ts.

## Fails on B, not on A

5 name and file pairs fail on B only. They are in 3 files.

### answer-authored-text.test.ts

- Test: a bot that also escapes backslashes for bash: `$name`s go, backslashes stay
  - First error: what bash sent: `Other`'s value, verbatim
  - Solo rerun: fails alone too.

Guess, not checked: the test runs bash with a double-quoted string. Git Bash may handle backslashes in double quotes differently from the POSIX shell the test expects.

### custom-provider-restart.test.ts

- Test: cold restart refuses the new auth/old URL gap and double-I/O failure, with or without env
  - First error: ifError got unwanted exception: spawnSync C:\Program Files\nodejs\node.exe ETIMEDOUT
  - Solo rerun: passes alone.
- Test: malformed/unreadable private snapshots are never rewritten or used, unrelated bytes survive
  - First error: ifError got unwanted exception: spawnSync C:\Program Files\nodejs\node.exe ETIMEDOUT
  - Solo rerun: passes alone.
- Test: missing auth file initializes normally with explicit new key, preserving other settings
  - First error: ifError got unwanted exception: spawnSync C:\Program Files\nodejs\node.exe ETIMEDOUT
  - Solo rerun: passes alone.

Guess, not checked: a child node process took longer than the spawnSync timeout under the load of the full run. The three tests pass when the file runs alone.

### lh-edge-paths.test.ts

- Test: prints save_failed with no cursor, and a rerun with the same key makes the lesson once
  - First error: Expected values to be strictly equal: 0 !== 1 (assert.equal(failed.code, 1), line 185)
  - Solo rerun: fails alone too.

Guess, not checked: the test sets the chats folder to read-only with chmod 0o555. Windows does not enforce POSIX folder modes, so the save succeeds and the exit code is 0.

Parent suites that also fail on B only: backslash TeX through a real double-quoted bash string (answer-authored-text.test.ts), lh lesson new when the save fails (lh-edge-paths.test.ts).

## Fails on A, not on B

None. Every name and file pair that fails on A also fails on B.

## Passed on their solo rerun

- Run A: 0 of 98 failing rows pass alone.
- Run B: 3 of 103 failing rows pass alone. They are in custom-provider-restart.test.ts.
- These three tests are timing-sensitive. They failed in the full run and passed alone.

## Check list: check-baseline.txt

- The file listed the 100 unique names from run B. The names are leaf test names. Ticket 41 corrected two tests and removed their names, so 98 stay: `prints save_failed with no cursor...` and `a bot that also escapes backslashes for bash...`.
- Run B has 103 failing rows. The 3 extra rows come from repeated titles.
- Repeated title: "session query and grep count the damaged file as a coverage gap" appears 4 times in chat-list-isolation.test.ts.
- Order: plain byte order (sort). The linuxdev list orders four 'isolates malformed sideChats' lines differently.
- The linuxdev list had 22 names. All 22 of them fail on B.
- The previous list is kept as check-baseline-linuxdev.txt.

## Not done or skipped

- 16 tests are skipped by the test code in each run. They did not run.
- No npm audit fix. No lock file change. No push.
- No clean clone run. No CI run.
- No full run was repeated. The only repeats are the solo reruns.
- No stall of 15 minutes or more was seen during the full runs.

## Failing tests by file: run A


### antigravity-annotated-question-host.test.ts (7 rows)
- actual host cold graded Coding Questions answer resumes only its exact bound result
- actual host cold ungraded Community answer resumes only its exact bound result
- actual host native dismissed disposition is local, never grades, and cold next turn sends only bound cancellation and new text
- actual host native incompatible disposition is local, never grades, and cold next turn sends only bound cancellation and new text
- cold annotated resume advances from a first answer to a distinct second pose and sends only the second answer delta
- expired native session rebuilds a long lesson without clipping its graded answer
- fresh annotated sibling batch preserves exact results even when sibling calls reuse an ID

### antigravity-host-settlement.test.ts (32 rows)
- Antigravity continues a chat started by a different provider
- Antigravity continues after saved compaction invalidates the prior prefix
- Antigravity continues after saved edit invalidates the prior prefix
- a cold saved Antigravity question can be answered after losing its native reference
- a copied native ref never loads another main chat’s native session
- a lost native reference does not change plugin availability or a canonical practice pose
- a main turn settles against its admitted AGY engine even if the picker changes before publication
- a native chat continues after switching away, taking a turn, and switching back
- a native question settlement double failure stays visible live but the canonical pose can continue cold
- a silent native answer turn keeps the submitted answer but clears continuation authority
- explicit Continue sends its saved real learner result once
- explicit Continue sends its saved real learner result once past a later compaction marker
- fresh handoff keeps the entire answered sibling batch even if its assistant prose does not fit
- fresh lesson replay delivers the answer and an already accepted parked steer exactly once
- fresh lesson replay refuses an oversized parked steer without consuming it or the saved answer
- fresh main continuation defers unbudgeted optional side exchanges without losing them
- host settle fails after a real saved AGY question if its reference cannot be written
- host settle fails after a real saved AGY question if its reference cannot be written (terminal save also fails)
- losing native authority does not reopen a superseded question
- main native practice treats Silent whitespace as a terminal reply error without native authority
- main native prober treats Silent empty as a terminal reply error without native authority
- main native prober treats Silent thinking as a terminal reply error without native authority
- main native visible question and ordinary text still settle successfully
- native main POST refuses a held write-ahead rename for a partial sibling answer
- native main POST refuses a held write-ahead rename for new input
- no automatic fresh fallback after a native prompt is dispatched; an explicit Retry can continue
- ordinary native read preserves canonical completed output even after dropping the reference
- ordinary native response is preserved but unsuccessful if the resumable reference write fails
- ordinary native response is preserved but unsuccessful if the resumable reference write fails (terminal save also fails)
- practice continues fresh after a silent dismissal
- practice continues fresh on the existing active problem
- warm, cold, and missing reference reads preserve the same canonical pending pose

### appearance-chrome.test.ts (1 rows)
- external desktop development reads the server's directory rather than the shell's -dev profile

### auth-store.test.ts (1 rows)
- the file is mode 0600 (secrets), also after rewrites

### automatic-updates.test.ts (1 rows)
- explicit OFF skips automatic checks, but manual checks still run without reading the preference

### batch-stt.test.ts (1 rows)
- custom key is bound, hidden from generic inventory, and permanently cleared on settings URL rebind

### chat-list-isolation.test.ts (8 rows)
- isolates malformed sideChats: "x"
- isolates malformed sideChats: [false]
- isolates malformed sideChats: [null]
- isolates malformed sideChats: {}
- session query and grep count the damaged file as a coverage gap (4 rows)

### chatgpt-auth.test.ts (1 rows)
- private JSON file round-trips global state; creation and atomic replacement are owner-only

### claude-code-stream.test.ts (3 rows)
- a late MCP compatibility error cannot restore a cancelled worker continuation
- cwd is an empty temp dir; prompt and mcp config live in a separate private dir
- normal completion escalates termination when the child ignores SIGTERM

### data-dir-seam.test.ts (1 rows)
- unset = the repo data/ exactly as before (fresh child process, no env)

### desktop-platform.test.ts (1 rows)
- constructs light native chrome before renderer reporting and accepts appearance only from its exact main-frame origin

### learner-image-snapshots.test.ts (1 rows)
- uses the shared sensitive-path guard for displays and annotation dispatch

### model-catalog.test.ts (2 rows)
- catalogProviders() marks claude-code absent and modelCatalog() hides it when the CLI is missing
- providerKeyPresent("claude-code") requires both explicit opt-in and executable presence

### passive-tooltip.test.tsx (1 rows)
- waits a cold 500ms, opens focus immediately, and never creates an interaction owner

### plugin-document-proxy.test.ts (1 rows)
- installed Next forced-clone control demonstrates the previous oversized-epilogue acceptance

### plugin-highlight-code.test.ts (1 rows)
- validates inputs and does not prepare a grammar for aborted, empty, plain, unsupported or oversized requests

### plugin-install-local.test.ts (1 rows)
- the documented npm command builds and installs without a checkout, and build failure prevents installation

### safe-fetch-connector.test.ts (2 rows)
- HTTPS preserves certificate/SNI validation and refuses a private peer before HTTP dispatch
- checks a hostname's actual peer again when DNS changes on a new connection

### session-grep.test.ts (4 rows)
- decoded display labels return exact JSON entry locators, not matches on keys or values of hidden properties
- grep finds a distant match in saved thinking and SQL slices the intended row and follows its pose link
- plain text after an embedded NUL can still be located with the reported SQL byte offset
- side locators resolve in SQL; context stays in its own thread and delivery copies do not hit

### session-identity.test.ts (10 rows)
- managed openai requests preserve native session affinity and caching
- managed openrouter requests preserve native session affinity and caching
- one-shot custom/deepseek-v4.1-flash calls carry private routing ids with caching off
- one-shot opencode-go/claude-haiku-5-5 calls carry private routing ids with caching off
- one-shot opencode-go/gemini-4-argon calls carry private routing ids with caching off
- one-shot opencode-go/glm-5.3 calls carry private routing ids with caching off
- one-shot opencode-go/gpt-6-luna calls carry private routing ids with caching off
- one-shot routing identity stays stable across a native transport retry
- plugin workers keep isolated deepseek-v4.1-flash sessions across tool rounds (cache none)
- plugin workers keep isolated glm-5.3 sessions across tool rounds (cache default)

### session-query-runtime.test.ts (7 rows)
- a deadline reaps a busy native query and allows a later read
- cancellation while loading frees the worker slot
- enforces row and final encoded JSON byte ceilings without claiming unseen rows
- pathological regex runs off the server thread, times out and releases the shared worker slot
- rejects writes, side statements and tables outside the evidence projection
- returns a UTF-8 bounded prefix and lets SQL retrieve later text exactly
- runs real read-only SQLite with exact aliases, JSON, CTEs and visible coverage

### session-query-tool.test.ts (2 rows)
- a fresh prober can retrieve both attempts, distinguish prior cues and pose a targeted follow-up offline
- running queries see fresh saves and original side and practice evidence

### subscription-auth.test.ts (3 rows)
- github-copilot: independent default-ON file, restart, explicit OAuth lease and local disconnect
- main loader resolves Pi's import-only PUBLIC package exports and native OAuth without a CLI or network
- xai: independent default-ON file, restart, explicit OAuth lease and local disconnect

### verify-release.test.ts (6 rows)
- select emits machine JSON for the workflow's download step
- select warns loudly for the legacy unprefixed draft tag
- verify fails a draft with a missing blockmap and a stale asset
- verify fails closed when the tag disagrees with package.json
- verify passes the complete draft and exits 0
- verify works after a package version bump without changing the tests

## Failing tests by file: run B


### answer-authored-text.test.ts (1 rows)
- a bot that also escapes backslashes for bash: `$name`s go, backslashes stay

### antigravity-annotated-question-host.test.ts (7 rows)
- actual host cold graded Coding Questions answer resumes only its exact bound result
- actual host cold ungraded Community answer resumes only its exact bound result
- actual host native dismissed disposition is local, never grades, and cold next turn sends only bound cancellation and new text
- actual host native incompatible disposition is local, never grades, and cold next turn sends only bound cancellation and new text
- cold annotated resume advances from a first answer to a distinct second pose and sends only the second answer delta
- expired native session rebuilds a long lesson without clipping its graded answer
- fresh annotated sibling batch preserves exact results even when sibling calls reuse an ID

### antigravity-host-settlement.test.ts (32 rows)
- Antigravity continues a chat started by a different provider
- Antigravity continues after saved compaction invalidates the prior prefix
- Antigravity continues after saved edit invalidates the prior prefix
- a cold saved Antigravity question can be answered after losing its native reference
- a copied native ref never loads another main chat’s native session
- a lost native reference does not change plugin availability or a canonical practice pose
- a main turn settles against its admitted AGY engine even if the picker changes before publication
- a native chat continues after switching away, taking a turn, and switching back
- a native question settlement double failure stays visible live but the canonical pose can continue cold
- a silent native answer turn keeps the submitted answer but clears continuation authority
- explicit Continue sends its saved real learner result once
- explicit Continue sends its saved real learner result once past a later compaction marker
- fresh handoff keeps the entire answered sibling batch even if its assistant prose does not fit
- fresh lesson replay delivers the answer and an already accepted parked steer exactly once
- fresh lesson replay refuses an oversized parked steer without consuming it or the saved answer
- fresh main continuation defers unbudgeted optional side exchanges without losing them
- host settle fails after a real saved AGY question if its reference cannot be written
- host settle fails after a real saved AGY question if its reference cannot be written (terminal save also fails)
- losing native authority does not reopen a superseded question
- main native practice treats Silent whitespace as a terminal reply error without native authority
- main native prober treats Silent empty as a terminal reply error without native authority
- main native prober treats Silent thinking as a terminal reply error without native authority
- main native visible question and ordinary text still settle successfully
- native main POST refuses a held write-ahead rename for a partial sibling answer
- native main POST refuses a held write-ahead rename for new input
- no automatic fresh fallback after a native prompt is dispatched; an explicit Retry can continue
- ordinary native read preserves canonical completed output even after dropping the reference
- ordinary native response is preserved but unsuccessful if the resumable reference write fails
- ordinary native response is preserved but unsuccessful if the resumable reference write fails (terminal save also fails)
- practice continues fresh after a silent dismissal
- practice continues fresh on the existing active problem
- warm, cold, and missing reference reads preserve the same canonical pending pose

### appearance-chrome.test.ts (1 rows)
- external desktop development reads the server's directory rather than the shell's -dev profile

### auth-store.test.ts (1 rows)
- the file is mode 0600 (secrets), also after rewrites

### automatic-updates.test.ts (1 rows)
- explicit OFF skips automatic checks, but manual checks still run without reading the preference

### batch-stt.test.ts (1 rows)
- custom key is bound, hidden from generic inventory, and permanently cleared on settings URL rebind

### chat-list-isolation.test.ts (8 rows)
- isolates malformed sideChats: "x"
- isolates malformed sideChats: [false]
- isolates malformed sideChats: [null]
- isolates malformed sideChats: {}
- session query and grep count the damaged file as a coverage gap (4 rows)

### chatgpt-auth.test.ts (1 rows)
- private JSON file round-trips global state; creation and atomic replacement are owner-only

### claude-code-stream.test.ts (3 rows)
- a late MCP compatibility error cannot restore a cancelled worker continuation
- cwd is an empty temp dir; prompt and mcp config live in a separate private dir
- normal completion escalates termination when the child ignores SIGTERM

### custom-provider-restart.test.ts (3 rows)
- cold restart refuses the new auth/old URL gap and double-I/O failure, with or without env
- malformed/unreadable private snapshots are never rewritten or used, unrelated bytes survive
- missing auth file initializes normally with explicit new key, preserving other settings

### data-dir-seam.test.ts (1 rows)
- unset = the repo data/ exactly as before (fresh child process, no env)

### desktop-platform.test.ts (1 rows)
- constructs light native chrome before renderer reporting and accepts appearance only from its exact main-frame origin

### learner-image-snapshots.test.ts (1 rows)
- uses the shared sensitive-path guard for displays and annotation dispatch

### lh-edge-paths.test.ts (1 rows)
- prints save_failed with no cursor, and a rerun with the same key makes the lesson once

### model-catalog.test.ts (2 rows)
- catalogProviders() marks claude-code absent and modelCatalog() hides it when the CLI is missing
- providerKeyPresent("claude-code") requires both explicit opt-in and executable presence

### passive-tooltip.test.tsx (1 rows)
- waits a cold 500ms, opens focus immediately, and never creates an interaction owner

### plugin-document-proxy.test.ts (1 rows)
- installed Next forced-clone control demonstrates the previous oversized-epilogue acceptance

### plugin-highlight-code.test.ts (1 rows)
- validates inputs and does not prepare a grammar for aborted, empty, plain, unsupported or oversized requests

### plugin-install-local.test.ts (1 rows)
- the documented npm command builds and installs without a checkout, and build failure prevents installation

### safe-fetch-connector.test.ts (2 rows)
- HTTPS preserves certificate/SNI validation and refuses a private peer before HTTP dispatch
- checks a hostname's actual peer again when DNS changes on a new connection

### session-grep.test.ts (4 rows)
- decoded display labels return exact JSON entry locators, not matches on keys or values of hidden properties
- grep finds a distant match in saved thinking and SQL slices the intended row and follows its pose link
- plain text after an embedded NUL can still be located with the reported SQL byte offset
- side locators resolve in SQL; context stays in its own thread and delivery copies do not hit

### session-identity.test.ts (10 rows)
- managed openai requests preserve native session affinity and caching
- managed openrouter requests preserve native session affinity and caching
- one-shot custom/deepseek-v4.1-flash calls carry private routing ids with caching off
- one-shot opencode-go/claude-haiku-5-5 calls carry private routing ids with caching off
- one-shot opencode-go/gemini-4-argon calls carry private routing ids with caching off
- one-shot opencode-go/glm-5.3 calls carry private routing ids with caching off
- one-shot opencode-go/gpt-6-luna calls carry private routing ids with caching off
- one-shot routing identity stays stable across a native transport retry
- plugin workers keep isolated deepseek-v4.1-flash sessions across tool rounds (cache none)
- plugin workers keep isolated glm-5.3 sessions across tool rounds (cache default)

### session-query-runtime.test.ts (7 rows)
- a deadline reaps a busy native query and allows a later read
- cancellation while loading frees the worker slot
- enforces row and final encoded JSON byte ceilings without claiming unseen rows
- pathological regex runs off the server thread, times out and releases the shared worker slot
- rejects writes, side statements and tables outside the evidence projection
- returns a UTF-8 bounded prefix and lets SQL retrieve later text exactly
- runs real read-only SQLite with exact aliases, JSON, CTEs and visible coverage

### session-query-tool.test.ts (2 rows)
- a fresh prober can retrieve both attempts, distinguish prior cues and pose a targeted follow-up offline
- running queries see fresh saves and original side and practice evidence

### subscription-auth.test.ts (3 rows)
- github-copilot: independent default-ON file, restart, explicit OAuth lease and local disconnect
- main loader resolves Pi's import-only PUBLIC package exports and native OAuth without a CLI or network
- xai: independent default-ON file, restart, explicit OAuth lease and local disconnect

### verify-release.test.ts (6 rows)
- select emits machine JSON for the workflow's download step
- select warns loudly for the legacy unprefixed draft tag
- verify fails a draft with a missing blockmap and a stale asset
- verify fails closed when the tag disagrees with package.json
- verify passes the complete draft and exits 0
- verify works after a package version bump without changing the tests

