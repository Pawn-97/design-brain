# Author a requirement map

Help a colleague understand the relationships, constraints and open decisions in Discovery. Choose the content, layout, views and reading order for this question. The renderer supplies styling, navigation and previews.

## Check the source

From the workspace root use Node.js 18+ and the existing requirement folder. Substitute the real paths in these commands.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --discovery "<requirement>/discovery.md" --check
```

Check the whole Discovery and its language even for one edit. An empty task list is valid. Reuse a `current` map if it still explains the requirement and no redraw was requested. For a changed map, compare with the exact edits you made or a matching prior revision from history when available. Never ask the designer for drawing data.

- **Full review** for changed paths, rules, permissions, metric definitions, priority, scope, task meaning or language. Also use it for missing, older or unverifiable maps, unknown changes and uncertain dependencies. Reconcile all views, branches, details, tasks, scope and references. Keep sound layout choices. Continue below with `--input`.
- **Wording only** when you can account for every change and have established that meaning and dependencies are unchanged. Follow [Scoped updates](../scripts/runtime/requirement-map.md#scoped-updates) with `--update` in place of `--input`. The tool checks the complete previous source, reproduces a layout for an unrelated typo or updates matched fields. Verify the affected nodes, sidebars, inbound links and citations against the source. If anything is missed or the tool requires full review, return to the full path. Never edit a source marker by hand.

Both paths require a new preview, the checks below and publication of the reviewed bytes. Report the actual scope and any gaps.

If Node is missing or too old, report that the interactive map needs Node.js 18+ and return to the caller. Do not install dependencies, modify the old map or block Discovery.

## Find the story

Read the current `discovery.md` and the **Conversation and documents** setting in `personal/profile.md`. Use that language for everything you write, including tabs, scope, notes, links and task previews. Preserve product terms, actual UI strings and verbatim questions. The prototype language applies only to interface copy. Check reused job text too.

1. Read the entire document, including tables, footnotes and text alongside older jobs. Lead with the relationship that explains the question best. Data definitions, permission rules, states and decisions can stand on their own. Never request a rewrite, invent tasks or assign priorities to fit the map.
2. Where a baseline is documented, show the relevant difference from the intended outcome without clicking. Never manufacture a baseline.
3. Make key conditions and known risks visible. Trace confirmed requirements even when unranked. Preserve every Must job's outcome and any stated protection at the point of risk. Distinguish Should work, exclusions and adjacent products. Use `scope` for boundaries that need no diagram.
4. For an open decision, show the alternatives, trade-offs and which downstream steps depend on each. Include who decides and when only if known. Mark the unresolved choice **and** its conditional consequences `pending`. Name the condition in plain words and link back to the choice. If a whole grouping is provisional, say so in its caption. A Must job can still have an undecided implementation or release.

## Choose a visual for each question

Use as few views as explain the work. One may be enough. These are cues, with no prescribed sequence or quota.

| What the reader needs to understand | Possible representation |
| --- | --- |
| What gets easier for the same person? | `comparison` pairs the same task across two situations. |
| How do paths split and rejoin? | `workflow` draws shared steps once. Branch at the actual block, show the response and recovery, and rejoin only where outcomes converge. Separate roles when setup and use differ. |
| Which states can change or recur? | `lifecycle` names the triggers for transitions, including failures and retries. |
| Which choice, permission or parent controls the rest? | `tree` groups alternatives or scope under their parent. Use a flow for shared descendants. |
| Where does a result come from? | `dataflow` follows inputs through transformations to what the user sees. |
| Who hands what to whom? | `sequence` follows exchanges between participants. Use `timeline` when the actual timing matters and dates are known. |
| Does the relationship need another spatial arrangement? | `canvas` places cards and arrows explicitly. Check every connection. |

Name each view for its question or takeaway. Avoid grids of job summaries. Every arrow must have a meaning supported by the source. Do not imply that independent tasks happen in sequence. Split a crowded graph at a meaningful decision or role boundary and link the related nodes.

## Write drawing data

Read the language notes, **Input** and **View formats** in `<plugin>/scripts/runtime/requirement-map.md`, then only the example sections for the chosen diagrams. Write a temporary JSON file. Do not generate page code or read the bundled engine.

- Give each view a short, distinct tab name and focus the node that best explains the view. Use short, concrete action or outcome labels. Keep one idea per node. Use `sub` for a short qualifier, `description` for context and `note` for a design consequence or open question. Put essential information in the visible label or caption if the layout hides subtitles.
- Use `source` to locate the supporting passage, row or note. Carry relevant links from the text, footnotes or shared references into the node or task’s `citations`. Explain the reason for a decision when known, or why an open choice matters. Use `sections` for details specific to the node. Link related nodes with `links`. For branching mobile flows, name `routes` after real scenarios and follow actual edges.
- Omit `jobs` for a task-free map. Legacy headings are recognized automatically. Where tasks exist, link relevant nodes, keep IDs in references only and make each Must task reachable. To add tasks or replace unsafe, lengthy or untranslated previews, supply the complete list including recognized IDs and priorities. Preserve known concerns, success criteria and safe source links when replacing a preview. Omit unstated priorities. Never paste the full document, discussions, personal information or secrets into the drawing.
- Trace every claim to Discovery. Retain Technical Library attribution for product facts or mark them unconfirmed. Use `pending` for unconfirmed behavior, `assumption` for stated assumptions and `confirmed` only for settled facts. Describe requirements as goals. Never turn a proposal into a decision or invent screens, interface copy, people, metrics or dates.

Render to a unique temporary HTML file outside the requirement folder. Check diagnostics, correct the drawing data and repeat as needed. Keep the same preview for review and publication.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --input "<temporary-json>" \
  --discovery "<requirement>/discovery.md" --output "<temporary-preview.html>"
```

## Check before sharing

- **Retell.** Review each view at 1440 × 900 with details closed where possible. When independent review is authorized and available, give a fresh reviewer only the screenshots for this check. Explain the main relationship, scope, open decisions and exclusions. Compare against the full source even when no tasks were detected. Keep unsupported alternatives off the main path. Fix omissions on the map. Flag source gaps for the caller.
- **Interaction.** In the host browser, check buttons, arrow keys and direct hashes. Check node details and citation targets against their sources without opening restricted links. When present, open task previews from single and shared nodes and return to the map. Follow decision links, branches and scope links. Check wording and language.
- **Readability.** Check desktop and 375 px mobile. Verify that labels and relationships are legible at the initial zoom, paths work on mobile, nothing clips or overflows the page, and there are no console errors or network dependencies. State any checks that could not be run.

## Publish the reviewed map

After correcting any known errors, run the following with the same inputs. If browser checks are unavailable, perform the content and reference checks and disclose the unverified interactions.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --input "<temporary-json>" \
  --discovery "<requirement>/discovery.md" --publish "<temporary-preview.html>"
```

This replaces only the sibling `requirement-map.html` after the renderer reproduces the reviewed preview. If inputs changed, re-read them, reconcile the drawing and repeat preview and review before retrying. On unresolved failure return the error to the caller. Clean up your temporary JSON and HTML on success or failure. Never add drawing data or temporary previews to design assets or history.
