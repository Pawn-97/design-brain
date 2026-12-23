# Apply Changes

Apply the designer's chosen changes to the specified design. Keep unrelated proposals and artifacts intact.

## 1. Locate the request

Resolve the requirement from the request and current context. Feedback numbers are local to a requirement. If several requirements fit, ask which one before selecting a record. Follow [Source access](SKILL.md#source-access) and check `asset_health.py --root . --requirement <ID>` before revising a prototype.

Inspect named items from the workspace root. For example:

```bash
python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID> --only FB-003 --target hifi
```

`--only` accepts one or more feedback or decision references, including settled records. `--target lofi|hifi` locates an existing page. Omit options the designer left open. For a general batch, reuse or request the open list without `--only`. Both options are read-only. A missing or ambiguous match needs clarification. Never substitute another item, requirement or stage.

Sync Figma comments or look up Zoom discussions only on request, under the existing [Figma](../../shared/figma.md), [feedback](../../shared/review-feedback.md) and source rules. Refresh affected records after a sync. New findings stay outside the selection unless explicitly included. A request just to inspect or preview stops before edits, imports, snapshots or outcome updates.

## 2. Decide what can proceed

Compare the selection with current decisions, relevant feedback, the full requirement (including prose, tables and legacy jobs), flow and requested pages where present. Trace impacts using [Revisions](design.md#revisions-where-to-re-enter). Reading a related file does not authorize changing it.

- **Proceed directly** when the designer asks to apply a specific settled decision (`Not in design yet`) or explicitly adopts a feedback item, and the target and change are unambiguous. A clear instruction to implement the proposal counts as adoption. Reuse prior agreement. Skip a full backlog preview and repeat confirmation.
- **Keep choices open** for a mention, a reviewer's recommendation, `New`, `To discuss` or `Unconfirmed` alone. Confirm unresolved decisions before applying. Respect `Won't change` and overturned decisions. For an already applied item, check the requested stage and report what holds without repeating the change. Another stage's outcome alone proves nothing about this one.
- **Ask once about unresolved choices** when selection or scope is unclear, requested changes conflict, a settled choice would be reversed or work must expand. Cite the relevant IDs and wording, explain the effect and recommend a resolution. For a general batch, group open decisions, unconfirmed items and feedback by what needs a choice. Continue independent authorized work. Leave all unselected records untouched.

For a shared rule, check [decision dependencies](../../shared/decision-evidence.md). Report direct references and candidates for review. Do not edit other requirements without separate authorization.

## 3. Respect the selected scope

Use the named stage or the single unambiguous target from context. For Hi-fi only, edit only the affected Hi-fi implementation. The same limit applies to Lo-fi only. Never add a missing prototype or update the other stage implicitly. If a change requires Discovery or direction, obtain agreement on the affected files and consequences first, then follow that stage (including Pause 1 for Discovery). Honor narrower file limits throughout, including record writes.

## 4. Edit and click-verify

Follow [Versions](SKILL.md#versions) before editing.

1. **Flow and sources.** Update `ux-flow.md` only when an approved change affects its content and the edit is in scope. Preserve unaffected passages, references and any Jobs check. Leave Discovery and the map alone for prototype-only work. After an approved Discovery edit follow [step 5](discovery.md#5-choose-a-visual) once when in scope and include any changed visual file in `--affects`.
2. **Update only the selected prototype pages.** Follow first-principles UX (`<plugin>/shared/methods/first-principles-ux.md`) and fix any blocking findings introduced by the edits. Keep `db-meta` aligned with the approved changes, then re-run `python3 "<plugin>/scripts/studio.py" inject` on each edited prototype so the review controls match.
3. **Verify:** Preview local paths and adjacent states first if helpful. For tracked closure run `python3 "<plugin>/scripts/proto-verify.py" --input <page> --render` on each modified prototype (it includes the self-check, [design.md](design.md) step 4) until it reports no errors. Then open the modified prototype in the host's browser tool and click through every modified path, scenario, and edge state. Confirm zero console errors and zero dead controls. For Hi-fi edits, follow the [selected system and checks](../../shared/zoomkit.md).

Link each tracked change to a [rendered check on the original prototype](../../shared/behavior-checks.md#closing-a-tracked-change). Verify the requested scope, including applicable visual and keyboard checks. Leave failed, untested or unobservable outcomes open and explain what remains. A review copy cannot close the original.

## 5. Batch-settle records and rebuild dashboard

Only after the modified prototype passes verification and record updates are in scope. Let the tool name the revision without asking the designer. A label identifies a stage and revision. It cannot establish verification.

1. Mark the applied decisions as `In design` and the applied feedback items as `Changed` in one command:
   ```bash
   python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID> \
     --apply-decisions "<decision-id-1>" "<decision-id-2>" \
     --apply-feedback FB-001 FB-002 \
     --auto-version hifi
   ```
   Pass only the stages actually changed and verified (`lofi`, `hifi`, or `lofi hifi` together). Group items with the same targets in one call. Replace `--auto-version …` with `--version "<label>" --stages hifi` for a designer-specified label, naming the actual stages. Omit empty ID lists. Decisions accept `D-NNN`, `<src>::<date> · <title>` or a unique `<date> · <title>`. Reuse the returned `version`. If verification blocks a batch, address the gap or separate independently verified items. Never bypass it with a manual status. If nothing was updated, inspect the existing records and report any unresolved scope. Do not invent a label or take a duplicate snapshot.
2. For any feedback items the designer resolved as `Won't change` or `To discuss`, record each with:
   ```bash
   python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> \
     --resolve FB-003 --outcome "Won't change" --detail "<designer's reason>"
   ```
3. Save a formal version ([SKILL.md](SKILL.md) → Versions). Pass `--prototype-label "<returned version>"` for a prototype revision. Include the label and applied IDs in the summary. Use the latest changed stage, the first applied feedback or decision as trigger, the changed files in `--affects` and the appropriate `--reentered` layer. Flow-only changes have no prototype label.
4. Regenerate the dashboard:
   ```bash
   python3 "<plugin>/scripts/build-dashboard.py" --root .
   ```

## 6. Deliver change summary and reply drafts

Give the designer:
1. **Clickable link** to the updated prototype and any changed flow. Report each result and outstanding record. Read `verification` in the response or a fresh `pending-changes --only …` lookup. State whether the other stage was verified, failed, stale, unchecked or absent.
2. **Change summary:** name the prototype label, what changed, why, and which decision / `FB-NNN` each change closed, plus any items marked `Won't change` or `To discuss`.
3. **Ready-to-paste reply drafts** when relevant to the selected changes: short, polite replies grouped by channel (e.g., per Figma comment thread or a single Team Chat update) that the designer can copy and paste. Label them clearly as drafts; never post or send any message automatically.
4. **Optional preference check.** Use the evidence rules in `<plugin>/shared/review-feedback.md`. Only suggest confirmed, consistent choices with matching context and reasons across requirements. Show evidence and wait for approval before saving.
