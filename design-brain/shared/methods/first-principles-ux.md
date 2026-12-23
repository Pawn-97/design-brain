# First-Principles UX

Use this to compare design options, walk a concept path, and review a clickable prototype. It judges UX, not visual style.

## Walk the path

Walk the real path before judging it. With a clickable prototype, click both the useful and the apparently unused controls; with a static artifact, stop at expected behavior and say what cannot be observed. At each step ask:

1. Can the people who use this surface understand it?
2. Can the person predict the result before acting?
3. Does the step create necessary understanding, record a real decision, or protect a material consequence?
4. Are the capability, rule, state, and feedback present at the point of use?

Name the likely wrong conclusion the person would draw: the capability is absent, the product is broken, they are ineligible without explanation, or the task is more complex than it is. Inspect one blockage at a time.

## Principles

- **Understandable to its users.** Establish who uses this surface, what they already know and how often they use it. They should understand the language and primary action without help. Familiar professional terms and dense layouts are fine for frequent expert use. Assume a first-time user only when the audience is unknown or the moment is a first use. Rewrite implementation wording, misleading metaphors and internal terms these users would not know.
- **Predictable.** Before an action, show the condition, material consequence, automatic behavior, and eligibility rule needed for a safe decision. Visible smart defaults are fine; unexplained automation is not.
- **Every step earns its place.** An extra step must create understanding, capture a real decision, or protect a material consequence. Keep explicit generate, submit, and confirm actions when they trigger a meaningful result.
- **Capability at the use site.** Expose task-relevant controls near the work; infrequent administration can stay in settings.
- **Every action responds.** Success, a meaningful next state, or a reason it could not proceed. Silent failure and dead interaction always fail.
- **Size matches the job.** Challenge panels, forms, settings, and persistent secondary controls larger than the job's real complexity — but never cut explanation, trigger, feedback, safety, or recovery to get there.

When principles conflict: understanding, predictability, findability, trigger, feedback, safety, and recovery come first; reduce surface and steps only after those hold. Automation may act for the user when its rule and consequence are visible and meaningful control remains. Visual imbalance matters only when it plausibly reads as broken.

## Decompose constraints

Translate an external requirement into the outcome it needs before accepting the interface it arrived with. Does Legal need a qualification result or a specific form? Must an existing setting stay where it is, or only stay available? Is supplied wording binding or proposed? Is raw data required, or only the decision derived from it?

Existing habits carry transition cost but do not make a harmful pattern correct. Change them when the problem is material and likely to grow, and note the migration impact.

## Situational heuristics

- When a choice has a consequence or condition the person cannot predict, state it in one short line beside the choice; keep deeper help for genuinely long material. Do not add a line that only restates the label.
- Mark a new, hard-to-find capability at first exposure; explain an advanced, hard-to-understand one. A marker is temporary and cannot carry the explanation.
- Explain what a capability is before using a preview to demonstrate it.
- Keep the primary action near the current object when content growth would otherwise force repeated visual travel.
- Complete a small job in place; use a larger surface only when the option set and decision are genuinely complex.
- Prefer a colleague's option when it removes a step and improves understanding. Judge the work, not its authorship.

## Classify findings

- **Must fix** — the design cannot proceed: its users cannot understand the language without help, an action has no response, a condition or consequence must be guessed, a small task opens a disproportionate system, interaction is dead, or reduction removed explanation, trigger, feedback, safety, or recovery. In wireframes and Lo-fi, obscured content, inaccessible actions, focus loss and submenus that close on the way to a target also block delivery.
- **Visual suggestions** — evaluate nested groups, dividers, secondary text and repeated actions in context. Keep justified exceptions for familiar patterns, task frequency, clarity or touch access.
- **Worth discussing** — an impact still needs the designer's judgment: a low-value extra action, weak state visibility, a missing first-use cue, an inherited interaction defended only by habit, or underspecified feedback. Raise these with the designer.

When the design space is open, state the issue and its user impact without prescribing the fix; when the target behavior is narrow, give the concrete correction. One local observation justifies one local fix, not a general rule.

## Boundaries

Path walking, use-site findability, and constraint decomposition are separate checks; do each even when the principles pass. Visual system, motion, brand, information-architecture strategy, growth, and pricing are outside this method — the Design System and the designer own them. This method does not replace product facts, accessibility evaluation, technical validation, or the designer's approval.
