# Prototype Review Studio & Wireframe Decision Bar

The review controls are plugin code, not something you write. You write the product page plus one `db-meta` block, then inject the runtime:

```bash
python3 "<plugin>/scripts/studio.py" inject "<folder>/prototype-lofi/index.html"
```

The same command works for `prototype-hifi/index.html` and `wireframes.html`. It validates `db-meta` (fix every reported problem and re-run), then inlines the runtime between `<!-- db-studio:start -->` and `<!-- db-studio:end -->` before `</body>`. Re-running replaces that block, so run it again after every edit to the page or its `db-meta` (including Apply Delta). Never edit inside the markers. `studio.py strip <html>` removes the block; `studio.py validate <html>` only checks `db-meta`.

The runtime gives the designer: scenario switcher and current step, state presets, JTBD self-check drawer, Pin comments with feedback export (`Export feedback JSON`, `Copy for AI`), a `+35% text` expansion toggle for translated-copy stress tests, a `Self-check` layout audit, and `Hide (H)`. On wireframes it adds a choose / mix-and-match / notes footer under each candidate and a sticky **Copy decision** bar. It renders in its own shadow DOM with `data-proto-controls` and `zk-allow-custom`, so it does not restyle the page and ZoomKit's `check.mjs` ignores it.

## 1. Prototypes (`prototype-lofi/index.html`, `prototype-hifi/index.html`)

Page contract:

- Put the whole product UI inside `<main id="product-canvas">…</main>`.
- Give key controls a stable `data-db-id` (letters, digits, `-`), for example `data-db-id="save-rules"`. Pins anchor to it; controls without one get an automatic ID from their text, which breaks when the copy changes.
- React to the selected scenario and state; the runtime holds no product logic. It sets `data-db-scenario` and `data-db-state` (the state ID without `state:`) on `#product-canvas` and `<html>`, and fires `db:change` on `window` (`event.detail = {scenario, state}`) once at load and on every switch. Drive state views with CSS such as `[data-db-state="empty"] .rule-list { display: none; }`, or re-render in a `db:change` listener.
- Render the first scenario's default view without the runtime too: a shared build made with `bundle-html.py --strip-controls` removes it and only applies the first scenario and state.
- Optional calls, always guarded: `window.DesignBrainStudio?.setStep("Step 2 · Confirm scope")` when the flow moves on; `setScenario(id)` / `setState(id)` to follow in-page navigation.
- Self-check: with the browser window 1280px wide, run `await window.DesignBrainStudio.audit()` in the page (or click `Self-check`). It switches through every scenario × state, with normal and `+35%` text, and returns `{ok, errors, warnings, notes, findings, report}`. Errors: the page scrolls sideways (`page-overflow`), an element runs outside the window (`offscreen`), content is cut off without an ellipsis (`clipped`), text spills out of a control (`spill`), a view shows nothing (`empty`), or a script error fires on a switch (`script-error`). Warning: a state looks exactly like the scenario's default state (`same-as-default`, often a state that was never built). `notes` flags a window that is not 1280px wide and script errors from before the check. Problems already present with normal text are not repeated for `+35%`. It does not click product controls; dead buttons are still found by clicking through the flow. For views that render after a delay, pass `{settleMs: 100}`.
- The runtime adds a 44px top bar and pads `<body>` by that height (exposed as `--db-studio-top`), keeping the padding inside a body fixed to the window height. Size full-height layouts with `calc(100vh - var(--db-studio-top, 0px))` instead of `100vh`.
- On a ZoomKit page the canvas is the template's frame (`<main class="stage">` in `blank`, `.app` in the shells, turned into a `<main>`); see the high-fidelity step in `design.md`.

`db-meta` (place it anywhere outside the markers):

```html
<script type="application/json" id="db-meta">
{
  "version": 1,
  "jobs": [
    {"id": "J1", "priority": "Must", "story": "As an admin, when I'm away, I want auto replies so senders know.",
     "criteria": ["Creates a rule in two clicks", "Sees which rule is active"],
     "threat": "A rule fires for internal colleagues by mistake"}
  ],
  "states": ["state:normal", "state:empty", "state:error"],
  "scenarios": [
    {"id": "main", "label": "Normal flow", "step": "Step 1 · Pick rules"},
    {"id": "first-run", "label": "First run", "state": "state:empty"},
    {"id": "J1.threat", "label": "Threat: internal sender", "step": "Step 2 · Confirm scope"}
  ]
}
</script>
```

- `jobs`: every Must and Should job from `ux-flow.md` with the same IDs (`J1`, `J2`); `priority` is `Must`, `Should`, or `Delight`; `criteria` are the success criteria; `threat` is optional.
- `states`: the presets that apply, from `state:normal`, `state:empty`, `state:error`, `state:no-permission`, `state:dense`, `state:loading`. The first is the default.
- `scenarios`: every scenario in `ux-flow.md`. `id` is lowercase-kebab (`main`, `bulk-edit`) or `J<n>.threat` for a Job's Threat scenario; `state` (optional) is the preset it opens in, otherwise the first state; `step` (optional) is the step label shown in the bar.
- Use the same job, Threat, and state IDs in `ux-flow.md`, whatever language its text is in.

Pins export rows for `workbench.py feedback --import` with `source_type: "Prototype pin"` and a source such as `prototype-lofi/index.html#pin-3:at.save-rules:x42.5:y18.2:s.empty` (pin number, anchor, position within the anchor, state). Pins are saved in the browser when the page is opened directly; inside the dashboard they last until reload, so tell the designer to export before closing.

## 2. Wireframes (`wireframes.html`)

- Mark each candidate frame with `data-db-option="A"`, `"B"`, `"C"`; the footer is appended inside it.
- `db-meta`: `{"version": 1, "options": [{"id": "A", "label": "Option A · Inline", "parts": ["Entry point", "Core step", "Result"]}, …]}` with 2–4 options. `parts` are the pieces the designer may mix into the chosen option.
- **Copy decision** produces plain text such as `Selected: Option B + Mix (Option A: Entry point)` plus notes, for the designer to paste back into the conversation.
