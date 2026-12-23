# Repo check (fork)

Run from bash (Git Bash on Windows). Install once per checkout:

```
npm ci
npm run plugins:setup
```

`plugins:setup` (upstream 0.6.0) installs each source plugin's locked dependencies under `plugins/`. The typecheck reads plugin sources, so it fails without it. Rerun it when a plugin lockfile changes.

The check:

```
export NODE_OPTIONS=--max-old-space-size=4096
npm run typecheck && npm run lint && NODE_ENV=test node node_modules/tsx/dist/cli.mjs --test --test-concurrency=2 tests/*.test.ts tests/*.test.tsx
```

The last command starts `tsx` through `node`, not `npx`. On Windows, `npx` goes through cmd.exe, which stops with "The command line is too long" on the full list of test files.

Since upstream 0.9.3 the typecheck needs more heap than Node's default on a machine with about 11 GB of memory (the default there is about 2.2 GB, and `tsc` stops with "heap out of memory", exit 134). The first line raises it.

`npm test` runs the same suite, but its `NODE_ENV=test` prefix fails under npm's default Windows shell (cmd.exe). Run the test command directly from bash instead.
