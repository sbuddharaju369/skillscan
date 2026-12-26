# Rules Changelog

Policy: **one rule change = one commit = one re-audit of the full corpus.**
Every entry records the change, the *evidence* (the offending finding that
justified it), and the effect. This file is the audit trail of the auditor
itself — the false-positive lessons here are the moat.

Reports are stamped with `engine` and `rules_version` so any label can be
traced to the exact rule set that produced it, and re-verified by re-running
the same engine against the pinned `source_commit`.

## Rules v2 — 2026-12-26 (skillscan 0.1.0 baseline)

Tuning rounds against the first real-world corpus (5 MCP reference servers,
5 official OpenClaw skills). Rules v1 flagged **all 10 targets FAIL** —
worst case 406 high / 563 medium findings on `autoreview` — with
signal-to-noise unusable. Every change below was proven by re-auditing the
full corpus.

### Scope split: code vs docs vs configs
- **Change:** capability rules apply only to code files; docs (`.md`) get a
  narrow high-confidence rule set (embedded `curl`/`rm -rf`/`eval(`/key-file
  paths, explicit `API_KEY` declarations); configs and lockfiles are ignored.
- **Evidence:** `fetch` server — 123 "network access" findings in
  `test_protocol.py`, 67 in `README.md`, hundreds more from `package-lock.json`
  URLs (localhost, registry mirrors, dependency metadata).
- **Effect:** lockfile and prose noise eliminated; doc declarations of
  credential use retained as *signal* (a skill telling you it uses an API key
  belongs on the label).

### Secrets: access patterns instead of bare words
- **Change:** bare `TOKEN|SECRET|CREDENTIAL` words dropped. Secrets now
  require credential-*access* forms: `os.environ[...KEY]` / `process.env` +
  secret-name conjunctions, `Bearer`/`Authorization` construction, `id_rsa`,
  keychain, 1Password, `op read`, `.env` file references.
- **Evidence:** 240× "reads credentials/secrets" in `autoreview`'s
  `test_autoreview_hardening.py` — the word "credentials" in test prose.
- **Effect:** high findings on `autoreview` fell 406 → 17.

### Eval: JS RegExp `.exec(` is not `exec()`
- **Change:** negative lookbehind `(?<!\.)\bexec\s*\(` so regex-method calls
  don't count as dynamic code execution.
- **Evidence:** `everything` server, `bearer-auth.test.ts:208` —
  `/^data: (\{.*\})$/m.exec(await pong.text())` flagged as eval.

### Network: `child_process` reclassified as shell; localhost excluded
- **Change:** `child_process` moved from network → shell rules;
  `https?://(?!localhost)` so local test transports aren't "network access".
- **Evidence:** `filesystem` server's bin-smoke tests spinning up localhost
  HTTP transports were deriving a false network capability.

### Secrets: JS spread syntax `...env` is not a `.env` file
- **Change:** lookbehind on the dotenv file pattern: `(?<!\.)\.env['\"\s]`.
- **Evidence:** `bin-smoke.test.ts:43` — `env: { ...process.env, ...env }`
  matched `\.env\b` via the third ellipsis dot. (Genuine `.env` file writes,
  e.g. `fs.writeFile(path.join(dir, ".env"), "")`, still match — correctly.)

### Test files demoted, not trusted
- **Change:** test/spec files: severity capped at medium, tagged `[in tests]`,
  excluded from capability derivation and combination escalation.
- **Evidence:** all remaining findings on `filesystem`/`git`/`memory` servers
  lived in `*_test.py` / `*.test.ts` files — true observations, but tests are
  not runtime behavior.
- **Effect:** false criticals on `filesystem`/`git`/`memory` dropped to zero.
  `everything` **keeps** its critical — that server genuinely exposes
  environment variables over HTTP; that is the system working.

### Declaration-honoring combination rules
- **Change:** `secrets+network` / `eval+secrets` escalate to critical only
  when the involved capabilities are *undeclared* by the skill's manifest.
- **Rationale:** a skill declaring `capabilities: [network, secrets]` is being
  honest; the label must reward honesty. The escalation exists to expose
  *concealed* risk.

### Deduplication with hit counts
- **Change:** repeated matches of one rule in one file collapse into one
  finding carrying a `hits` count.
- **Evidence:** 95 separate fs-write findings from a single test file.

## Rules v1 — 2026-12-26 (superseded same day)

Initial ruleset: one rule list applied to every text file, bare-word secrets
matching, no dedup, no test awareness, no declaration honoring. First corpus
run: all 10 targets FAIL; the label that fails everything tells you nothing.
Superseded by v2 within one session — kept here as the honest record of
where the precision came from.
