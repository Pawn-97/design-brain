'use strict';
const data = JSON.parse(document.getElementById('map-data').textContent);
const { views, jobs, scope, copy } = data;
const t = (key) => (Object.hasOwn(copy, key) ? copy[key] : key);
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch],
  );
const icons = {
  plus: 'M12 5v14M5 12h14',
  edit: 'M15 5l4 4M4 20l5-1L21 7l-4-4L5 15z',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  layers: 'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  eye: 'M2 12Q12-4 22 12Q12 28 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  file: 'M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4',
  bulb: 'M9 17h6c0-3 4-3 4-8A7 7 0 0 0 5 9c0 5 4 5 4 8Zm1 4h4',
  check: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
  undo: 'M4 10h10a5 5 0 0 1 0 10H9M9 5l-5 5 5 5',
  spark: 'M10 4Q10 13 2 13Q10 13 10 22Q10 13 18 13Q10 13 10 4ZM19 2v6M16 5h6',
  shield: 'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3',
  folder: 'M2 5h8l2 3h10v12H2z',
  gauge: 'M3 18a10 10 0 1 1 18 0zM12 14l5-6',
  bell: 'M4 17h16l-2-4V9a6 6 0 0 0-12 0v4zM10 21h4',
  pause: 'M8 5v14M16 5v14',
  chat: 'M3 4h18v13H9l-6 4zM8 9h8M8 13h5',
  coin: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M15 8h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9M12 6v2M12 16v2',
  scale: 'M12 3v18m-5 0h10M3 6h18M6 6l-4 9h8zM18 6l-4 9h8z',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 6 0 1 1 16 0',
  left: 'M15 5l-7 7 7 7',
  right: 'M9 5l7 7-7 7',
  close: 'M6 6l12 12M6 18 18 6',
  list: 'M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1',
  pointer: 'M4 3l16 8-7 2 5 6-2 2-5-6-3 6z',
  down: 'M12 3v17m-6-6 6 6 6-6',
};
const $ = (id) => document.getElementById(id),
  icon = (k, attrs = 'class="ico"') =>
    '<svg ' +
    attrs +
    ' aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="' +
    (Object.hasOwn(icons, k) ? icons[k] : icons.file) +
    '"/></svg>';
document.querySelectorAll('[data-i]').forEach((el) => (el.outerHTML = icon(el.dataset.i)));
const activeView = () => views[page];
const node = (id) => activeView().nodes.find((n) => n.id === id);
const task = (id) => jobs.find((j) => j.id === id);
const compact = () => matchMedia('(max-width:1000px)').matches;
const toneLabel = {
  default: 'Requirement',
  confirmed: 'Confirmed',
  pending: 'Unconfirmed',
  assumption: 'Assumption',
  optional: 'Optional',
  pain: 'Pain point',
  end: 'Outcome',
  out: 'Out of scope',
  adjacent: 'Adjacent',
};
const priority = (job) => {
  if (job.priority === 'Must') return t('Required');
  if (job.priority === 'Should') return t('Optional');
  return t('Priority not specified');
};
const tag = (label, style = '') => '<span class="tag ' + style + '">' + esc(label) + '</span>';
const more = (action, label, extra = '') =>
  '<button class="more" data-do="' +
  esc(action) +
  '"><span>' +
  esc(label) +
  '</span>' +
  extra +
  icon('right') +
  '</button>';
const ref = (link) => more('jump:' + link.view + ':' + link.node, link.label);
const jobButton = (j) =>
  more(
    'job:' + j.id,
    j.title,
    j.status ? tag(j.status, 'amber') : j.priority === 'Should' ? tag(priority(j)) : '',
  );
const paragraph = (value) => (value ? '<p>' + esc(value) + '</p>' : '');
const section = (heading, value) => (value ? '<h3>' + esc(t(heading)) + '</h3>' + paragraph(value) : '');
function sources({ source, citations = [] }) {
  if (!source && !citations.length) return '';
  const links = citations.map(({ label, url }) =>
    '<a target="_blank" rel="noopener noreferrer" href="' + esc(url) + '">' + esc(label) + '</a>',
  );
  return '<small class="source">' + esc(t('Source')) +
    (source ? ' · ' + esc(source) : '') + links.join('') + '</small>';
}
const tile = (n) => '<span class="tile">' + icon(n.icon) + '</span>';
let page = 0,
  selected = '',
  zoom = 1,
  stack = [];

function preview(j) {
  return (
    '<div class="single"><div class="row spread"><strong>' +
    esc(t('User task')) +
    '</strong>' +
    (j.priority ? tag(priority(j)) : '') +
    '</div>' +
    jobButton(j) +
    section('User concern', j.threat) +
    section('Success criteria', j.success) +
    '</div>'
  );
}
function details(n) {
  const pending = ['pending', 'assumption'].includes(n.tone);
  let html =
    '<div class="row spread kicker">' +
    esc(t('Node details')) +
    tag(t(toneLabel[n.tone]), 'tone-' + n.tone) +
    '</div>' +
    '<div class="row sectionTitle">' +
    tile(n) +
    '<h2>' +
    esc(n.label) +
    '</h2></div>' +
    paragraph(n.description || n.sub);
  for (const section of n.sections)
    html += '<h3>' + esc(section.title) + '</h3>' + paragraph(section.text);
  if (n.note)
    html +=
      '<div class="call"><b>' +
      icon(pending ? 'chat' : 'shield') +
      esc(t(pending ? 'Open question' : 'Design note')) +
      '</b>' +
      paragraph(n.note) +
      '</div>';
  if (n.jobs.length === 1) html += preview(task(n.jobs[0]));
  if (n.jobs.length > 1)
    html +=
      '<div class="related"><div class="row spread"><strong>' +
      esc(t('Related tasks')) +
      '</strong><small>' +
      esc(t('Select to preview')) +
      '</small></div>' +
      n.jobs.map((id) => jobButton(task(id))).join('') +
      '</div>';
  if (n.links.length) html += '<div class="cross">' + n.links.map(ref).join('') + '</div>';
  return html + sources(n);
}
function jobContent(j) {
  const related = views.flatMap((v) => {
    const associated = v.nodes.filter((n) => n.jobs.includes(j.id));
    const n = associated.find((n) => n.jobs.length === 1) || associated[0];
    return n ? [{ view: v.id, node: n.id, label: v.tab + ' · ' + n.label }] : [];
  });
  return (
    '<div class="row">' +
    (j.priority ? tag(priority(j)) : '') +
    (j.status ? tag(j.status, 'amber') : '') +
    '</div><h2>' +
    esc(j.title) +
    '</h2>' +
    section('Context and goal', j.story) +
    section('Today', j.today) +
    section('User concern', j.threat) +
    section('Success criteria', j.success) +
    section('Opportunity', j.delight) +
    (related.length ? '<h3>' + esc(t('Show on map')) + '</h3>' + related.map(ref).join('') : '') +
    sources(j)
  );
}
function openPanel(key, add = true) {
  const [type, id] = key.split(':');
  if (add) stack.push(key);
  let title, content;
  if (type === 'node') {
    title = activeView().tab;
    content = details(node(id));
  }
  if (type === 'job') {
    title = t('Task preview');
    content = jobContent(task(id));
  }
  if (type === 'jobs') {
    title = t('User tasks');
    content = ['Must', 'Should', null]
      .map((level) => {
        const list = jobs.filter((j) => (j.priority ?? null) === level);
        return list.length
          ? '<h3>' + esc(priority(list[0])) + ' · ' + list.length + '</h3>' + list.map(jobButton).join('')
          : '';
      })
      .join('');
  }
  if (type === 'scope') {
    title = t('Scope & decisions');
    content = scope
      .map(
        (s) =>
          '<h3>' +
          esc(s.title) +
          '</h3>' +
          s.items.map((it) => (typeof it === 'string' ? paragraph(it) : ref(it))).join(''),
      )
      .join('');
  }
  $('mt').textContent = title;
  $('body').innerHTML = content;
  $('back').hidden = stack.length < 2;
  if (!$('modal').open) $('modal').showModal();
  $('modal').scrollTop = 0;
  $('modal').querySelector('[data-do="close"]').focus({ preventScroll: true });
}
function closePanel() {
  stack = [];
  $('modal').close();
}

// Walk only the declared edges. Keep alternate branches separate at joins.
function highlight(id) {
  const seen = new Set();
  for (const direction of ['from', 'to']) {
    const visited = new Set(),
      queue = [id];
    while (queue.length) {
      const key = queue.pop();
      if (visited.has(key)) continue;
      visited.add(key);
      for (const e of activeView().links)
        if (e[direction] === key) {
          seen.add(e.from + ':' + e.to);
          queue.push(direction === 'from' ? e.to : e.from);
        }
    }
  }
  for (const el of $('viz').querySelectorAll('[data-edge-from]')) {
    el.classList.toggle('live', seen.has(el.dataset.edgeFrom + ':' + el.dataset.edgeTo));
  }
}
function pick(id, peek = false) {
  selected = id;
  for (const el of document.querySelectorAll('[data-id]')) {
    const on = el.dataset.id === id;
    el.classList.toggle('selected', on);
    el.setAttribute('aria-pressed', String(on));
  }
  for (const pair of document.querySelectorAll('.pair'))
    pair.classList.toggle('related-pair', Boolean(pair.querySelector('.selected')));
  highlight(id);
  $('side').innerHTML = details(node(id));
  $('side').scrollTop = 0;
  if (peek && compact()) openPanel('node:' + id);
  if (peek && !compact() && $('viz').querySelector('.graph') && zoom > 1) {
    $('viz').querySelector('.selected')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
}

function renderComparison(view) {
  const { before, after, pairs } = view.comparison;
  const card = (id, heading) => {
    const n = node(id);
    return (
      '<button data-id="' +
      id +
      '" class="compare-card ' +
      n.tone +
      '"><span class="compare-label">' +
      esc(heading) +
      '</span><span class="row">' +
      tile(n) +
      '<b>' +
      esc(n.label) +
      '</b></span>' +
      paragraph(n.sub) +
      '</button>'
    );
  };
  const left = before || t('Today'),
    right = after || t('Proposed');
  $('viz').innerHTML =
    '<div class="compare"><div class="comparison-head"><span>' +
    esc(left) +
    '</span><span>' +
    esc(right) +
    '</span></div>' +
    pairs
      .map(
        (pair) =>
          '<div class="pair"><strong>' +
          esc(pair.title) +
          '</strong>' +
          card(pair.before, left) +
          icon('right') +
          card(pair.after, right) +
          '</div>',
      )
      .join('') +
    '</div>';
}

// The workflow card skin keeps Archify's measured rectangles and routed
// arrows. Other layouts preserve native labels, swimlanes and annotations.
function skinCard(el, n) {
  const rect = el.querySelector('rect.c-mask');
  const { x, y, width: w, height: h } = rect.getBBox();
  el.setAttribute('transform', 'translate(' + x + ' ' + y + ')');
  el.innerHTML =
    '<rect class="outer" width="' +
    w +
    '" height="' +
    h +
    '" rx="11"/><rect x="12" y="10" width="22" height="22" rx="6" fill="var(--chip)"/>' +
    icon(n.icon, 'x="15" y="13" width="16" height="16" style="color:var(--accent)"') +
    '<text x="12" y="' +
    (n.sub ? h - 28 : h - 16) +
    '" font-weight="650" font-size="12.2" fill="var(--fg)">' +
    esc(n.label) +
    '</text>' +
    (n.sub
      ? '<text x="12" y="' + (h - 11) + '" font-size="10.2" fill="var(--sub)">' + esc(n.sub) + '</text>'
      : '') +
    '<path d="M' +
    (w - 20) +
    ' 16l4 4-4 4" fill="none" stroke="var(--sub)" stroke-width="1.25"/>';
  for (const label of el.querySelectorAll('text')) {
    if (label.getComputedTextLength() > w - 22) {
      label.setAttribute('textLength', w - 22);
      label.setAttribute('lengthAdjust', 'spacingAndGlyphs');
    }
  }
}
function renderGraph(view) {
  const box = $('viz');
  // Only the current SVG is mounted. Native marker IDs can safely repeat in other views.
  box.innerHTML = view.svg;
  const svg = box.querySelector('svg');
  svg.classList.add('graph', view.cards ? 'cards' : 'native');
  svg.setAttribute('role', 'group');
  svg
    .querySelectorAll(
      '[data-tree-toggle],[data-tree-expand-all],[data-tree-stack],style,script,foreignObject,rect[fill="url(#grid)"]',
    )
    .forEach((e) => e.remove());
  if (view.cards) {
    for (const el of svg.children)
      if (['rect', 'text'].includes(el.localName)) el.setAttribute('display', 'none');
  }
  for (const el of svg.querySelectorAll('[data-node-id]')) {
    const n = node(el.dataset.nodeId);
    el.classList.add('node', n.tone);
    el.dataset.id = n.id;
    el.setAttribute('aria-label', [n.label, n.sub, t(toneLabel[n.tone])].filter(Boolean).join(' · '));
    el.setAttribute('role', 'button');
    el.setAttribute('tabindex', '0');
    if (view.cards) skinCard(el, n);
  }
  if (view.cards || view.type === 'tree') {
    const r = svg.getBBox();
    if (r.width && r.height)
      svg.setAttribute('viewBox', [r.x - 16, r.y - 16, r.width + 32, r.height + 32].join(' '));
  }
  zoom = 1;
  setZoom(1);
  for (const marker of svg.querySelectorAll('marker')) marker.setAttribute('markerUnits', 'userSpaceOnUse');
}
function setZoom(value) {
  const svg = $('viz').querySelector('.graph');
  if (!svg) return;
  zoom = Math.max(1, Math.min(3, value));
  svg.style.width = zoom * 100 + '%';
  svg.style.maxHeight = zoom === 1 ? '' : 'none';
  $('viz').scrollTo(0, 0);
  $('zoom').querySelector('[data-do=minus]').disabled = zoom === 1;
  $('zoom').querySelector('[data-do=plus]').disabled = zoom === 3;
  if (zoom > 1) svg.querySelector('.selected')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}
function mobileNode(n) {
  return (
    '<button class="step ' +
    n.tone +
    '" data-id="' +
    n.id +
    '">' +
    tile(n) +
    '<span><b>' +
    esc(n.label) +
    '</b><small>' +
    esc(n.sub || t(toneLabel[n.tone])) +
    '</small></span>' +
    icon('right') +
    '</button>'
  );
}
function renderMobile(view, id) {
  const container = $('mobile');
  if (view.comparison) {
    container.replaceChildren();
    return;
  }
  const routes = view.routes;
  container.innerHTML =
    '<p class="instructions">' + esc(t('Select a step for details')) + '</p><div id="route"></div>';
  const showAll = () => {
    $('route').innerHTML = view.nodes
      .map((n) => {
        const adjacent = view.links
          .filter((l) => l.from === n.id || l.to === n.id)
          .map((l) => {
            const outgoing = l.from === n.id;
            return (
              esc(t(outgoing ? 'To' : 'From')) +
              ' · ' +
              esc(node(outgoing ? l.to : l.from).label) +
              (l.label ? ' · ' + esc(l.label) : '')
            );
          });
        return (
          mobileNode(n) +
          (adjacent.length ? '<div class="neighbors">' + adjacent.join('<br>') + '</div>' : '')
        );
      })
      .join('');
  };
  if (!routes.length) {
    showAll();
    return;
  }
  const select = document.createElement('select');
  select.setAttribute('aria-label', t('Explore a path'));
  for (const [i, r] of routes.entries()) select.add(new Option(r.label, i));
  select.add(new Option(t('Show all'), -1));
  container.prepend(select);
  select.value = routes.findIndex((r) => r.ids.includes(id));
  select.onchange = () => {
    const path = routes[select.value];
    if (!path) {
      showAll();
      return;
    }
    $('route').innerHTML = path.ids
      .map((key) => mobileNode(node(key)))
      .join('<div class="down">' + icon('down') + '</div>');
  };
  select.onchange();
}
function show(index, target, peek = false) {
  page = (index + views.length) % views.length;
  const view = activeView();
  const id = target || view.focus || view.nodes[0].id;
  $('title').textContent = view.title;
  $('summary').textContent = view.caption || '';
  $('tabs')
    .querySelectorAll('button')
    .forEach((b, i) => b.setAttribute('aria-current', String(i === page)));
  const tab = $('tabs').children[page];
  $('tabs').scrollLeft = tab.offsetLeft + tab.offsetWidth / 2 - $('tabs').clientWidth / 2;
  $('page').textContent = page + 1 + ' / ' + views.length;
  $('viz').classList.toggle('comparison', !!view.comparison);
  $('zoom').hidden = !!view.comparison;
  $('viz').scrollTo(0, 0);
  if (view.comparison) renderComparison(view);
  else if (phone.matches) $('viz').replaceChildren();
  else renderGraph(view);
  renderMobile(view, id);
  $('legend').innerHTML = [...new Set(view.nodes.map((n) => n.tone))]
    .map((style) => '<span><i class="tone-' + style + '"></i>' + esc(t(toneLabel[style])) + '</span>')
    .join('');
  pick(id, peek);
  try {
    history.replaceState(null, '', '#' + (page + 1));
  } catch {}
}

const phone = matchMedia('(max-width:740px)');
phone.addEventListener('change', () => {
  if (!activeView().comparison) show(page, selected);
});
function init() {
  for (const el of document.querySelectorAll('[data-text]')) el.textContent = t(el.dataset.text);
  for (const el of document.querySelectorAll('[data-label]'))
    el.setAttribute('aria-label', t(el.dataset.label));
  $('count').textContent = jobs.length;
  $('jobs').hidden = !jobs.length;
  $('scope').hidden = !scope.length;
  $('name').textContent = data.title;
  $('phase').textContent = data.phase || '';
  $('phase').hidden = !data.phase;
  $('description').textContent = data.summary || '';
  $('identity').textContent = [t('Discovery'), data.id].filter(Boolean).join(' · ');
  $('tabs').innerHTML = views
    .map(
      (v, i) =>
        '<button data-do="tab:' +
        i +
        '"><small>' +
        String(i + 1).padStart(2, '0') +
        '</small>' +
        esc(v.tab) +
        '</button>',
    )
    .join('');
  document.querySelector('.navkeys').hidden = document.querySelector('.keyhelp').hidden = views.length < 2;
  const load = () => {
    const i = Number(location.hash.slice(1));
    show(Number.isInteger(i) && i >= 1 && i <= views.length ? i - 1 : 0);
  };
  addEventListener('hashchange', () => {
    closePanel();
    load();
  });
  load();
}
$('modal').oncancel = () => {
  stack = [];
};
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-id],[data-do]');
  if (!el) {
    if (e.target === $('modal')) {
      const r = e.target.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
        closePanel();
    }
    return;
  }
  if (el.dataset.id) {
    pick(el.dataset.id, true);
    return;
  }
  const action = el.dataset.do,
    [cmd, i, id] = action.split(':');
  switch (cmd) {
    case 'close':
      closePanel();
      break;
    case 'back':
      stack.pop();
      openPanel(stack.at(-1), false);
      break;
    case 'jump':
      closePanel();
      show(
        views.findIndex((v) => v.id === i),
        id,
        true,
      );
      break;
    case 'tab':
      show(+i);
      break;
    case 'prev':
      show(page - 1);
      break;
    case 'next':
      show(page + 1);
      break;
    case 'fit':
      setZoom(1);
      break;
    case 'plus':
      setZoom(zoom + 0.5);
      break;
    case 'minus':
      setZoom(zoom - 0.5);
      break;
    default:
      openPanel(action);
  }
});
document.addEventListener('keydown', (e) => {
  if ($('modal').open || e.target.closest('select') || e.altKey || e.metaKey || e.ctrlKey) return;
  if ([' ', 'Enter'].includes(e.key) && e.target.matches('.node')) {
    e.preventDefault();
    pick(e.target.dataset.id, true);
  }
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
    e.preventDefault();
    show(page + (e.key === 'ArrowRight' ? 1 : -1));
    $('tabs').children[page].focus({ preventScroll: true });
  }
});
init();
