# ZoomKit

High-fidelity prototypes and content review use the ZoomKit design system. ZoomKit ships as its own plugin, `zoomkit`, maintained by the design system team and kept current by them; Design Brain does not bundle it. Its skill is `zoomkit:prototype` in Claude and `prototype` from the `zoomkit` plugin in Codex.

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

## Files Design Brain reads

All inside the installed plugin's `skills/prototype/` folder (the folder that contains its `SKILL.md`):

- `reference/content.md`: Zoom content guidelines (voice, sentence case, numbers and dates, punctuation, terminology). Each rule has an ID such as `$rule:sentence-case` and a level: must, must-not, should, or should-not.
- `reference/guidelines.md`: design principles and page-wide rules.
