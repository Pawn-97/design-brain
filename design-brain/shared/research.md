# research.md: what Discovery and tracking ran

`research.md` in a requirement folder records **how** research ran, not what it found: which lines ran or why not, how many results each source gave, how many came from the requirement's scope, what it cost in tokens, what is excluded from the scope, and how far the Zoom search has reached. Findings go into `discovery.md`.

Write it only through `workbench.py`; never edit it by hand:

    python3 "<plugin>/scripts/workbench.py" research-log --root . --requirement <ID> <<'JSON'
    {"checked_through": "2026-12-07 10:00",
     "status": [{"line": "B · Zoom assets", "source": "Chat", "status": "OK", "results": 14, "in_scope": 9, "tokens": 42000, "note": ""}]}
    JSON

Continuous tracking also passes `"tracking": ["- 2026-12-07 · Chat · <who said what> · [source](https://…)"]`; the lines go under `## Tracking log`, below a `### <date>` heading per run. Every key is optional. `scope remove` and `scope miss` add Excluded lines themselves.

## Layout

```markdown
# Research: <requirement title>

> Written by design-brain through workbench.py. Format: <plugin>/shared/research.md.

- Checked through: 2026-12-07 10:00

## Execution status

| Date | Line | Source | Status | Results | In scope | Tokens | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-07 | A · Technical Library | 3 questions | OK | 4 | — | 52000 | |
| 2026-12-07 | B · Zoom assets | Chat | OK | 14 | 9 | 42000 | |
| 2026-12-07 | B · Zoom assets | My Notes | No results | 0 | 0 | — | |
| 2026-12-07 | C · Online data | — | Not triggered | — | — | — | no [data] questions |

## Excluded

- Channel: phone-ux · removed by the designer (conversation) · 2026-12-07
- Meeting: Phone weekly · no hits ×2 · 2026-12-09
```

## Rules

- **Lines:** `A · Technical Library`, `B · Zoom assets`, `C · Online data` (`<plugin>/shared/online-data.md`; Source is `D1`–`D3` for one row per `[data]` question, or `—`), `Tracking` (continuous tracking in the morning brief or `/track`; sources as line B).
- **Sources** for line B: `Meeting`, `Chat`, `My Notes`, `Doc`. Chat is not split into direct messages and channels. Take the type from the tool and datasource that returned the result, never from the summary text. Line A uses the number of questions.
- **Status:** `OK`, `No results`, `Failed`, `Incomplete` (more results than were read), `Not used`, `Off` (the capability is off), `Not triggered` (allowed but its condition did not hold, such as no `[data]` question), `Not connected`, `Not installed`, `Needs sign-in`, `No permission`. Every line that did not run still gets one row saying why. Never skip a failure silently.
- **Results / In scope:** whole numbers; In scope counts results that came from a confirmed or proposed scope entry rather than from a keyword search. `—` when not applicable.
- **Tokens:** the subagent's reported token use for that line, when the host reports it. When you can only estimate, pass `"estimated": true`; the file shows `~` in front. Leave it out when unknown.
- **Rows are appended, never edited.** The latest row per line and source is the current result.
- **Checked through:** the end of the last Zoom window read (Discovery line B or tracking). The next search starts here. Older requirements may still have `Internal discussion checked through: YYYY-MM-DD` in `discovery.md`; use it when this file has no date.
- **Excluded:** entries the designer removed from the scope, and proposed entries that had no hits twice. Never propose them again.
- Field names and fixed values stay in English; the text of notes follows the language in `personal/profile.md`.
