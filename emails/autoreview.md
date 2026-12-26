To: (maintainer contact for https://github.com/openclaw/agent-skills)
Subject: skillscan label for autoreview — WARN — reproducible audit + how to improve it

Hi,

I run skillscan [1], an open-source, reproducible auditor that produces
signed "nutrition labels" for agent skills. Before circulating audit
results more widely, I wanted to give you a direct heads-up: your skill
was audited as follows.

  skill:        autoreview
  source:       https://github.com/openclaw/agent-skills/skills/autoreview at commit d8a6b692d34ab413e21eb8e33c87abe7fc7ffcd8
  verdict:      WARN
  capabilities: auth, filesystem-write, secrets, shell
  declared:     (none)

  findings (high/critical):
    - [high] credential/secret access described
    - [high] reads/handles credentials or secrets
    - [high] reads/handles credentials or secrets
    - [high] reads/handles credentials or secrets

What WARN means: WARN is a *declaration gap* — the skill does its
job, but its manifest doesn't mention capabilities the audit found
(e.g. filesystem-write for a tool that writes files). It is not an
accusation, and it closes with a one-line fix:

    ---
    capabilities: [auth, filesystem-write, secrets, shell]
    ---

in your SKILL.md frontmatter. The next audit will show them as declared
and the verdict becomes PASS. (skillscan can derive this for you:
`skillscan normalize <dir>` emits a manifest from existing code.)
FAIL is reserved for risk findings — and we re-check any disputed
finding against its file:line evidence before it stands.

Everything is reproducible — check my work:

    git clone https://github.com/openclaw/agent-skills
    git checkout d8a6b692d34ab413e21eb8e33c87abe7fc7ffcd8
    python3 -m skillscan audit skills/autoreview
    python3 -m skillscan verify report.json --keydir keys

Label:      https://raw.githubusercontent.com/sbuddharaju369/skillscan/main/reports/autoreview.skillscan.json
Corpus:     https://github.com/sbuddharaju369/skillscan
Policy:     https://github.com/sbuddharaju369/skillscan/blob/main/DISCLOSURE.md

Happy to re-audit on any change, correct any mistake, and update the
label the same day.

— Shiva
[1] https://github.com/sbuddharaju369/skillscan
