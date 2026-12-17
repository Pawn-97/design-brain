# Requirement map template

Build one local HTML file from drawing data. The generator uses Node.js 18+ and the bundled engine. Run from the plugin scripts directory.

```sh
node requirement-map.mjs --root <workspace> --input <drawing.json> --output <preview.html> [--discovery <discovery.md>]
node requirement-map.mjs --root <workspace> --discovery <discovery.md> --check
node requirement-map.mjs --root <workspace> --discovery <discovery.md> --input <drawing.json> --publish <preview.html>
```

The CLI reads the document language from personal/profile.md. Supply all authored labels, summaries and explanations in that language. Keep product labels as written in the source. Controls use English or Simplified Chinese. Other document languages need a locale tag, the matching profile language name in `language` and translated `copy` entries for all keys in `requirementMapChinese` in dashboard-copy.js. The generator does not translate authored content.

## Input

Supply a plain JSON object with a nonempty `title` and a nonempty `views` array.

- The input determines view count, order and labels. Each view has a unique `id`, a `title`, optional `tab`, `caption` and initial node ID `focus`. Use one of the formats below per view.
- Optional map fields include `id`, `phase`, `summary`, and `scope` (a list of groups with a title and items, each a plain string or an internal link).
- `jobs` is optional. Supply the views directly for prose, tables or rules. With `--discovery`, omitted jobs reuse only recognized legacy headings such as `### J10 · Must · Recover an export` and their standard fields. No matches means no tasks. A supplied list replaces extraction and must retain all recognized task IDs and priorities.
- Each task needs a unique `id` and `title`. Use `priority` only for an explicit Must or Should. Omit it or use null otherwise. Optional fields include story, today, threat, success, delight, status and source. For a drawing-only ID, cite the actual source passage.
- For nodes and tasks, `source` is a plain-text locator in Discovery. Add optional `citations` for clickable references, e.g. `[{"label":"Export policy, §2","url":"https://example.org/policy#scope"}]`. Use only safe HTTP(S) links suitable for this audience. Omit credentials and private tokens. Recognized task fields retain inline Markdown web links automatically. Include the relevant citations yourself for replacement tasks, footnotes or shared sources. Keep internal map navigation in `links`.
- A node can include `sections`, an ordered list of plain-text `title` and `text` pairs in the document language. Use only relevant, supported details. No standard section names are required.
- Node details include optional sub, icon, tone, description, note, jobs (an array of task IDs), source and links. Links are objects with label, view ID in `view` and node ID in `node`. IDs use letters, digits, underscores, periods or hyphens and start with a letter, digit or underscore. Node IDs are unique within each view.
- For `icon`, choose from `plus edit search layers eye file bulb check undo spark shield lock folder gauge bell pause chat coin scale user`. Available tones are default, confirmed, pending, assumption, pain, end, optional, out and adjacent. A task's priority and the status of a decision are independent.
- Provide plain text. The generator embeds all supplied content in the output, including details behind controls. Use only content suitable for the intended audience.

## View formats

1. `comparison` has an ordered list of rows with a title and before/after nodes. Each node contains its own ID, label and details. Optional comparison.before and comparison.after override the localized column headings. The pair is a contrast within one task, with no transition implied between rows.
2. `diagram` accepts Archify workflow, dataflow, lifecycle, sequence, timeline or tree data. Use `details` on the view keyed by native node ID. Labels and positions come from the diagram. The template supplies schema version, title, output and locale defaults. For the icon card style, set `cards: true` on a plain workflow with explicit node sizes (144 by 78 recommended). This style omits lane headings. Leave cards off to retain swimlane names, phases and groups. Optional view.routes is a list of named mobile paths with `label` and ordered node `ids` connected by actual edges. All nodes remain available.
3. For free placement use `diagram.diagram_type` set to `canvas`. Provide nodes with id, label, x, y, optional width and height and inline details. Optional edges connect from and to IDs with straight arrows. Set branch to true for a dashed line. This layout uses explicit positions, so check spacing and crossings visually.

With Discovery, preserve recognized job IDs and priorities and link every Must task to a node. Preview outside the requirement folder. For a Discovery file inside the workspace, `--check` compares the document and language to the existing map, and `--publish` writes the sibling `requirement-map.html` only if the reviewed preview still matches. The CLI leaves the document, status, dashboard and history to the calling workflow.

## Scoped updates

After reviewing the complete change, supply a temporary JSON file with exact, unique replacements from the source. Use `wording-only` only for verified editorial changes. For example:

    {"review":"wording-only","edits":[{"before":"Saved selection","after":"Saved filters"}]}

Run the same commands above with `--discovery` and `--update <edits.json>` instead of `--input <drawing.json>`, including on `--check`. The output names the mode and affected view/node IDs. Treat `full` or an error as a request to reconcile the whole drawing. Never suppress an unaccounted difference. Delete temporary inputs after use.

- `reuse` requires an isolated spelling correction outside the drawing and identical regenerated map data.
- `local` replaces matching whole node labels, descriptions, notes, section text, source locators, link labels or citation URLs. Include each changed passage and destination. Check repeated references and related paraphrases yourself. The tool cannot establish business meaning.
- `full` uses the complete drawing workflow. A stale drawing with unchanged map data cannot be republished against a changed document by swapping the source marker.

## Examples

These are independent syntax examples. Read only the relevant sections. The comparison shows a whole input. The others show one entry in `views`. The dataflow works without tasks. Where present, J10 refers to the example task in the comparison. Replace all illustrative content, including IDs, labels and relationships. For workflow nodes, dataflow nodes and sequence participants, `type` is a rendering hint from `frontend backend database cloud security messagebus external`.

### comparison

```json
{
  "title": "Report exports",
  "summary": "Analysts can retry an interrupted export.",
  "jobs": [
    {"id":"J10", "priority":"Must", "title":"Recover an export", "threat":"Losing filters", "success":"The retry uses the original filters."}
  ],
  "views": [
    {
      "id":"retry", "tab":"Recovery", "title":"What changes after a failure?",
      "comparison":{"rows":[
        {"title":"Recover the report",
         "before":{"id":"manual","label":"Recreate filters","tone":"pain","jobs":["J10"]},
         "after":{"id":"reuse","label":"Retry with saved filters","tone":"end","jobs":["J10"]}}
      ]}
    }
  ]
}
```

### workflow

Place one node per lane and column. Use short labels that fit at normal zoom. For cards, put branch conditions on the destination or in the caption so they survive the mobile path view.

```json
{
  "id":"recover","tab":"Retry","title":"Can the original selection be reused?",
  "caption":"Check the filters before retrying. If access changed, review the selection first.",
  "cards":true, "focus":"check",
  "diagram":{
    "diagram_type":"workflow",
    "lanes":[{"id":"same","label":"Unchanged"},{"id":"different","label":"Changed"}],
    "nodes":[
      {"id":"check","label":"Check filters","type":"frontend","lane":"same","col":0,"width":144,"height":78},
      {"id":"keep","label":"Keep filters","type":"frontend","lane":"same","col":1,"width":144,"height":78},
      {"id":"review","label":"Review filters","type":"frontend","lane":"different","col":1,"width":144,"height":78},
      {"id":"retry","label":"Retry export","type":"frontend","lane":"same","col":2,"width":144,"height":78}
    ],
    "edges":[
      {"from":"check","to":"keep"},{"from":"check","to":"review","role":"branch"},
      {"from":"keep","to":"retry"},{"from":"review","to":"retry"}
    ]
  },
  "details":{
    "check":{"icon":"search","jobs":["J10"],"note":"Show which filters were used on the first attempt."},
    "keep":{"icon":"check","sub":"Access unchanged","jobs":["J10"]},
    "review":{"icon":"lock","sub":"Access changed","jobs":["J10"],"note":"Identify affected filters before retrying."},
    "retry":{"icon":"undo","jobs":["J10"],"tone":"end","description":"Retry with the selection the analyst verified."}
  },
  "routes":[
    {"label":"Same access","ids":["check","keep","retry"]},
    {"label":"Access changed","ids":["check","review","retry"]}
  ]
}
```

### lifecycle

Use an ordered `mainPath` of state IDs. Other states can branch off and rejoin. State types include `start active waiting decision success failure neutral external`.

```json
{
  "id":"status","tab":"Status","focus":"failed","title":"What happens if the export fails?",
  "diagram":{
    "diagram_type":"lifecycle","mainPath":["queued","running","ready"],
    "states":[
      {"id":"queued","type":"start","label":"Queued"},
      {"id":"running","type":"active","label":"Processing"},
      {"id":"ready","type":"success","label":"Ready"},
      {"id":"failed","type":"failure","label":"Failed"}
    ],
    "transitions":[
      {"from":"queued","to":"running","label":"Start"},{"from":"running","to":"ready","label":"Finish"},
      {"from":"running","to":"failed","label":"Error"},{"from":"failed","to":"running","label":"Retry"}
    ]
  },
  "details":{"queued":{"jobs":["J10"]},"running":{"jobs":["J10"]},"ready":{"jobs":["J10"],"tone":"end"},"failed":{"jobs":["J10"],"tone":"pain","note":"Keep the original selection for retry."}}
}
```

### tree

```json
{
  "id":"choice","tab":"Who can retry","focus":"who","title":"Who can retry an export?",
  "caption":"Both options are still open.",
  "diagram":{"diagram_type":"tree","nodes":[
    {"id":"who","label":"Retry access"},
    {"id":"owner","parent":"who","label":"Owner only"},
    {"id":"team","parent":"who","label":"All editors"}
  ]},
  "details":{
    "who":{"jobs":["J10"],"tone":"pending","note":"Can editors recover a teammate's export?"},
    "owner":{"jobs":["J10"],"tone":"pending","description":"Limits access. Recovery waits for the owner."},
    "team":{"jobs":["J10"],"tone":"pending","description":"Allows handoff. Each editor needs a permission check."}
  }
}
```

### dataflow

For a sparse two-stage flow, a compact `meta.viewBox` keeps labels readable. For larger graphs, start with automatic sizing and check the result.

```json
{
  "id":"inputs","tab":"Filters","focus":"report","title":"Which filters does the retry use?",
  "diagram":{
    "diagram_type":"dataflow","meta":{"viewBox":[700,360]},"stages":[{"label":"Original request"},{"label":"Retry"}],
    "nodes":[{"id":"saved","type":"database","stage":0,"label":"Saved filters"},{"id":"report","type":"frontend","stage":1,"label":"Report"}],
    "flows":[{"from":"saved","to":"report","label":"Original selection"}]
  },
  "details":{
    "saved":{"source":"Retry policy / Original request","description":"Filters captured when the request was submitted."},
    "report":{"source":"Retry policy / Selection","sections":[{"title":"Filter source","text":"Use the saved selection."}],"note":"Show the selection used for this file."}
  }
}
```

### sequence

Increase message `y` values in reading order. Attach details to participants.

```json
{
  "id":"handoff","tab":"Notification","focus":"analyst","title":"How does the analyst learn the result?",
  "diagram":{
    "diagram_type":"sequence",
    "participants":[{"id":"analyst","label":"Analyst","type":"frontend"},{"id":"export","label":"Export service","type":"backend"}],
    "messages":[{"from":"analyst","to":"export","label":"Retry","y":165},{"from":"export","to":"analyst","label":"File ready","y":220,"variant":"return"}]
  },
  "details":{"export":{"jobs":["J10"]},"analyst":{"jobs":["J10"],"note":"Identify which retry produced the file."}}
}
```

### timeline

Use `observed` only for recorded events. Use `illustrative` for an example supplied by Discovery. Keep the original time zone explicit.

```json
{
  "id":"history","tab":"Timing","focus":"done","title":"When did the retry finish?",
  "diagram":{
    "diagram_type":"timeline","meta":{"evidence":"illustrative","timezone":"UTC"},
    "events":[{"id":"retry","title":"Retry requested","at":"2026-01-01T09:00:00Z"},{"id":"done","title":"File ready","at":"2026-01-01T10:00:00Z"}]
  },
  "details":{"retry":{"jobs":["J10"]},"done":{"jobs":["J10"],"tone":"end","description":"The analyst can retrieve the file."}}
}
```

### canvas

```json
{
  "id":"constraint","tab":"Access","focus":"review","title":"What can block a retry?",
  "diagram":{
    "diagram_type":"canvas",
    "nodes":[
      {"id":"access","label":"Access expired","x":0,"y":0,"tone":"pain","icon":"lock","jobs":["J10"]},
      {"id":"review","label":"Review access","x":235,"y":60,"icon":"shield","jobs":["J10"],"note":"Explain which filters require access."}
    ],
    "edges":[{"from":"access","to":"review"}]
  }
}
```
