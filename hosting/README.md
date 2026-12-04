# Design Brain marketplace on AgentBox

An AgentBox edge function that serves the Design Brain plugin to Claude and Codex the same way ZoomKit does:

- `GET /marketplace.json`: the Claude marketplace, pointing at the current archive with its version and sha256
- `GET /design-brain-<version>.zip`: the plugin archive; its root is the plugin root (`.claude-plugin/plugin.json`)
- `GET /zoom-design-brain.git/...`: the Codex marketplace, a read-only git repository served over git's static ("dumb") HTTP protocol. It holds one commit with the Codex build (`design-brain/scripts/build-codex.py`) under the marketplace name `zoom-design-brain`. Each release replaces it with a new one-commit snapshot; `codex plugin marketplace upgrade` handles that.

## Publish a version

1. Commit the new `design-brain/` (with a raised `version` in `design-brain/.claude-plugin/plugin.json`) in this repository.
2. `python3 hosting/build-release.py` packages the committed folder (the Claude archive and the Codex git repository; it runs the plugin self-test) into `functions/zoom-design-brain/release.ts` (generated, not committed).
3. From `hosting/`: `abx login --team rickon-kong` if the session expired, then `abx func deploy`.
4. Check `https://<function address>/marketplace.json` shows the new version, then install or update in Claude. For Codex, `git clone https://<function address>/zoom-design-brain.git` should show the new version in its commit message.

Claude only accepts archive URLs on https, so a full Claude install can't be tested against `abx func dev`. Codex can: local dev serves the function under `/zoom-design-brain/`, so use `codex plugin marketplace add http://localhost:<port>/zoom-design-brain/zoom-design-brain.git` with a throwaway `CODEX_HOME`.
