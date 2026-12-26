---
name: Contest a label
about: Dispute a finding, verdict, or capability on a skillscan report
labels: contest
title: "Contest: <skill-slug>"
---

**Filed by:** (your GitHub identity is the provenance for this contest — maintainers, feel free to file for your own skills)

**Skill slug:**
(prefilled below if filed from the registry page)

**Report digest:**

**Audited commit:**

**Disputed finding(s):**
(list each finding with its file:line from the report)

**Evidence that the finding is inaccurate:**
(the specific code or context that shows the finding is a false positive)

**Declaration PR (if closing a declaration gap):**
(link to the commit/PR that adds `capabilities: [...]` to your SKILL.md / package manifest)

---

For reviewers: contested findings are re-checked against the pinned commit and
the rule that produced them. Outcomes are one of: rule fix (RULES_CHANGELOG
entry + corpus re-audit), report correction, or upheld with rationale.
Every outcome is linked back to this issue. See DISCLOSURE.md.
