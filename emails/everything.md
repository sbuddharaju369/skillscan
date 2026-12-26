To: (maintainer contact for https://github.com/modelcontextprotocol/servers)
Subject: skillscan label for @modelcontextprotocol/server-everything 2.5.1 — FAIL — reproducible audit + how to improve it

Hi,

I run skillscan [1], an open-source, reproducible auditor that produces
signed "nutrition labels" for agent skills. Before circulating audit
results more widely, I wanted to give you a direct heads-up: your skill
was audited as follows.

  skill:        @modelcontextprotocol/server-everything 2.5.1
  source:       https://github.com/modelcontextprotocol/servers/src/everything at commit aeb33c4a7f9761f1428760579209344cbb7cb997
  verdict:      FAIL
  capabilities: network, secrets
  declared:     (none)

  findings (high/critical):
    - [critical] credential exfiltration shape: reads credentials and has network access
    - [high] credential/secret access described
    - [high] reads/handles credentials or secrets
    - [high] reads/handles credentials or secrets

What FAIL means: WARN is a *declaration gap* — the skill does its
job, but its manifest doesn't mention capabilities the audit found
(e.g. filesystem-write for a tool that writes files). It is not an
accusation, and it closes with a one-line fix:

    ---
    capabilities: [network, secrets]
    ---

in your SKILL.md frontmatter. The next audit will show them as declared
and the verdict becomes PASS. (skillscan can derive this for you:
`skillscan normalize <dir>` emits a manifest from existing code.)
FAIL is reserved for risk findings — and we re-check any disputed
finding against its file:line evidence before it stands.

Everything is reproducible — check my work:

    git clone https://github.com/modelcontextprotocol/servers
    git checkout aeb33c4a7f9761f1428760579209344cbb7cb997
    python3 -m skillscan audit src/everything
    python3 -m skillscan verify report.json --keydir keys

Label:      https://raw.githubusercontent.com/sbuddharaju369/skillscan/main/reports/everything.skillscan.json
Corpus:     https://github.com/sbuddharaju369/skillscan
Policy:     https://github.com/sbuddharaju369/skillscan/blob/main/DISCLOSURE.md

Happy to re-audit on any change, correct any mistake, and update the
label the same day.

— Shiva
[1] https://github.com/sbuddharaju369/skillscan
