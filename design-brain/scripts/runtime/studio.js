/* Design Brain — Prototype Review Studio runtime.
 * Injected by scripts/studio.py between db-studio markers; do not edit inside a prototype.
 * Holds review tools only (scenario/state switching, JTBD check, pins, text expansion, hide).
 * It never contains product logic: the page reacts to data-db-scenario / data-db-state or the db:change event.
 */
(function () {
  "use strict";
  if (window.DesignBrainStudio) return;
  var doc = document;

  function readJSON(id) {
    var el = doc.getElementById(id);
    if (!el) return { __error: "missing #" + id };
    try { return JSON.parse(el.textContent); } catch (e) { return { __error: "#" + id + " is not valid JSON" }; }
  }
  var config = readJSON("db-studio-config");
  var meta = readJSON("db-meta");
  var KIND = config.kind === "wireframes" ? "wireframes" : "prototype";
  var FILE = typeof config.file === "string" ? config.file : "index.html";
  var STATE_LABELS = { normal: "Normal", empty: "Empty", error: "Error", "no-permission": "No permission", dense: "Dense", loading: "Loading" };
  var ALLOW = "prototype controls: scaffolding, not product UI";

  // ---------- storage (iframe sandboxes without allow-same-origin throw on localStorage) ----------
  var store = (function () {
    var ok = false;
    try { localStorage.setItem("__db_probe", "1"); localStorage.removeItem("__db_probe"); ok = true; } catch (e) { ok = false; }
    var prefix = "db-studio:" + location.pathname + ":";
    return {
      ok: ok,
      get: function (key, fallback) {
        if (!ok) return fallback;
        try { var v = localStorage.getItem(prefix + key); return v == null ? fallback : JSON.parse(v); } catch (e) { return fallback; }
      },
      set: function (key, value) {
        if (!ok) return;
        try { localStorage.setItem(prefix + key, JSON.stringify(value)); } catch (e) { /* quota or sandbox */ }
      }
    };
  })();

  // ---------- helpers ----------
  function h(tag, attrs, kids) {
    var el = doc.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else if (k === "text") el.textContent = v;
      else el.setAttribute(k, v === true ? "" : v);
    });
    (kids || []).forEach(function (c) { if (c != null) el.appendChild(typeof c === "string" ? doc.createTextNode(c) : c); });
    return el;
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function makeHost(id, parent) {
    var host = doc.createElement("div");
    if (id) host.id = id; else host.className = "db-studio-footer";
    host.setAttribute("data-proto-controls", "");
    host.setAttribute("zk-allow-custom", ALLOW);
    var root = host.attachShadow({ mode: "open" });
    var tpl = doc.getElementById("db-studio-style");
    if (tpl && tpl.content) root.appendChild(tpl.content.cloneNode(true));
    (parent || doc.body).appendChild(host);
    return { host: host, root: root };
  }
  function isOurs(node) {
    for (var n = node; n; n = n.parentNode || n.host) {
      if (n.nodeType === 1 && n.hasAttribute && n.hasAttribute("data-proto-controls")) return true;
    }
    return false;
  }
  function isEditable(ev) {
    var path = ev.composedPath ? ev.composedPath() : [ev.target];
    for (var i = 0; i < path.length; i++) {
      var n = path[i];
      if (!n || n.nodeType !== 1) continue;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(n.tagName) || n.isContentEditable) return true;
    }
    return false;
  }
  function copyText(text) {
    function fallback() {
      var ta = h("textarea", { style: "position:fixed;top:-1000px;opacity:0" });
      ta.value = text; doc.body.appendChild(ta); ta.select();
      var ok = false;
      try { ok = doc.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
      return ok;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallback(); });
    }
    return Promise.resolve(fallback());
  }
  function download(name, text) {
    try {
      var url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      var a = h("a", { href: url, download: name });
      doc.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    } catch (e) { /* downloads blocked */ }
  }
  // Shows the result of a copy; when the clipboard is blocked, shows the text for manual copying.
  function copyInto(container, text, okMsg) {
    copyText(text).then(function (ok) {
      var old = container.querySelector(".note, textarea.manual");
      while (old) { old.remove(); old = container.querySelector(".note, textarea.manual"); }
      if (ok) container.appendChild(h("div", { class: "note", text: okMsg }));
      else {
        container.appendChild(h("div", { class: "note", text: "Clipboard blocked — select and copy:" }));
        var ta = h("textarea", { class: "manual", readonly: true });
        ta.value = text; container.appendChild(ta); ta.select();
      }
    });
  }
  var hidden = false;
  var hideListeners = [];
  function setHidden(v) { hidden = v; hideListeners.forEach(function (fn) { fn(); }); }
  doc.addEventListener("keydown", function (ev) {
    if (ev.defaultPrevented || ev.metaKey || ev.ctrlKey || ev.altKey || isEditable(ev)) return;
    if (ev.key === "h" || ev.key === "H") { setHidden(!hidden); ev.preventDefault(); }
  });
  function padBody(side, px) {
    var prop = "padding-" + side;
    var body = doc.body;
    if (body.__dbPad == null) body.__dbPad = {};
    if (body.__dbPad[side] == null) {
      body.__dbPad[side] = { inline: body.style.getPropertyValue(prop), computed: getComputedStyle(body).getPropertyValue(prop) || "0px" };
    }
    var orig = body.__dbPad[side];
    if (px) body.style.setProperty(prop, "calc(" + orig.computed + " + " + px + "px)");
    else body.style.setProperty(prop, orig.inline);
    doc.documentElement.style.setProperty("--db-studio-" + side, (px || 0) + "px");
    // Pages that fix the body to the window height (ZoomKit: html, body { height: 100% }) would grow by the bar's
    // height; border-box keeps the padding inside that height. No effect on a body with automatic height.
    if (body.__dbBox == null) body.__dbBox = body.style.getPropertyValue("box-sizing");
    body.__dbPad[side].on = !!px;
    var anyPad = Object.keys(body.__dbPad).some(function (k) { return body.__dbPad[k].on; });
    body.style.setProperty("box-sizing", anyPad ? "border-box" : body.__dbBox);
  }

  if (KIND === "wireframes") initWireframes(); else initPrototype();

  // =====================================================================================
  // Prototype studio
  // =====================================================================================
  function initPrototype() {
    var metaError = meta.__error || (!Array.isArray(meta.jobs) || !Array.isArray(meta.scenarios) ? "db-meta needs jobs and scenarios" : "");
    var jobs = Array.isArray(meta.jobs) ? meta.jobs : [];
    var scenarios = Array.isArray(meta.scenarios) && meta.scenarios.length ? meta.scenarios : [{ id: "main", label: "Main flow" }];
    var states = (Array.isArray(meta.states) && meta.states.length ? meta.states : ["state:normal"]).map(function (s) { return String(s).replace(/^state:/, ""); });
    var canvas = doc.getElementById("product-canvas");
    if (!canvas) { canvas = doc.body; metaError = metaError || "add <main id=\"product-canvas\"> around the product UI"; }

    var ui = { scenario: scenarios[0].id, state: scenarios[0].state ? scenarios[0].state.replace(/^state:/, "") : states[0], step: scenarios[0].step || "", drawer: null, pinMode: false, expand: false, highlight: null };
    var pins = store.get("pins", []);
    var jtbd = store.get("jtbd", {});
    var listeners = [];
    var pageErrors = [];
    window.addEventListener("error", function (ev) { pageErrors.push(String(ev.message || ev.error || "Script error")); });
    window.addEventListener("unhandledrejection", function (ev) { pageErrors.push("Unhandled rejection: " + String(ev.reason && ev.reason.message || ev.reason)); });

    var bar = makeHost("db-studio-bar");
    var layer = makeHost("db-studio-pins");

    function scenarioById(id) { for (var i = 0; i < scenarios.length; i++) if (scenarios[i].id === id) return scenarios[i]; return null; }
    function contextLabel(scId, st) {
      var sc = scenarioById(scId);
      return (sc ? sc.label : scId) + " · " + (STATE_LABELS[st] || st);
    }

    function apply(fire) {
      canvas.setAttribute("data-db-scenario", ui.scenario);
      canvas.setAttribute("data-db-state", ui.state);
      doc.documentElement.setAttribute("data-db-scenario", ui.scenario);
      doc.documentElement.setAttribute("data-db-state", ui.state);
      if (fire) {
        var detail = { scenario: ui.scenario, state: ui.state };
        window.dispatchEvent(new CustomEvent("db:change", { detail: detail }));
        listeners.forEach(function (fn) { try { fn(detail); } catch (e) { pageErrors.push(String(e && e.message || e)); console.error(e); } });
      }
      renderBar();
      schedulePins();
    }
    function setScenario(id) {
      var sc = scenarioById(id);
      if (!sc) return;
      ui.scenario = id;
      ui.state = sc.state ? sc.state.replace(/^state:/, "") : states[0];
      ui.step = sc.step || ui.step;
      apply(true);
    }
    function setState(id) {
      id = String(id).replace(/^state:/, "");
      if (states.indexOf(id) === -1) return;
      ui.state = id;
      apply(true);
    }

    // ---------- JTBD ----------
    function jtbdItems() {
      var items = [];
      jobs.forEach(function (j) {
        (j.criteria || []).forEach(function (c, i) { items.push(j.id + ":c" + i); });
        if (j.threat) items.push(j.id + ":threat");
      });
      return items;
    }
    function jtbdCount() {
      var items = jtbdItems();
      return items.filter(function (k) { return jtbd[k]; }).length + "/" + items.length;
    }

    // ---------- bar ----------
    function btn(label, onclick, pressed, title) {
      return h("button", { type: "button", onclick: onclick, "aria-pressed": pressed == null ? null : String(!!pressed), title: title || null, text: label });
    }
    function renderBar() {
      var root = bar.root;
      Array.prototype.slice.call(root.children).forEach(function (c) { if (c.tagName !== "STYLE") c.remove(); });
      if (hidden) {
        root.appendChild(btn("Show controls", function () { setHidden(false); }, null, "Show prototype controls (H)"));
        root.lastChild.className = "show";
        return;
      }
      var select = h("select", { "aria-label": "Scenario", onchange: function (e) { setScenario(e.target.value); } },
        scenarios.map(function (s) { var o = h("option", { value: s.id, text: s.label }); if (s.id === ui.scenario) o.selected = true; return o; }));
      var seg = h("div", { class: "seg", role: "group", "aria-label": "State preset" },
        states.map(function (s) { return btn(STATE_LABELS[s] || s, function () { setState(s); }, ui.state === s); }));
      root.appendChild(h("div", { class: "bar", role: "toolbar", "aria-label": "Prototype controls" }, [
        h("span", { class: "brand", text: "Prototype controls" }),
        ui.step ? h("span", { class: "step", title: ui.step, text: ui.step }) : null,
        h("div", { class: "grp" }, [h("span", { class: "lbl", text: "Scenario" }), select]),
        states.length > 1 ? h("div", { class: "grp" }, [h("span", { class: "lbl", text: "State" }), seg]) : null,
        metaError ? h("span", { class: "err", text: "⚠ " + metaError }) : null,
        h("span", { class: "spacer" }),
        btn("JTBD " + jtbdCount(), function () { toggleDrawer("jtbd"); }, ui.drawer === "jtbd"),
        btn("Pin comment", function () { setPinMode(!ui.pinMode); }, ui.pinMode, "Click the product to drop a numbered pin"),
        btn("Pins (" + pins.length + ")", function () { toggleDrawer("pins"); }, ui.drawer === "pins"),
        btn("+35% text", function () { setExpand(!ui.expand); }, ui.expand, "Lengthen every text by ~35% to test translated copy"),
        btn(ui.auditing ? "Checking…" : "Self-check", runAuditFromBar, ui.drawer === "audit", "Switch through every scenario and state, with and without +35% text, and list layout problems"),
        btn("Hide (H)", function () { setHidden(true); })
      ]));
      if (ui.drawer === "jtbd") root.appendChild(renderJtbd());
      if (ui.drawer === "pins") root.appendChild(renderPinsDrawer());
      if (ui.drawer === "audit" && lastAudit) root.appendChild(renderAuditDrawer());
      if (ui.pinMode) root.appendChild(h("div", { class: "pinmode-hint", text: "Click anywhere on the product to pin a comment · Esc to stop" }));
    }
    function toggleDrawer(name) { ui.drawer = ui.drawer === name ? null : name; renderBar(); }

    function renderJtbd() {
      var kids = [h("h3", { text: "JTBD self-check" })];
      if (!jobs.length) kids.push(h("div", { class: "muted", text: "No jobs in db-meta." }));
      jobs.forEach(function (j) {
        var rows = [h("div", {}, [h("span", { class: "tag", text: j.id + " · " + (j.priority || "Must") + " " }), j.story || ""])];
        (j.criteria || []).forEach(function (c, i) { rows.push(checkRow(j.id + ":c" + i, c, "")); });
        if (j.threat) rows.push(checkRow(j.id + ":threat", "Threat answered: " + j.threat, " threat"));
        kids.push(h("div", { class: "job" }, rows));
      });
      if (!store.ok) kids.push(h("div", { class: "muted", text: "Checks are not saved in this view." }));
      return h("div", { class: "drawer", role: "dialog", "aria-label": "JTBD self-check" }, kids);
    }
    function checkRow(key, text, extra) {
      var box = h("input", { type: "checkbox", onchange: function (e) { jtbd[key] = e.target.checked; store.set("jtbd", jtbd); renderBar(); } });
      box.checked = !!jtbd[key];
      return h("label", { class: "check" + extra }, [box, h("span", { text: text })]);
    }

    // ---------- pins ----------
    var INTERACTIVE = "a,button,input,select,textarea,summary,label,[role=button],[role=tab],[role=link],[role=checkbox],[role=switch],[role=menuitem],[onclick],[tabindex]";
    function slug(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 24); }
    function assignIds() {
      var used = {};
      Array.prototype.forEach.call(canvas.querySelectorAll("[data-db-id]"), function (el) { used[el.getAttribute("data-db-id")] = true; });
      Array.prototype.forEach.call(canvas.querySelectorAll(INTERACTIVE), function (el) {
        if (el.hasAttribute("data-db-id") || isOurs(el)) return;
        var base = "auto-" + el.tagName.toLowerCase() + "-" + (slug(el.getAttribute("aria-label") || el.textContent || el.getAttribute("placeholder") || el.getAttribute("name")) || "x");
        var id = base, n = 2;
        while (used[id]) id = base + "-" + n++;
        used[id] = true;
        el.setAttribute("data-db-id", id);
      });
    }
    function safeAnchor(id) { return String(id).replace(/[^A-Za-z0-9-]/g, "-").slice(0, 40) || "canvas"; }
    function anchorEl(anchor) {
      if (anchor === "canvas") return canvas;
      var all = canvas.querySelectorAll("[data-db-id]");
      for (var i = 0; i < all.length; i++) if (safeAnchor(all[i].getAttribute("data-db-id")) === anchor) return all[i];
      return null;
    }
    function pinSource(p) { return FILE + "#pin-" + p.n + ":at." + p.anchor + ":x" + p.x + ":y" + p.y + ":s." + p.state; }
    function pinSummary(p) { return ("[" + contextLabel(p.scenario, p.state) + "] " + p.comment).slice(0, 240); }
    function exportJSON() {
      return JSON.stringify(pins.map(function (p) { return { source_type: "Prototype pin", source: pinSource(p), summary: pinSummary(p) }; }), null, 2);
    }

    function setPinMode(on) { ui.pinMode = on; closePopover(); renderBar(); }
    function blockIfPinning(ev) {
      if (!ui.pinMode || hidden || isOurs(ev.target) || !canvas.contains(ev.target)) return false;
      ev.preventDefault(); ev.stopPropagation();
      return true;
    }
    ["pointerdown", "mousedown", "mouseup", "pointerup", "submit", "dblclick"].forEach(function (type) {
      doc.addEventListener(type, blockIfPinning, true);
    });
    doc.addEventListener("click", function (ev) {
      if (!blockIfPinning(ev)) return;
      assignIds();
      var el = ev.target.closest ? ev.target.closest("[data-db-id]") : null;
      if (el && !canvas.contains(el)) el = null;
      var target = el || canvas;
      var r = target.getBoundingClientRect();
      var x = r.width ? Math.min(100, Math.max(0, (ev.clientX - r.left) / r.width * 100)) : 0;
      var y = r.height ? Math.min(100, Math.max(0, (ev.clientY - r.top) / r.height * 100)) : 0;
      openPopover({ anchor: el ? safeAnchor(el.getAttribute("data-db-id")) : "canvas", x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10, scenario: ui.scenario, state: ui.state }, ev.clientX, ev.clientY);
    }, true);
    doc.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape") return;
      if (popover) closePopover(); else if (ui.pinMode) setPinMode(false); else if (ui.drawer) toggleDrawer(ui.drawer);
    });

    var popover = null;
    function closePopover() { if (popover) { popover.remove(); popover = null; } }
    function openPopover(draft, cx, cy) {
      closePopover();
      var ta = h("textarea", { maxlength: "220", placeholder: "What should change here?", "aria-label": "Pin comment" });
      function save() {
        var text = ta.value.trim().replace(/\s+/g, " ");
        if (!text) { ta.focus(); return; }
        var n = pins.reduce(function (m, p) { return Math.max(m, p.n); }, 0) + 1;
        draft.n = n; draft.comment = text;
        pins.push(draft); store.set("pins", pins);
        closePopover(); renderBar(); schedulePins();
      }
      ta.addEventListener("keydown", function (e) { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) save(); });
      popover = h("div", { class: "pop", role: "dialog", "aria-label": "New pin" }, [
        h("div", { class: "muted", text: "[" + contextLabel(draft.scenario, draft.state) + "] on " + draft.anchor }),
        ta,
        h("div", { class: "actions" }, [btn("Save pin", save), btn("Cancel", closePopover)])
      ]);
      popover.style.left = Math.max(8, Math.min(window.innerWidth - 296, cx + 12)) + "px";
      popover.style.top = Math.max(52, Math.min(window.innerHeight - 180, cy + 12)) + "px";
      layer.root.appendChild(popover);
      ta.focus();
    }

    function renderPinsDrawer() {
      var box = h("div", { class: "drawer", role: "dialog", "aria-label": "Pins" }, [h("h3", { text: "Pins (" + pins.length + ")" })]);
      if (!pins.length) box.appendChild(h("div", { class: "muted", text: "Turn on Pin comment, then click the product." }));
      pins.forEach(function (p) {
        box.appendChild(h("div", { class: "row" + (ui.highlight === p.n ? " hl" : "") }, [
          h("span", { class: "txt", text: "#" + p.n + " " + pinSummary(p) }),
          btn("Go", function () { goToPin(p); }),
          btn("Delete", function () {
            pins = pins.filter(function (q) { return q.n !== p.n; }); store.set("pins", pins); renderBar(); schedulePins();
          })
        ]));
      });
      var actions = h("div", { class: "actions" }, [
        btn("Export feedback JSON", function () {
          var text = exportJSON();
          download("prototype-pins.json", text);
          copyInto(box, text, "✓ Copied JSON for workbench.py feedback --import");
        }),
        btn("Copy for AI", function () {
          copyInto(box, "Import these prototype pins into review-feedback.md (workbench.py feedback --import), then run Apply Delta.\n\n" + exportJSON(), "✓ Copied — paste into Claude or Codex");
        })
      ]);
      if (!pins.length) Array.prototype.forEach.call(actions.children, function (b) { b.disabled = true; });
      box.appendChild(actions);
      if (!store.ok) box.appendChild(h("div", { class: "muted", text: "Pins are not saved across reloads in this view — export them before closing." }));
      return box;
    }
    function goToPin(p) {
      ui.highlight = p.n;
      if (p.scenario !== ui.scenario && scenarioById(p.scenario)) ui.scenario = p.scenario;
      if (p.state !== ui.state && states.indexOf(p.state) !== -1) ui.state = p.state;
      apply(true);
      var el = anchorEl(p.anchor);
      if (el && el.scrollIntoView) el.scrollIntoView({ block: "center" });
    }

    var raf = 0;
    function schedulePins() { if (!raf) raf = requestAnimationFrame(function () { raf = 0; renderPins(); }); }
    function renderPins() {
      Array.prototype.slice.call(layer.root.querySelectorAll(".pin")).forEach(function (n) { n.remove(); });
      layer.host.hidden = hidden;
      if (hidden) return;
      assignIds();
      pins.forEach(function (p) {
        var el = anchorEl(p.anchor);
        if (!el) return;
        var r = el.getBoundingClientRect();
        if (!r.width && !r.height) return;
        var dot = h("button", { type: "button", class: "pin" + (ui.highlight === p.n ? " hl" : ""), title: pinSummary(p), text: String(p.n),
          onclick: function () { ui.highlight = p.n; ui.drawer = "pins"; renderBar(); schedulePins(); } });
        dot.style.left = (r.left + r.width * p.x / 100) + "px";
        dot.style.top = (r.top + r.height * p.y / 100) + "px";
        layer.root.appendChild(dot);
      });
    }
    window.addEventListener("resize", schedulePins);
    doc.addEventListener("scroll", schedulePins, true);

    // ---------- +35% text expansion (pseudo-localization) ----------
    var FILL = "ẽxpàñdéd ţřåñşľàţîöñ ţêxţ ";
    var expanded = new Map();
    var expandedAttrs = new Map();
    var mutating = false;
    function skipText(node) {
      var p = node.parentNode;
      return !p || /^(SCRIPT|STYLE|TEXTAREA|NOSCRIPT)$/.test(p.nodeName) || isOurs(p);
    }
    function grow(text) {
      var m = /^([\s\S]*?)(\s*)$/.exec(text);
      var core = m[1];
      if (!core.trim()) return text;
      var extra = Math.max(2, Math.ceil(core.trim().length * 0.35));
      var pad = "";
      while (pad.length < extra) pad += FILL;
      return core + " " + pad.slice(0, extra).trim() + m[2];
    }
    function expandText(node) {
      if (skipText(node)) return;
      var rec = expanded.get(node);
      if (rec && node.nodeValue === rec.exp) return;
      var orig = node.nodeValue;
      var exp = grow(orig);
      if (exp === orig) return;
      expanded.set(node, { orig: orig, exp: exp });
      node.nodeValue = exp;
    }
    function expandAttrs(el) {
      if (!el.getAttribute || isOurs(el)) return;
      var ph = el.getAttribute("placeholder");
      if (ph == null) return;
      var rec = expandedAttrs.get(el);
      if (rec && ph === rec.exp) return;
      var exp = grow(ph);
      expandedAttrs.set(el, { orig: ph, exp: exp });
      el.setAttribute("placeholder", exp);
    }
    function expandAll(rootNode) {
      mutating = true;
      if (rootNode.nodeType === 3) expandText(rootNode);
      else if (rootNode.nodeType === 1) {
        var walker = doc.createTreeWalker(rootNode, NodeFilter.SHOW_TEXT);
        var batch = [];
        while (walker.nextNode()) batch.push(walker.currentNode);
        batch.forEach(expandText);
        expandAttrs(rootNode);
        Array.prototype.forEach.call(rootNode.querySelectorAll("[placeholder]"), expandAttrs);
      }
      mutating = false;
    }
    function restoreAll() {
      mutating = true;
      expanded.forEach(function (rec, node) { if (node.nodeValue === rec.exp) node.nodeValue = rec.orig; });
      expandedAttrs.forEach(function (rec, el) { if (el.getAttribute("placeholder") === rec.exp) el.setAttribute("placeholder", rec.orig); });
      expanded.clear(); expandedAttrs.clear();
      mutating = false;
    }
    function setExpand(on) {
      ui.expand = on;
      if (on) expandAll(canvas); else restoreAll();
      renderBar(); schedulePins();
    }
    new MutationObserver(function (records) {
      records = records.filter(function (rec) { return !isOurs(rec.target); });
      if (!records.length) return;
      schedulePins();
      if (!ui.expand || mutating) return;
      records.forEach(function (rec) {
        if (rec.type === "characterData") expandAll(rec.target);
        else if (rec.type === "attributes") expandAttrs(rec.target);
        else Array.prototype.forEach.call(rec.addedNodes, expandAll);
      });
    }).observe(canvas, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["placeholder", "class", "style", "hidden"] });

    hideListeners.push(function () {
      if (hidden) { ui.pinMode = false; closePopover(); }
      padBody("top", hidden ? 0 : 44);
      renderBar(); schedulePins();
    });

    // ---------- self-check (layout audit across scenarios x states, with and without +35%) ----------
    var lastAudit = null;
    function describe(el) {
      var id = el.getAttribute("data-db-id");
      if (id) return '[data-db-id="' + id + '"]';
      var s = el.tagName.toLowerCase();
      if (el.id) s += "#" + el.id;
      else if (el.classList && el.classList.length) s += "." + Array.prototype.slice.call(el.classList, 0, 2).join(".");
      var t = (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 32);
      return t ? s + ' "' + t + '"' : s;
    }
    function visible(el, cs) {
      if (cs.display === "none" || cs.visibility === "hidden") return false;
      var r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    }
    function scrollsX(cs) { return cs.overflowX === "auto" || cs.overflowX === "scroll"; }
    function clipsX(cs) { return cs.overflowX === "hidden" || cs.overflowX === "clip"; }
    function clipsY(cs) { return cs.overflowY === "hidden" || cs.overflowY === "clip"; }
    var CONTROL = "button, a[href], [role=button], [role=tab], [role=menuitem], label, select, summary";
    function snapshot() {
      // What a reviewer would see: visible text plus the shape of the visible tree.
      var count = 0;
      Array.prototype.forEach.call(canvas.querySelectorAll("*"), function (el) { if (el.getClientRects().length) count++; });
      return (canvas.innerText || "").replace(/\s+/g, " ").trim() + "|" + count;
    }
    function measure(found, where) {
      var vw = doc.documentElement.clientWidth;
      if (doc.documentElement.scrollWidth > vw + 1) {
        found("error", "page-overflow", "page", "The page scrolls sideways: content is " + (doc.documentElement.scrollWidth - vw) + "px wider than the window.", where);
      }
      if (!(canvas.innerText || "").trim()) found("error", "empty", "#product-canvas", "Nothing is shown.", where);
      var els = Array.prototype.slice.call(canvas.querySelectorAll("*"), 0, 4000);
      var reported = new Set();
      els.forEach(function (el) {
        if (isOurs(el)) return;
        var cs = getComputedStyle(el);
        if (!visible(el, cs)) return;
        var r = el.getBoundingClientRect();
        // Leaves the window sideways, unless an ancestor scrolls or clips it (that ancestor is reported instead).
        if (r.right > vw + 1 || r.left < -1) {
          var a = el.parentElement, contained = false;
          while (a && a !== doc.body) {
            if (reported.has(a)) { contained = true; break; }
            var acs = getComputedStyle(a);
            if (scrollsX(acs) || clipsX(acs)) { contained = true; break; }
            a = a.parentElement;
          }
          if (!contained) { reported.add(el); found("error", "offscreen", describe(el), "Runs " + Math.round(r.right > vw + 1 ? r.right - vw : -r.left) + "px outside the window.", where); }
        }
        // Content cut off by its own box without an ellipsis.
        if (clipsX(cs) && el.scrollWidth > el.clientWidth + 1 && cs.textOverflow !== "ellipsis") {
          found("error", "clipped", describe(el), "Content is cut off on the side (" + (el.scrollWidth - el.clientWidth) + "px hidden).", where);
        } else if (clipsY(cs) && el.scrollHeight > el.clientHeight + 1 && !scrollsX(cs) && cs.overflowY !== "auto" && cs.overflowY !== "scroll") {
          found("error", "clipped", describe(el), "Content is cut off at the bottom (" + (el.scrollHeight - el.clientHeight) + "px hidden).", where);
        }
        // A control whose text spills out of it.
        if (el.matches(CONTROL) && !clipsX(cs) && el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
          found("error", "spill", describe(el), "Text spills " + (el.scrollWidth - el.clientWidth) + "px out of the control.", where);
        }
      });
    }
    function audit(options) {
      options = options || {};
      var before = { scenario: ui.scenario, state: ui.state, expand: ui.expand };
      var errorsBefore = pageErrors.length;
      var byKey = {}, list = [], combos = 0;
      function found(level, type, target, detail, where) {
        // Report a problem once: if it already shows with normal text, +35% did not cause it.
        if (where.text !== "normal text" && byKey[type + "|" + target + "|normal text"]) return;
        var key = type + "|" + target + "|" + where.text;
        if (!byKey[key]) { byKey[key] = { level: level, type: type, target: target, detail: detail, text: where.text, where: [] }; list.push(byKey[key]); }
        byKey[key].where.push(where.label);
      }
      var pairs = [];
      scenarios.forEach(function (sc) { states.forEach(function (st) { pairs.push([sc, st]); }); });
      var tick = function () { return Promise.resolve(); }; // microtasks only: timers stall in background tabs
      var settle = options.settleMs > 0 ? function () { return new Promise(function (r) { setTimeout(r, options.settleMs); }); } : tick;
      var seen = {};
      function pass(expand) {
        if (ui.expand !== expand) setExpand(expand);
        return pairs.reduce(function (chain, pair) {
          return chain.then(function () {
            ui.scenario = pair[0].id; ui.state = pair[1]; ui.step = pair[0].step || ui.step;
            var errs = pageErrors.length;
            apply(true);
            return settle().then(tick).then(function () {
              combos++;
              var where = { label: contextLabel(pair[0].id, pair[1]), text: expand ? "+35% text" : "normal text" };
              pageErrors.slice(errs).forEach(function (msg) { found("error", "script-error", "page", msg, where); });
              measure(found, where);
              if (!expand) seen[pair[0].id + "|" + pair[1]] = snapshot();
            });
          });
        }, Promise.resolve());
      }
      return pass(false).then(function () { return pass(true); }).then(function () {
        scenarios.forEach(function (sc) {
          var base = sc.state ? sc.state.replace(/^state:/, "") : states[0];
          states.forEach(function (st) {
            if (st !== base && seen[sc.id + "|" + st] === seen[sc.id + "|" + base]) {
              found("warning", "same-as-default", "#product-canvas", "Looks exactly like " + (STATE_LABELS[base] || base) + "; this state may not be built.", { label: contextLabel(sc.id, st), text: "normal text" });
            }
          });
        });
        var vw = doc.documentElement.clientWidth;
        var notes = [];
        if (Math.abs(window.innerWidth - 1280) > 16) notes.push("The window is " + window.innerWidth + "px wide; resize it to 1280 for the width check.");
        var earlier = pageErrors.slice(0, errorsBefore).filter(function (m, i, all) { return all.indexOf(m) === i; });
        if (earlier.length) notes.push("Script errors before the check (on load or while clicking): " + earlier.slice(0, 3).join(" | "));
        pageErrors.length = errorsBefore; // errors the check itself triggered are already findings
        ui.scenario = before.scenario; ui.state = before.state;
        if (ui.expand !== before.expand) setExpand(before.expand);
        apply(true);
        var errors = list.filter(function (f) { return f.level === "error"; }).length;
        lastAudit = {
          ok: errors === 0, viewport: { width: window.innerWidth, contentWidth: vw }, combinations: combos,
          errors: errors, warnings: list.length - errors, notes: notes,
          findings: list.slice(0, 60).map(function (f) { return { level: f.level, type: f.type, target: f.target, detail: f.detail, text: f.text, where: f.where.slice(0, 6), count: f.where.length }; })
        };
        lastAudit.report = auditText(lastAudit);
        return lastAudit;
      });
    }
    function auditText(a) {
      var lines = ["Self-check: " + (a.ok ? "PASS" : "FAIL") + " · " + a.errors + " error(s), " + a.warnings + " warning(s) · " + a.combinations + " views at " + a.viewport.width + "px"];
      a.notes.forEach(function (n) { lines.push("NOTE " + n); });
      a.findings.forEach(function (f) {
        lines.push((f.level === "error" ? "ERROR " : "WARN  ") + "[" + f.type + "] " + f.target + " — " + f.detail + " (" + f.text + "; " + f.where.join(", ") + (f.count > f.where.length ? ", +" + (f.count - f.where.length) + " more" : "") + ")");
      });
      return lines.join("\n");
    }
    function runAuditFromBar() {
      if (ui.auditing) return;
      ui.auditing = true; ui.drawer = null; renderBar();
      audit().then(function () { ui.auditing = false; ui.drawer = "audit"; renderBar(); },
        function (e) { ui.auditing = false; lastAudit = { report: "Self-check failed: " + (e && e.message || e), findings: [], notes: [], ok: false, errors: 1, warnings: 0, combinations: 0, viewport: {} }; ui.drawer = "audit"; renderBar(); });
    }
    function renderAuditDrawer() {
      var a = lastAudit;
      var rows = a.findings.map(function (f) {
        return h("div", { class: "row" }, [h("span", { class: "txt" }, [
          h("span", { class: f.level === "error" ? "tag-err" : "tag-warn", text: f.level === "error" ? "Error " : "Warning " }),
          f.target + " — " + f.detail, h("div", { class: "muted", text: f.text + " · " + f.where.join(", ") + (f.count > f.where.length ? " +" + (f.count - f.where.length) : "") })
        ])]);
      });
      var actions = h("div", { class: "actions" });
      var drawer = h("div", { class: "drawer", role: "dialog", "aria-label": "Self-check results" }, [
        h("h3", { text: (a.ok ? "Self-check passed" : "Self-check found problems") }),
        h("div", { class: "muted", text: a.errors + " error(s), " + a.warnings + " warning(s) across " + a.combinations + " views" + (a.viewport.width ? " at " + a.viewport.width + "px" : "") }),
        a.notes.length ? h("div", { class: "note-warn" }, a.notes.map(function (n) { return h("div", { text: n }); })) : null
      ].concat(rows.length ? rows : [h("div", { class: "muted", text: "No layout problems found. Click through the flow to confirm every control responds." })]).concat([actions]));
      actions.appendChild(btn("Copy results", function () { copyInto(drawer, a.report, "Copied."); }));
      actions.appendChild(btn("Run again", runAuditFromBar));
      return drawer;
    }

    window.DesignBrainStudio = {
      kind: "prototype",
      get scenario() { return ui.scenario; },
      get state() { return ui.state; },
      setScenario: setScenario,
      setState: setState,
      setStep: function (text) { ui.step = String(text || ""); renderBar(); },
      onChange: function (fn) { if (typeof fn === "function") listeners.push(fn); },
      audit: audit
    };

    padBody("top", 44);
    apply(false);
    // Fire the initial state after the page's own scripts have attached listeners.
    setTimeout(function () { apply(true); }, 0);
  }

  // =====================================================================================
  // Wireframes decision bar
  // =====================================================================================
  function initWireframes() {
    var options = Array.isArray(meta.options) ? meta.options : [];
    var metaError = meta.__error || (options.length < 2 ? "db-meta needs 2-4 options" : "");
    var saved = store.get("decision", null);
    var st = saved && typeof saved === "object" ? saved : { chosen: null, mix: {}, notes: {}, overall: "" };
    st.mix = st.mix || {}; st.notes = st.notes || {};
    function save() { store.set("decision", st); }
    function optLabel(o) { return o.label || ("Option " + o.id); }
    var missing = [];
    var footers = [];

    options.forEach(function (o) {
      var frame = doc.querySelector('[data-db-option="' + o.id + '"]');
      if (!frame) { missing.push(o.id); return; }
      var f = makeHost(null, frame);
      footers.push({ opt: o, host: f });
    });
    var dbar = makeHost("db-studio-decision");

    function renderFooter(entry) {
      var o = entry.opt, root = entry.host.root;
      Array.prototype.slice.call(root.children).forEach(function (c) { if (c.tagName !== "STYLE") c.remove(); });
      var chosen = st.chosen === o.id;
      var kids = [h("button", { type: "button", "aria-pressed": String(chosen), onclick: function () { st.chosen = chosen ? null : o.id; delete st.mix[st.chosen]; save(); renderAll(); }, text: chosen ? "✓ Chosen: " + optLabel(o) : "Choose " + optLabel(o) })];
      if ((o.parts || []).length && !chosen) {
        kids.push(h("div", { class: "mixlbl", text: "Mix into the chosen option:" }));
        o.parts.forEach(function (part) {
          var box = h("input", { type: "checkbox", onchange: function (e) {
            var list = st.mix[o.id] || [];
            list = list.filter(function (p) { return p !== part; });
            if (e.target.checked) list.push(part);
            if (list.length) st.mix[o.id] = list; else delete st.mix[o.id];
            save(); renderBar();
          } });
          box.checked = (st.mix[o.id] || []).indexOf(part) !== -1;
          kids.push(h("label", { class: "check" }, [box, h("span", { text: part })]));
        });
      }
      var note = h("input", { type: "text", maxlength: "200", placeholder: "Notes on " + optLabel(o) + "…", "aria-label": "Notes on " + optLabel(o),
        oninput: function (e) { st.notes[o.id] = e.target.value; save(); renderBar(); } });
      note.value = st.notes[o.id] || "";
      kids.push(note);
      root.appendChild(h("div", { class: "foot" }, kids));
    }
    function summaryLine() {
      if (!st.chosen) return "Nothing selected yet";
      var chosen = options.filter(function (o) { return o.id === st.chosen; })[0];
      var mix = Object.keys(st.mix).filter(function (k) { return k !== st.chosen && st.mix[k].length; }).map(function (k) {
        var o = options.filter(function (x) { return x.id === k; })[0];
        return (o ? optLabel(o) : k) + ": " + st.mix[k].join(", ");
      });
      return "Selected: " + (chosen ? optLabel(chosen) : st.chosen) + (mix.length ? " + Mix (" + mix.join("; ") + ")" : "");
    }
    function decisionText() {
      var lines = ["Wireframe decision (" + FILE + ")", "- " + summaryLine()];
      options.forEach(function (o) { if (st.notes[o.id]) lines.push("- Notes on " + optLabel(o) + ": " + st.notes[o.id]); });
      if (st.overall) lines.push("- Overall: " + st.overall);
      return lines.join("\n");
    }
    var barBox = null;
    function renderBar() {
      var root = dbar.root;
      Array.prototype.slice.call(root.children).forEach(function (c) { if (c.tagName !== "STYLE") c.remove(); });
      if (hidden) {
        var show = h("button", { type: "button", class: "show", title: "Show decision controls (H)", onclick: function () { setHidden(false); }, text: "Show controls" });
        show.style.top = "auto"; show.style.bottom = "8px";
        root.appendChild(show);
        return;
      }
      var overall = h("input", { type: "text", maxlength: "300", placeholder: "Anything else to change or combine?", "aria-label": "Overall note",
        oninput: function (e) { st.overall = e.target.value; save(); } });
      overall.value = st.overall || "";
      var problems = [];
      if (metaError) problems.push(metaError);
      if (missing.length) problems.push("no frame marked data-db-option=\"" + missing.join("\", \"") + "\"");
      barBox = h("div", { class: "dbar", role: "toolbar", "aria-label": "Wireframe decision" }, [
        h("span", { class: "brand", text: "Decision" }),
        h("span", { class: "sum", text: summaryLine() }),
        problems.length ? h("span", { class: "err", text: "⚠ " + problems.join(" · ") }) : null,
        overall,
        h("button", { type: "button", onclick: function () { copyInto(barBox, decisionText(), "✓ Copied — paste into Claude or Codex"); }, text: "Copy decision" }),
        h("button", { type: "button", onclick: function () { setHidden(true); }, text: "Hide (H)" })
      ]);
      root.appendChild(barBox);
    }
    function renderAll() { footers.forEach(renderFooter); renderBar(); }
    hideListeners.push(function () {
      footers.forEach(function (f) { f.host.host.hidden = hidden; });
      padBody("bottom", hidden ? 0 : 52);
      renderBar();
    });

    window.DesignBrainStudio = { kind: "wireframes", decisionText: decisionText };
    padBody("bottom", 52);
    renderAll();
  }
})();
