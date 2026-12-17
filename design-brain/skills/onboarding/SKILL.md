---
name: onboarding
description: First-time setup of a designer's workspace - with their agreement, create the folder structure, ask three questions (name and language, products and platform, design now or see the dashboard), check the connectors, then start a requirement or open the dashboard. Use when the session-start note says the folder is not set up and the designer agrees, when personal/profile.md is missing, or when the user asks to set up a workspace, add a product, or redo setup. Not for editing the plugin's own skills or scripts.
---

# Onboarding

Goal: within five minutes of agreeing, the designer is designing their first requirement or looking at their dashboard. They answer three questions, and they never create a folder or file by hand.

Ask only what the first design needs. Other skills ask the rest when they first need it: the morning brief asks for the roadmap, chats, and a schedule; meeting prep and message drafts ask about a person they can't find; recurring meetings and watched requirements accumulate from the morning brief. Don't ask about these here.

If no session-start note appeared, run `python3 "<plugin>/scripts/workspace.py" check --root .` first.

If the designer arrived with a design requirement or another request, remember it and return to it at the end.

## 0. Ask before creating anything

Check the folder: `python3 "<plugin>/scripts/workspace.py" status --root .`

- `workspace` with a profile: setup is done. For "add a product", add its row to Products owned in `personal/profile.md` (step 3); `design-brain` builds its map at first design. For "redo setup", confirm what to redo, then repeat only those steps.
- `not set up` or `skipped`: ask once, in plain words: "Set up this folder (`<path>`) as your design workspace? I'll add folders for your notes, to-dos, and requirements, and a dashboard." If the folder already has unrelated content (a code repository, documents), say so and suggest an empty folder instead.
  - **No:** run `python3 "<plugin>/scripts/workspace.py" skip --root .` so they aren't asked again here, and continue with their original request without the workspace.
  - **Yes:** continue.

## 1. Create the file tree

Run `python3 "<plugin>/scripts/workspace.py" init --root .`. It copies the starter files (never overwriting existing ones), creates `memory/`, `records/`, `outputs/`, `product-packs/`, `workspaces/`, fills `Name` in `personal/profile.md` with the computer account's full name, and writes `.design-brain/workspace.json`. The Claude package adds the dashboard preview entry to `.claude/launch.json`. The Codex package adds workspace guidance in `AGENTS.md`. The command's output includes the detected `name`.

Also read the computer's timezone (`readlink /etc/localtime`, the part after `zoneinfo/`; on Windows `tzutil /g`). Don't ask for it.

Don't create requirement folders under `workspaces/`. They appear when the designer clicks Start on a requirement on the dashboard, or when `design-brain` starts one.

## 2. Ask three questions

One message, in the language they are writing in. Number the questions, give examples, and show what you detected so they can answer in one reply:

1. **Name and language:** "I'll call you <detected name>. Is that right? If the roadmap or chats write your name differently (English name, Chinese name, nickname), tell me those too. Which language should I use with you and in documents?" (Default language: the one they are writing in. Prototype interface copy stays English unless they say otherwise.) Aliases matter because the roadmap only matches the full name or an alias, never a surname or first name alone.
2. **Products and platform:** which Zoom products they design (several allowed, e.g. Meetings, Team Chat, Phone) and for which platforms (Desktop, Web, Mobile).
3. **First step:** "Do you want to start designing a requirement right away, or look at your dashboard first?" Skip this question if they arrived with a requirement.

If they leave something out, use the default (detected name, no aliases, their current language) and say so; ask again only for products, which design needs.

## 3. Write the profile

Write `personal/profile.md` in their chosen language, keeping the field keys exactly as in the template (see `<plugin>/rules/formats.md`):

- Name (their confirmed real name), Aliases (comma-separated, `—` if none), Timezone (IANA, from step 1, e.g. `Asia/Shanghai`). Leave Role and Location as `—`.
- Products owned: one row per product with its `<slug>` and `product-packs/<slug>/index.md`. Derive `<slug>` from the product's Technical Library URL (`<plugin>/shared/technical-library.md`, Product maps): find the URL with `searchDocumentation` or `https://library.zoom.com/llms.txt`. If a product isn't in the Technical Library, write `—` as its slug and tell them design will work without a product map. Don't build maps here.
- Platform, Languages. Keep Design options and Habits as they are.

## 4. Check the connectors

Read `<plugin>/shared/technical-library.md`. In this session:

- **Zoom Technical Library** (`zoom-technical-library`; the plugin bundles it): the slug lookup in step 3 already tested it. If the tools are missing, tell the designer to start a fresh session after installing or enabling the plugin; meanwhile the HTTP method in `technical-library.md` keeps design work going.
- **Zoom** (meetings, chat, docs, calendar: tools such as `search`, `ask`, `get_meeting_assets`): try a small `search` on today's calendar. If unavailable, it needs connecting in their AI tool's settings (in Claude: Settings → Connectors); the morning brief, meeting prep, follow-up, message drafts, and the internal-discussion search during design need it.
- **Figma** (bundled; reads designs from Figma links): try the read-only account identity tool if it is available. If access can't be verified yet or sign-in is required, the first use may ask them to sign in (`<plugin>/shared/figma.md`).
- **ZoomKit** (separate plugin for default high-fidelity builds) — check whether its `prototype` skill is in this session. If missing, see [installation](../../shared/zoomkit.md). Other systems and the bundled [Prism content review](../prism-content-design/SKILL.md) remain available.

Record the results:

    python3 "<plugin>/scripts/workspace.py" connectors --root . --set technical-library=ok --set zoom=unavailable

Use the actual outcomes, with one `--set` per checked connector (`technical-library`, `zoom`, `figma`). A successful read is `ok`. Missing tools, a required sign-in, or otherwise confirmed lack of access is `unavailable`. Leave an unverified connector out.

Tell them in one or two sentences: the timezone you set (they can correct it), and only the connectors that are missing with what that affects. Setup continues either way. Anytime later, if something stops working or a colleague needs to troubleshoot their setup, run `python3 "<plugin>/scripts/workspace.py" doctor --root .` for a one-click environment health check (Python, workspace, records, ZoomKit, connectors, and port 8765).

## 5. Start

- Regenerate the dashboard: `python3 "<plugin>/scripts/build-dashboard.py" --root .`.
- **They want to design, or arrived with a requirement:** ask for the requirement if they haven't given it, then continue with `design-brain`. Mention once that the dashboard is ready whenever they want it.
- **They want the dashboard:** follow the `dashboard` skill's Open it instructions for this host and check the greeting shows their name. Then tell them briefly: to design, state a big requirement, ask for a quick tweak, or paste an existing screenshot or Figma link for a fast gap and edge-case check; saying "morning brief" fills the dashboard from their meetings, chats, and roadmap.
- Tell them they can ask you to remember a preference at any time; you'll update their files.
- If they arrived with another request, continue it now.
