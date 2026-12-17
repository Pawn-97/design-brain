# Design Brain marketplace

A small HTTP service that serves the Design Brain plugin to Claude and Codex the same way ZoomKit does:

- `GET /marketplace.json`: the Claude marketplace, pointing at the current archive with its version and sha256
- `GET /design-brain-<version>.zip`: the plugin archive; its root is the plugin root (`.claude-plugin/plugin.json`)
- `GET /zoom-design-brain.git/...`: the Codex marketplace, a read-only git repository served over git's static ("dumb") HTTP protocol. It holds one commit with the Codex build (`design-brain/scripts/build-codex.py`) under the marketplace name `zoom-design-brain`. Each release replaces it with a new one-commit snapshot; `codex plugin marketplace upgrade` handles that.

The service is `functions/zoom-design-brain/index.ts`. It uses no platform APIs, so the same file runs in both places below.

## Where it runs

**App Creator, dg01 (current).** App `Zoom Design Brain`, slug `zoom-design-brain`, address `https://zoom-design-brain.fx.dg-0a.agentbox.zoomagents.ai`.

- App ID `0820058e-1de9-4e23-a2f4-b41d4dab2f1a`, session ID `2d6d2112-5fc0-41e6-84b8-db457c1c678b`.
- Visibility is `PUBLIC`: Claude and Codex download without signing in. Keep it that way, or installs break.
- `appcreator/` holds the App Creator project files (`package.json`, lockfile, `serverless.toml`, and the build check `scripts/check-release.mjs`, which fails the build if the archive's sha256 doesn't match `release.ts`).

**AgentBox (old, being retired).** Team `rickon-kong`, function `zoom-design-brain`, address `https://zoom-design-brain.fx.zoomdev.us`, config `agentbox.ts`. Colleagues who installed before December 2026 still use it. Keep deploying there too until it is shut down, so they keep getting updates; the README tells them how to switch.

## Publish a version

1. Commit the new `design-brain/` (with a raised `version` in `design-brain/.claude-plugin/plugin.json`) in this repository.
2. `python3 hosting/build-release.py` packages the committed folder (the Claude archive and the Codex git repository; it runs the plugin self-test) into `functions/zoom-design-brain/release.ts` (generated, not committed).
3. App Creator. Sign in once a day with `app-creator auth login --env dg01` (opens a browser). Then, with `S` the session ID and `A` the App ID above:
   1. `python3 hosting/build-appcreator-zip.py` writes `hosting/.appcreator-out/workspace.zip` (not committed) after a clean `npm ci` and `npm run build`.
   2. Get the current source revision: `app-creator session code revisions $S --env dg01 --format json` → `headSha`.
   3. Dry run, then import, each with a new UUID: `app-creator session workspace import $S --file hosting/.appcreator-out/workspace.zip --expected-revision <headSha> --client-request-id <uuid> [--dry-run] --env dg01 --format json`. The import must end `COMPLETED/PUSHED` with `pushed: true`; note its `commitId`.
   4. `app-creator session preview ensure $S --env dg01 --format json` and check the preview (it needs sign-in; `app-creator app token issue` gives a token).
   5. Publish: `app-creator app release list $A --env dg01 --format json` for the current release ID, then `app-creator app release create $A --expected-source-revision <commitId> --expected-release-id <current release ID> --idempotency-key zdb-release-<version>-<short commit> --yes --env dg01 --format json`. Query the release list before retrying an unclear result.
4. AgentBox, while it is still up: from `hosting/`, `abx login --team rickon-kong` if the session expired, then `abx func deploy zoom-design-brain`.
5. Check `https://<address>/marketplace.json` shows the new version on both addresses, then install or update in Claude. For Codex, `git clone https://<address>/zoom-design-brain.git` should show the new version in its commit message.

Claude only accepts archive URLs on https, so a full Claude install can only be tested against a published address. Test with a throwaway `CLAUDE_CONFIG_DIR` (Claude) or `CODEX_HOME` (Codex) so your own installation is untouched.
