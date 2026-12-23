---
name: show-me
description: Create a concise visual explanation of a hard-to-understand output, draw or refresh a requirement map (requirement-map.html) from discovery.md, or assemble a presentation-ready critique walkthrough page (walkthrough.html) from a requirement folder.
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

Use when Discovery step 5 chooses a map or when the designer asks to draw, refresh or upgrade the whole requirement. Read the entire `discovery.md` in its existing format and check the document language. Map the relationships it describes, even without JTBD headings, tasks or priorities. If the document is missing, say what is needed and leave existing files untouched. For a map-only request, preserve Discovery, decisions, status and prototypes. Do not restart research or advance to Design.

Follow **[Author a requirement map](../../shared/requirement-map.md)**, to choose a scoped update or full review. Both require source and interaction checks and a matching reviewed preview. The general HTML examples above do not apply. When replacing an existing map in Codex, first run `python3 "<plugin>/scripts/workbench.py" history autosave --root .` unless already saved before this edit. Keep version history optional as in the design-brain skill.

- **Called from Discovery or a revision:** return the outcome to the caller, who handles confirmation and formal history. Do not create an extra milestone.
- **Standalone:** link the published file. For a successful redraw of an already versioned requirement, save one research snapshot using [Versions](../design-brain/SKILL.md#versions) with `--trigger designer --affects requirement-map.html` and a short summary. A map alone never confirms Discovery.
- **On failure:** report the reason, leave the last map in place and warn it may be out of date. You may explain the point with a table or an annotated `show-me-<topic>.html` page instead. Never name it `requirement-map.html` or describe it as an updated map.

After either outcome run `python3 "<plugin>/scripts/build-dashboard.py" --root .` so the Discovery stage shows the current files and any warning. Report dashboard or history issues separately from the map result.

## Critique walkthrough (`walkthrough.html`)

When the designer asks for a **critique walkthrough**, **review deck**, or **walkthrough page** for a requirement, assemble one self-contained HTML presentation saved directly as `walkthrough.html` in that requirement folder (the dashboard automatically lists it under Design assets as **Walkthrough**).

Read the existing files in the requirement folder (`status.md`, `discovery.md`, `wireframes.html`, `ux-flow.md`, `decisions.md`, `review-feedback.md`, and check whether `prototype-lofi/index.html` / `prototype-hifi/index.html` exist). Never invent product facts or decisions that are not in the folder; mark any unconfirmed assumption clearly.

Choose the order, length and interaction for the audience. Make these clear:

- **Problem and scope:** confirmed goals, rules, conditions and known risks from the full source, including unranked requirements. Name the reviewed revision and flag [outdated evidence](../../shared/behavior-checks.md#source-checks).
- **Direction and why:** the chosen design and why it beats the alternatives considered, if there were any.
- **Prototypes to open:** relative links to the existing pages, plus attached Figma and PRD links from `status.md`.
- **Settled decisions:** each with its date, source and status.
- **Decisions needed today:** unresolved feedback, unconfirmed decisions and open choices anywhere in the source, including tables and notes, with what each one affects.

Cite the source of each claim and keep proposals separate from agreed behavior. Everything must work by keyboard.

Write prose in the language set in `personal/profile.md` (keep UI strings in their actual interface language). Open `walkthrough.html` in the host's browser tool to confirm clean layout and zero console errors, then give the designer a clickable link and rebuild the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`).
