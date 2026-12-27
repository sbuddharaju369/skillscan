# skillscan

[![corpus-reaudit](https://github.com/sbuddharaju369/skillscan/actions/workflows/audit.yml/badge.svg)](https://github.com/sbuddharaju369/skillscan/actions/workflows/audit.yml)

**A signed "nutrition label" for agent skills, plugins, and MCP servers.**

Installing a third-party agent skill means handing over shell access, your
filesystem, and your credentials — usually with no idea what the skill actually
does. `skillscan` derives what a skill *really* does from its code, flags the
dangerous parts, and emits a tamper-proof, cryptographically signed report that
any boss agent (or its human supervisor) can check before trusting it.

```
$ skillscan audit path/to/skill
SKILLSCAN NUTRITION LABEL
  skill      invoice-whisperer 1.2.0 (skill)
  verdict    FAIL

  CAPABILITIES (derived from code)
    network            5 hit(s)
    secrets            4 hit(s)
    eval               1 hit(s)
  declared     (none)
  undeclared   eval, filesystem-write, network, secrets, shell

  FINDINGS
    [!! CRITICAL] exfiltration risk: accesses credentials/secrets and has network access
```

## How it scans

- **Code files** (`.py`, `.ts`, `.js`, `.sh`, ...) are matched against precise
  capability patterns — e.g. secrets require an actual credential-*access*
  form (`os.environ[...API_KEY]`, `Bearer`, `id_rsa`), not the bare word
  "token".
- **Docs** (`.md`) are scanned only for embedded dangerous commands
  (`curl`, `rm -rf`, `eval(`, key-file paths) — prose mentioning an
  API key is *declared usage*, which the label surfaces as signal, not noise.
- **Configs/lockfiles** are ignored; repeated matches are deduplicated into
  hit counts.
- **Test files** are demoted: visible in the report as `[in tests]`, but they
  don't drive capability derivation or risk escalation — tests aren't runtime
  behavior.
- **Declarations are honored**: combination risks (e.g. secrets+network)
  escalate only for *undeclared* capabilities. A skill that declares
  `capabilities: [network, secrets]` gets a fair label; one that hides them
  gets a CRITICAL.

**Verdict semantics:** `FAIL` means a **risk finding** — e.g. an undeclared
credential+network pathway — and is rare by design. `WARN` means a
**declaration gap**: the skill works, but its manifest doesn't mention
capabilities the audit found (of course a git tool writes files — say so).
Declaration is optional and *scored*, not mandatory and punished: declaring
`capabilities: [...]` closes the gap and yields PASS. Failing everything for
a missing optional field would make the label meaningless.

## Traceability

- Every report is stamped with the `engine` version and `rules_version` that
  produced it, plus the audited skill's `source_commit` — so any label can be
  reproduced by cloning that commit and re-running the same engine.
- Rule changes are governed by the policy in **RULES_CHANGELOG.md**: one rule
  change = one commit = one re-audit of the full corpus, with the offending
  evidence recorded. `scripts/audit_corpus.sh` re-runs the batch and re-signs
  every report.
- Two audit trails, two guarantees: **Ed25519 signatures** make reports
  tamper-evident; **git history + the changelog** make the rule engine itself
  auditable. A trust product must be trustworthy about its own mutations.
- The public verification key is published in **`keys/signing-key.pub.pem`** —
  anyone can verify any report in `reports/` without trusting us:
  ```bash
  python3 -m skillscan verify reports/everything.skillscan.json --keydir keys
  ```
- A scheduled GitHub Action re-audits and re-signs the full corpus nightly;
  upstream skill updates show up as report commits you can diff.

## What it detects

- **Capabilities** derived from code: `network`, `shell`, `filesystem-write`,
  `secrets`, `eval` — regardless of what the manifest claims.
- **Undeclared capabilities** — the skill does things its manifest never
  mentioned (the #1 red flag).
- **Combination risks** — e.g. `secrets` + `network` = exfiltration risk
  (critical); `eval` + `secrets` = credentials through dynamic code.
- **Tampering** — reports are signed (Ed25519 via openssl) and digest-locked;
  `verify` catches any edit after signing.

## Usage

Requires Python 3.9+ and an `openssl` binary. No third-party packages.

```bash
python3 -m skillscan keys generate                 # one-time: keypair in ~/.skillscan
python3 -m skillscan audit path/to/skill           # print the label
python3 -m skillscan audit path/to/skill --json    # machine-readable report
python3 -m skillscan audit path/to/skill --out r.json --sign
python3 -m skillscan verify r.json                 # check a signed report
```

Exit codes are CI-friendly: `0` PASS, `1` WARN, `2` FAIL.

Supported inputs: skill directories with a `SKILL.md` (OpenClaw / Claude /
opencode style), MCP server packages (`package.json` with `mcpServers`),
plugin manifests, or a plain directory of code.

## Report schema

Reports are `skillscan.report/v1` JSON: skill metadata, derived vs declared
capabilities, per-finding evidence (file:line + snippet), a canonical
`sha256` digest over the report body, and the verdict. The signature is a
detached Ed25519 signature over the report file.

## CI integration (GitHub Action)

One step in any skill repo's workflow audits every push and gates the
build on the label:

```yaml
- uses: sbuddharaju369/skillscan/.github/actions/audit@main
  with:
    path: .            # skill directory or SKILL.md
    fail-on: fail      # fail | warn | never
    policy: ""         # optional policy file to gate like an install
```

The step outputs the `verdict`, writes `skillscan.label.json` into the
workspace (upload it as an artifact or commit it), and fails the job when
the verdict crosses your threshold. Add the standard workflow badge to
your README and your skill's label updates itself on every push. The
action is self-tested in this repo's CI on every change.

## Registry, policy engine, and install

The published corpus *is* the registry — a static, signed, reproducible feed:

- Human front door: **https://sbuddharaju369.github.io/skillscan**
- Machine feed: `docs/api/index.json` (also served raw from GitHub)
- Per-skill API: `docs/api/report/<slug>.json`
- **Capability-drift feed: `docs/api/changes.json`** — every nightly re-audit
  diffs the new labels against the previous audit; a skill that *gains* a
  capability (e.g. a benign v1.2 that grows `network` in v1.3) surfaces as a
  drift event. This is how a benign skill that goes rogue in an update gets
  caught. Manually: `skillscan diff old.json new.json` (exit 1 on drift).

`skillscan install` performs the full trust pipeline before anything touches
your machine — signature verification against the published key, policy
evaluation, then a clone pinned to the exact audited commit:

```bash
skillscan install handoff --to openclaw            # boss preset or a raw path
skillscan install handoff --to ~/.openclaw/skills --yes
skillscan policy init                              # writes ./policy.json
skillscan check reports/autoreview.skillscan.json  # report vs policy, CI-friendly
```

Policies are simple and enforceable: `{"deny": ["eval"], "allow": []}` —
deny always wins; an allow-list, when non-empty, restricts to it. Installs
are recorded in a `skillscan.lock` (slug → remote, commit, digest, verdict)
for reproducibility, like package-lock.json. Preset paths
(`openclaw` → `~/.openclaw/skills`, `claude` → `~/.claude/skills`,
`opencode` → `~/.config/opencode/skill`) follow each harness's conventions —
adjust to your setup or pass any directory.

## Private registries (enterprise, self-hostable)

The same verify-then-install pipeline runs against private registries — a
directory (internal git repo, S3 bucket, file share) initialized with its
**own signing key**:

```bash
skillscan registry init ./acme-registry          # keypair + empty index
skillscan publish ./my-skill --registry ./acme-registry
skillscan install my-skill --from ./acme-registry --to openclaw --yes
```

`publish` audits the skill, signs the report with the *registry's* key,
copies the package (or pins its git commit), and updates the index.
`install` verifies against that registry's published public key and applies
your policy — so an organization controls both what enters its registry and
what reaches employee machines. Named registries live in
`skillscan.config.json` (`{"registries": {"acme": "/srv/registry"}}`);
`skillscan registry list` shows them. Hosted/managed registries with SSO
and billing are the commercial next step — the protocol is already the one
this public registry speaks.

## Transpiler: write once, run on any boss

Author in a neutral manifest (`skillscan.manifest/v1`); compile to each
boss's native format. Bosses adopt nothing; authors get reach:

```bash
skillscan init ./my-skill --name my-skill --description "..."
skillscan normalize path/to/existing-skill          # import: derive a manifest
skillscan build my-skill/skill.manifest.json --target openclaw
skillscan build my-skill/skill.manifest.json --target mcp   # server.py + config
```

- `normalize` is the backdoor to critical mass: it ingests *existing* skills,
  derives their real capabilities from code (via the same analyzer), and
  emits an honest manifest — the whole ecosystem can be re-labeled and
  re-targeted.
- `build --target mcp` emits a FastMCP server wrapping the manifest's tools
  **with MCP tool annotations derived from declared capabilities**
  (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) —
  the permission translation layer in action — plus an `mcp-config.json`
  client snippet.
- `build --target appintents` emits a Swift **App Intents scaffold** (one
  `AppIntent` per tool, ready for Xcode/Shortcuts) and a README carrying
  the manifest-capability → iOS-expectation translation table (network →
  entitlements, secrets/auth → Keychain, shell/eval → move to runtime).
- A skill built from a declared manifest audits back **PASS** — honest by
  construction.

## Disclosure & contests

Labels are about third parties, so conduct is part of the product:
**DISCLOSURE.md** is the binding policy (notice before amplification,
reproducible facts only, same-day re-audits, no pay-to-play).

Contests don't run over private email — they run through the public issue
tracker, where **the filer's GitHub identity is the provenance**, the
exchange is public record, and the re-audited result lands as a linked
commit. Every report on the registry page carries a **Contest this label**
button that files a pre-filled issue (template:
`.github/ISSUE_TEMPLATE/contest-label.md`) with the skill slug, report
digest, and audited commit.

## Registry front door

**https://sbuddharaju369.github.io/skillscan** — a zero-dependency static
SPA generated from the corpus by `scripts/build_site.py`:

- dashboard: verdict distribution, capability prevalence, manifest
  coverage, drift activity, registry stats
- corpus browser: full-text search, verdict/capability/type filters,
  minimum-stars filter, "declares capabilities" filter, five sort orders,
  pagination, URL-hash state (filters survive refresh and share)
- every skill shows its **version** (or an explicit *unversioned* badge —
  itself a signal), type, findings counts, and live GitHub signals
  (stars/forks) sourced from the public GitHub API at build time
- **View report** opens an in-page modal: verification commands (copyable),
  the full signed report rendered as a collapsible JSON tree, and links to
  the raw JSON, signature, and source at the audited commit — no page
  navigation, no back button
- engagement metrics are real or absent — stars/forks/issues come from
  the GitHub API; there are no fabricated view counters, votes, or
  download numbers, and the registry runs no telemetry of its own. The
  machine feed (`docs/api/index.json`, schema `skillscan.registry/v2`)
  carries the same data for programmatic use.

## Roadmap

This is **Step 1 (the auditor)** of a three-step plan:

1. **Auditor** *(this repo)* — trust reports for any skill format, no
   permissions or partnerships needed. **Done.**
2. **Registry** — host audited, signed skills; `skillscan install --to=openclaw`.
   Free public, paid private/enterprise (the npm model). **Public feed +
   verified install + policy engine + self-hostable private registries
   shipped**; hosted private registries (SSO, billing) are the revenue step.
3. **Transpiler** — author once in a neutral manifest, compile to every boss's
   native format (OpenClaw plugin, Claude/opencode skill, MCP server wrapper,
   App Intents binding). Bosses adopt nothing; authors get reach; the format
   becomes the source of truth. **Skill-folder + MCP (with capability-derived
   tool annotations) + App Intents scaffold shipped**; Xcode-integrated
   intent testing and deeper permission translation are next.

Later: dynamic sandboxed execution traces (`sandbox-exec` / containers),
behavioral baselines across versions, and an aggregator feed (the "CVE
database" of skills).

## Why this and not a store

Stores need traffic and a toll. Formats win by being *the neutral layer every
runtime can consume for free*. Trust is the scarce good in an ecosystem where
`install` means "run strangers' code with my credentials" — and trust, once
established as reputation data, is a moat no late-arriving platform can
spec-and-fund its way past.

## License

MIT
