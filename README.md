# Zoom Design Brain

An AI design partner for Zoom product designers, packaged as a plugin for Claude and Codex.

- **Design Brain** takes a requirement from a raw request to a clickable prototype: it clarifies the problem, checks product facts in the Zoom Technical Library and past internal discussions, builds a low-fidelity prototype, then a high-fidelity one with ZoomKit.
- **Chief of Staff** keeps a daily dashboard of your work: today's priorities and meetings, open items, a requirement board, and history. It is fed by the morning brief, meeting prep, meeting follow-up, and reply drafts, using your Zoom meetings, chats, docs, and roadmap.

Your own data stays in a workspace folder on your computer. Plugin updates never touch it.

## Before you start

- Claude (desktop app Code tab or Claude Code in a terminal), or Codex.
- Python 3.9 or later (`python3 --version`; macOS usually has it).
- Connected to the VPN or the Zoom network.
- Recommended:
  - **ZoomKit plugin**, for high-fidelity prototypes and content review. Without it, design stops at low fidelity.
  - **Zoom connector** in your AI tool's settings (Claude: Settings → Connectors), for the morning brief, meeting prep and follow-up, reply drafts, and internal discussion search.
  - **Figma** sign-in, asked the first time you share a Figma link.
  - **git**, for version history of your designs (on a Mac without it, run `xcode-select --install` once). Without it, everything else still works.

## Install in Claude

From within a Claude session, type each line and press Enter:

1. `/plugin marketplace add https://zoom-design-brain.fx.dg-0a.agentbox.zoomagents.ai/marketplace.json`
2. `/plugin install design-brain@zoom-design-brain`
3. If asked, choose "Install for you (user scope)".

Install ZoomKit the same way:

1. `/plugin marketplace add https://zoomkit-prototypes.fx.zoomdev.us/marketplace.json`
2. `/plugin install zoomkit@zoomkit-plugins`

In a terminal, the same commands work without the slash: `claude plugin marketplace add …`, `claude plugin install …`. They are the same on macOS and Windows.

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

Claude doesn't check this marketplace for new versions by itself, even after a restart, so the **Update** button stays hidden until you refresh it. When a new version is out:

1. In a Claude session, type `/plugin marketplace update zoom-design-brain` to fetch the latest version list.
2. Open Claude's plugin page, select **Design brain**, and click **Update**. Or type `/plugin update design-brain@zoom-design-brain`.

To skip step 1 in the future, turn on auto-update for the `zoom-design-brain` marketplace in the plugin manager (`/plugin` → Marketplaces). Claude then refreshes it each time it starts.

Start a new session afterwards. Your workspace folder is not changed by updates.

## Codex

Open Terminal on macOS, or PowerShell or Windows Terminal on Windows. Codex needs Git (`git --version`).

```sh
codex plugin marketplace add https://zoom-design-brain.fx.dg-0a.agentbox.zoomagents.ai/zoom-design-brain.git
codex plugin add design-brain@zoom-design-brain
```

Open a fresh Codex session, open an empty folder, and say "Set up this Design Brain workspace." Codex doesn't start setup from a greeting alone.

Codex doesn't update the plugin automatically. To get the latest version, run `codex plugin marketplace upgrade zoom-design-brain` and start a fresh session. In Codex, open the dashboard in your browser at `http://localhost:8765` and say "morning brief" to run it; there is no scheduled run.

Install ZoomKit for Codex the same way:

```sh
codex plugin marketplace add https://zoomkit-prototypes.fx.zoomdev.us/zoomkit-plugins.git
codex plugin add zoomkit@zoomkit-plugins
```

## Switch from the old address

Until December 2026 the plugin was installed from `https://zoom-design-brain.fx.zoomdev.us`. That address keeps working for now, but new versions are published at the address above. If you installed from the old one, switch once (your workspace folder is not changed):

- Claude: `/plugin marketplace remove zoom-design-brain`, then the two install lines under [Install in Claude](#install-in-claude), then start a new session.
- Codex: `codex plugin marketplace remove zoom-design-brain`, then the two commands under [Codex](#codex), then start a fresh session.

To check which address you have, run `claude plugin marketplace list` (or `codex plugin marketplace list`).

## Uninstall

```sh
claude plugin uninstall design-brain@zoom-design-brain
```

Your workspace folder stays where it is; delete it yourself if you no longer need it.

## Feedback

Questions, problems, and ideas: contact Rickon Kong. When something goes wrong, say what you asked, what happened, and which AI tool you used.

## For maintainers

Plugin source is in `design-brain/`; run `python3 design-brain/scripts/check.py` to lint it, run the self-tests, and verify the Codex build. The marketplace is an App Creator App on dg01 (code in `hosting/`); see [hosting/README.md](hosting/README.md) to publish a version. Claude only offers an update when the version changes, and only after the user refreshes the marketplace (see Update).
