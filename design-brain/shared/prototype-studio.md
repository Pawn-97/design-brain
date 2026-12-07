# Prototype Review Studio & Wireframe Decision Bar

Reusable, zero-dependency interaction patterns for `wireframes.html`, `prototype-lofi/index.html`, and `prototype-hifi/index.html`. Keep every prototype self-contained (inline HTML/CSS/JS, in-memory state, works via `file://` and local dashboard).

## 1. Prototype Review Studio Bar (`prototype-lofi/index.html` & `prototype-hifi/index.html`)

Place one visually distinct scaffolding bar outside the product UI (fixed top bar or compact header strip, clearly labeled `Prototype controls`, never mistaken for product UI).

- **ZoomKit compatibility (Hi-fi):** wrap the entire studio bar and its drawers/overlays in an outer container with `zk-allow-custom="prototype controls: scaffolding, not product UI"` so ZoomKit's `check.mjs` ignores scaffolding while checking the product surface. Also add `data-proto-controls` on the outer container so `bundle-html.py --strip-controls` can cleanly strip it when preparing a clean presentation build if requested.
- **Keep product UI separate:** render the product interface inside `<main id="product-canvas">…</main>`. Never attach prototype controls inside the product canvas except temporary pin markers while Pin Mode is active.

Include these five compact controls in the studio bar:

1. **Current step & scenario switcher:** shows the active step name and buttons to jump straight to each scenario in `ux-flow.md` (normal flow, empty, error, Threat scenarios).
2. **Data & edge-state presets:** segmented buttons or selector switching the live screen's state instantly without reloading (`Normal`, `Empty`, `Dense (50+)`, `No permission`, `Error` — include only the states relevant to the flow).
3. **JTBD self-check drawer:** toggle button (`JTBD check`) opening a collapsible side/drop drawer listing each Must/Should job, its success criteria, and its Threat with interactive checkboxes so the designer or reviewers can verify coverage live during critique.
4. **Inline Pin Comments + Feedback Export:**
   - Toggle button (`Pin comment`). When active, clicking inside `#product-canvas` places a numbered pin (`#1`, `#2`, …) at the clicked `%x, %y` coordinates and opens a small popover capturing a short comment plus the active scenario/preset label.
   - Clicking a pin highlights it or allows deleting/editing; pins show a count badge on the studio bar (`Pins (2)`).
   - **"Export feedback JSON"** button (inside the Pins drawer) copies (and optionally downloads) a JSON array formatted directly for `workbench.py feedback --import`:
     ```json
     [
       {
         "source_type": "Prototype pin",
         "source": "prototype-lofi/index.html#pin-1",
         "summary": "[Empty state] Add a shortcut to import sample rules."
       }
     ]
     ```
     Use `prototype-hifi/index.html#pin-N` when inside `prototype-hifi/index.html`. Keep each summary under 240 characters and prefix with `[<scenario/state>]` when helpful.
   - Also provide a **"Copy for AI"** button that copies a short prompt + the JSON so the designer can paste it directly into Claude or Codex to import into `review-feedback.md` and run Apply Delta.
5. **Hide controls (`Hide bar` / shortcut `H`):** collapses the studio bar into a small floating corner button (`Show controls`) for distraction-free presenting or taking clean screenshots.

## 2. Wireframe Interactive Decision Bar (`wireframes.html`)

Keep candidate frames static grayscale sketches side by side, and add a lightweight decision bar so the designer can pick an option (or mix parts) with clicks instead of typing everything from scratch:

1. **Per-candidate selection card footer:**
   - Primary radio/toggle: `Choose Option A` / `Choose Option B` / `Choose Option C`.
   - **Mix & match checkboxes** on each candidate's key parts (e.g., `Entry point`, `Core step`, `Result / feedback`) so the designer can select "Option B overall, but take Option A's entry point".
   - Compact per-option text input (`Notes on Option A…`) for quick tweaks or caveats.
2. **Sticky bottom decision bar:**
   - Live one-line summary of what is currently selected (e.g., `Selected: Option B + Mix (Option A: Entry point)`).
   - Optional overall note input (`Anything else to change or combine?`).
   - **"Copy decision"** button: copies a clean, structured plain-text decision summary (selected option, mixed parts, notes) to the clipboard (with `navigator.clipboard.writeText` + textarea fallback) and shows `✓ Copied — paste into Claude or Codex`.
