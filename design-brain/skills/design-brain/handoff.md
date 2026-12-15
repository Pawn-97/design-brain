# Engineering Handoff Spec & Figma Drift Check

Two delivery-ready workflows that turn a requirement folder into an engineer-ready specification and catch omissions in final Figma frames before engineering starts.

## 1. Export Engineering Handoff Spec (`handoff-spec.md`)

Goal: generate one crisp, scannable `handoff-spec.md` in the requirement folder that answers engineers' recurring questions (states, exact UI copy, settled rules, open technical questions) without them having to hunt through five files.

### Inputs to read

Read every file that exists in the requirement folder:
- `status.md` (ID, delivery month, owner, attached Figma / PRD / Jira links)
- `discovery.md` (Must/Should jobs, Threats, Technical Library sourced facts, unconfirmed items)
- `ux-flow.md` (steps, system feedback, edge states, Jobs check)
- `decisions.md` and `review-feedback.md` (settled decisions, `Not in design yet` warnings, feedback outcomes)
- Run `python3 "<plugin>/scripts/asset_health.py" --root . --requirement <ID>` before choosing the prototype. Examine only relevant changed controls, flow and evidence in the actual files. A later timestamp alone never establishes a mismatch. If local history or Figma cannot be checked, mark that source unchecked. Never infer synchronization from a missing warning.
- If a relevant Lo-fi or flow change is missing in Hi-fi, or a behavior check disagrees, pause selection. Explain the discrepancy and ask whether to synchronize first or which version to deliver. Record that choice and unresolved differences in the spec. Otherwise use current Hi-fi when present, then Lo-fi. Only after checking a flagged target against the current upstream design, save a formal snapshot with `--confirmed prototype-hifi/index.html` (or the corresponding Lo-fi path).

Never invent backend behavior, permissions, or product limits not supported by a Zoom Technical Library source (`<plugin>/shared/technical-library.md`); mark unverified assumptions explicitly as `Unconfirmed`.

### Structure of `handoff-spec.md`

Write explanatory prose and headings in the language set in `personal/profile.md`. Keep the **Exact UI Copy** column strictly in the actual interface language (English unless `personal/profile.md` says otherwise).

1. **Overview & Assets:** requirement ID, delivery month, owner, Must jobs solved, and clickable links to Figma, PRD, Jira, Walkthrough, and prototype files. If any decision is still `Not in design yet` or `Unconfirmed` (or feedback is `New` / `To discuss`), place a short callout at the top so engineers know what is still moving.
2. **State & Edge-Case Matrix:** one Markdown table covering every key screen or component:
   `| Screen / Step | Normal | Empty | Loading | Error | No Permission | Dense / Long Text |`
   Write concrete behavior (message, fallback, disabled state, recovery action) or `N/A` when genuinely inapplicable.
3. **Exact UI Copy Table:** extract every user-facing string from the confirmed prototype:
   `| Location (Screen & Element) | Exact UI Copy | Trigger / Condition | Notes |`
   If ZoomKit is installed (`<plugin>/shared/zoomkit.md`), sanity-check the table against `reference/content.md` must / must-not rules and flag any violation before finalizing.
4. **Settled Business Rules & Decisions:** list all `In design` decisions and confirmed `Changed` / `Won't change` feedback entries with date and source link, so engineering knows why specific rules exist.
5. **Open Questions & Engineering Checks:** list `Unconfirmed` technical facts, pending `To discuss` items, and backend/API constraints that need engineering verification before build.

After writing `handoff-spec.md`:
- Regenerate the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`) so **Handoff spec** appears in the requirement's Design assets and opens in the side panel.
- Give the designer a clickable link to `handoff-spec.md` and highlight any `Unconfirmed` or `Not in design yet` warnings that still need resolution.
- When the designer needs to hand off the entire requirement folder offline (e.g., to another designer or engineering partner), run `python3 "<plugin>/scripts/workbench.py" export --root . --requirement <ID>` to generate a clean zip bundle (`outputs/YYYY-MM-DD-export-<slug>.zip`) containing `HANDOVER-README.md` and all requirement files while excluding personal workspace folders (`personal/`, `memory/`, `records/`) and hidden junk files.

---

## 2. Figma Final Drift Check

Goal: inspect final Figma frames before handoff and catch any dropped Must job, forgotten decision, missing edge state, or copy regression.

### Steps

1. **Locate the Figma target:** use the Figma URL supplied in the conversation (and attach it with `workbench.py link` if not already in `status.md`), or use the Figma link(s) attached under `## Assets` in `status.md`.
2. **Read the Figma frames:** read the design via the bundled `figma` MCP server (`<plugin>/shared/figma.md`). If the Figma connection is unavailable or needs sign-in, tell the designer clearly or accept screenshots of the final frames as fallback.
3. **Cross-check against four local sources of truth:**
   - **Must Jobs & Threats (`discovery.md` / `ux-flow.md`):** confirm each Must job's success criterion is visibly supported and each Threat is answered in the frames.
   - **Settled & Pending Decisions (`decisions.md`):** verify every `In design` decision matches what is drawn in Figma, and list any `Not in design yet` / `Unconfirmed` decisions that have not landed.
   - **Flow & Edge States (`ux-flow.md` / `handoff-spec.md`):** check whether empty, loading, error, no-permission, and destructive-confirmation states are represented or documented.
   - **UI Copy & ZoomKit Content Rules:** compare visible Figma strings against the confirmed prototype / `handoff-spec.md` for unintended wording drift, and if ZoomKit is installed (`<plugin>/shared/zoomkit.md`), check strings against `reference/content.md` must / must-not rules.
4. **Deliver the Drift Check Report:** output a concise report in the designer's language grouped into:
   - **Must fix before handoff** (dropped Must job/Threat, contradicted settled decision, missing critical error/confirmation state, or must-rule copy error);
   - **Worth checking** (missing secondary edge-state frame, subtle copy drift vs. prototype, unconfirmed technical edge case);
   - **Aligned** (brief checklist of jobs, decisions, and states verified as matching).

Never modify Figma or silently edit local records. At the end, ask whether the designer wants to record any findings as `New` feedback, update `handoff-spec.md`, or apply fixes back into the prototype.
