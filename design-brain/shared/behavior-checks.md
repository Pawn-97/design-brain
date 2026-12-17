# Verify a critical outcome

Choose one observable outcome grounded in a confirmed requirement, existing task or decision. Use synthetic data. For example, both pages have 800 rows with a filter matching 12. The visible export receipt must show the selected count. Keep stable `data-db-id` attributes on the action and its visible result. Use the same scenario and fixture on both prototypes.

In the requirement folder, keep a small `behavior-checks.json` array only for the behaviors under test. This is test data, never arbitrary JavaScript.

```json
[{"id":"filtered-export","requirement":"export-scope","scenario":"export","state":"normal","decision":"D-012",
  "steps":[{"id":"confirm-export","click":true},{"id":"receipt","expect":"12 rows"}]}]
```

For a `requirements` item in [prototype metadata](prototype-studio.md), link the case with `requirement` and match the final `expect` to the declared `expected` text. Use only declared scenarios and states. Keep human-only checks separate when there is no visible text to assert. Legacy cases without a requirement link still run.

Use the real decision ID when it exists. Otherwise omit it. Pick an actual scenario and state (without the `state:` prefix). Steps can fill a field with `"fill":"value"`, click, or expect exact visible text. For a failure path check the error, click retry and check the recovered result. Avoid personal data and raw source content. State what a visible receipt proves. An actual download, backend behavior, native keyboard interactions or flows across browser tabs need separate verification.

Run from the workspace:

    python3 "<plugin>/scripts/proto-verify.py" --input "<folder>/prototype-hifi/index.html" --render --behavior "<folder>/behavior-checks.json" --record-behavior --json

For Lo-fi alone use its index. A Hi-fi run exercises both pages. Omit `--record-behavior` for a read-only check. The saved observations in `behavior-results.json` belong to the current plan and prototype contents. Recheck after edits. Save a formal version as usual and refresh the dashboard. Only report the checked outcomes as verified. Without a run or browser, say unchecked and list the browser walkthrough still needed. Never treat declared scenarios as evidence of an outcome. Preserve old versions and decisions, including superseded reasoning.

Read `requirements` in the report by stage. Each entry lists its source and indicates `missing criterion`, `unchecked`, `failed` or `verified`. Only linked cases in this run count. Inspect their controls and observations in `behavior.evidence`. A run with passing cases and outstanding requirements is `partial`. The top-level `ok` means no tool errors. It does not establish full coverage. Manual ticks, static declarations and layout checks never verify behavior.

## Scope and evidence

Keep the desktop baseline. Add repeatable `--viewport 390x844` (or other target sizes) to run layout and behavior in CSS pixels. Inspect the measured dimensions and per-view observations. Use actual target inputs in the walkthrough. A `{"id":"retry","key":"Enter"}` step probes a key handler with synthetic events. Test native activation, tab order, focus visibility and recovery with real browser keys separately.

For a local edit preview affected paths and adjacent states first with repeatable `--scenario export --state normal --state custom-partial-success` alongside `--render`. This is partial and cannot record evidence. Expand to all relevant cases for unclear impact, shared UI, permissions, core behavior, formal review, closure and delivery. Distinguish rendered views, actions, checked on-screen results and unchecked external effects. A simulated receipt never proves a file or live product.

## Closing a tracked change

Link each affected case to `"feedback":"FB-003"`, `"decision":"D-012"` or both when the same result answers both. For a legacy decision without an ID, use its full `id` from pending changes. Keep the actual requirement link when available. Exercise the affected action and check its result.

For a visible copy change with no action, use a display check such as:

```json
{"id":"empty-copy","feedback":"FB-003","display":true,"scenario":"export","state":"empty",
 "steps":[{"id":"empty-message","expect":"No activities match this queue. Try another queue."}]}
```

This checks visible text only. Never substitute it for behavior or treat it as proof of styling, focus or real downloads. Run the command above on the original page with `--render --behavior … --record-behavior`. For Hi-fi alone add `--target-only`. Normal Hi-fi runs check both pages. The saved run covers the pages and cases it actually tested. Preserve relevant cases in the plan. Do not edit receipts by hand.

Only settle an item when all its linked cases pass for each selected stage and other required reviews pass. Recheck changed inputs. A new recorded attempt removes eligibility from the prior run on those pages. The result retains the original source IDs and separately records the outcome update so the write does not invalidate its own observations.

## Reviewing an unchanged original

When the original must stay untouched and needs review controls, put the instrumented copy in `<folder>/review/prototype-lofi/index.html` (or the corresponding Hi-fi path). Keep the plan, receipts, report and shareable screenshots together under `review/`. Use the same verification command with this directory in place of `<folder>`. Do not duplicate Discovery or the flow. The verifier reads the parent requirement and records the original version. Keep product behavior unchanged and check it against the original.

Link the evidence from the review using relative paths. Confirm that `asset_health.py` lists the expected cases under `review_copy`. These outcomes apply only to the copy. Missing, changed or unbound evidence needs review before delivery.

## Source checks

Run `python3 "<plugin>/scripts/asset_health.py" --root . --requirement <ID>` at review or handoff. Read the original material even if there is no map. Keep the references in the work being produced, without rewriting Discovery or adding a parallel document.

- **Locate the evidence.** Link a distinctive passage, table row or existing decision ID. Identify the reviewed revision using the saved version when it matches, otherwise a short content ID from `sources`. These IDs cover local Discovery, decisions and flow files when present. Check shared decisions, external evidence and newer feedback separately.
- **Check both directions.** Compare confirmed scope to the actual screens, controls and results, including restrictions in prose or footnotes next to legacy jobs. Flag each missing, untested or explicitly excluded item. Trace proposed behavior back to its authority. Keep inferences, pending permissions and superseded decisions separate. The `requirements` list only covers declared rules. Empty lists and `no_known_gap` cannot establish completeness.
- **Reconcile changes.** For each relevant `source_gaps` entry, compare its baseline with the current source. Follow the affected node, flow step, control, test and handoff text. Reuse IDs when wording or order changes without changing meaning. File changes flag possible discrepancies. If the match is uncertain, leave it open. Preserve earlier rounds and links.
- **Verify again.** A `recheck` result has different or unavailable source evidence, including older receipts without source IDs. Review the expected result against the current rule before rerunning the affected checks. A fresh run proves only the observed interaction. Saving a snapshot or confirming an unchanged file never refreshes a receipt.
