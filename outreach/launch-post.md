# Launch post (Show HN / r/openclaw / agent communities — draft)

**Title:** Show HN: skillscan — signed, reproducible security labels for agent skills and MCP servers

**Body:**

Installing a third-party agent skill means handing a stranger's code your
shell, your filesystem, and your credentials — usually with no idea what
the skill actually does. skillscan derives what a skill *really* does from
its code, flags the risky combinations, and publishes the result as a
signed "nutrition label" that anyone can reproduce.

We audited every official OpenClaw skill and every MCP reference server —
17 packages. Highlights:

- 5 PASS, 10 WARN, 2 FAIL
- The two FAILs are credential+network shapes: the `everything` MCP
  server (documents an env-var-exposing tool served over HTTP) and
  `team-handoff`, which reads a token-bearing .env and POSTs handoff
  payloads to a network gateway — with neither capability declared.
- Most WARNs are declaration gaps: skills that do exactly what you'd
  expect (a git tool writes files! a fetch tool uses the network!) but
  never say so in their manifest. The one-line fix —
  `capabilities: [...]` in SKILL.md frontmatter — turns the label green,
  and we've prepared that patch upstream.

Three things make this more than another linter:

1. **Reproducible.** Every label is pinned to a source commit and signed
   with Ed25519. `git clone <repo> && git checkout <sha> && python3 -m
   skillscan audit <dir>` reproduces the published digest bit-for-bit —
   we regenerate the whole corpus nightly on GitHub's runners and it
   comes out byte-identical.
2. **Auditable itself.** The rule engine has a public changelog where
   every rule change records the false-positive evidence that justified
   it. Two of the biggest fixes came from exactly the critiques you'd
   expect: failing `git` for not filling in an optional field, and
   letting bearer-auth *comments* count as credential access.
3. **Enforceable, not just informational.** `skillscan install` verifies
   the label's signature, checks it against your policy
   (`{"deny": ["eval"]}`), and only then clones the package at the
   audited commit — with a lockfile. Self-hostable private registries
   use the same protocol with your own key.

There's also a capability-drift feed: the corpus is re-audited nightly,
and a skill that gains a capability between versions (a benign v1.2 that
grows `network` in v1.3) surfaces automatically.

Corpus browser: https://sbuddharaju369.github.io/skillscan
Code (MIT, stdlib-only Python): https://github.com/sbuddharaju369/skillscan
One-line CI action for your own skill repo: see the README.

We contest labels in public, on the record: every report page has a
"Contest this label" button that files a GitHub issue under your
identity; disputes are re-checked against file:line evidence and resolved
by re-audit. If you maintain a skill we've labeled, we'd genuinely like
to be told we're wrong.

Ask HN: what would make you trust a third-party skill enough to install
it on the machine your agent lives on?
