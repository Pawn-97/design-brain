# Design Brain marketplace on AgentBox

An AgentBox edge function that serves the Design Brain plugin to Claude the same way ZoomKit does:

- `GET /marketplace.json`: the marketplace, pointing at the current archive with its version and sha256
- `GET /design-brain-<version>.zip`: the plugin archive; its root is the plugin root (`.claude-plugin/plugin.json`)

## Publish a version

1. Commit the new `design-brain/` (with a raised `version` in `design-brain/.claude-plugin/plugin.json`) in this repository.
2. `python3 hosting/build-release.py` packages the committed folder into `functions/zoom-design-brain/release.ts` (generated, not committed).
3. From `hosting/`: `abx login --team rickon-kong` if the session expired, then `abx func deploy`.
4. Check `https://<function address>/marketplace.json` shows the new version, then install or update in Claude.

Claude only accepts archive URLs on https, so a full install can't be tested against `abx func dev`; local dev only checks that both addresses respond.
