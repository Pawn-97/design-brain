---
name: prism-content-design
description: Review English UI copy against Prism content design guidelines for Zoom. Use for content review, copy audits, or checking wording, terminology, voice, casing and formatting in supplied strings, screenshots, Figma frames and prototypes. Product mentions, ordinary writing and UX-only reviews do not trigger a copy audit.
---

# Prism content review

Review the selected product copy. Keep the review read-only. Give suggestions in the interface language and explanations in the designer's language. Respect exclusions and approved exceptions. A review alone never changes a design, a decision or a feedback outcome.

## Collect the text

- For pasted text or a screenshot, use only what is legible. For a question about one string, answer it directly with the relevant rule and proposed wording.
- For Figma, use the [Figma connection](../../shared/figma.md) to inspect text layers in the selected frames. Ask for the target if unclear. Audit the whole file only on request. Link nodes when available.
- For a prototype, open the selected version and visit the in-scope steps, scenarios and states. Include menus, tooltips, form hints, empty states, loading, errors and toasts. Report inaccessible states separately.
- Include product-authored status labels, badges, categories and field placeholders. Flag leftover filler or default component copy. Skip sample values, customer data, layer names, annotations and prototype controls. In a mixed string, preserve variables and review the surrounding wording.

## Apply both references

Read both bundled files in full for an audit. For one wording question, consult the applicable sections. No external design system plugin is required.

1. [Terminology](references/terminology.md) governs banned and deprecated words, restricted terms, near-synonyms, product names and roles. Follow it for branded forms even when a style example differs, such as Zoom Chat. Flag a conflict if it affects the result. Choose the replacement for the actual context, including Settings versus a chat panel.
2. [Content style](references/content-style.md) governs voice, casing, punctuation, lists, numbers and dates. Default to neutral explanations, use a caring tone for successes and direct, blame-free wording for warnings. Lead with the next action and prefer specific labels over generic prompts like “Submit.” Check sentence case, branded forms, active voice, filler, contractions, plain English, units and time ranges. Do not use emoji, slang, sarcasm or italics for emphasis in UI copy.
3. Check meaning before recommending changes. For example, distinguish audio or video capture from text-only transcription and check for an AI signifier near Generate. If behavior or consent implications are unclear, state what needs confirmation and give conditional alternatives. Use [Technical Library](../../shared/technical-library.md) for product claims or mark them Unconfirmed. A terminology definition alone cannot establish behavior.
4. Preserve approved meaning, variables and constraints. Flag missing vocabulary or unresolved conflicts for a decision. Apply English rules only where applicable and identify any language coverage gaps.

## Report

Group findings by terminology and consent-sensitive risks first, casing and voice next, then punctuation and formatting. Cite the actual reference section or term. For repeated issues, retain all affected locations.

For audits, the sole exception to Terminology §7's output restriction is verbatim evidence in the current text column (including Exact UI Copy in handoff). Keep banned and deprecated terms out of explanations and suggestions. When a handoff or drift check has its own format, retain that format and place the relevant findings there.

| Location (frame, step or element) | Current text | Issue | Rule | Suggested text |
| --- | --- | --- | --- | --- |

End with the issue count, most common problem if any, decisions needed and actual coverage. Distinguish unchecked states from a clean result. For a combined review, keep copy findings separate from the UX verdict. For a saved prototype round, return the report to the [Design Brain review workflow](../design-brain/design.md#review-the-prototype).
