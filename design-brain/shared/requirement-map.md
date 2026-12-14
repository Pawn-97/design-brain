# Author a requirement map

A colleague who missed the discussions should be able to explain who needs what, why it matters and which decisions remain open. Design Brain chooses the content, relationships, layout, number of views and reading order for this requirement. The renderer supplies styling, navigation and previews.

## Check the source

From the workspace root use Node.js 18+ and the existing requirement folder. Substitute the real paths in these commands.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --discovery "<requirement>/discovery.md" --check
```

The check reports the document language, recognized tasks and map status. For `missing`, `legacy` or `changed`, build from the latest Discovery. For `current`, reuse the map if it still explains the requirement correctly, unless the designer requested a redraw. A matching source alone does not prove the drawing is good. Preserve useful structure and terminology across updates. Reconsider affected relationships, outcomes, comparisons, scope and links when a job changes. Never copy stale facts from an old page.

If Node is missing or too old, report that the interactive map needs Node.js 18+ and return to the caller. Do not install dependencies, modify the old map or block Discovery.

## Find the story

Read the current `discovery.md` and the **Conversation and documents** setting in `personal/profile.md`. Use that language for everything you write, including tabs, scope, notes, links and task previews. Preserve product terms, actual UI strings and verbatim questions. The prototype language applies only to interface copy. Check reused job text too.

1. Start from the Summary and Problem. Identify the actor, trigger, desired outcome and hardest thing to understand. Use a short summary and lead with the view that explains it best.
2. Compare *Today* and any current baseline with the intended outcome for the same actor and task. When evidence supports a change, make the contrast visible without clicking. Show where today's workaround breaks and what the person should be able to do afterwards. Use paired cards for independent changes, or show the old and new paths when the sequence matters. Label targets as intended. If today is unknown, say so where it matters. Never manufacture a baseline for a new capability.
3. Trace each Must job to a visible result. Put the protection implied by its Threat at the point of risk, such as showing the comparison period before trusting a trend. Keep important conditions visible even when details are collapsed. Distinguish Should work, exclusions and adjacent products. Use `scope` for boundaries that need no diagram.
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
- Link nodes to the relevant tasks through `jobs`. Keep J-IDs in references and source attribution only. Each Must job needs a reachable card. Attach only directly related jobs to shared steps. Give non-task nodes a meaningful explanation and a `source` section. Use `links` to jump to related decisions or paths. For branching mobile flows, name `routes` after real scenarios and follow actual edges.
- Normally omit top-level `jobs` and let `--discovery` reuse the job text. Compare the previews with the document. If extraction is incomplete, unsafe, too verbose or in another language, supply the **complete** job list once with concise faithful text, including Should jobs. Keep concerns and observable success criteria. Never paste the full document, discussions, personal information or secrets into the drawing.
- Trace every claim to Discovery. Retain Technical Library attribution for product facts or mark them unconfirmed. Use `pending` for unconfirmed behavior, `assumption` for stated assumptions and `confirmed` only for settled facts. Describe requirements as goals. Never turn a proposal into a decision or invent screens, interface copy, people, metrics or dates.

Render to a unique temporary HTML file outside the requirement folder. Check diagnostics, correct the drawing data and repeat as needed. Keep the same preview for review and publication.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --input "<temporary-json>" \
  --discovery "<requirement>/discovery.md" --output "<temporary-preview.html>"
```

## Check before sharing

- **Retell.** Review each view at 1440 × 900 with details closed where possible. When independent review is authorized and available, give a fresh reviewer only the screenshots for this check. From the visible story alone, retell the user, problem, change, settled scope, open decisions and exclusions. Compare with the Summary, Must jobs and Threats, Decide first and Out of scope. Check that an unsupported alternative cannot be mistaken for the main path. Fix omissions on the map. Flag gaps in Discovery for the caller.
- **Interaction.** In the host browser, check buttons, arrow keys and direct hashes. Select a single-task node and a shared node when present, open the task preview and return to the map. Follow decision links, branches and scope links. Check wording, language and source accuracy across views and previews.
- **Readability.** Check desktop and 375 px mobile. Verify that labels and relationships are legible at the initial zoom, paths work on mobile, nothing clips or overflows the page, and there are no console errors or network dependencies. State any checks that could not be run.

## Publish the reviewed map

After correcting any known errors, run the following with the same inputs. If browser checks are unavailable, perform the content and reference checks and disclose the unverified interactions.

```sh
node "<plugin>/scripts/requirement-map.mjs" --root . --input "<temporary-json>" \
  --discovery "<requirement>/discovery.md" --publish "<temporary-preview.html>"
```

This replaces only the sibling `requirement-map.html` after the renderer reproduces the reviewed preview. If inputs changed, re-read them, reconcile the drawing and repeat preview and review before retrying. On unresolved failure return the error to the caller. Clean up your temporary JSON and HTML on success or failure. Never add drawing data or temporary previews to design assets or history.
