# Apply Changes

Goal: pull every pending decision and unresolved review feedback item on a requirement into one impact preview, apply the designer-confirmed changes cleanly to `ux-flow.md` and the prototype, settle the records in batch, and produce ready-to-paste change summaries and reply drafts.

## 1. Collect pending changes

Run from the workspace root:

```bash
python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID>
```

Before presenting the preview, check whether fresher inputs should be pulled in first:
- **Figma comments:** if the requirement has an attached Figma link and the designer asked to sync Figma comments (or hasn't synced since the last Figma review), follow `<plugin>/shared/figma.md` and `<plugin>/shared/review-feedback.md` to import new threads first, then re-run `pending-changes`.
- **New Zoom discussions:** if `discovery.md` exists and Zoom tools are available, ask once if the designer wants to check Zoom for new discussions since `discovery.md`'s checked-through date (skip if already checked in this session).

If `pending-changes` returns zero open decisions and zero unresolved feedback, tell the designer in one sentence and ask what they want to change or do next.

## 2. Impact preview (before editing any design file)

Read `discovery.md` (if present), `ux-flow.md`, and the active prototype (`prototype-hifi/index.html` if it exists, otherwise `prototype-lofi/index.html`) so you understand the current design and Must jobs.

Present one compact preview table/list in the designer's language grouped into:
1. **Settled decisions not yet in design (`Not in design yet`)** — list each decision's ID/title, key points, affected files, and whether it touches or conflicts with any Must job, success criterion, or Threat.
2. **Unconfirmed decisions (`Unconfirmed`)** — flag that they are not yet confirmed; ask whether to confirm & apply, or leave out.
3. **Review feedback (`New` / `To discuss`)** — list each `FB-NNN`, source type, summary, affected files, and any conflict with a Must job, Threat, or settled decision.

Add one line on **where to re-enter** ([design.md](design.md) → Revisions): the earliest layer the selected items change. When it is flow or interface, say so in a few words and continue as below. When it reaches Discovery or the direction, say which items reach it and why, and which downstream files would be redone; the designer confirms this together with the scope in step 3. If they agree, re-enter there and follow that stage (Pause 1 again for Discovery), then come back to step 4 here for the prototype, and step 5 to settle the records.

Highlight any conflicts explicitly (e.g., "FB-003 asks to hide the confirmation summary, which weakens Threat T2 from `discovery.md` — recommend keeping a collapsed summary or marking `Won't change`").

## 3. Designer confirms scope

Wait for the designer to confirm:
- Which decisions and `FB-NNN` items to apply now;
- Which `FB-NNN` items should be marked `Won't change` (with their reason) or `To discuss` (with an optional note);
- Where to re-enter, when the preview says the change reaches Discovery or the direction (or a lighter change at the layer they choose);
- The prototype version label for this revision (e.g., `Lo-fi v2` or `Hi-fi v2`; propose the next logical version number so they can just say "yes").

Never apply design edits or write feedback outcomes / decision status updates before the designer confirms.

## 4. Batch edit and click-verify

1. **Update `ux-flow.md` first:** update the affected steps, system feedback, edge states, and **Jobs check** so `ux-flow.md` remains the single source of truth. If a confirmed decision changes a Must job or Threat, update the existing `discovery.md` too and refresh its map per [Discovery step 5](discovery.md#5-draw-the-requirement-map) unless already done for this revision. Include a changed map in the iteration’s `--affects`. Leave Discovery and the map alone for prototype-only changes.
2. **Update the prototype:** apply all confirmed changes to `prototype-lofi/index.html` (and `prototype-hifi/index.html` if a Hi-fi prototype already exists and the designer wants it updated too). Follow first-principles UX (`<plugin>/shared/methods/first-principles-ux.md`) and fix any blocking findings introduced by the edits. Keep `db-meta` in step with the updated `ux-flow.md` (new or removed scenarios, states, jobs), then re-run `python3 "<plugin>/scripts/studio.py" inject` on each edited prototype so the review controls match.
3. **Verify:** run `python3 "<plugin>/scripts/proto-verify.py" --input <page> --render` on each modified prototype (it includes the self-check, [design.md](design.md) step 4) until it reports no errors. Then open the modified prototype in the host's browser tool and click through every modified path, scenario, and edge state. Confirm zero console errors and zero dead controls. If `prototype-hifi/index.html` was modified, re-run ZoomKit's `check.mjs` until `clean`.

For behavior changes run `<plugin>/shared/behavior-checks.md` with the affected decision IDs. Only settle confirmed changes after checking the requested targets. If only Lo-fi was updated, identify any remaining Hi-fi checks. Never record an untested stage as verified.

## 5. Batch-settle records and rebuild dashboard

Only after the modified prototype passes verification:

1. Mark the applied decisions as `In design` and the applied feedback items as `Changed` in one command:
   ```bash
   python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID> \
     --apply-decisions "<decision-id-1>" "<decision-id-2>" \
     --apply-feedback FB-001 FB-002 \
     --version "<prototype version>"
   ```
   (Omit `--apply-decisions` or `--apply-feedback` when that list is empty. `--apply-decisions` accepts the stable decision ID `D-NNN`, the full `<src>::<date> · <title>`, or `<date> · <title>` when unique on the requirement.)
2. For any feedback items the designer resolved as `Won't change` or `To discuss`, record each with:
   ```bash
   python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> \
     --resolve FB-003 --outcome "Won't change" --detail "<designer's reason>"
   ```
3. Save a formal version ([SKILL.md](SKILL.md) → Versions): `--stage` the latest stage you changed (`lofi` or `hifi`; `flow` if only `ux-flow.md` changed), `--trigger` the first applied `feedback FB-NNN` or `decision YYYY-MM-DD` (or `designer` when neither), `--summary` naming every applied item and the prototype version label, `--affects` the files you changed, and `--reentered research|direction` when step 2 re-entered there.
4. Regenerate the dashboard:
   ```bash
   python3 "<plugin>/scripts/build-dashboard.py" --root .
   ```

## 6. Deliver change summary and reply drafts

Give the designer:
1. **Clickable link** to the updated prototype (and `ux-flow.md`).
2. **Version diff summary (`v1 → v2`):** concise bullet list of what changed, why, and which decision / `FB-NNN` each change closed — plus any items marked `Won't change` or `To discuss`.
3. **Ready-to-paste reply drafts:** short, polite replies grouped by channel (e.g., per Figma comment thread or a single Team Chat update) that the designer can copy and paste. Label them clearly as drafts; never post or send any message automatically.
4. **Optional preference check.** Use the evidence rules in `<plugin>/shared/review-feedback.md`. Only suggest confirmed, consistent choices with matching context and reasons across requirements. Show evidence and wait for approval before saving.
