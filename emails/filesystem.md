To: (maintainer contact for https://github.com/modelcontextprotocol/servers)
Subject: skillscan label for @modelcontextprotocol/server-filesystem 2.6.0 — FAIL — reproducible audit + how to improve it

Hi,

I run skillscan [1], an open-source, reproducible auditor that produces
signed "nutrition labels" for agent skills. Before circulating audit
results more widely, I wanted to give you a direct heads-up: your skill
was audited as follows.

  skill:        @modelcontextprotocol/server-filesystem 2.6.0
  source:       https://github.com/modelcontextprotocol/servers/src/filesystem at commit aeb33c4a7f9761f1428760579209344cbb7cb997
  verdict:      FAIL
  capabilities: filesystem-write, network
  declared:     (none)

  findings (high/critical):
    - [high] reads/handles credentials or secrets
    - [high] undeclared capability 'filesystem-write' (not listed in manifest)
    - [high] undeclared capability 'network' (not listed in manifest)

Important: FAIL here means "trust gap", not a judgment of intent —
the skill does things its manifest does not declare. If these capabilities
are expected, declaring them is a one-line fix:

    ---
    capabilities: [filesystem-write, network]
    ---

in your SKILL.md frontmatter. The next audit will show them as declared
and the label becomes fair. (skillscan can derive this for you:
`skillscan normalize <dir>` emits a manifest from existing code.)

Everything is reproducible — check my work:

    git clone https://github.com/modelcontextprotocol/servers
    git checkout aeb33c4a7f9761f1428760579209344cbb7cb997
    python3 -m skillscan audit src/filesystem
    python3 -m skillscan verify report.json --keydir keys

Label:      https://raw.githubusercontent.com/sbuddharaju369/skillscan/main/reports/filesystem.skillscan.json
Corpus:     https://github.com/sbuddharaju369/skillscan
Policy:     https://github.com/sbuddharaju369/skillscan/blob/main/DISCLOSURE.md

Happy to re-audit on any change, correct any mistake, and update the
label the same day.

— Shiva
[1] https://github.com/sbuddharaju369/skillscan
