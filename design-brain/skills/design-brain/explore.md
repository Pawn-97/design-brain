# Design explorations

Use for informal design trials and for finding, continuing or linking an exploration. Read available references without changing them. For external research follow [source access](SKILL.md#source-access) and [Research by question](../../shared/research.md) without creating requirement records. Keep unverified assumptions provisional. Follow [Compare three options first](SKILL.md#compare-three-options-first) and [Lo-fi visuals](design.md#lo-fi-visuals). Keep the product shell, realistic terminology and the designer's language preferences.

Use [the current decision and evidence](SKILL.md#decide-how-to-resolve-uncertainty). Show the reversible trial first when it answers a layout question. Apply the same First-principles UX blocking checks before showing work. Preserve open questions when switching back to research or formal design.

## Find or continue

Run `python3 "<plugin>/scripts/draft.py" list --root .` for the gallery, optionally with `--query "<words>"`. Use `--requirement <ID>` to list that requirement's snapshots, including ones whose original is gone. Match titles, slugs, linked IDs and dates in the designer's timezone. For a visual clue or an ambiguous reference, inspect likely pages, show the candidates and ask only if needed. Open the matching HTML through the host's local preview. A lookup ends here.

To continue, start from the requested page, preserve the original and save the result with a fresh slug. Keep alternatives separate. Never create a requirement just to try a design.

## Save

- **Entry or structure** — show page relationships and entry points. Label static regions and boundaries. Do not simulate unrelated tasks.
- **One interaction** — make the promised path clickable. Demonstrate its outcome, important failure and recovery. Test keyboard access and the path in a browser. Mark anything untested.
- **Review or Hi-fi** — return to normal routing and formal checks. A draft cannot count as an approved prototype.

Write one self-contained HTML page per alternative. Include a short, distinctive `<title>`, a visible initial layout without JavaScript for the thumbnail, and inline assets. Show the scope on the page. Pipe each to `python3 "<plugin>/scripts/draft.py" save --root . --name <slug>` with a unique lowercase slug. Open the returned local file under `.design-brain/drafts/` and report the path and limits. No requirement, decision, map, formal version or morning-brief task is created.

## Only on explicit request

Run `python3 "<plugin>/scripts/draft.py" <action> --root . --name <slug>` with the chosen alternative:

- `keep --requirement <ID>` links an independent copy under Design explorations. Never overwrite a different snapshot.
- `create --title "<name>" --product "<product>" [--quarter YYYY-QN]` creates a requirement with that reference. Follow the usual product and quarter rules.
- `rename --title "<title>"` changes the gallery title. `unlink --requirement <ID>` removes that snapshot only. `delete` removes the original only. Resolve ambiguous targets before acting.

Refresh once after changes with `python3 "<plugin>/scripts/build-dashboard.py" --root .`. Point to Dashboard → Explorations. A linked `exploration-<slug>.html` is a reference only. If asked to proceed with formal design, use it in the normal workflow with the same formal checks and review gates. Carry only the designer's confirmed choices and their relevant evidence into the flow. Identify provisional details explicitly. For a mix, save the approved combination as its own standalone trial and link only that copy. Do not copy the gallery or a multi-option page into the requirement.
