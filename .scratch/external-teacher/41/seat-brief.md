# Ticket 41, interrogate round 1: brief for every seat

Break this change. Read `.scratch/external-teacher/41/round-1-brief.md` in full first. It has the scope, the intent, the bar, the settled decisions, the hardware, the live paths, the check and the shell rules. Your launch message has the SHA and your angle. Start no subagents.

## Start

1. `git rev-parse HEAD` must print the SHA. Only if it does not, run `git checkout --detach <SHA>`.
2. Read the ticket's `## Comments` and the notes in `.scratch/external-teacher/41/` as the record of earlier rounds. They are not part of the change. Report no finding on their text.
3. `npm ci`, then `npm run plugins:setup`.
4. Run the check before any probe:

   ```
   python3 "$HOME/.agents/tools/seat-audit" preflight --seat . --check bash .scratch/external-teacher/41/seat-check.sh
   ```

   It takes about 4 to 10 minutes, and only one seat's check runs at a time on this machine, so it can wait for another seat. Start it in the background with the longest time limit that your tool allows, wait for it, and quote its last line. A pass ends with `seat-audit preflight: PASSED. ...`. On a refusal, quote it, attack nothing, and end your reply with the `Findings: refused (<cause>)` line that it printed. If a time limit stopped it, end with `Findings: refused (preflight did not finish)`.

## Rules

- Prove each finding with a run against the real code: a failing test, a repro script, or command output that shows the wrong behavior. Leave out anything that you did not run. That covers style, naming, structure, and risks that need a future change to matter.
- Put probe and repro scripts under `.scratch/external-teacher/41/` in your worktree, never at its root. Keep every other file inside your worktree. Leave them uncommitted.
- Temp files go in `<your worktree>/.seat-tmp`. Start every shell command with `export TEMP="<your worktree>/.seat-tmp" TMP="<your worktree>/.seat-tmp" TMPDIR="<your worktree>/.seat-tmp";`.
- Each probe sets `LH_DATA_DIR`, `LH_AUTH_FILE` and `LH_URL` for itself and prints them before its first write. Start a server on a free port that you choose, bound to 127.0.0.1.
- Make each mutation in a `git archive` copy of the SHA under your `.seat-tmp`, never in the worktree that a test or a read uses. Run every command in that copy with `GIT_CEILING_DIRECTORIES` set to the copy's parent folder. The copy needs its own `npm ci` and `npm run plugins:setup`.
- Write no git config. Push nothing. Commit nothing.
- Stop or wait on only the processes that you started, by PID. Never use `pkill`, `killall`, or a loop on `pgrep` or `ps | grep`.
- Never run `rm` on a variable, a `$(...)` or a glob.

## Report

For each finding: a title, the exact command, the output that it printed, and the output that the intent requires. For a failure that only the real Grok Bot or a phone can show, report it under "Needs hardware" with the bench step that would show it. No findings is a valid result. Name any server or file that you left behind.

The last line of your reply must be `Findings: <count>`, or after a refusal the `Findings: refused (<cause>)` line.
