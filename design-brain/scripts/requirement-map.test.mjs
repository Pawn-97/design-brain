import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildRequirementMap, documentLanguage, readJobs } from './requirement-map.mjs';

const profile =
  '## Languages\r\n- Conversation and documents (briefs): 中文\r\n- Prototype interface copy: English\r\n## Other\r\n';
assert.equal(documentLanguage(profile), 'zh-CN');
assert.equal(
  documentLanguage(profile.replace('中文', 'English').replace('copy: English', 'copy: Chinese')),
  'en',
);
assert.equal(documentLanguage('## Languages\n- Conversation and documents: zh_CN'), 'zh-CN');
assert.equal(documentLanguage(''), 'en');
assert.equal(documentLanguage('## Languages\n- Conversation and documents: —'), 'en');

const discovery = `## Jobs
### J10 · Must · Export
- *Job story:* I want to export
  the current selection.
- *Today:* See [reports](https://example.org).
- *Threat:* Losing the filter.
- *Success criteria:* Same selection.
### J20 · Should · Retry
- *Job story:* Retry an export.
- *Threat:* Duplicates.
- *Success criteria:* Only one download.
## Internal discussion
This must never be embedded.
`;
const jobs = readJobs(discovery);
assert.deepEqual(readJobs(discovery.replace('J10 · Must', 'Must · J10')), jobs);
assert.equal(jobs.length, 2);
assert.equal(jobs[0].story, 'I want to export the current selection.');
assert.equal(jobs[0].today, 'See reports.');
assert.throws(() => readJobs('no headings'), /No recognizable/);
const label = '</script><script>bad()</script>';
const comparison = {
  id: 'delta',
  title: 'Change',
  comparison: {
    rows: [
      {
        title: 'Save',
        before: { id: 'before', label: 'Save a copy', jobs: ['J10'], tone: 'pain' },
        after: {
          id: 'after',
          label: 'Export',
          jobs: ['J10'],
          tone: 'end',
          links: [{ label: 'See options', view: 'scope', node: 'keep' }],
        },
      },
    ],
  },
};
const scope = {
  id: 'scope',
  title: 'Task map',
  diagram: {
    diagram_type: 'tree',
    nodes: [
      { id: 'keep', label: 'Keep filters' },
      { id: 'retry', parent: 'keep', label: 'Retry' },
    ],
  },
  details: { keep: { jobs: ['J10'], note: label }, retry: { jobs: ['J20'] } },
};
const canvas = {
  id: 'free',
  title: 'Roles',
  diagram: {
    diagram_type: 'canvas',
    nodes: [
      { id: 'a', x: 0, y: 60, label: 'Editor' },
      { id: 'b', x: 230, y: 0, label: 'Reviewer' },
    ],
    edges: [{ from: 'a', to: 'b' }],
  },
};
const spec = { title: 'Export', locale: 'en', views: [comparison, scope, canvas] };
const { html, diagnostics } = buildRequirementMap(spec, { profile, discovery });
assert.deepEqual(diagnostics, []);
assert.equal(html, buildRequirementMap(spec, { profile, discovery }).html);
assert.match(html, /<html lang="zh-CN">/);
assert.doesNotMatch(html, /This must never be embedded|<script>bad|__DATA__|<script src=/);
const embedded = JSON.parse(html.match(/id="map-data">([^<]+)<\/script>/)[1]);
assert.deepEqual(embedded.jobs, jobs);
assert.deepEqual(
  embedded.views.map((v) => v.type),
  ['comparison', 'tree', 'canvas'],
);
assert.equal(embedded.views[1].nodes[0].note, label);
assert.match(embedded.views[1].svg, /lang="zh-CN"/);
assert.match(embedded.views[2].svg, /data-edge-to="b"/);
assert.ok(embedded.copy['Task preview']);
const runtime = readFileSync(new URL('./runtime/requirement-map.js', import.meta.url), 'utf8');
const template = readFileSync(new URL('./runtime/requirement-map.html', import.meta.url), 'utf8');
for (const pattern of [/\bt\('([^']+)'\)/g, /data-(?:text|label)="([^"]+)"/g]) {
  for (const [, key] of (runtime + '\n' + template).matchAll(pattern)) {
    assert.ok(embedded.copy[key.replaceAll('&amp;', '&')], key);
  }
}
const single = { ...spec, jobs, views: [scope] };
assert.throws(() => buildRequirementMap({ ...single, views: [canvas] }, { discovery }), /required task J10/);
assert.throws(
  () => buildRequirementMap({ ...single, jobs: [jobs[0]], views: [canvas] }, { discovery }),
  /priority: J20/,
);
assert.match(buildRequirementMap(single, { discovery: '# Legacy brief' }).html, /design-brain-source/);
assert.match(buildRequirementMap(single).html, /<html lang="en">/);
assert.throws(() => buildRequirementMap({ ...single, views: [] }), /At least one/);
assert.throws(() => buildRequirementMap({ ...single, views: [scope, scope] }), /duplicate view/);
assert.throws(() => buildRequirementMap({ ...single, views: [comparison] }), /Unknown link target/);
assert.throws(() => buildRequirementMap({ ...single, jobs: [] }), /Unknown task/);
assert.throws(
  () =>
    buildRequirementMap({
      ...single,
      views: [{ ...scope, routes: [{ label: 'Bad', ids: ['retry', 'keep'] }] }],
    }),
  /Disconnected route/,
);
assert.throws(
  () => buildRequirementMap({ ...single, views: [{ ...scope, details: { bad: {} } }] }),
  /Unknown node details/,
);
assert.throws(() => buildRequirementMap({ ...single, locale: 'fr' }), /Missing text/);
assert.throws(() => buildRequirementMap({ ...single, locale: 'en" onload="bad()' }), /Supply language/);

// Exercise the actual JSON an author reads, including the examples in the Codex package.
const guide = readFileSync(new URL('./runtime/requirement-map.md', import.meta.url), 'utf8');
const [example, ...otherViews] = Array.from(guide.matchAll(/^```json\n([\s\S]*?)\n```/gm), (match) =>
  JSON.parse(match[1]),
);
const examples = [...example.views, ...otherViews];
const built = buildRequirementMap({ ...example, views: examples });
assert.deepEqual(built.diagnostics, []);
const rendered = JSON.parse(built.html.match(/id="map-data">([^<]+)<\/script>/)[1]);
assert.deepEqual(
  rendered.views.map((view) => view.type).sort(),
  ['canvas', 'comparison', 'dataflow', 'lifecycle', 'sequence', 'timeline', 'tree', 'workflow'],
);
for (const view of rendered.views) {
  for (const node of view.nodes) {
    assert.ok(node.jobs.length || node.source, view.id + '/' + node.id);
  }
}
