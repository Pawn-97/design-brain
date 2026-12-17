// Offline Requirement map builder. The caller decides what to visualize.
import { readFileSync, realpathSync, writeFileSync, renameSync, rmSync } from 'node:fs';
import { basename, dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { randomUUID } from 'node:crypto';
import { hash, inspectMap, mapData, sealMap, updateDrawing } from './map-refresh.mjs';
import { renderMapFigure } from './map-engine.mjs';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const dictionary = JSON.parse(
  read('dashboard-copy.js').match(/const requirementMapChinese = (\{[\s\S]*?\n\});/)[1],
);
const keyPattern = /^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$/;
const encode = (data) => JSON.stringify(data).replace(/</g, '\\u003c');
const text = (value, field) => {
  if (typeof value !== 'string' || !value.trim()) throw new Error('Missing text for ' + field);
  return value;
};
function index(items, name) {
  const found = new Map();
  for (const item of items) {
    const id = item?.id;
    if (typeof id !== 'string' || !keyPattern.test(id) || found.has(id))
      throw new Error('Invalid or duplicate ' + name + ' ID: ' + id);
    found.set(id, item);
  }
  return found;
}

// Use the same document field as board.py; never use prototype UI language.
function languageField(profile) {
  const block = profile
    .replace(/\r/g, '')
    .split(/^## Languages[ \t]*\n/m)[1]
    ?.split(/^## /m)[0];
  return block?.match(/^- Conversation and documents(?: \([^\n]*\))?:[ \t]*(.*)$/m)?.[1]?.trim() || '—';
}

export function documentLanguage(profile) {
  const value = languageField(profile);
  if (value === '—' || /^english\b/i.test(value)) return 'en';
  if (/\b(?:chinese|mandarin|zh(?:[-_][a-z0-9]+)*)\b|中文|汉语|漢語|普通话|普通話/i.test(value))
    return 'zh-CN';
  return value;
}

// board.py checks the same digest without loading the map or requiring Node.
function sourceDigest(profile, discovery) {
  return hash(languageField(profile) + '\n' + discovery);
}

function interfaceCopy(locale, labels, jobs) {
  if (/^zh(?:-|$)/i.test(locale)) return dictionary;
  if (/^en(?:-|$)/i.test(locale)) return {};
  // A custom document language can supply its own complete set of controls.
  const keys = Object.keys(dictionary).filter(
    (key) => key !== 'Priority not specified' || jobs.some((job) => job.priority == null),
  );
  return Object.fromEntries(keys.map((k) => [k, text(labels?.[k], locale + ' / ' + k)]));
}

function webCitation(url) {
  if (typeof url !== 'string' || !/^https?:\/\//i.test(url) || /[\s\\<>"]/.test(url)) return false;
  try {
    const parsed = new URL(url);
    if (parsed.username || parsed.password) return false;
    const keys = [...parsed.searchParams.keys(), ...new URLSearchParams(parsed.hash.slice(1)).keys()];
    return !keys.some((key) => /^(?:.*[-_])?(?:token|secret|signature|password|pwd|api[-_]?key)$/i.test(key));
  } catch {
    return false;
  }
}

const fields = new Map([
  ['Job story', 'story'], ['Today', 'today'], ['Threat', 'threat'],
  ['Success criteria', 'success'], ['Delight', 'delight'],
  ['用户故事', 'story'], ['现状', 'today'], ['顾虑', 'threat'],
  ['成功标准', 'success'], ['惊喜', 'delight'],
]);

// The optional discovery input saves repeating entire user tasks in drawing data.
// Only recognized job sections are read. Never copy the raw request or discussions.
export function readJobs(markdown, { optional = false } = {}) {
  const tasks = [];
  let job, field, fence;
  for (const line of markdown.split(/\r?\n/)) {
    // A template example inside a fenced block is not part of the requirement.
    if (fence) {
      if (fence.test(line)) fence = null;
      continue;
    }
    const opening = line.match(/^ {0,3}(`{3,}|~{3,})/);
    if (opening) {
      fence = new RegExp('^ {0,3}' + opening[1][0] + '{' + opening[1].length + ',}\\s*$');
      field = null;
      continue;
    }
    if (/^#{1,3} /.test(line)) {
      // Older Discovery guidance put the priority before the ID.
      const heading = line.replace(/^###\s+(Must|Should)\s*[·:—–-]\s*(J\d+)\b/, '### $2 · $1');
      const match = heading.match(/^###\s+(J\d+)\s*[·:—–-]\s*(Must|Should)\s*[·:—–-]\s*(.+)$/);
      job = null;
      field = null;
      if (match) {
        job = { id: match[1], priority: match[2], title: match[3].trim() };
        tasks.push(job);
      }
    } else if (job) {
      const part = line.match(/^[-*]\s+\*{0,2}([^*:：]+)\*{0,2}[:：]\*{0,2}\s*(.*)$/);
      if (part && fields.has(part[1])) {
        field = fields.get(part[1]);
        job[field] = part[2];
      } else if (field && /^\s+\S/.test(line)) job[field] += ' ' + line.trim();
      else field = null;
    }
  }
  if (!tasks.length && !optional)
    throw new Error('No recognizable Discovery jobs. Supply the job list explicitly.');
  for (const task of tasks) {
    const citations = new Map();
    for (const field of Object.keys(task)) {
      if (field === 'id' || field === 'priority') continue;
      task[field] = task[field]
        .replace(/\[([^\]]+)\]\(((?:[^()\s]|\([^()]*\))+)(?:\s+"[^"]*")?\)/g, (_, label, url) => {
          if (label.trim() && webCitation(url) && !citations.has(url)) citations.set(url, { label, url });
          return label;
        })
        .replace(/\*\*/g, '');
    }
    if (citations.size) task.citations = [...citations.values()];
  }
  return tasks;
}

const entities = {
  workflow: 'nodes',
  tree: 'nodes',
  dataflow: 'nodes',
  lifecycle: 'states',
  sequence: 'participants',
  timeline: 'events',
};
const relationships = {
  workflow: 'edges',
  dataflow: 'flows',
  lifecycle: 'transitions',
  sequence: 'messages',
};
const tones = [
  'default',
  'confirmed',
  'optional',
  'pending',
  'assumption',
  'end',
  'pain',
  'out',
  'adjacent',
];
function describe(node, details) {
  const { id, label = node.title, sublabel, explanation } = node;
  const {
    icon = 'file',
    tone = 'default',
    sub = sublabel,
    description = explanation,
    note,
    sections = [],
    jobs = [],
    links = [],
    source,
    citations,
  } = details ?? {};
  if (!tones.includes(tone)) throw new Error('Unknown tone on ' + id);
  if (!Array.isArray(jobs) || !Array.isArray(links))
    throw new Error('Expected lists of jobs and links on ' + id);
  if (!Array.isArray(sections)) throw new Error('Expected a list of sections on ' + id);
  const content = sections.map((section) => ({
    title: text(section?.title, 'section title on ' + id),
    text: text(section?.text, 'section text on ' + id),
  }));
  return {
    id, label: text(label, id), sub, icon, tone, description, note, sections: content, jobs, links, source, citations,
  };
}

// Free placement for relationships that need a layout outside Archify.
// Keep labels and interaction in the same trusted template. No authored markup.
function prepareCanvas(base, diagram) {
  const nodes = diagram.nodes.map((n) => describe(n, n));
  const byId = index(nodes, 'canvas node');
  const positions = new Map();
  const paths = [];
  const boxes = [];
  for (const n of diagram.nodes) {
    const { x, y, width = 148, height = 78, id } = n;
    if (![x, y, width, height].every(Number.isFinite) || width < 100 || height < 72)
      throw new Error('Invalid box on ' + id);
    positions.set(id, { cx: x + width / 2, cy: y + height / 2, width, height });
    boxes.push(
      '<g data-node-id="' +
        id +
        '"><rect class="c-mask" x="' +
        x +
        '" y="' +
        y +
        '" width="' +
        width +
        '" height="' +
        height +
        '"/></g>',
    );
  }
  const links = (diagram.edges ?? []).map(({ from, to, branch = false }) => {
    if (!byId.has(from) || !byId.has(to) || from === to)
      throw new Error('Invalid canvas edge in ' + base.id);
    const a = positions.get(from),
      b = positions.get(to);
    const dx = b.cx - a.cx,
      dy = b.cy - a.cy;
    const offset = (n) => 0.5 / Math.max(Math.abs(dx) / n.width, Math.abs(dy) / n.height);
    const start = offset(a),
      end = 1 - offset(b);
    if (start >= end) throw new Error('Overlapping canvas nodes: ' + from + ', ' + to);
    const line =
      'M' +
      (a.cx + start * dx) +
      ' ' +
      (a.cy + start * dy) +
      ' L' +
      (a.cx + end * dx) +
      ' ' +
      (a.cy + end * dy);
    paths.push(
      '<path data-edge-from="' +
        from +
        '" data-edge-to="' +
        to +
        '" d="' +
        line +
        '" class="' +
        (branch ? 'a-dashed' : 'a-default') +
        '" marker-end="url(#tip)"/>',
    );
    return { from, to };
  });
  const svg =
    '<svg viewBox="0 0 800 480"><defs><marker id="tip" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto"><path d="M0 0L8 4L0 8Z"/></marker></defs>' +
    paths.join('') +
    boxes.join('') +
    '</svg>';
  return { ...base, type: 'canvas', nodes, links, routes: [], cards: true, svg };
}

function prepareView(view, locale, diagnostics) {
  const { id, tab, title, caption, focus, diagram, comparison, details = {}, routes = [] } = view;
  const base = { id, tab: text(tab ?? title, id), title: text(title, id), caption, focus };
  if (Boolean(diagram) === Boolean(comparison))
    throw new Error('Expected a diagram or comparison in ' + id);
  if (comparison) {
    const { before, after, rows } = comparison;
    if (!rows?.length) throw new Error('Empty comparison: ' + id);
    // Pairs express a change in the same task, not two sequential actions.
    const pairs = rows.map((row) => ({
      title: text(row.title, id),
      before: row.before.id,
      after: row.after.id,
    }));
    const nodes = rows.flatMap((row) => [row.before, row.after].map((n) => describe(n, n)));
    return { ...base, type: 'comparison', nodes, links: [], comparison: { before, after, pairs } };
  }
  const type = diagram.diagram_type;
  if (type === 'canvas') return prepareCanvas(base, diagram);
  if (!Object.hasOwn(entities, type)) throw new Error('Unknown diagram type in ' + id);
  const meta = { title, ...diagram.meta };
  meta.legend ??= { mode: 'hidden' };
  const input = {
    schema_version: type === 'workflow' ? 2 : type === 'lifecycle' ? 3 : 1,
    ...diagram,
    meta,
  };
  const rendered = renderMapFigure(input, { locale });
  for (const diagnostic of rendered.diagnostics) diagnostics.push({ ...diagnostic, view: id });
  const nodes = input[entities[type]].map((n) =>
    describe(n, Object.hasOwn(details, n.id) ? details[n.id] : undefined),
  );
  const known = index(nodes, 'node');
  for (const detail of Object.keys(details))
    if (!known.has(detail)) throw new Error('Unknown node details: ' + detail);
  const links =
    type === 'tree'
      ? input.nodes.filter((n) => n.parent).map((n) => ({ from: n.parent, to: n.id }))
      : (input[relationships[type]] ?? []).map(({ from, to, label }) => ({ from, to, label }));
  for (const route of routes) {
    text(route.label, 'route');
    if (
      !route.ids?.length ||
      !route.ids.every(
        (key, i) =>
          known.has(key) && (!i || links.some((l) => l.from === route.ids[i - 1] && l.to === key)),
      )
    )
      throw new Error('Disconnected route in ' + id);
  }
  const cards = Boolean(view.cards);
  if (
    cards &&
    (type !== 'workflow' ||
      input.groups?.length ||
      input.phases?.length ||
      input.nodes.some((n) => !(n.width >= 100 && n.height >= 72)))
  ) {
    throw new Error('Card styling needs a plain workflow with roomy nodes in ' + id);
  }
  return { ...base, type, nodes, links, routes, cards, svg: rendered.svg };
}

function validateReferences(views, jobs, scope) {
  const lookup = index(views, 'view'),
    tasks = index(jobs, 'task');
  function validateLink(link) {
    text(link.label, 'link');
    if (!lookup.get(link.view)?.nodes.some((n) => n.id === link.node))
      throw new Error('Unknown link target: ' + link.view + '/' + link.node);
  }
  function validateCitations({ id, citations = [] }) {
    if (!Array.isArray(citations)) throw new Error('Expected a list of citations on ' + id);
    for (const ref of citations) {
      text(ref?.label, 'citation on ' + id);
      if (!webCitation(ref.url)) throw new Error('Invalid citation URL on ' + id);
    }
  }
  for (const job of jobs) {
    text(job.title, job.id);
    validateCitations(job);
    if (job.priority != null && !['Must', 'Should'].includes(job.priority))
      throw new Error('Invalid task priority on ' + job.id);
  }
  for (const view of views) {
    const nodes = index(view.nodes, 'node');
    if (!nodes.size || (view.focus && !nodes.has(view.focus)))
      throw new Error('Missing focus node: ' + view.id);
    for (const n of nodes.values()) {
      validateCitations(n);
      for (const task of n.jobs)
        if (!tasks.has(task)) throw new Error('Unknown task ' + task + ' on ' + n.id);
      n.links.forEach(validateLink);
    }
    for (const edge of view.links)
      if (!nodes.has(edge.from) || !nodes.has(edge.to)) throw new Error('Broken edge in ' + view.id);
  }
  for (const group of scope) {
    text(group.title, 'scope group');
    for (const item of group.items) if (typeof item !== 'string') validateLink(item);
  }
}

export function buildRequirementMap(spec, { profile, discovery } = {}) {
  // Legacy headings are a convenience and a coverage check, not a prerequisite for a map.
  const recognized = discovery ? readJobs(discovery, { optional: true }) : [];
  const { title, id, phase, summary, scope = [], jobs = recognized } = spec;
  if (!Array.isArray(jobs)) throw new Error('Expected a list of jobs');
  text(title, 'map title');
  const setting = profile === undefined ? (spec.locale ?? 'en') : documentLanguage(profile);
  const tag = /^[a-z]{2,3}(-[a-z0-9]{1,8})*$/i;
  const locale = tag.test(setting) ? setting : spec.language === setting ? spec.locale : null;
  if (typeof locale !== 'string' || !tag.test(locale))
    throw new Error('Supply language, locale and UI translations for ' + setting);
  if (!spec.views?.length) throw new Error('At least one view is required');
  const diagnostics = [];
  const views = spec.views.map((view) => {
    const prepared = prepareView(view, locale, diagnostics);
    // Keep native layout inputs, never the Discovery or a second copy of the author's drawing.
    if (view.diagram && discovery) {
      prepared.layout = prepared.type === 'canvas' ? {
        diagram_type: 'canvas',
        nodes: view.diagram.nodes.map(({ id, x, y, width, height }) => ({ id, x, y, width, height })),
        edges: view.diagram.edges,
      } : view.diagram;
    }
    return prepared;
  });
  validateReferences(views, jobs, scope);
  const copy = interfaceCopy(locale, spec.copy, jobs);
  if (discovery) {
    if (spec.jobs) {
      for (const job of recognized) {
        if (!jobs.some((item) => item.id === job.id && item.priority === job.priority))
          throw new Error('Missing task or changed Discovery priority: ' + job.id);
      }
    }
    const linked = new Set(views.flatMap((view) => view.nodes.flatMap((node) => node.jobs)));
    for (const job of jobs)
      if (job.priority === 'Must' && !linked.has(job.id))
        throw new Error('Link a visible node to required task ' + job.id);
  }
  const notices = ['NOTICE', 'LICENSE', 'LICENSE-MIT', 'THIRD_PARTY_NOTICES.md'].map((file) =>
    read('vendor/archify/' + file),
  );
  // Drawing IDs need not correspond to headings in the source document.
  const headings = new Set(recognized.map((job) => job.id));
  const previews = jobs.map((job) => {
    if (job.source || !discovery) return job;
    return { ...job, source: headings.has(job.id) ? 'discovery.md / ' + job.id : 'discovery.md' };
  });
  const refresh = discovery ? {
    autoJobs: !spec.jobs,
    language: tag.test(setting) ? {} : { language: spec.language, locale, copy },
  } : undefined;
  const slots = {
    LANG: locale,
    SOURCE: discovery === undefined ? '' : sourceDigest(profile ?? '', discovery),
    TITLE: (title + ' · ' + (copy['Requirement map'] ?? 'Requirement map'))
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;'),
    CSS: read('runtime/requirement-map.css'),
    JS: read('runtime/requirement-map.js'),
    DATA: encode({ title, id, phase, summary, views, jobs: previews, scope, copy, refresh }),
    NOTICES: '<script type="application/json" id="archify-notices">' + encode(notices) + '</script>',
  };
  const html = read('runtime/requirement-map.html').replace(/__([A-Z]+)__/g, (_, key) => slots[key]);
  return { html: sealMap(html), diagnostics };
}

function existingMap(target) {
  try {
    return readFileSync(target, 'utf8');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
}

export function refreshRequirementMap(previous, update, { profile = '', discovery }) {
  const { spec, mode, affected } = updateDrawing({
    html: previous, discovery, digest: (md) => sourceDigest(profile, md), entities,
    readJobs: (md) => readJobs(md, { optional: true }), update,
  });
  const result = buildRequirementMap(spec, { profile, discovery });
  const before = JSON.parse(mapData(previous));
  const after = JSON.parse(mapData(result.html));
  const touched = new Set(affected.map(id => id.split('/')[0]));
  // Only the reviewed views may differ. For a typo the complete map data must be identical.
  const unchanged = (data) => ({ ...data, views: data.views.filter(view => !touched.has(view.id)) });
  if (JSON.stringify(unchanged(before)) !== JSON.stringify(unchanged(after)))
    throw new Error('Full map review required: unexpected changes outside the edit.');
  return { ...result, mode, affected };
}

function main() {
  const { values } = parseArgs({
    options: {
      root: { type: 'string' },
      discovery: { type: 'string' },
      update: { type: 'string' },
      input: { type: 'string' },
      output: { type: 'string' },
      publish: { type: 'string' },
      check: { type: 'boolean' },
    },
  });
  const { root, input, update, output, publish, check } = values;
  if (!root || [check, output, publish].filter(Boolean).length !== 1 || (input && update) || (!check && !input && !update))
    throw new Error('Use --root <workspace> with --check, --input and --output, or --input and --publish. Use --update instead of --input for scoped edits.');
  const profile = readFileSync(join(root, 'personal', 'profile.md'), 'utf8');
  const path = values.discovery && resolve(values.discovery);
  const discovery = path ? readFileSync(path, 'utf8') : undefined;
  const target = path && join(dirname(path), 'requirement-map.html');
  if (check || publish || update) {
    if (!discovery?.trim() || basename(path) !== 'discovery.md')
      throw new Error('Supply a nonempty --discovery <requirement>/discovery.md.');
    const workspace = realpathSync(join(root, 'workspaces')) + sep;
    if (!realpathSync(path).startsWith(workspace) || !realpathSync(dirname(path)).startsWith(workspace))
      throw new Error('Discovery must be inside this workspace.');
  }
  if (output && (!output.endsWith('.html') || (target && resolve(output) === target)))
    throw new Error('Use a separate HTML preview file, then --publish <preview.html>.');

  const previous = target ? existingMap(target) : undefined;
  const prior = inspectMap(previous);
  const status = prior.status ?? (prior.source === sourceDigest(profile, discovery) ? 'current' : 'changed');
  let scoped;
  let reason;
  if (update) {
    try {
      const edits = JSON.parse(readFileSync(update, 'utf8'));
      scoped = refreshRequirementMap(previous, edits, { profile, discovery });
    } catch (error) {
      if (!check) throw error;
      reason = error.message;
    }
  }
  const mode = scoped?.mode ?? (status === 'current' && !update && check ? 'current' : 'full');
  const affected = scoped?.affected;
  if (check) {
    console.log(JSON.stringify({ status, language: documentLanguage(profile), mode, affected, reason,
      tasks: readJobs(discovery, { optional: true }).map(({ id, priority }) => ({ id, priority })) }));
    return;
  }

  const { html, diagnostics } = scoped ??
    buildRequirementMap(JSON.parse(readFileSync(input, 'utf8')), { profile, discovery });
  if (publish) {
    // Re-render from current inputs so an edit during review cannot promote an old preview.
    if (!readFileSync(publish).equals(Buffer.from(html)))
      throw new Error('The preview no longer matches the inputs. Review the changes and render again.');
    if (!update && status === 'changed' && mapData(previous) === mapData(html))
      throw new Error('Unchanged drawing for a different source. Verify wording edits or reconcile the full map.');
  }
  const destination = publish ? target : output;
  const temp = destination + '.' + randomUUID() + '.tmp';
  try {
    writeFileSync(temp, html, { flag: 'wx' });
    if (publish && (existingMap(target) !== previous || readFileSync(path, 'utf8') !== discovery ||
        languageField(readFileSync(join(root, 'personal', 'profile.md'), 'utf8')) !== languageField(profile)))
      throw new Error('The map or its source changed during publication. Review it again.');
    renameSync(temp, destination);
  } finally {
    rmSync(temp, { force: true });
  }
  console.log(JSON.stringify({ output: destination, diagnostics, mode, affected }));
}
if (
  process.argv[1] &&
  process.argv[1] !== '-' &&
  realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  try {
    main();
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
