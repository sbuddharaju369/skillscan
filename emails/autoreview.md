To: (maintainer contact for https://github.com/openclaw/agent-skills)
Subject: skillscan label for autoreview — FAIL — reproducible audit + how to improve it

Hi,

I run skillscan [1], an open-source, reproducible auditor that produces
signed "nutrition labels" for agent skills. Before circulating audit
results more widely, I wanted to give you a direct heads-up: your skill
was audited as follows.

  skill:        autoreview
  source:       https://github.com/openclaw/agent-skills/skills/autoreview at commit d8a6b692d34ab413e21eb8e33c87abe7fc7ffcd8
  verdict:      FAIL
  capabilities: filesystem-write, secrets, shell
  declared:     (none)

  findings (high/critical):
    - [high] credential/secret access described
    - [high] reads/handles credentials or secrets
    - [high] reads/handles credentials or secrets
    - [high] reads/handles credentials or secrets

Important: FAIL here means "trust gap", not a judgment of intent —
the skill does things its manifest does not declare. If these capabilities
are expected, declaring them is a one-line fix:

    ---
    capabilities: [filesystem-write, secrets, shell]
    ---

in your SKILL.md frontmatter. The next audit will show them as declared
and the label becomes fair. (skillscan can derive this for you:
`skillscan normalize <dir>` emits a manifest from existing code.)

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
