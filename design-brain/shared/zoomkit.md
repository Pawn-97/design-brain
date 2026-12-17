# ZoomKit

For a new Hi-fi page default to ZoomKit. Preserve the chosen implementation on edits. The designer's current choice, exclusions and reference limits take precedence across Quick, build, revisions, review and handoff. Never silently substitute another system. When a required tool is unavailable, explain the gap, leave the affected build unverified and continue independent work such as testing Lo-fi.

Only for a ZoomKit build, run its `check.mjs` until clean and inspect both themes where applicable. Report pass only on actual clean output for that page. For other systems report ZoomKit as inapplicable and run their own applicable checks. Always verify behavior.

[Prism content review](../skills/prism-content-design/SKILL.md) ships with Design Brain and works independently of the builder. Respect content review exclusions and report skipped checks separately. A clean build does not establish that the copy passed review.

ZoomKit ships as its own plugin, `zoomkit`, maintained by the design system team and kept current by them; Design Brain does not bundle it. Its skill is `zoomkit:prototype` in Claude and `prototype` from the `zoomkit` plugin in Codex.

## Check that it is installed

Before the step that needs it, look for the ZoomKit `prototype` skill in this session's skill list. If it is missing, tell the designer that this step needs the ZoomKit plugin, give them the install steps below, and say they must start a new session after installing. Until then, offer to stop at the low-fidelity prototype.

## Install

Claude:

```
/plugin marketplace add https://zoomkit-prototypes.fx.zoomdev.us/marketplace.json
/plugin install zoomkit@zoomkit-plugins
```

Codex: add the ZoomKit marketplace (`git@git.zoom.us:internal/design/zoomkit-prototypes.git`, needs Zoom GitLab access), then install the `zoomkit` plugin from it.

The skill checks for its own updates each time it runs. If it says it updated itself, the designer starts a new session before building.

For ZoomKit design principles and page-wide rules, see `skills/prototype/reference/guidelines.md` in the installed ZoomKit plugin.
