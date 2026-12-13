---
name: show-me
description: Create a concise visual explanation of a hard-to-understand output, draw a requirement map (requirement-map.html) from discovery.md, or assemble a presentation-ready critique walkthrough page (walkthrough.html) from a requirement folder.
disable-model-invocation: true
---

Help the designer understand the current topic of conversation. The reader is a UX designer, not an engineer: show flows, states, screens, and trade-offs, not code. Skip the preamble.

## Pick the form

A picture is usually easier to take in than text, and something the designer can click is often easier than a picture. Pick the lightest form that makes the key point clear, moving up only when the lighter one would leave the point hard to see:

1. **Plain text** for a single fact or a short answer.
2. **A diagram or table** for a flow, a set of states, a structure, or a comparison.
3. **One HTML page** when the point is about layout, interaction, or how several states differ on screen.

Write any text in plain, controlled language: short sentences, one idea per sentence, common words, active voice, the same term for the same thing every time. When writing in English, aim for about 80% of ASD-STE100: follow its sentence rules, but keep product and feature names exactly as the product uses them. Place each visual next to the short text it supports, and keep only the steps, states, and parts needed to answer the current question.

## Examples

These are illustrations of each form, not templates. Use whichever fits; most answers need one.

A user flow, including where it can fail:

```mermaid
flowchart LR
    A[Open report] --> B{Has data?}
    B -- Yes --> C[Show chart]
    B -- No --> D[Empty state: explain why + set filter]
    C --> E[Export]
    E -- Fails --> F[Error toast + retry]
```

The states an object moves through:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Scheduled: set time
    Scheduled --> Running: time reached
    Running --> Done
    Running --> Failed
    Failed --> Scheduled: retry
```

The structure of a screen:

```text
Report page
├── Header: title, date range, Export
├── Filter bar: queue, agent, channel
├── Summary cards (4)
└── Detail table
    └── Row → side panel with transcript
```

Two or three options side by side:

| | A: Inline filters | B: Filter panel |
| --- | --- | --- |
| Steps to filter | 1 | 2 |
| Space for many filters | Low | High |
| Fits | Few, frequent filters | Many, occasional filters |

What changes in a flow:

```diff
 Open report
-Pick date range
+Date range defaults to last 7 days
 View chart
+Save as view
```

## HTML pages

When a diagram cannot show the point, write one self-contained HTML file: a screen comparison, an interactive walkthrough with buttons to switch states, an annotated layout, or a short slide sequence. It is disposable, so make it as large or interactive as the point needs. Use real labels and data, match the product's colors, type, and spacing, and support desktop and mobile.

Save it as `show-me-<topic>.html` in the current requirement folder, or in the working directory when there is none, then open it with the current host's browser tool or give the designer a clickable link.

## Requirement map (`requirement-map.html`)

When `discovery.md` is written (Discovery calls this section before Pause 1), or when the designer asks for a **requirement map** or to "draw the whole requirement", turn that requirement's `discovery.md` into one self-contained HTML file saved as `requirement-map.html` in the requirement folder. The dashboard lists it under Design assets as **Requirement map**.

The reader is a colleague who was not in any of the conversations. After paging through the map, they should retell the requirement correctly: what is being built, for whom, why, what is settled, what is still open, and what is out of scope. Pictures carry what prose buries: design requirements drawn as their own boxes get retold; the same requirements inside a job paragraph get dropped.

**Pick the figures.** Draw only what `discovery.md` contains, usually 2–5 figures, in this order:

| Draw | When `discovery.md` has | Shows |
| --- | --- | --- |
| Before / after | Problem, and Today of the Must jobs | Today's steps and where they get stuck, next to the new path; who uses it and who enables it |
| Flow with trust points | Jobs with Threats | One end user's path from asking to getting the result, drawn as steps joined by arrows (see Flow below) |
| Fork | A Decide first section | The question, who decides and when, the options side by side (benefit and cost), and what the choice decides downstream |
| Scope | Must, Should, and Out of scope, or open boundary questions | Must inside Should, Out of scope apart, neighboring Zoom products apart from both, and only the open questions that block design, on the edge |

Skip a figure whose content is not in `discovery.md`. Don't draw screens or states the design has not reached.

**Flow.** Follow the end user of the Must jobs through one attempt, from the trigger to the result they act on; when several Must jobs share that path, draw it once and tag each step with its J-IDs. Join the steps with arrows. Draw each place where the path is blocked or fails as a side branch from the step where it happens, labeled with what the user sees and what they can do next. When `discovery.md` has no interface copy, write the design requirement instead ("says the admin has not enabled the app") and never invent UI text. Admin-only work (setup, monitoring) goes on a branch or in another figure, not in the main path. Put each Threat's design requirement in its own green box beside the step it protects.

**Keep boxes short.** One plain sentence per box, about 20 Chinese characters or 12 English words, plus its J-ID. Details stay in `discovery.md`; a box that needs a second line of explanation is two points or too much.

**Stay faithful.** Every box traces to a section or J-ID in `discovery.md`; add no facts, people, or dates it does not have. Use the same words as `discovery.md` and its *Terms* line. Draw unconfirmed items with a dashed amber border. A step that holds only under one option of an open question (for example, users connect their own account only under option 1) also gets the dashed amber border, plus "depends on figure N". When a whole grouping is still unconfirmed (for example, the Must/Should split awaits the designer), say so in that figure's caption instead of dashing every box. Write prose in the document language set in `personal/profile.md`; keep product terms, UI strings, and quoted user questions exactly as `discovery.md` writes them.

**Lay it out as slides.** One figure per screen, switched with Left/Right keys and a bottom row of named buttons; the URL hash (`#2`) opens a figure directly. Each screen repeats a header with the requirement name and ID, two sentences rebuilt from the Summary (what is being built and for whom; the biggest open question and when it will be decided), and a legend with five kinds: solid = settled or in scope; dashed amber = unconfirmed or depends on an open question; green = design requirement that builds trust; grey = out of scope; dotted blue-grey = existing neighbor (a Zoom product next to this requirement, neither in nor out of scope). Unconfirmed wins over every other style: a neighbor whose role is unconfirmed is dashed amber. Each figure has a short title and a one-sentence caption. Build boxes and arrows with plain HTML and CSS (inline SVG is fine). Load nothing from the network: no Mermaid or other script CDNs, no web fonts.

**Check before showing it:**

- Open it in the host's browser tool: no console errors, every figure reachable by keys and buttons.
- At 1440 px and 375 px wide nothing overflows horizontally and no text is clipped.
- Screenshot each figure at 1440×900 and give only the screenshots to a fresh subagent with no context: "Retell this requirement in at most 400 words: what is being built, for whom, why, what is settled, what is open, and what is out of scope." Compare the retelling with the Summary, the Must jobs' Threats, and Out of scope in `discovery.md`. If it misses or distorts a point, fix the figure that should carry it (usually by giving that point its own box) and check again.

Then give the designer a clickable link and rebuild the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`).

## Critique walkthrough (`walkthrough.html`)

When the designer asks for a **critique walkthrough**, **review deck**, or **walkthrough page** for a requirement, assemble one self-contained HTML presentation saved directly as `walkthrough.html` in that requirement folder (the dashboard automatically lists it under Design assets as **Walkthrough**).

Read the existing files in the requirement folder (`status.md`, `discovery.md`, `wireframes.html`, `ux-flow.md`, `decisions.md`, `review-feedback.md`, and check whether `prototype-lofi/index.html` / `prototype-hifi/index.html` exist). Never invent product facts or decisions that are not in the folder; mark any unconfirmed assumption clearly.

Structure `walkthrough.html` as 5 clean, presentation-ready sections (with Left/Right keyboard navigation, a compact top/side section index, a `Print / PDF` stylesheet, and an optional presenter-notes toggle `P`):

1. **Problem & JTBD:** requirement title, owner/delivery context from `status.md`, Must & Should jobs, success criteria, and Threats (or the concise goal & Current UI baseline from `ux-flow.md` on Quick-track requirements).
2. **Direction & trade-offs:** why the selected direction beats the alternatives considered in `ux-flow.md` / `wireframes.html`, plus a direct relative link to `wireframes.html` when it exists. Omit or collapse if wireframes were skipped.
3. **Interactive flow & prototype launch:** prominent launch buttons opening `./prototype-hifi/index.html` and/or `./prototype-lofi/index.html` (and attached Figma/PRD links from `status.md`), alongside a visual step-by-step summary and edge-state coverage table (empty, error, permission, dense).
4. **Settled decisions (traceability):** table of decisions from `decisions.md` (date, decision, source, status `In design` / `Not in design yet`) so stakeholders see what is already agreed instead of re-litigating it.
5. **Open questions & decisions needed today:** unresolved `New` / `To discuss` feedback from `review-feedback.md`, `Unconfirmed` decisions, and `Open questions` from `ux-flow.md` / `discovery.md`, presented as scannable decision cards with interactive checkboxes for taking live notes during critique.

Write prose in the language set in `personal/profile.md` (keep UI strings in their actual interface language). Open `walkthrough.html` in the host's browser tool to confirm clean layout and zero console errors, then give the designer a clickable link and rebuild the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`).
