#!/usr/bin/env node

import { readFile, writeFile } from 'node:fs/promises';
import { extname, resolve } from 'node:path';
import process from 'node:process';

const PRINCIPLES = [
  "Don't make users think",
  'Less UI',
  'Less clicks',
  'No hidden logic',
];

const HELP = `
Build an interactive screenshot review HTML.

Usage:
  node scripts/build_review_html.mjs --input <review.json> --out <review.html>

Input schema:
{
  "title": "Review title",
  "locale": "en | zh-CN",
  "screenshot": "/absolute/path/to/screenshot.png",
  "pageGoal": "Short page goal; mark it provisional when inferred",
  "task": "Optional: a specific supplied user task",
  "conclusion": {
    "verdict": "Approval | Concern | Rejection",
    "reason": "Decisive reason copied from the direct review"
  },
  "userPath": {
    "journey": "Optional: expected multi-action, multi-state, or multi-screen path",
    "firstBlockage": "Optional: first point where the supplied design diverts"
  },
  "evidenceBoundary": "What was visible, performed, described, and unverified",
  "toVerify": [
    { "question": "Optional consequential uncertainty", "check": "What to observe to resolve it" }
  ],
  "placeholderNote": "Optional: one sentence naming the most visible placeholder-noise instance set aside",
  "findings": [
    {
      "id": 1,
      "kind": "principle | supplemental",
      "decision": "Concern | Rejection",
      "title": "Issue title",
      "problem": "The failure, its cause, and its anchor: location, observed state, visible or user-described",
      "principle": "Exactly one of the four public principles; omit for supplemental",
      "rationale": "Principle reason or evidence-grounded supplemental rationale",
      "wrongConclusion": "Optional: one evidence-supported mistaken conclusion",
      "impact": "Concrete user cost or qualified risk for the page goal or task",
      "targetState": "Optional: intended result when it needs separate explanation",
      "recommendation": "Specific correction or recommended direction",
      "tradeoff": "Optional trade-off when several valid solutions remain",
      "acceptanceCheck": "Observable task-specific check",
      "regions": [
        { "x": 10, "y": 20, "width": 30, "height": 15 }
      ]
    }
  ]
}

New reviews use pageGoal; task is optional. Legacy task-based reviews still render. A legacy hierarchyRead field is accepted but hidden.
Use userPath only when a multi-state sequence is needed to understand the findings.
Use toVerify only for consequential uncertainties; its items do not affect the verdict.
The problem field carries its own anchor; there is no separate evidence field.
Use placeholderNote only when the frame carried placeholder noise you set aside.
Put checked states and unverified outcomes in evidenceBoundary, after the findings. Legacy conclusion.scope is ignored.
Regions are optional; use an empty array for behavior-only evidence.
Region values are percentages from 0 to 100 relative to the screenshot.
The screenshot is embedded in the HTML. Local PNG, JPEG, GIF, WebP, SVG, and AVIF files are supported.
`;

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (token === '--help' || token === '-h') return { help: true };
    if (token === '--input' || token === '--out') {
      const value = argv[index + 1];
      if (!value || value.startsWith('--')) throw new Error(`Missing value for ${token}`);
      args[token.slice(2)] = value;
      index += 1;
      continue;
    }
    throw new Error(`Unknown argument: ${token}`);
  }
  if (!args.input || !args.out) throw new Error('Both --input and --out are required.');
  return args;
}

function assertString(value, path) {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new Error(`${path} must be a non-empty string.`);
  }
}

function assertNumber(value, path) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`${path} must be a finite number.`);
  }
}

function validateReview(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Input must be a JSON object.');
  }

  const review = { ...value, locale: value.locale ?? 'en' };
  assertString(review.title, 'title');
  assertString(review.screenshot, 'screenshot');
  if (review.pageGoal !== undefined) assertString(review.pageGoal, 'pageGoal');
  if (review.task !== undefined) assertString(review.task, 'task');
  if (review.pageGoal === undefined && review.task === undefined) {
    throw new Error('pageGoal is required for new reviews; legacy reviews may supply task.');
  }
  if (!['en', 'zh-CN'].includes(review.locale)) {
    throw new Error('locale must be en or zh-CN.');
  }

  if (!review.conclusion || typeof review.conclusion !== 'object' || Array.isArray(review.conclusion)) {
    throw new Error('conclusion must be an object.');
  }
  assertString(review.conclusion.verdict, 'conclusion.verdict');
  if (!['Approval', 'Concern', 'Rejection'].includes(review.conclusion.verdict)) {
    throw new Error('conclusion.verdict must be Approval, Concern, or Rejection.');
  }
  assertString(review.conclusion.reason, 'conclusion.reason');
  assertString(review.evidenceBoundary, 'evidenceBoundary');
  if (review.toVerify !== undefined) {
    if (!Array.isArray(review.toVerify)) throw new Error('toVerify must be an array when provided.');
    review.toVerify.forEach((item, index) => {
      if (!item || typeof item !== 'object' || Array.isArray(item)) {
        throw new Error(`toVerify[${index}] must be an object.`);
      }
      assertString(item.question, `toVerify[${index}].question`);
      assertString(item.check, `toVerify[${index}].check`);
    });
  }
  if (review.placeholderNote !== undefined) assertString(review.placeholderNote, 'placeholderNote');

  if (review.userPath !== undefined) {
    if (review.task === undefined) throw new Error('userPath requires task.');
    if (!review.userPath || typeof review.userPath !== 'object' || Array.isArray(review.userPath)) {
      throw new Error('userPath must be an object when provided.');
    }
    assertString(review.userPath.journey, 'userPath.journey');
    assertString(review.userPath.firstBlockage, 'userPath.firstBlockage');
  }

  if (!Array.isArray(review.findings)) throw new Error('findings must be an array.');
  let concernSeen = false;

  review.findings.forEach((finding, index) => {
    const base = `findings[${index}]`;
    if (!finding || typeof finding !== 'object' || Array.isArray(finding)) {
      throw new Error(`${base} must be an object.`);
    }
    if (finding.id !== index + 1) {
      throw new Error(`${base}.id must be ${index + 1} so IDs match issue-card order.`);
    }
    if (!['principle', 'supplemental'].includes(finding.kind)) {
      throw new Error(`${base}.kind must be principle or supplemental.`);
    }
    if (!['Concern', 'Rejection'].includes(finding.decision)) {
      throw new Error(`${base}.decision must be Concern or Rejection.`);
    }
    if (finding.decision === 'Concern') concernSeen = true;
    if (finding.decision === 'Rejection' && concernSeen) {
      throw new Error('Rejection findings must appear before Concern findings.');
    }

    [
      'title',
      'problem',
      'rationale',
      'recommendation',
      'acceptanceCheck',
    ].forEach((key) => assertString(finding[key], `${base}.${key}`));
    if (finding.targetState !== undefined) assertString(finding.targetState, `${base}.targetState`);
    if (finding.wrongConclusion !== undefined) {
      assertString(finding.wrongConclusion, `${base}.wrongConclusion`);
    }
    if (finding.impact !== undefined) {
      assertString(finding.impact, `${base}.impact`);
    } else {
      assertString(finding.taskImpact, `${base}.impact or ${base}.taskImpact`);
    }

    if (finding.kind === 'principle') {
      assertString(finding.principle, `${base}.principle`);
      if (!PRINCIPLES.includes(finding.principle)) {
        throw new Error(`${base}.principle must be exactly one of the four public principles.`);
      }
    } else if ('principle' in finding && finding.principle !== undefined && finding.principle !== null && finding.principle !== '') {
      throw new Error(`${base}.principle must be omitted for supplemental observations.`);
    }

    if (finding.tradeoff !== undefined) assertString(finding.tradeoff, `${base}.tradeoff`);

    const regions = finding.regions ?? [];
    if (!Array.isArray(regions)) throw new Error(`${base}.regions must be an array when provided.`);
    regions.forEach((region, regionIndex) => {
      const regionBase = `${base}.regions[${regionIndex}]`;
      if (!region || typeof region !== 'object' || Array.isArray(region)) {
        throw new Error(`${regionBase} must be an object.`);
      }
      ['x', 'y', 'width', 'height'].forEach((key) => assertNumber(region[key], `${regionBase}.${key}`));
      if (region.x < 0 || region.y < 0 || region.width <= 0 || region.height <= 0) {
        throw new Error(`${regionBase} must use non-negative x/y and positive width/height.`);
      }
      if (region.x + region.width > 100 || region.y + region.height > 100) {
        throw new Error(`${regionBase} must stay within the screenshot's 0–100% bounds.`);
      }
    });
  });

  const expectedVerdict = review.findings.some((finding) => finding.decision === 'Rejection')
    ? 'Rejection'
    : review.findings.length > 0
      ? 'Concern'
      : 'Approval';
  if (review.conclusion.verdict !== expectedVerdict) {
    throw new Error(`conclusion.verdict must be ${expectedVerdict} for the supplied findings.`);
  }

  return review;
}

function mimeFor(path) {
  const extension = extname(path).toLowerCase();
  const types = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
    '.svg': 'image/svg+xml',
    '.avif': 'image/avif',
  };
  const mime = types[extension];
  if (!mime) throw new Error(`Unsupported screenshot format: ${extension || '(none)'}`);
  return mime;
}

async function embedScreenshot(value, inputPath) {
  if (/^data:image\//.test(value)) return value;
  const screenshotPath = resolve(inputPath, '..', value);
  const bytes = await readFile(screenshotPath);
  return `data:${mimeFor(screenshotPath)};base64,${bytes.toString('base64')}`;
}

function safeJson(value) {
  return JSON.stringify(value).replaceAll('<', '\\u003c').replaceAll('>', '\\u003e').replaceAll('&', '\\u0026');
}

function escapeHtml(value) {
  return value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}

function renderHtml(review, screenshotData) {
  const { hierarchyRead, ...publicReview } = review;
  const payload = safeJson({ ...publicReview, screenshot: screenshotData });
  return `<!doctype html>
<html lang="${review.locale}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${escapeHtml(review.title)}</title>
  <style>
    :root { color-scheme: light; font-family: Inter, ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    * { box-sizing: border-box; }
    body { margin: 0; background: #f5f5f3; color: #171717; }
    button { font: inherit; }
    .page { width: min(1600px, 100%); margin: 0 auto; padding: 24px; }
    .header { margin-bottom: 20px; }
    .eyebrow { margin: 0 0 6px; color: #6b6b66; font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }
    h1 { margin: 0; font-size: clamp(24px, 3vw, 40px); line-height: 1.1; }
    .conclusion, .context-row { margin: 12px 0 0; max-width: 980px; color: #3e3e39; font-size: 16px; line-height: 1.55; }
    .verdict, .context-label { font-weight: 800; }
    .verdict.rejection { color: #b42318; }
    .verdict.concern { color: #9a6700; }
    .verdict.approval { color: #087443; }
    .layout { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(340px, .8fr); gap: 20px; align-items: start; }
    .canvas, .panel, .evidence-footer { border: 1px solid #deded9; border-radius: 16px; background: #fff; box-shadow: 0 10px 30px rgba(0,0,0,.06); }
    .canvas { padding: 12px; overflow: hidden; }
    .shot { position: relative; width: 100%; }
    .shot img { display: block; width: 100%; height: auto; border-radius: 8px; }
    .region { position: absolute; padding: 0; border: 4px solid #e11900; border-radius: 6px; background: rgba(225,25,0,.08); cursor: pointer; box-shadow: 0 0 0 2px rgba(255,255,255,.9), 0 0 0 5px rgba(225,25,0,.24); }
    .region:hover, .region:focus-visible, .region.active { background: rgba(225,25,0,.2); outline: none; }
    .marker { position: absolute; top: -18px; left: -18px; display: grid; place-items: center; width: 34px; height: 34px; border: 3px solid #fff; border-radius: 999px; background: #d31300; color: #fff; font-size: 15px; font-weight: 900; box-shadow: 0 3px 10px rgba(0,0,0,.32); }
    .panel { position: sticky; top: 16px; overflow: hidden; }
    .finding-nav { display: flex; gap: 8px; padding: 14px; overflow-x: auto; border-bottom: 1px solid #e8e8e3; }
    .finding-tab { flex: 0 0 auto; min-width: 40px; height: 38px; padding: 0 10px; border: 1px solid #d2d2cb; border-radius: 999px; background: #fff; color: #4d4d48; font-weight: 800; cursor: pointer; }
    .finding-tab:hover, .finding-tab:focus-visible, .finding-tab.active { border-color: #d31300; background: #d31300; color: #fff; outline: none; }
    .detail { padding: 20px; }
    .detail h2 { margin: 0; font-size: 22px; line-height: 1.3; }
    .meta { margin: 8px 0 18px; color: #6b6b66; font-size: 14px; font-weight: 700; line-height: 1.4; }
    .field { margin-top: 16px; }
    .field h3 { margin: 0 0 5px; color: #6b6b66; font-size: 12px; letter-spacing: .06em; text-transform: uppercase; }
    .field p { margin: 0; color: #30302d; font-size: 15px; line-height: 1.55; white-space: pre-wrap; }
    .empty { padding: 20px; color: #5d5d58; }
    .evidence-footer { margin-top: 20px; padding: 20px; }
    .evidence-footer h2 { margin: 0 0 8px; font-size: 18px; }
    .evidence-footer p { margin: 0; color: #40403c; line-height: 1.55; }
    @media (max-width: 900px) {
      .page { padding: 14px; }
      .layout { grid-template-columns: 1fr; }
      .panel { position: static; }
    }
  </style>
</head>
<body>
  <main class="page">
    <header class="header">
      <p class="eyebrow" id="eyebrow"></p>
      <h1 id="page-title"></h1>
      <p class="conclusion"><span class="verdict" id="verdict"></span> — <span id="reason"></span></p>
      <p class="context-row" id="page-goal-row" hidden><span class="context-label" id="page-goal-label"></span> <span id="page-goal"></span></p>
      <p class="context-row" id="task-row" hidden><span class="context-label" id="task-label"></span> <span id="task"></span></p>
      <div id="path-context" hidden>
        <p class="context-row"><span class="context-label" id="path-label"></span> <span id="journey"></span></p>
        <p class="context-row"><span class="context-label" id="blockage-label"></span> <span id="first-blockage"></span></p>
      </div>
    </header>
    <div class="layout">
      <section class="canvas" id="canvas">
        <div class="shot" id="shot">
          <img id="screenshot">
        </div>
      </section>
      <aside class="panel" id="panel">
        <nav class="finding-nav" id="finding-nav"></nav>
        <article class="detail" id="detail"></article>
      </aside>
    </div>
    <section class="evidence-footer" id="to-verify-section" aria-labelledby="to-verify-heading" hidden>
      <h2 id="to-verify-heading"></h2>
      <ul id="to-verify-list"></ul>
    </section>
    <section class="evidence-footer" id="placeholder-note-section" aria-labelledby="placeholder-note-heading" hidden>
      <h2 id="placeholder-note-heading"></h2>
      <p id="placeholder-note"></p>
    </section>
    <section class="evidence-footer" aria-labelledby="evidence-boundary-heading">
      <h2 id="evidence-boundary-heading"></h2>
      <p id="evidence-boundary"></p>
    </section>
  </main>
  <script>
    const review = ${payload};
    const copy = review.locale === 'zh-CN' ? {
      eyebrow: '设计评审',
      pageGoal: '页面目标：',
      task: '评审任务：',
      path: '用户路径：',
      blockage: '最先卡住的位置：',
      canvas: '带问题标记的界面截图',
      screenshot: '待评审的界面截图',
      panel: '评审问题',
      navigation: '问题编号',
      problem: '问题',
      impact: '对用户的影响',
      taskImpact: '对当前任务的影响',
      wrongConclusion: '用户可能认为',
      principleReason: '原则判断',
      supplementalReason: '判断依据',
      targetState: '目标状态',
      recommendation: '推荐改法',
      tradeoff: '取舍',
      acceptance: '怎么算改好了',
      evidenceBoundary: '这次看了什么、没看什么',
      toVerify: '待验证',
      placeholderNote: '示例数据说明',
      supplemental: '补充观察',
      empty: '未发现需要处理的问题。',
      decisions: { Rejection: '必须解决', Concern: '建议解决' },
      verdicts: { Approval: '当前未发现明显问题', Concern: '有问题建议改进', Rejection: '有关键问题需要解决' },
    } : {
      eyebrow: 'Design review',
      pageGoal: 'Page goal:',
      task: 'Review task:',
      path: 'User path:',
      blockage: 'First blockage:',
      canvas: 'Annotated interface screenshot',
      screenshot: 'Interface screenshot under review',
      panel: 'Review issues',
      navigation: 'Issue numbers',
      problem: 'Problem',
      impact: 'User impact',
      taskImpact: 'Task impact',
      wrongConclusion: 'User may conclude',
      principleReason: 'Principle judgment',
      supplementalReason: 'Supporting rationale',
      targetState: 'Target state',
      recommendation: 'Recommended change',
      tradeoff: 'Trade-off',
      acceptance: "How to tell it's fixed",
      evidenceBoundary: "What was and wasn't checked",
      toVerify: 'To verify',
      placeholderNote: 'Placeholder data note',
      supplemental: 'Supplemental observation',
      empty: 'No issues to address.',
      decisions: { Rejection: 'Must resolve', Concern: 'Should resolve' },
      verdicts: { Approval: 'No material issues found', Concern: 'Improvements recommended', Rejection: 'Key issues to resolve' },
    };

    const title = document.querySelector('#page-title');
    const verdict = document.querySelector('#verdict');
    const reason = document.querySelector('#reason');
    const task = document.querySelector('#task');
    const pathContext = document.querySelector('#path-context');
    const journey = document.querySelector('#journey');
    const firstBlockage = document.querySelector('#first-blockage');
    const screenshot = document.querySelector('#screenshot');
    const shot = document.querySelector('#shot');
    const nav = document.querySelector('#finding-nav');
    const detail = document.querySelector('#detail');

    document.querySelector('#eyebrow').textContent = copy.eyebrow;
    document.querySelector('#page-goal-label').textContent = copy.pageGoal;
    document.querySelector('#task-label').textContent = copy.task;
    document.querySelector('#path-label').textContent = copy.path;
    document.querySelector('#blockage-label').textContent = copy.blockage;
    document.querySelector('#evidence-boundary-heading').textContent = copy.evidenceBoundary;
    document.querySelector('#canvas').setAttribute('aria-label', copy.canvas);
    document.querySelector('#panel').setAttribute('aria-label', copy.panel);
    nav.setAttribute('aria-label', copy.navigation);
    screenshot.alt = copy.screenshot;

    title.textContent = review.title;
    const verdictText = copy.verdicts[review.conclusion.verdict];
    verdict.textContent = verdictText;
    verdict.classList.add(review.conclusion.verdict.toLowerCase());
    reason.textContent = review.conclusion.reason;
    if (review.pageGoal) {
      document.querySelector('#page-goal').textContent = review.pageGoal;
      document.querySelector('#page-goal-row').hidden = false;
    }
    if (review.task) {
      task.textContent = review.task;
      document.querySelector('#task-row').hidden = false;
    }
    screenshot.src = review.screenshot;
    document.querySelector('#evidence-boundary').textContent = review.evidenceBoundary;

    if (review.userPath) {
      journey.textContent = review.userPath.journey;
      firstBlockage.textContent = review.userPath.firstBlockage;
      pathContext.hidden = false;
    }

    if (review.toVerify?.length) {
      document.querySelector('#to-verify-heading').textContent = copy.toVerify;
      const list = document.querySelector('#to-verify-list');
      review.toVerify.forEach((item) => {
        const entry = document.createElement('li');
        const question = document.createElement('strong');
        question.textContent = item.question;
        entry.append(question, ' — ' + item.check);
        list.append(entry);
      });
      document.querySelector('#to-verify-section').hidden = false;
    }

    if (review.placeholderNote) {
      document.querySelector('#placeholder-note-heading').textContent = copy.placeholderNote;
      document.querySelector('#placeholder-note').textContent = review.placeholderNote;
      document.querySelector('#placeholder-note-section').hidden = false;
    }

    function addField(label, value) {
      const section = document.createElement('section');
      section.className = 'field';
      const heading = document.createElement('h3');
      heading.textContent = label;
      const text = document.createElement('p');
      text.textContent = value;
      section.append(heading, text);
      detail.append(section);
    }

    function selectFinding(id, focusDetail = false) {
      const finding = review.findings.find((item) => item.id === id);
      if (!finding) return;
      document.querySelectorAll('[data-finding-id]').forEach((element) => {
        const active = Number(element.dataset.findingId) === id;
        element.classList.toggle('active', active);
        if (element.matches('.finding-tab')) element.setAttribute('aria-current', active ? 'true' : 'false');
        if (element.matches('.region')) element.setAttribute('aria-pressed', active ? 'true' : 'false');
      });

      detail.replaceChildren();
      const heading = document.createElement('h2');
      heading.tabIndex = -1;
      heading.textContent = '#' + finding.id + ' ' + finding.title;
      detail.append(heading);

      const meta = document.createElement('p');
      meta.className = 'meta';
      const category = finding.kind === 'principle' ? finding.principle : copy.supplemental;
      meta.textContent = copy.decisions[finding.decision] + ' · ' + category;
      detail.append(meta);

      addField(copy.problem, finding.problem);
      addField(finding.kind === 'principle' ? copy.principleReason : copy.supplementalReason, finding.rationale);
      if (finding.wrongConclusion) addField(copy.wrongConclusion, finding.wrongConclusion);
      addField(finding.impact ? copy.impact : copy.taskImpact, finding.impact ?? finding.taskImpact);
      if (finding.targetState) addField(copy.targetState, finding.targetState);
      addField(copy.recommendation, finding.recommendation);
      if (finding.tradeoff) addField(copy.tradeoff, finding.tradeoff);
      addField(copy.acceptance, finding.acceptanceCheck);
      if (focusDetail) heading.focus();
    }

    review.findings.forEach((finding) => {
      const tab = document.createElement('button');
      tab.className = 'finding-tab';
      tab.type = 'button';
      tab.dataset.findingId = finding.id;
      tab.textContent = '#' + finding.id;
      tab.setAttribute('aria-label', copy.decisions[finding.decision] + ': ' + finding.title);
      tab.addEventListener('click', () => selectFinding(finding.id, true));
      nav.append(tab);

      (finding.regions ?? []).forEach((region) => {
        const markerRegion = document.createElement('button');
        markerRegion.className = 'region';
        markerRegion.type = 'button';
        markerRegion.dataset.findingId = finding.id;
        markerRegion.style.left = region.x + '%';
        markerRegion.style.top = region.y + '%';
        markerRegion.style.width = region.width + '%';
        markerRegion.style.height = region.height + '%';
        markerRegion.setAttribute('aria-label', '#' + finding.id + ': ' + finding.title);
        markerRegion.setAttribute('aria-pressed', 'false');
        const marker = document.createElement('span');
        marker.className = 'marker';
        marker.textContent = finding.id;
        marker.setAttribute('aria-hidden', 'true');
        markerRegion.append(marker);
        markerRegion.addEventListener('click', () => selectFinding(finding.id, true));
        shot.append(markerRegion);
      });
    });

    if (review.findings.length > 0) {
      selectFinding(review.findings[0].id);
    } else {
      nav.hidden = true;
      detail.innerHTML = '<p class="empty">' + copy.empty + '</p>';
    }
  </script>
</body>
</html>`;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    process.stdout.write(HELP);
    return;
  }
  const inputPath = resolve(args.input);
  const review = validateReview(JSON.parse(await readFile(inputPath, 'utf8')));
  const screenshotData = await embedScreenshot(review.screenshot, inputPath);
  await writeFile(resolve(args.out), renderHtml(review, screenshotData));
  process.stdout.write(`Created ${resolve(args.out)}\n`);
}

main().catch((error) => {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
});
