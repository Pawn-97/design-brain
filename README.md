# Zoom Design Brain

An AI design partner for Zoom product designers, packaged as a plugin for Claude and Codex.

- **Design Brain** takes a requirement from a raw request to a clickable prototype: it clarifies the problem, checks product facts in the Zoom Technical Library and past internal discussions, builds a low-fidelity prototype, then a high-fidelity one with ZoomKit.
- **Chief of Staff** keeps a daily dashboard of your work: today's priorities and meetings, open items, a requirement board, and history. It is fed by the morning brief, meeting prep, meeting follow-up, and reply drafts, using your Zoom meetings, chats, docs, and roadmap.

Your own data stays in a workspace folder on your computer. Plugin updates never touch it.

## Before you start

- Claude (desktop app Code tab or Claude Code in a terminal), or Codex.
- Python 3.9 or later (`python3 --version`; macOS usually has it).
- Access to `git.zoom.us` over SSH: running `ssh -T git@git.zoom.us` should greet you by your GitLab username. If it doesn't, add your SSH key in GitLab (avatar → Edit profile → SSH Keys) first. The install uses SSH because an HTTPS address asks for a password the install command can't prompt for.
- Recommended:
  - **ZoomKit plugin**, for high-fidelity prototypes and content review. Without it, design stops at low fidelity.
  - **Zoom connector** in your AI tool's settings (Claude: Settings → Connectors), for the morning brief, meeting prep and follow-up, reply drafts, and internal discussion search.
  - **Figma** sign-in, asked the first time you share a Figma link.

## Install in Claude

Run these in a terminal, one at a time:

```sh
claude plugin marketplace add git@git.zoom.us:rickon.kong/zoom-design-brain.git
claude plugin install design-brain@zoom-design-brain
```

Or type the same commands in a Claude Code session with a slash: `/plugin marketplace add …` and `/plugin install …`.

Install ZoomKit as well:

```sh
claude plugin marketplace add https://zoomkit-prototypes.fx.zoomdev.us/marketplace.json
claude plugin install zoomkit@zoomkit-plugins
```

Then start a **new session**. Sessions that were already open don't load the plugin.

## First use

1. Create an empty folder, for example `~/Desktop/design-workspace`, and start a new session in it.
2. Say anything, or type `/design-brain:setup`. Claude asks whether to set the folder up as your workspace. Nothing is created until you agree.
3. Answer three questions: your name and language, the products and platforms you design for, and whether to start designing now or look at your dashboard first.

After that:

- **To design**, describe a requirement, e.g. "Design a way for Phone admins to bulk-edit call queues."
- **For your dashboard**, say "morning brief" each workday morning. The first time, it asks where your roadmap is and which chats to watch.
- **Other commands**: `/design-brain:prep` (meeting prep), `/design-brain:followup` (after a meeting), `/design-brain:reply` (reply drafts; nothing is ever sent for you).

Use the same folder every day; it is where your requirements, notes, and dashboard live.

## Update

When a new version is out, open Claude's plugin page, select **Design brain**, and click **Update**. Or run:

```sh
claude plugin update design-brain@zoom-design-brain
```

Start a new session afterwards. Your workspace folder is not changed by updates.

## Codex

Clone this repository and build the Codex package from its root:

```sh
git clone git@git.zoom.us:rickon.kong/zoom-design-brain.git
cd zoom-design-brain
python3 design-brain/scripts/build-codex.py --install
```

Open a fresh Codex session, open an empty folder, and say "Set up this Design Brain workspace." Codex doesn't start setup from a greeting alone.

To update, run `git pull` in the cloned folder, run the build command again, and start a fresh session. In Codex, open the dashboard in your browser at `http://localhost:8765` and say "morning brief" to run it; there is no scheduled run. Install ZoomKit for Codex from `git@git.zoom.us:internal/design/zoomkit-prototypes.git`.

## Uninstall

```sh
claude plugin uninstall design-brain@zoom-design-brain
```

Your workspace folder stays where it is; delete it yourself if you no longer need it.

## Feedback

Questions, problems, and ideas: contact Rickon Kong. When something goes wrong, say what you asked, what happened, and which AI tool you used.

## For maintainers

Plugin source is in `design-brain/`; see [design-brain/README.md](design-brain/README.md) for its layout and the Codex build. To publish a version, raise `version` in `design-brain/.claude-plugin/plugin.json` and push. Claude only offers an update when the version changes.
