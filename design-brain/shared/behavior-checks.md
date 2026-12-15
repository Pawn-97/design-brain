# Verify a critical outcome

Choose the smallest observable success criterion from the job and the decision. Use synthetic data. For example, both pages have 800 rows with a filter matching 12. The visible export receipt must show the selected count. Keep stable `data-db-id` attributes on the action and its visible result. Use the same scenario and fixture on both prototypes.

In the requirement folder, keep a small `behavior-checks.json` array only for the behaviors under test. This is test data, never arbitrary JavaScript.

```json
[{"id":"filtered-export","scenario":"export","state":"normal","decision":"D-012",
  "steps":[{"id":"confirm-export","click":true},{"id":"receipt","expect":"12 rows"}]}]
```

Use the real decision ID when it exists. Otherwise omit it. Pick an actual scenario and state (without the `state:` prefix). Steps can fill a field with `"fill":"value"`, click, or expect exact visible text. For a failure path check the error, click retry and check the recovered result. Avoid personal data and raw source content. State what a visible receipt proves. An actual download, backend behavior, native keyboard interactions or flows across browser tabs need separate verification.

Run from the workspace:

    python3 "<plugin>/scripts/proto-verify.py" --input "<folder>/prototype-hifi/index.html" --render --behavior "<folder>/behavior-checks.json" --record-behavior --json

For Lo-fi alone use its index. A Hi-fi run exercises both pages. Omit `--record-behavior` for a read-only check. The saved observations in `behavior-results.json` belong to the current plan and prototype contents. Recheck after edits. Save a formal version as usual and refresh the dashboard. Only report the checked outcomes as verified. Without a run or browser, say unchecked and list the browser walkthrough still needed. Never treat declared scenarios as evidence of an outcome. Preserve old versions and decisions, including superseded reasoning.
