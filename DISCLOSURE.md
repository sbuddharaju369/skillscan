# Disclosure Policy

skillscan publishes labels about third-party skills. This document is the
commitment to the people whose work we label. A trust product must be
trustworthy about its own conduct.

## Principles

1. **Notice before amplification.** Before any label about a skill is
   promoted beyond this repository (social media, registries, press), the
   maintainers receive a direct heads-up with their full report and the
   one-command reproduction steps. Draft notices live in `emails/`.
2. **Facts, reproducibly derived.** Every finding is mechanical, tied to
   file:line evidence, produced by a versioned rule set, and reproducible
   by anyone from the pinned source commit. No vibes, no speculation
   about intent.
3. **Verdict semantics are stated with every label.** `FAIL` = a risk
   finding (e.g. an undeclared credential+network pathway) and is rare.
   `WARN` = declaration gap — informational, closable with one line, never
   presented as an accusation. We will correct anyone who presents either
   as "malicious".
4. **The fix is public and symmetric.** Authors can close the gap in one
   line (`capabilities: [...]` in SKILL.md frontmatter). We re-audit and
   republish the same day, at no charge, no matter who the author is.
5. **Corrections are first-class.** Wrong finding? File an issue or PR
   against the rule set (`RULES_CHANGELOG.md` documents every change and
   the evidence behind it). Confirmed false positives are fixed, noted in
   the changelog, and the corpus re-signed.
6. **No pay-to-play.** Labels cannot be bought, suppressed, or improved by
   any commercial relationship. The only path to a better label is a
   better manifest or better code.
7. **PASS labels are not spammed.** Skills that pass receive no unsolicited
   email; their labels are simply published.

## Scope

The corpus currently consists of official/reference skills chosen for
ecosystem relevance, not for notoriety. As the corpus grows, the same
policy applies to every target: no exceptions for popularity, employer,
or adversary status.
