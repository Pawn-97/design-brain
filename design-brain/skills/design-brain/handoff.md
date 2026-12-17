# Engineering Handoff Spec & Figma Drift Check

Use full relevant [checks](../../shared/behavior-checks.md#scope-and-evidence) for delivery. Distinguish rendered views, exercised interactions, verified outcomes and unchecked product effects. Respect the [chosen system and reference scope](../../shared/zoomkit.md). State which system checks actually ran. Limit drift findings to authorized comparison regions.

Two delivery-ready workflows that turn a requirement folder into an engineer-ready specification and catch omissions in final Figma frames before engineering starts.

## 1. Export Engineering Handoff Spec (`handoff-spec.md`)

Goal: generate one crisp, scannable `handoff-spec.md` in the requirement folder that answers engineers' recurring questions (states, exact UI copy, settled rules, open technical questions) without them having to hunt through five files.

Start from existing evidence, even when Discovery, wireframes or Lo-fi were skipped. Do not create missing design stages to complete a handoff. Identify missing proof and its impact. For a readiness check only, report findings without writing files or snapshots. For a requested spec, prepare supported sections and leave unresolved choices open.

### Inputs to read

Read every file that exists in the requirement folder:
- `status.md` (ID, delivery month, owner, attached Figma / PRD / Jira links)
- `discovery.md` (read the full text, tables and footnotes, including any legacy jobs, explicit priorities, Threats, Technical Library sources and open issues)
- `ux-flow.md` (steps, conditions, system feedback, edge states and links to requirements)
- `decisions.md` and `review-feedback.md` (settled decisions, `Not in design yet` warnings, feedback outcomes)
- For [review copies](../../shared/behavior-checks.md#reviewing-an-unchanged-original), distinguish the tested copy from the proposed delivery file. Keep new evidence inside the requirement. For offline handover, check that cited screenshots, reports and the tested page open from the extracted ZIP. Report any missing evidence before calling the bundle ready.
- Run `python3 "<plugin>/scripts/asset_health.py" --root . --requirement <ID>` before choosing the prototype. Follow [source checks](../../shared/behavior-checks.md#source-checks) and inspect the relevant controls and evidence. A missing or outdated map never prevents checking the original text. If local history or Figma cannot be checked, mark that source unchecked. Never infer synchronization from a missing warning.
- If a confirmed requirement, decision, Lo-fi or flow change is missing in the proposed version, or a behavior check disagrees, pause selection. Explain the discrepancy and ask whether to synchronize first or which version to deliver. Record that choice and unresolved differences in the spec. Otherwise use current Hi-fi when present, then Lo-fi. Only after checking a flagged target against the current upstream design, save a formal snapshot with `--confirmed prototype-hifi/index.html` (or the corresponding Lo-fi path).

Never invent backend behavior, permissions, or product limits not supported by a Zoom Technical Library source (`<plugin>/shared/technical-library.md`); mark unverified assumptions explicitly as `Unconfirmed`.

Use the [decision evidence](../../shared/decision-evidence.md) in `delivery` to compare decision owners, versions and original prototype results. State cross-requirement risks, untested product behavior and unknown post-launch effects explicitly. Compare observed conditions with the delivery scope.

### Structure of `handoff-spec.md`

Write explanatory prose and headings in the language set in `personal/profile.md`. Keep the **Exact UI Copy** column strictly in the actual interface language (English unless `personal/profile.md` says otherwise).

1. **Overview & Assets:** requirement ID, delivery month, owner, agreed scope, selected prototype and source revisions, material differences from other versions, and clickable links to Figma, PRD, Jira, Walkthrough, and prototype files. If any decision is still `Not in design yet` or `Unconfirmed` (or feedback is `New` / `To discuss`), place a short callout at the top so engineers know what is still moving.
2. **State & Edge-Case Matrix:** one Markdown table covering every key screen or component:
   `| Screen / Step | Normal | Empty | Loading | Error | No Permission | Dense / Long Text |`
   Include relevant custom states. Write concrete behavior (message, fallback, disabled state, recovery action) or `N/A` when genuinely inapplicable. Mark missing evidence as unverified.
3. **Exact UI Copy Table:** extract every user-facing string from the confirmed prototype:
   `| Location (Screen & Element) | Exact UI Copy | Trigger / Condition | Notes |`
   Before finalizing, check the table with [Prism content review](../prism-content-design/SKILL.md) unless excluded. Keep the confirmed wording verbatim. Flag copy issues and proposed alternatives separately in Notes. Report any skipped checks.
4. **Settled Business Rules & Decisions:** trace each confirmed requirement to its original passage, table row or decision and its screen, behavior and observed result. Include confirmed items without a priority. Identify anything pending implementation, unverified or explicitly excluded, with reasons. Preserve existing IDs, dates and links for active decisions and confirmed feedback outcomes. A decision to keep the design or a superseded decision is not a new feature.
5. **Open Questions & Engineering Checks:** separate undecided permissions, scope and proposals from implementation instructions. Include `Unconfirmed` facts, `To discuss` feedback, missing criteria, outdated evidence and backend/API checks. State what remains unproven even when a visible prototype result matches.

After writing `handoff-spec.md`:
- Regenerate the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`) so **Handoff spec** appears in the requirement's Design assets and opens in the side panel.
- Give the designer a clickable link to `handoff-spec.md` and highlight any `Unconfirmed` or `Not in design yet` warnings that still need resolution.
- When the designer needs to hand off the entire requirement folder offline (e.g., to another designer or engineering partner), run `python3 "<plugin>/scripts/workbench.py" export --root . --requirement <ID>` to generate a clean zip bundle (`outputs/YYYY-MM-DD-export-<slug>.zip`) containing `HANDOVER-README.md` and all requirement files while excluding personal workspace folders (`personal/`, `memory/`, `records/`) and hidden junk files.

---

## 2. Figma Final Drift Check

Goal: inspect final Figma frames before handoff and catch any missing confirmed outcome, forgotten decision, missing edge state, or copy regression.

### Steps

1. **Locate the Figma target:** use the Figma URL supplied in the conversation (and attach it with `workbench.py link` if not already in `status.md`), or use the Figma link(s) attached under `## Assets` in `status.md`.
2. **Read the Figma frames:** read the design via the bundled `figma` MCP server (`<plugin>/shared/figma.md`). If the Figma connection is unavailable or needs sign-in, tell the designer clearly or accept screenshots of the final frames as fallback.
3. **Cross-check against four local sources of truth:**
   - **Confirmed scope and risks:** compare the full source and flow to the frames, including conditions without priorities, every Must job's success criteria and each stated Threat. Cite the affected passage and frame. Mark interactions that static frames cannot demonstrate as unchecked.
   - **Settled & Pending Decisions (`decisions.md`):** verify every `In design` decision matches what is drawn in Figma, and list any `Not in design yet` / `Unconfirmed` decisions that have not landed.
   - **Flow & Edge States (`ux-flow.md` / `handoff-spec.md`):** check whether empty, loading, error, no-permission, and destructive-confirmation states are represented or documented.
   - **UI copy:** compare visible Figma strings with the confirmed prototype or `handoff-spec.md` for wording drift. Separately check the in-scope Figma copy with [Prism content review](../prism-content-design/SKILL.md) unless excluded. Identical strings can still violate a rule. Report skipped checks and distinguish proposed wording from approved changes.
4. **Deliver the Drift Check Report:** output a concise report in the designer's language grouped into:
   - **Must fix before handoff** (missing confirmed requirement or required protection, contradicted settled decision, missing critical error/confirmation state, banned or deprecated terms, confirmed consent or meaning errors, or other explicit Prism rule violations)
   - **Worth checking** (missing secondary edge-state frame, subtle copy drift, style suggestions, uncertain terminology or unconfirmed technical edge cases)
   - **Aligned** (brief checklist of requirements, decisions, and states verified as matching).

Never modify Figma or silently edit local records. At the end, ask whether the designer wants to record any findings as `New` feedback, update `handoff-spec.md`, or apply fixes back into the prototype.
