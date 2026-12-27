# Upstream PR: openclaw/agent-skills (draft + patch)

**Title:** Add `capabilities:` declarations to SKILL.md manifests

**Body:**

Hi — I run skillscan [1], an open-source auditor that produces signed,
reproducible "nutrition labels" for agent skills by deriving their real
capabilities from code. Auditing this repo (all 10 skills, pinned at
commit `d8a6b692d34a`), the labels came out WARN/FAIL for four skills —
not because the code does anything wrong, but because the manifests
don't declare what the code does:

| skill | verdict | runtime capabilities found | after this PR |
|---|---|---|---|
| beam | WARN | shell | **PASS** |
| session-viewer | WARN | filesystem-write, network, shell | **PASS** |
| team-handoff | FAIL | network, secrets | **WARN** |
| autoreview | WARN | auth, filesystem-write, secrets, shell | WARN (genuinely handles credentials — a high finding remains, by design) |

This PR adds one line per skill — `capabilities: [...]` in the SKILL.md
frontmatter — so downstream tools (and humans) can see what each skill
does before installing it. skillscan's labels are declaration-aware:
declared capabilities stop being "gaps" and start being claims.

Reproduce any of this yourself:

    git clone https://github.com/openclaw/agent-skills
    git clone https://github.com/sbuddharaju369/skillscan
    cd skillscan && python3 -m skillscan audit ../agent-skills/skills/beam

The team-handoff FAIL is worth a look on its own regardless of this PR:
`scripts/team-handoff.sh` reads `~/.config/openclaw/team-handoff.env`
(handoff tokens) and POSTs payloads to `OPENCLAW_HANDOFF_URL` — the
credential+network shape — with neither declared. Declaring both (as
this PR does) downgrades it to WARN with a "review the data flow" note,
which is exactly the honest label for what it does.

Happy to adjust the capability lists if I've mis-derived anything —
that's precisely what the contest process is for [2].

— Shiva

[1] https://github.com/sbuddharaju369/skillscan
[2] https://github.com/sbuddharaju369/skillscan/blob/main/DISCLOSURE.md

---

**To submit:**

    git clone https://github.com/openclaw/agent-skills && cd agent-skills
    git checkout -b capability-declarations
    git apply /path/to/skillscan/outreach/agent-skills-declarations.patch
    git commit -am "Add capabilities declarations to SKILL.md manifests"
    # fork + push + open the PR with the body above
