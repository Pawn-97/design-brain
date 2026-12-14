// Synthetic product flows only. Exercise the same public entry from source
// and the isolated Codex package, with no additional npm dependencies.
import assert from 'node:assert/strict';
import { renderMapFigure, figureTypes } from './map-engine.mjs';

const edge = (from, to, label) => ({ from, to, label });
const fixtures = {
  workflow: {
    schema_version: 2,
    lanes: [{ id: 'user', label: 'Editor' }, { id: 'copy', label: 'Existing' }],
    nodes: [
      { id: 'new', label: 'New', type: 'frontend', lane: 'user', col: 0 },
      { id: 'edit', label: 'Edit', type: 'frontend', lane: 'copy', col: 0 },
      { id: 'draft', label: 'Draft', type: 'backend', lane: 'user', col: 1 },
      { id: 'save', label: 'Save', type: 'database', lane: 'user', col: 2 },
      { id: 'discard', label: 'Discard', type: 'backend', lane: 'copy', col: 2 },
    ],
    edges: [
      { from: 'new', to: 'draft' }, { from: 'edit', to: 'draft' },
      { from: 'draft', to: 'save' }, { from: 'draft', to: 'discard', role: 'branch' },
    ],
  },
  dataflow: {
    schema_version: 1,
    stages: [{ label: 'Input' }, { label: 'Output' }],
    nodes: [
      { id: 'raw', type: 'database', stage: 0, label: 'Records' },
      { id: 'report', type: 'frontend', stage: 1, label: 'Report' },
    ],
    flows: [edge('raw', 'report', 'Totals')],
  },
  lifecycle: {
    schema_version: 3,
    mainPath: ['queued', 'running', 'done'],
    states: [
      { id: 'queued', label: 'Queued', type: 'start' },
      { id: 'running', label: 'Running', type: 'active' },
      { id: 'done', label: 'Done', type: 'success' },
    ],
    transitions: [edge('queued', 'running', 'Start'), edge('running', 'done', 'Finish')],
  },
  tree: {
    schema_version: 1,
    nodes: [{ id: 'root', label: 'Scope' }, { id: 'included', label: 'Required', parent: 'root' }],
  },
  timeline: {
    meta: { title: "Test", evidence: "illustrative" },
    schema_version: 1,
    events: [
      { id: 'open', title: 'Open', at: '2026-01-01T09:00:00Z' },
      { id: 'close', title: 'Close', at: '2026-01-01T10:00:00Z' },
    ],
  },
  sequence: {
    schema_version: 1,
    participants: [
      { id: 'editor', label: 'Editor', type: 'frontend' },
      { id: 'reviewer', label: 'Reviewer', type: 'backend' },
    ],
    messages: [
      { ...edge('editor', 'reviewer', 'Submit'), y: 165 },
      { ...edge('reviewer', 'editor', 'Return'), y: 220, variant: 'return' },
    ],
  },
};

assert.deepEqual(Object.keys(fixtures).sort(), [...figureTypes].sort());
for (const [type, fixture] of Object.entries(fixtures)) {
  const input = { diagram_type: type, meta: { title: 'Test' }, ...fixture };
  const before = structuredClone(input);
  const { svg, diagnostics } = renderMapFigure(input);
  assert.deepEqual(diagnostics, [], type);
  assert.match(svg, /<svg viewBox="0 0 [\d.]+ [\d.]+"/);
  assert.match(svg, /lang="en"/);
  assert.doesNotMatch(svg, /\b(?:NaN|Infinity)\b|<script|<image\b/);
  const entities = input.nodes ?? input.participants ?? input.states ?? input.events;
  for (const item of entities) assert.ok(svg.includes('data-node-id="' + item.id + '"'), item.id);
  const translated = renderMapFigure(input, { locale: 'zh-CN' });
  assert.match(translated.svg, /lang="zh-CN"/);
  assert.deepEqual(renderMapFigure(input), { svg, diagnostics });
  assert.deepEqual(input, before);
}

const workflow = { diagram_type: 'workflow', meta: { title: 'Editing' }, ...fixtures.workflow };
const { svg } = renderMapFigure(workflow);
for (const { from, to } of workflow.edges) {
  assert.ok(svg.includes('data-edge-from="' + from + '" data-edge-to="' + to + '"'));
}
assert.throws(() => renderMapFigure({ diagram_type: 'constructor' }), /Unsupported map figure/);
assert.throws(() => renderMapFigure({ ...workflow, nodes: [] }), /nodes/);
assert.throws(() => renderMapFigure({ ...workflow, edges: [edge('draft', 'missing', 'Save')] }), /missing/);
assert.throws(() => renderMapFigure({ ...workflow, meta: { ...workflow.meta, parentHref: 'other.html' } }), /external reference/);
const localized = { diagram_type: 'tree', meta: { title: 'Tasks', locale: 'en' }, ...fixtures.tree };
localized.nodes = [{ id: 'root', label: '内容 <x>' }];
const chinese = renderMapFigure(localized, { locale: 'zh-CN' });
assert.match(chinese.svg, /内容 &lt;x&gt;/);
assert.doesNotMatch(chinese.svg, /<x>/);
assert.ok(renderMapFigure(localized, { locale: 'zz' }).diagnostics.some(d => d.code.includes('fallback')));
