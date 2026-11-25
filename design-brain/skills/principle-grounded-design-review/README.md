# Principle-grounded Design Review

Review a visible page or task through its goal, content, actions, hierarchy, grouping, wording, behavior, and four fixed UX principles. The review distinguishes visible evidence, performed interactions, user-described behavior, and unverified outcomes.

## Judgment

The four public principle labels are `Don't make users think`, `Less UI`, `Less clicks`, and `No hidden logic`. They explain findings rather than form a scorecard. The binding evidence, severity, and attribution rules live in [references/review-kernel.md](references/review-kernel.md); its diagnostics are illustrative, so the reviewer can use broader UX knowledge to find candidates.

A page hierarchy scan inventories the main content and visible actions, compares expected priority with expressed visual priority, and checks grouping and density. A separate pass checks whether the content in every supplied state supports what the user needs to read, inspect, compare, or confirm. A material, evidenced mismatch may be a finding even when a task remains possible. The review does not assume usage frequency, risk, interaction outcomes, or measured user behavior from a static frame.

## Inputs

- A visible interface: screenshot, Figma frame, prototype, or structural description with content and controls.
- A page goal, supplied by the user or stated as a provisional inference from the interface.
- Optional: a specific user task, situation, usage frequency, domain rule, and control outcomes.

After scanning the page, the reviewer asks user-answerable, decision-changing questions together and waits for answers. User-described rules inform the review without proving runtime behavior. Other unverified outcomes remain coverage gaps, and the supported visible-layer review proceeds when an answer is unavailable.

## Output

The direct review starts with a plain-language conclusion, decisive reason, and a short page goal. The hierarchy scan and screened-out candidates stay internal; a relevant priority comparison appears in its issue card. The review includes every independent, material, evidence-supported issue without a fixed count. Each card anchors the problem, attributes one principle or supplemental observation, describes a concrete user cost or qualified risk, and gives a correction and acceptance check. Simple issues stay brief; complex ones explain the trade-off. Consequential uncertainty appears separately as "To verify" and does not affect the conclusion. The closing coverage paragraph names the states checked and the interaction outcomes still unverified.

Annotated HTML is optional after an explicit request. Its JSON schema and invocation are documented by:

```bash
node scripts/build_review_html.mjs --help
```

The generator accepts page-goal reviews and still renders legacy task-based JSON. A legacy hierarchyRead field is accepted but not displayed.

## Files

- [SKILL.md](SKILL.md): review workflow and output contract.
- [references/review-kernel.md](references/review-kernel.md): binding judgment rules and illustrative diagnostics.
- [references/labels.json](references/labels.json): public label wording per language.
- [scripts/build_review_html.mjs](scripts/build_review_html.mjs): optional annotated HTML.
- [agents/openai.yaml](agents/openai.yaml): Codex UI metadata.
