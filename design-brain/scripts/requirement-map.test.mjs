import { hash, inspectMap } from './map-refresh.mjs';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { buildRequirementMap, documentLanguage, readJobs, refreshRequirementMap } from './requirement-map.mjs';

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
assert.deepEqual(jobs[0].citations, [{ label: 'reports', url: 'https://example.org' }]);
assert.equal(jobs[1].citations, undefined);
const legacyZh = `### Must · J1 · 保留筛选
- **用户故事**：主管需要导出[筛选结果](https://example.org/report(v2)#scope)。
- **顾虑**：可能误导出全部。
- **成功标准**：与[表格](https://example.org/report(v2)#scope)一致。
## 其他材料
[无关](https://example.org/unrelated)`;
const [zh] = readJobs(legacyZh);
assert.equal(zh.story, '主管需要导出筛选结果。');
assert.equal(zh.threat, '可能误导出全部。');
assert.equal(zh.success, '与表格一致。');
assert.deepEqual(zh.citations, [{ label: '筛选结果', url: 'https://example.org/report(v2)#scope' }]);
const unsafeUrls = [
  'javascript:alert(1)', 'file:///tmp/doc', '//example.org', 'https://user:pass@example.org',
  'https://example.org/?access_token=fixture', 'https://example.org/#token=fixture',
];
for (const url of unsafeUrls) {
  const [job] = readJobs(`### J1 · Must · Review\n- Today: [context](${url})`);
  assert.equal(job.today, 'context');
  assert.equal(job.citations, undefined);
}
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
const legacyPreviews = jobs.map((job) => ({ ...job, source: 'discovery.md / ' + job.id }));
assert.deepEqual(embedded.jobs, legacyPreviews);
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
const mapData = (spec, discovery) => {
  const { html } = buildRequirementMap(spec, { discovery });
  return JSON.parse(html.match(/id="map-data">([^<]+)<\/script>/)[1]);
};
// A drawing can explain the source directly, with no invented task or priority.
const rule = {
  source: 'Export policy / Supervisors',
  sections: [{ title: 'Export scope', text: 'Only the filtered rows.' }],
};
const policy = {
  title: 'Export permissions',
  views: [
    { ...scope, details: { keep: rule, retry: { tone: 'pending', note: 'Who else can export?' } } },
  ],
};
const prose = 'Supervisors can export filtered rows only.\n\n## Discussion\nPrivate draft.';
const cited = (citations) => ({
  ...policy,
  views: [{ ...scope, details: { keep: { ...rule, citations } } }],
});
const refs = [{ label: 'Export scope', url: 'https://example.org/reports?a=1&b=2#scope' }];
const annotated = mapData(cited(refs), prose);
assert.deepEqual(annotated.views[0].nodes[0].citations, refs);
assert.equal(annotated.views[0].nodes[1].citations, undefined);
for (const url of unsafeUrls) {
  const invalid = [{ label: 'Unsafe', url }];
  assert.throws(() => mapData(cited(invalid), prose), /citation/);
  assert.throws(() => mapData({ ...policy, jobs: [{ ...zh, citations: invalid }] }, prose), /citation/);
}
assert.throws(() => mapData(cited('bad'), prose), /citation/);
for (const source of [
  prose,
  '| Role | Export |\n|---|---|\n| Supervisor | Filtered rows |',
  'Example only\n```md\n' + discovery + '```\n' + prose,
]) {
  const data = mapData(policy, source);
  assert.deepEqual(data.jobs, []);
  assert.deepEqual(data.views[0].nodes[0].sections, rule.sections);
  assert.equal(data.views[0].nodes[0].source, rule.source);
  assert.equal(data.views[0].nodes[1].tone, 'pending');
  assert.doesNotMatch(JSON.stringify(data), /Private draft/);
}
const unranked = { id: 'export', title: 'Export results', source: 'Export policy' };
const mixed = {
  ...policy,
  jobs: [...jobs, unranked],
  views: [scope, { ...policy.views[0], id: 'policy', details: { keep: { ...rule, jobs: ['export'] } } }],
};
assert.deepEqual(mapData(mixed, discovery + prose).jobs, [...legacyPreviews, unranked]);
const localTask = { id: 'drawing-only', title: 'Export', priority: null };
assert.equal(mapData({ ...policy, jobs: [localTask] }, prose).jobs[0].source, 'discovery.md');
assert.deepEqual(readJobs('~~~md\n### J5 · Must · Example\n~~~\n' + discovery), jobs);
assert.deepEqual(mapData({ ...policy, jobs: [unranked] }, prose).jobs, [unranked]);
assert.throws(() => mapData({ ...policy, jobs: [{ ...unranked, priority: 'Low' }] }, prose), /priority/);
assert.throws(() => mapData({ ...policy, jobs: [] }, discovery), /priority: J10/);
assert.throws(
  () => mapData({ ...single, jobs: [{ ...jobs[0], priority: null }, jobs[1]] }, discovery),
  /priority: J10/,
);
assert.throws(() => mapData(single, discovery.replace('J10 · Must', 'J10 · Should')), /priority: J10/);
assert.throws(() => mapData({ ...spec, views: [scope] }, prose), /Unknown task/);
assert.throws(
  () => mapData({ ...policy, views: [{ ...scope, details: { keep: { sections: [{ title: 'Rule' }] } } }] }, prose),
  /section text/,
);
const unsafe = { ...scope, details: { keep: { sections: [{ title: label, text: label }] } } };
assert.doesNotMatch(buildRequirementMap({ ...policy, views: [unsafe] }, { discovery: prose }).html, /<script>bad/);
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

// The same refresh must reproduce each supported layout, without copying any old SVG or raw Discovery.
function revise(html, discovery, edits, review = 'wording-only') {
  return refreshRequirementMap(html, { review, edits }, { discovery });
}
const typo = { before: 'workkspace', after: 'workspace' };
const original = 'Private editorial context about the workkspace.';
const amended = original.replace(typo.before, typo.after);
const drawn = buildRequirementMap({ ...example, views: examples }, { discovery: original }).html;
const unpack = (page) => JSON.parse(page.match(/id="map-data">([^<]+)<\/script>/)[1]);
const reused = revise(drawn, amended, [typo]);
assert.equal(reused.mode, 'reuse');
assert.deepEqual(unpack(drawn), unpack(reused.html));
assert.doesNotMatch(reused.html, /Private editorial context/);
assert.equal(inspectMap(reused.html).source, hash('—\n' + amended));
assert.throws(() => revise(drawn, amended + '\nOnly admins can export.', [typo]), /other source/);
assert.throws(() => revise(drawn, amended, [typo], 'unknown'), /Full map review/);
assert.throws(() => revise(drawn, amended + ' workspace', [typo]), /ambiguous/);
assert.throws(() => revise(drawn, amended, [typo, typo]), /overlapping/);
const patchedHeader = drawn.replace(inspectMap(drawn).source, inspectMap(reused.html).source);
assert.equal(inspectMap(patchedHeader).status, 'unavailable');
assert.throws(() => revise(patchedHeader, amended, [typo]), /intact/);
assert.equal(inspectMap(drawn.replace('Report exports', 'Wrong exports')).status, 'unavailable');

// One description can be shown more than once and used as the label of an internal jump.
const wording = { before: 'Original selection', after: '筛选条件摘要' };
const citation = { before: 'https://example.org/start', after: 'https://example.org/guide' };
const linked = structuredClone(policy);
linked.views[0].details.keep = {
  description: wording.before, sections: [{ title: 'Details', text: wording.before }],
  citations: [{ label: wording.before, url: citation.before }],
};
linked.views[0].details.retry.links = [{ label: wording.before, view: 'scope', node: 'keep' }];
const linkedSource = '[Original selection](https://example.org/start)';
const oldPage = buildRequirementMap(linked, { discovery: linkedSource }).html;
const local = revise(oldPage, '[筛选条件摘要](https://example.org/guide)', [wording, citation]);
assert.equal(local.mode, 'local');
assert.deepEqual(local.affected, ['scope/keep', 'scope/retry']);
const updated = unpack(local.html).views[0];
assert.equal(updated.svg, unpack(oldPage).views[0].svg);
assert.equal(updated.nodes[0].description, wording.after);
assert.equal(updated.nodes[0].sections[0].text, wording.after);
assert.equal(updated.nodes[0].citations[0].url, citation.after);
assert.deepEqual(updated.nodes[1].links[0], { label: wording.after, view: 'scope', node: 'keep' });
assert.doesNotMatch(local.html, /Original selection|example\.org\/start/);

for (const [before, after] of [
  ['Denominator: answered calls', 'Denominator: all calls'], ['仅主管可导出', '所有成员可导出'],
  ['Review → Export', 'Export → Review'], ['12 rows', '800 rows'], ['Must', 'Should'],
  ['Discarded context', 'Different context'],
]) {
  const original = structuredClone(policy);
  if (before !== 'Discarded context') original.views[0].details.keep.description = before;
  const page = buildRequirementMap(original, { discovery: before }).html;
  assert.throws(() => revise(page, after, [{ before, after }]), /Full map review/);
}
const taskChange = { before: 'Losing the filter.', after: 'Losing the queue.' };
const oldTask = buildRequirementMap(spec, { discovery }).html;
assert.throws(() => revise(oldTask, discovery.replace(taskChange.before, taskChange.after), [taskChange]), /legacy tasks/);
