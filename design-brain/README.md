# Design Brain

Design Brain and Chief of Staff in one plugin, for Zoom product designers. One source serves both Claude and Codex: the core (`skills/`, `rules/`, `shared/`, `scripts/`, `templates/`) works in either; each platform adds a thin layer of its own.

- **Design Brain** takes a requirement from a raw request to a clickable prototype (`design-brain`, `grilling`, `principle-grounded-design-review`, `to-questionnaire`, `show-me`). High-fidelity prototypes and content review use the separate ZoomKit plugin (`zoomkit:prototype`); install it alongside Design Brain. See `shared/zoomkit.md`.
- **Chief of Staff** keeps a daily dashboard: Today, My items, a requirement board, and History, fed by Zoom meetings, chats, docs, and the designer's own requirement folders (`morning-brief`, `meeting-prep`, `meeting-followup`, `message-draft`, `dashboard`). In a requirement's details, review feedback includes unresolved Figma comments synced on request.

## Claude

**Install.** Add the team marketplace (on the VPN or Zoom network), then install the plugin:

```
/plugin marketplace add https://zoom-design-brain.fx.zoomdev.us/marketplace.json
/plugin install design-brain@zoom-design-brain
```

The marketplace is an AgentBox edge function in the `zoom-design-brain` repository (`hosting/`). It serves `marketplace.json` and a versioned zip of this folder. To publish, raise `version` in `.claude-plugin/plugin.json`, then follow `hosting/README.md` there; designers click Update on the plugin page and start a new session. Claude only offers an update when the version changes.

To test changes before publishing, add a local checkout folder as a marketplace instead. Claude then reads the plugin straight from that folder: edits take effect in the next session, or after `/reload-plugins`.

**Claude-only layer.** These files are used only by Claude; the core works without them.

| Path | What |
|---|---|
| `.claude-plugin/plugin.json` | Plugin name, version, description |
| `hooks/` | Session-start note: whether the folder is a workspace, where the plugin is, what to do first. Same text as `workspace.py check`; also keeps the dashboard entry in the workspace's `.claude/launch.json` current |
| `commands/` | Slash commands: `/brief`, `/prep`, `/followup`, `/reply`, `/setup` |

**Platform notes.**
- The dashboard opens in the Claude app's built-in browser (the `dashboard` preview). In Claude Code in a terminal, the skill starts the server and you open `http://localhost:8765` in your browser.
- The morning brief can run on workdays as a Claude scheduled task (offered after the first morning brief).
- The Zoom connector (meetings, chat, docs) is connected per account in Claude's settings (Connectors) and is not bundled.

## Codex

**Build and install locally.** Run this from the source repository root. The script builds and self-tests `dist/codex/`, registers the local marketplace, and installs the generated plugin in Codex.

```sh
python3 design-brain/scripts/build-codex.py --install
```

Run without `--install` to build the package and print the install commands. Open a fresh Codex session after installation. Restart the desktop app if it still shows the previous build.

**Smoke test.** Open a fresh folder and say “Set up this Design Brain workspace.” After setup, ask for a small design requirement and take it to low fidelity. Say “Open my Design Brain dashboard” and confirm that the card appears in your browser. Use a test folder for this pass. On a copy of an existing Claude workspace, open the dashboard directly to check that the same requirement data appears.

**Platform notes.**

- The skills check the workspace at first use. A greeting alone does not start onboarding. New workspaces include `AGENTS.md` for Codex and the shared `CLAUDE.md` workspace notes. An existing Claude workspace can be opened directly with the installed skills.
- Open the dashboard in your system browser at `http://localhost:8765`. If that port belongs to another workspace, start the test dashboard with `--port 8790` or another free port. Say “morning brief” to run it on demand.
- The package includes the Zoom Technical Library and Figma MCP server definitions. Technical Library also has an HTTP fallback. Figma requires sign-in for design access. Connect Zoom separately in Codex for internal discussion search and meeting and chat workflows.

**Skill Market release notes.** `dist/codex/plugins/design-brain/` is the plugin root. Use the generated `.codex-plugin/plugin.json` for the name, version, publisher, and listing copy. The skills share scripts, rules, references, and templates. ZoomKit is a separate plugin and is not part of this bundle. Preserve the full directory tree when distributing the plugin. The local Codex marketplace is the verified install route. Confirm with the Zoom AI Skill Market team how it can distribute the full bundle before publishing there.

## How it works

Tools and data are separate. The plugin holds the skills, rules, dashboard scripts, and connector settings; every designer's own data lives in their workspace folder, which plugin updates never touch.

1. Install the plugin and open an empty folder.
2. The session-start note in Claude or the skill's workspace check in Codex notices the folder isn't set up, and the AI asks whether to set it up. Nothing is created before the designer agrees.
3. `onboarding` creates the folder tree and asks three questions: name (detected from the computer account) and language, products and platform, and whether to start designing or open the dashboard. It sets the timezone from the computer and checks the connectors.
4. Everything else is asked when first needed. The first design for a product builds its Technical Library map in `product-packs/`. The first morning brief asks for the roadmap and chats to watch, then offers a workday schedule. Recurring meetings and related requirements accumulate from morning briefs.

## Layout

| Path | What |
|---|---|
| `skills/` | All skills |
| `rules/` | Operating principles, record-keeping rules, file formats (shared by every skill) |
| `scripts/` | Dashboard (board, workbench, server, template), archive, workspace setup, identity |
| `templates/workspace/` | Starter files for a new workspace |
| `shared/` | Technical Library rules, how to search internal Zoom discussions (`zoom-discussions.md`), Figma setup (`figma.md`), the ZoomKit dependency (`zoomkit.md`), and UX methods |
| `.mcp.json` | Zoom Technical Library and Figma connector definitions shared by both packages |

The Claude-only files are listed under Claude above.

Requires Python 3.9+.

## Before releasing

Update the version in `.claude-plugin/plugin.json` in the Design Brain source. Run the release command from the repository root:

```sh
python3 design-brain/scripts/build-codex.py --install
```

The build runs the workspace and dashboard workflow against the generated plugin in a temporary folder and exits with a nonzero status if a check fails. Edit the source for any fixes, rerun the build, and do the Codex smoke test above against the new install. For Claude, `python3 design-brain/scripts/selftest.py` verifies the source plugin, including its session-start hook.
