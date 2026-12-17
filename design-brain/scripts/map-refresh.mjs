// A scoped edit is proposed only after a semantic review of the entire Discovery.
// Prove the exact source delta independently. Never execute or transplant old SVG.
import { createHash } from 'node:crypto';

export const hash = (text) => createHash('sha256').update(text).digest('hex');
export const mapData = (html) => html?.match(/id="map-data">([^<]+)<\/script>/)?.[1];
const seal = /<meta name="design-brain-integrity" content="([a-f0-9]{64})" \/>/;
export function sealMap(html) {
  return html.replace('<meta name="design-brain-integrity" content="" />',
    '<meta name="design-brain-integrity" content="' + hash(html) + '" />');
}

export function inspectMap(html) {
  if (html === undefined) return { status: 'missing' };
  const header = html.slice(0, 1024);
  const source = header.match(/<meta name="design-brain-source" content="([a-f0-9]{64})"/)?.[1];
  if (!source) return { status: 'legacy' };
  const signature = header.match(seal);
  if (!signature && !header.includes('design-brain-integrity')) return { source };
  if (!signature || hash(html.replace(seal, '<meta name="design-brain-integrity" content="" />')) !== signature[1])
    return { status: 'unavailable' };
  return { source, verified: true };
}

function full(reason) {
  throw new Error('Full map review required: ' + reason);
}

function undo(discovery, edits) {
  if (!Array.isArray(edits) || !edits.length) full('missing exact edits');
  const ranges = edits.map(({ before, after }) => {
    if (![before, after].every(s => typeof s === 'string' && s.trim() && !/[\r\n]/.test(s)) || before === after)
      full('expected distinct single-line excerpts');
    const start = discovery.indexOf(after);
    if (start < 0 || start !== discovery.lastIndexOf(after)) full('ambiguous or missing excerpt');
    return { before, start, end: start + after.length };
  }).sort((a, b) => a.start - b.start);
  let original = '', cursor = 0;
  for (const { before, start, end } of ranges) {
    if (start < cursor) full('overlapping edits');
    original += discovery.slice(cursor, start) + before;
    cursor = end;
  }
  original += discovery.slice(cursor);
  for (const { before } of edits)
    if (original.indexOf(before) !== original.lastIndexOf(before)) full('ambiguous original');
  return original;
}

// These are vetoes, not a semantic classifier. Ambiguous changes use the normal drawing workflow.
const structural = /[\d#|`<>→=%％]|->/;
const ruleWords = /\b(?:must|should|may|can|cannot|only|not|never|all|if|unless|except|exclude\w*|include\w*|users?|admins?|members?|viewers?|editors?|supervisors?|roles?|permissions?|access|scope|workflow|path|route|denominator|numerator|priority|requires?|before|after|instead|then|allow\w*|denied|disabled|enabled)\b/i;
const ruleTerms = /权限|角色|允许|禁止|不可|必须|只能|仅|不得|所有|范围|优先级|分母|分子|指标|口径|准入|前提|如果|路径|然后|先后|改为|跳过|审批|主管|管理员|成员|查看者|编辑者|用户组|全部|排除|包含/i;

function spellingOnly(a, b) {
  // A reviewed, isolated transposition or doubled letter outside all mapped content.
  if (!/^[\p{L}]{4,}$/u.test(a) || !/^[\p{L}]{3,}$/u.test(b)) return false;
  let i = 0;
  while (a[i] === b[i] && i < a.length) i++;
  if (a.length === b.length + 1)
    return i > 0 && a[i] === a[i - 1] && a.slice(i + 1) === b.slice(i);
  return a.length === b.length && a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2);
}

export function updateDrawing({ html, discovery, digest, readJobs, update, entities }) {
  if (update?.review !== 'wording-only') full('no wording-only assessment');
  const { edits } = update;
  const prior = inspectMap(html);
  if (!prior.verified) full('no intact reusable map');
  const original = undo(discovery, edits);
  if (digest(original) !== prior.source) full('other source or language changes');
  if (JSON.stringify(readJobs(original)) !== JSON.stringify(readJobs(discovery))) full('legacy tasks changed');
  const data = JSON.parse(mapData(html) ?? 'null');
  if (!data?.refresh) full('missing layout');
  const { views, jobs, refresh, copy, ...base } = data;
  const spec = { ...base, ...refresh.language };
  if (!refresh.autoJobs) spec.jobs = jobs;
  const touched = new Set();
  const changes = new Map();
  const declared = JSON.stringify([base, jobs]);
  for (const { before, after } of edits) {
    if (changes.has(before) || declared.includes(before)) full('shared scope, title or task');
    const url = [before, after].every(s => /^https?:\/\//i.test(s));
    const start = discovery.indexOf(after);
    const end = discovery.indexOf('\n', start);
    const line = discovery.slice(discovery.lastIndexOf('\n', start) + 1, end < 0 ? undefined : end);
    if (/^\s*(?:#|\||[-*]\s+\**(?:Must|Should)\b)|(?:→|->)/i.test(line))
      full('heading, table or path changed');
    const context = line.replace(/https?:\/\/[^\s)]+/gi, '');
    if (ruleWords.test(context) || ruleTerms.test(context) ||
        (!url && [before, after].some(s => structural.test(s) || ruleWords.test(s) || ruleTerms.test(s))))
      full('possible rule or structural change');
    changes.set(before, { after, url, used: false });
  }

  // Match whole display fields. Never substitute inside IDs, routes, status or graph edges.
  function patch(value, id, url = false) {
    const edit = changes.get(value);
    if (!edit || edit.url !== url) return value;
    edit.used = true;
    touched.add(id);
    return edit.after;
  }
  spec.views = views.map(({ nodes, svg, layout, type, comparison, links, ...view }) => {
    const byId = new Map();
    for (const n of nodes) {
      const id = view.id + '/' + n.id;
      for (const key of ['label', 'sub', 'description', 'note', 'source']) n[key] = patch(n[key], id);
      for (const section of n.sections) section.text = patch(section.text, id);
      for (const link of n.links) link.label = patch(link.label, id);
      for (const ref of n.citations ?? []) {
        ref.label = patch(ref.label, id);
        ref.url = patch(ref.url, id, true);
      }
      byId.set(n.id, n);
    }
    if (comparison) {
      const { pairs, ...head } = comparison;
      return { ...view, comparison: { ...head, rows: pairs.map(({ title, before, after }) =>
        ({ title, before: byId.get(before), after: byId.get(after) })) } };
    }
    if (!layout) full('missing view layout');
    if (type === 'canvas') {
      layout.nodes = layout.nodes.map(n => ({ ...n, ...byId.get(n.id) }));
    } else {
      for (const entry of layout[entities[type]]) {
        const node = byId.get(entry.id);
        const labelKey = entry.label === undefined ? 'title' : 'label';
        entry[labelKey] = node.label;
        for (const field of ['sublabel', 'explanation']) {
          const edit = changes.get(entry[field]);
          if (edit?.used) entry[field] = edit.after;
        }
      }
      view.details = Object.fromEntries(byId);
    }
    return { ...view, diagram: layout };
  });
  // An old phrase can be part of its own replacement. Check other occurrences independently.
  function containsOld(value, before, after) {
    if (typeof value === 'string') return value !== after && value.includes(before);
    return value && typeof value === 'object' && Object.values(value).some(v => containsOld(v, before, after));
  }
  for (const [before, { after, used }] of changes) {
    if (containsOld(spec, before, after)) full('unresolved or repeated reference');
    if (!used && !spellingOnly(before, after)) full('edit not bound to a display field');
  }
  return { spec, mode: touched.size ? 'local' : 'reuse', affected: [...touched] };
}
