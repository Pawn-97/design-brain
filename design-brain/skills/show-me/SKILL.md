---
name: show-me
description: Create a concise visual explanation of a hard-to-understand output.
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

Save it as `show-me-<topic>.html` in the current requirement folder, or in the working directory when there is none, then open it for the user:

```
Bash(open path/to/show-me-<topic>.html)
```
