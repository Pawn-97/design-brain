# Discovery

Explain the problem and the decisions it depends on so a colleague can understand what should change and why. Respect the requested scope, including [Discovery only](SKILL.md#discovery-only). Downstream tools extract what they need from the original text. Never reshape Discovery to satisfy a parser or create a second requirements document.

## 1. Think through the requirement

Use the designer's requested method or choose the simplest way to expose the issue. Compare definitions and exclusions when numbers disagree, follow permissions across roles or trace transitions and recovery when state matters. Use JTBD when a person's situation and desired outcome explain the problem. Combine approaches as useful. Revisit the framing if the evidence changes it.

Read the user's original request and `product-packs/<slug>/index.md` (the product map; the slug is in Products owned in `personal/profile.md`). If `product-packs/<slug>/ux-patterns.md` also exists, read it for confirmed UI patterns and team UX conventions on this product (visual/interaction conventions only — never a substitute for Technical Library product facts). For Discovery only, use existing maps or consult the Technical Library directly without updating the product pack or profile. Otherwise, if the map doesn't exist yet, first tell the designer in one sentence that this is the first design for this product, so you are building its Technical Library map once (a few minutes), then build it per `<plugin>/shared/technical-library.md` → Building a map. Reuse pages already read and continue independent work while building it. When building a map for a product missing from Products owned, add its row (slug from the Technical Library URL) before building. If the product isn't in the Technical Library, continue without a map. Work out which product capabilities the requirement touches and which facts could change your understanding of it.

**Related work.** With an existing ID, use [related decisions](../../shared/decision-evidence.md) to compare prior choices, exceptions, rejected options and evidence under similar conditions. Use `workbench.py siblings --root . --requirement <ID>` for adjacent active work without decisions. Check relevant original passages before naming a conflict or adopting a pattern.

**Current UI baseline (optional):** if the designer shared a screenshot or Figma link of the existing screen (or `status.md` already has a Figma asset), inspect it (`<plugin>/shared/figma.md` for Figma links; record new links with `workbench.py link` only when in scope) and note the existing layout skeleton, entry points, visible controls, and interface labels. Screenshots and Figma frames anchor the visual UI structure; they never replace Technical Library citations for product rules or limits. If the requirement modifies an existing surface and no screen was shared, you may invite an optional screenshot or Figma link in step 3 without blocking progress.

## 2. Research what could change the design

Follow [Research by question](../../shared/research.md) using the request, supplied links, attached assets and confirmed references. Check [source access](SKILL.md#source-access) first. Use the relevant evidence from A (product rules), B (internal discussions) and C (observed usage). Explain missing coverage where it matters. Continue independent analysis and in-scope interaction sketches while evidence is pending.

For Discovery only, carry evidence forward without other writes. Otherwise follow the shared execution record and [online data](../../shared/online-data.md) recording rules as applicable. Capture unsettled meeting and chat review points as `New` via [review feedback](../../shared/review-feedback.md), including on later discussion lookups. Keep settled constraints for Pause 1.

## 3. Resolve material choices

Follow [how to resolve uncertainty](SKILL.md#decide-how-to-resolve-uncertainty). State settled constraints and their sources. Separate desired outcomes from proposed solutions. Attribute conflicting views and ask about priority only where it changes the result. Use step 2 for new factual gaps. Capture the answers and remaining dependencies in Discovery. Pause 1 covers the document.

## 4. Write discovery.md

Write for the intended reader in the document language from `personal/profile.md`. Honor the requested format. Lead with what the reader needs to understand or decide. A small change may take a paragraph. When a choice affects several screens, explain the disagreement and its consequences together, then show where behavior differs. Choose the length, wording and structure freely. Preserve product terms and exact UI labels.

Make clear who encounters the problem, when it matters and what a successful outcome looks like where known. Explain the agreed boundaries, exceptions and exclusions. Keep decisions and their reasons distinct from proposals, assumptions and conflicting views. For unresolved choices, show what depends on them and who can resolve them if known. Never invent rationale, concerns or success criteria.

Preserve explicit priorities, existing task and decision references and historical links when revising. Leave missing priorities unset. JTBD, Today, Threat and Delight are optional. No particular headings, IDs or English labels are required.

Place evidence where it reads best, including inline, in a table, in notes or in a shared reference list. Make each claim traceable to its supporting passage even when several claims share a source. Keep a safe reference to the request.

- Cite supporting Zoom Technical Library pages for product facts. Mark unsupported claims `Unconfirmed`, including behavior reported only in discussion. Screenshots and Figma establish visible UI only.
- Cite discussions by date and link, with decision authority when known and any limits on coverage. Keep the search window in `research.md` under normal recording rules.
- Link relevant aggregate evidence and explain what it changes. Observations alone cannot establish intent or product rules. Exclude private identifiers and raw transcripts.

For the solutions and constraints in the request, apply "Decompose constraints" from `<plugin>/shared/methods/first-principles-ux.md`: translate an external requirement into the outcome it needs before accepting its proposed interface.

Read back as a colleague returning next week. Can they explain the problem, what was decided and why, what remains open and what cannot yet be verified? Check against the request, active decisions and evidence, including tables, footnotes and legacy tasks. Fix gaps in meaning without imposing a template. For Discovery only, return the document here and stop.

## 5. Choose a visual

Add a visual only when it explains something the text cannot. Choose the form from the question:

- **None** when a few paragraphs are clear on their own.
- **A table in Discovery** for permissions, rules or definitions compared side by side.
- **A requirement map** for roles, branches, states or dependencies that a reader must trace. Follow the Requirement map section of `<plugin>/skills/show-me/SKILL.md` on the final `discovery.md`.
- **An annotated page** (`show-me-<topic>.html`) for layout, hierarchy or density. Follow HTML pages in the same skill. Label current UI, proposals and unverified behavior.

Say in one sentence which form you chose and why. The designer can always ask for a map. Show unresolved choices as pending.

If a map already exists and Discovery changed, refresh it when it still helps. Otherwise leave it and tell the designer it is out of date. If a visual fails, continue from the text.

Return the result to the calling workflow. For a revision outside a Discovery review, keep the caller's existing confirmation and version schedule. For initial Discovery and re-entry at Discovery, continue below with or without a visual.

## Pause 1

If a critical fact is missing, show the supported work, identify what would resolve the gap and keep affected scope in draft. Seek confirmation only for independent scope.

Link the current `discovery.md`. If you made or refreshed a visual file, link it and ask the designer to confirm them together. Otherwise ask them to confirm Discovery alone. If a visual failed, explain why. Mention any older map left in place and never present it as this revision. Mention any skipped checks. State that Design comes next, then wait.

If the designer changes Discovery at this pause, repeat step 5 and present the revised result before proceeding. A visual correction alone changes only the visual. If an unconfirmed item can only be answered by a PM or engineer, offer to use `to-questionnaire` and save the questionnaire in this requirement folder.

After confirmation, write the settled constraints to the requirement's `decisions.md`, save one formal version (`--stage research --trigger "milestone pause-1"`, [SKILL.md](SKILL.md) → Versions) and refresh the dashboard. Include only changed files in `--affects`. If an outdated map remains, say so in the version summary. Then read [design.md](design.md).

**Writing settled constraints.** Record only constraints clearly identified as settled in the confirmed text, wherever they appear. Document approval never promotes a suggestion, assumption, unconfirmed permission or open question to a decision. Follow `<plugin>/rules/record-keeping.md` → Cross-Record Consistency and the decision format in `<plugin>/rules/formats.md`:

- Before adding one, search the requirement's `decisions.md` for the same decision (a meeting follow-up or morning brief may have recorded it from the same source); if it exists, update it via `workbench.py decision update` instead of duplicating.
- Write each new constraint via `workbench.py decision add --root . --requirement <ID> --date <YYYY-MM-DD> --title "<title>" --decided-by "<who>" --source "<link>" --point "<point>" --impact "<what it constrains>" --status "Not in design yet" --via "design-brain discovery" --summary "recorded from discovery.md"`.
- If it overturns an older entry, mark the older one via `workbench.py decision overturn --root . --id "<older id>" --by "the <YYYY-MM-DD> decision" --via "design-brain discovery"`; never delete it.
- After the snapshot, regenerate the dashboard with `python3 "<plugin>/scripts/build-dashboard.py" --root .`. If a record, history or dashboard step fails, tell the designer why and continue.
