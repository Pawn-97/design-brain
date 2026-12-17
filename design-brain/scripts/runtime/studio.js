/* Design Brain — Prototype Review Studio runtime.
 * Injected by scripts/studio.py between db-studio markers; do not edit inside a prototype.
 * Holds review tools only (scenario/state switching, requirements check, comments, text expansion, hide).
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
  Object.keys(meta.stateLabels || {}).forEach(function (id) { STATE_LABELS[id] = meta.stateLabels[id]; });
  (Array.isArray(meta.states) ? meta.states : []).forEach(function (id) {
    var key = id.slice(6);
    if (key.startsWith("custom-") && !STATE_LABELS[key]) {
      var name = key.slice(7).replace(/-/g, " ");
      STATE_LABELS[key] = name[0].toUpperCase() + name.slice(1);
    }
  });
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
  // pin-ref:start — one format for a comment's location, used by export, the dashboard link, and the jump on open.
  // #pin-<n>:at.<anchor>:x<pct>:y<pct>:sc.<scenario>:s.<state>
  function pinRef(p) {
    return "pin-" + p.n + ":at." + p.anchor + ":x" + p.x + ":y" + p.y + ":sc." + p.scenario + ":s." + p.state;
  }
  function parsePinRef(hash) {
    var m = /^#?pin-(\d+):at\.([A-Za-z0-9-]+):x([\d.]+):y([\d.]+)(?::sc\.([A-Za-z0-9.-]+))?(?::s\.([a-z0-9-]+))?$/.exec(String(hash || ""));
    return m ? { n: +m[1], anchor: m[2], x: +m[3], y: +m[4], scenario: m[5] || "", state: m[6] || "" } : null;
  }
  // pin-ref:end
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
    var jobs = Array.isArray(meta.jobs) ? meta.jobs : [];
    var requirements = Array.isArray(meta.requirements) ? meta.requirements : [];
    var metaError = meta.__error || (!jobs.length && !requirements.length ? "Missing requirements or jobs" :
      !Array.isArray(meta.scenarios) ? "Missing scenarios" : "");
    var scenarios = Array.isArray(meta.scenarios) && meta.scenarios.length ? meta.scenarios : [{ id: "main", label: "Main flow" }];
    var states = (Array.isArray(meta.states) && meta.states.length ? meta.states : ["state:normal"]).map(function (s) { return String(s).replace(/^state:/, ""); });
    var canvas = doc.getElementById("product-canvas");
    if (!canvas) { canvas = doc.body; metaError = metaError || "add <main id=\"product-canvas\"> around the product UI"; }

    var ui = { scenario: scenarios[0].id, state: scenarios[0].state ? scenarios[0].state.replace(/^state:/, "") : states[0], step: scenarios[0].step || "", drawer: null, commenting: false, expand: false, highlight: null };
    var pins = store.get("pins", []);
    var manual = store.get("jtbd", {}); // Keep legacy checklist storage separate from browser test evidence.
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

    // Manual review only. A changed rule or expected result starts unchecked.
    var reviewButton;
    var reviewItems = requirements.map(function (r) {
      return { title: r.label, source: r.source, tag: r.priority, checks: r.expected ?
        [{ key: JSON.stringify([r.id, r.label, r.source, r.expected]), text: r.expected }] : [] };
    }).concat(jobs.map(function (j) {
      var checks = (j.criteria || []).map(function (text, i) { return { key: j.id + ":c" + i, text: text }; });
      if (j.threat) checks.push({ key: j.id + ":threat", text: "Threat answered: " + j.threat, risk: true });
      return { title: j.story, tag: j.id + (j.priority ? " · " + j.priority : ""), checks: checks };
    }));
    function manualCount() {
      var count = 0, total = 0, gaps = 0;
      reviewItems.forEach(function (item) {
        if (!item.checks.length) gaps++;
        item.checks.forEach(function (check) { total++; if (manual[check.key]) count++; });
      });
      return (total ? " " + count + "/" + total : "") + (gaps ? " · " + gaps + " pending" : "");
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
      reviewButton = btn("Requirements" + manualCount(), function () { toggleDrawer("requirements"); },
        ui.drawer === "requirements", "Manual requirements check");
      root.appendChild(h("div", { class: "bar", role: "toolbar", "aria-label": "Prototype controls" }, [
        h("span", { class: "brand", text: "Prototype controls" }),
        ui.step ? h("span", { class: "step", title: ui.step, text: ui.step }) : null,
        h("div", { class: "grp" }, [h("span", { class: "lbl", text: "Scenario" }), select]),
        states.length > 1 ? h("div", { class: "grp" }, [h("span", { class: "lbl", text: "State" }), seg]) : null,
        metaError ? h("span", { class: "err", text: "⚠ " + metaError }) : null,
        h("span", { class: "spacer" }),
        reviewButton,
        btn("Comment", function () { setCommenting(!ui.commenting); }, ui.commenting, "Click the product to leave a numbered comment"),
        btn("Comments (" + pins.length + ")", function () { toggleDrawer("pins"); }, ui.drawer === "pins"),
        btn("+35% text", function () { setExpand(!ui.expand); }, ui.expand, "Lengthen every text by ~35% to test translated copy"),
        btn(ui.auditing ? "Checking…" : "Self-check", runAuditFromBar, ui.drawer === "audit", "Switch through every scenario and state, with and without +35% text, and list layout problems and broken Lo-fi quality rules"),
        btn("Hide (H)", function () { setHidden(true); })
      ]));
      if (ui.drawer === "requirements") root.appendChild(renderRequirements());
      if (ui.drawer === "pins") root.appendChild(renderPinsDrawer());
      if (ui.drawer === "audit" && lastAudit) root.appendChild(renderAuditDrawer());
      if (ui.commenting) root.appendChild(h("div", { class: "pinmode-hint", text: "Click the product to comment · Esc to cancel" }));
    }
    function toggleDrawer(name) { ui.drawer = ui.drawer === name ? null : name; renderBar(); }

    function renderRequirements() {
      var kids = [h("h3", { text: "Requirements check" }),
        h("div", { class: "muted", text: "Manual review only. Automated results appear in the verification report." })];
      if (!reviewItems.length) kids.push(h("div", { class: "err", text: "No requirements or jobs supplied." }));
      reviewItems.forEach(function (item) {
        var rows = [h("div", {}, [item.tag ? h("span", { class: "tag", text: item.tag + " " }) : null, item.title])];
        if (item.source) rows.push(h("div", { class: "muted", text: "Source · " + item.source }));
        if (!item.checks.length) rows.push(h("div", { class: "note-warn", text: "No acceptance criterion yet" }));
        item.checks.forEach(function (check) {
          var box = h("input", { type: "checkbox", onchange: function () {
            manual[check.key] = box.checked;
            store.set("jtbd", manual);
            reviewButton.textContent = "Requirements" + manualCount();
          } });
          box.checked = !!manual[check.key];
          rows.push(h("label", { class: check.risk ? "check threat" : "check" }, [box, h("span", { text: check.text })]));
        });
        kids.push(h("div", { class: "job" }, rows));
      });
      if (!store.ok) kids.push(h("div", { class: "muted", text: "Checks are not saved in this view." }));
      return h("div", { class: "drawer requirements", role: "dialog", "aria-label": "Requirements check" }, kids);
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
    function pinSummary(p) { return ("[" + contextLabel(p.scenario, p.state) + "] " + p.comment).slice(0, 240); }
    function sendText(list) {
      return "Add these prototype comments to review-feedback.md (workbench.py feedback --import), then run Apply changes.\n\n" +
        JSON.stringify(list.map(function (p) { return { source_type: "Prototype pin", source: FILE + "#" + pinRef(p), summary: pinSummary(p) }; }), null, 2);
    }
    function savePins() { store.set("pins", pins); renderBar(); schedulePins(); }

    function setCommenting(on) { ui.commenting = on; closePopover(); renderBar(); }
    function blockIfCommenting(ev) {
      if (!ui.commenting || hidden || isOurs(ev.target) || !canvas.contains(ev.target)) return false;
      ev.preventDefault(); ev.stopPropagation();
      return true;
    }
    ["pointerdown", "mousedown", "mouseup", "pointerup", "submit", "dblclick"].forEach(function (type) {
      doc.addEventListener(type, blockIfCommenting, true);
    });
    doc.addEventListener("click", function (ev) {
      if (!blockIfCommenting(ev)) return;
      var draftBox = popover && popover.querySelector("textarea");
      if (draftBox && draftBox.value.trim()) { draftBox.focus(); return; }  // never drop a half-written comment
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
      if (popover) closePopover(); else if (ui.commenting) setCommenting(false); else if (ui.drawer) toggleDrawer(ui.drawer);
    });

    var popover = null;
    function closePopover() { if (popover) { popover.remove(); popover = null; } }
    function openPopover(draft, cx, cy) {
      closePopover();
      var ta = h("textarea", { maxlength: "220", placeholder: "What should change here?", "aria-label": "Comment" });
      function save() {
        var text = ta.value.trim().replace(/\s+/g, " ");
        if (!text) { ta.focus(); return; }
        draft.n = pins.reduce(function (m, p) { return Math.max(m, p.n); }, 0) + 1;
        draft.comment = text;
        pins.push(draft);
        ui.commenting = false;
        closePopover(); savePins();
      }
      ta.addEventListener("keydown", function (e) { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) save(); });
      popover = h("div", { class: "pop", role: "dialog", "aria-label": "New comment" }, [
        h("div", { class: "muted", text: "[" + contextLabel(draft.scenario, draft.state) + "] on " + draft.anchor }),
        ta,
        h("div", { class: "actions" }, [btn("Save", save), btn("Cancel", closePopover)])
      ]);
      popover.style.left = Math.max(8, Math.min(window.innerWidth - 296, cx + 12)) + "px";
      popover.style.top = Math.max(52, Math.min(window.innerHeight - 180, cy + 12)) + "px";
      layer.root.appendChild(popover);
      ta.focus();
    }

    function renderPinsDrawer() {
      var unsent = pins.filter(function (p) { return !p.sent; });
      var box = h("div", { class: "drawer", role: "dialog", "aria-label": "Comments" }, [h("h3", { text: "Comments (" + pins.length + ")" })]);
      if (!pins.length) box.appendChild(h("div", { class: "muted", text: "Turn on Comment, then click the product." }));
      pins.forEach(function (p) {
        box.appendChild(h("div", { class: "row" + (ui.highlight === p.n ? " hl" : "") + (p.sent ? " sent" : "") }, [
          h("span", { class: "txt", text: "#" + p.n + " " + pinSummary(p) }),
          p.sent ? h("span", { class: "tag", text: "Sent" }) : null,
          btn("Go", function () { goToPin(p); }),
          btn("Delete", function () { pins = pins.filter(function (q) { return q.n !== p.n; }); savePins(); })
        ]));
      });
      var send = btn(unsent.length && unsent.length < pins.length ? "Send " + unsent.length + " new to AI" : "Send to AI", function () {
        var text = sendText(unsent);
        unsent.forEach(function (p) { p.sent = true; });
        savePins();  // redraws the list, so show the copy result in the new one
        copyInto(bar.root.querySelector(".drawer"), text, "✓ Copied — paste into Claude or Codex");
      });
      send.disabled = !unsent.length;
      var actions = h("div", { class: "actions" }, [send]);
      if (unsent.length < pins.length) actions.appendChild(btn("Clear sent", function () { pins = unsent; savePins(); }));
      box.appendChild(actions);
      if (!store.ok) box.appendChild(h("div", { class: "muted", text: "Comments are not saved across reloads in this view — send them before closing." }));
      return box;
    }
    function goToPin(p) {
      ui.highlight = p.n;
      if (p.scenario && p.scenario !== ui.scenario && scenarioById(p.scenario)) {
        ui.scenario = p.scenario; ui.step = scenarioById(p.scenario).step || "";
      }
      if (p.state && p.state !== ui.state && states.indexOf(p.state) !== -1) ui.state = p.state;
      apply(true);
      var el = anchorEl(p.anchor);
      if (el && el.scrollIntoView) el.scrollIntoView({ block: "center" });
    }
    // Opening a link from the dashboard (#pin-…) shows where the comment was left, even in another browser.
    var linked = null;
    function readLinked() {
      var ref = parsePinRef(decodeURIComponent(location.hash));
      var saved = ref && pins.filter(function (p) { return p.n === ref.n && p.anchor === ref.anchor; })[0];
      if (ref && !saved) ref.linked = true;
      linked = saved || ref;
    }
    readLinked();
    window.addEventListener("hashchange", function () { readLinked(); if (linked) goToPin(linked); });

    // An anchored comment sits on the element's top-right corner so it never covers the label; several stack leftward.
    function pinPoint(p, r, stack) {
      if (p.anchor === "canvas") return { left: r.left + r.width * p.x / 100, top: r.top + r.height * p.y / 100 };
      return { left: r.right - stack * 20, top: r.top };
    }
    var raf = 0;
    function schedulePins() { if (!raf) raf = requestAnimationFrame(function () { raf = 0; renderPins(); }); }
    function renderPins() {
      Array.prototype.slice.call(layer.root.querySelectorAll(".pin")).forEach(function (n) { n.remove(); });
      layer.host.hidden = hidden;
      if (hidden) return;
      assignIds();
      var stacks = {};
      pins.concat(linked && linked.linked ? [linked] : []).forEach(function (p) {
        if (p.scenario && p.scenario !== ui.scenario || p.state && p.state !== ui.state) return;
        var el = anchorEl(p.anchor);
        if (!el) return;
        var r = el.getBoundingClientRect();
        if (!r.width && !r.height) return;
        var stack = stacks[p.anchor] = (stacks[p.anchor] || 0) + 1;
        var at = pinPoint(p, r, stack - 1);
        var dot = h("button", { type: "button", class: "pin" + (ui.highlight === p.n ? " hl" : "") + (p.sent ? " sent" : ""),
          title: p.linked ? "Comment #" + p.n + " from the dashboard" : pinSummary(p), text: String(p.n),
          onclick: function () { ui.highlight = p.n; ui.drawer = p.linked ? ui.drawer : "pins"; renderBar(); schedulePins(); } });
        dot.style.left = at.left + "px";
        dot.style.top = at.top + "px";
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
      if (hidden) { ui.commenting = false; closePopover(); }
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
    // ---------- Lo-fi quality rules (design.md, step 4), measured on the rendered page ----------
    // Layout and text rules apply to Lo-fi only; the chosen system governs Hi-fi. Rendering, row actions and menus apply to both.
    function isHifi() { return FILE.startsWith("prototype-hifi/") || !!(doc.querySelector('script[src*="zoomkit"]') || (window.customElements && window.customElements.get("zk-button"))); }
    var Q_ERRORS = ["wrap", "covered", "secondary-unreachable", "secondary-no-focus",
      "menu-lost", "menu-open", "menu-keyboard", "menu-exit", "menu-return", "menu-no-switch"];
    function qLevel(type) { return Q_ERRORS.indexOf(type) !== -1 ? "error" : "warning"; }
    var Q_CONTROL = "button, input, select, textarea, a[href], [role=button], [role=menuitem], [role=tab], [role=switch], [role=checkbox], summary";
    var Q_FIELD = "input, select, textarea, button, img, svg, [role=button], [role=menuitem]";
    var Q_EXEMPT_TEXT = "[data-db-explain], [role=alert], [role=status], [aria-live], table";
    function parseColor(s) { var m = (s || "").match(/[\d.]+/g) || [0, 0, 0, 0]; return { r: +m[0], g: +m[1], b: +m[2], a: m.length > 3 ? +m[3] : 1 }; }
    function lum(c) { function ch(v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); } return 0.2126 * ch(c.r) + 0.7152 * ch(c.g) + 0.0722 * ch(c.b); }
    function contrast(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
    function colorDiff(a, b) { return Math.abs(a.r - b.r) + Math.abs(a.g - b.g) + Math.abs(a.b - b.b); }
    function effBg(el) { for (; el && el !== doc.documentElement; el = el.parentElement) { var c = parseColor(getComputedStyle(el).backgroundColor); if (c.a > 0.05) return c; } return { r: 255, g: 255, b: 255, a: 1 }; }
    function effOpacity(el) { var o = 1; for (; el && el.nodeType === 1; el = el.parentElement) o *= parseFloat(getComputedStyle(el).opacity); return o; }
    function qVisible(el) { return visible(el, getComputedStyle(el)) && effOpacity(el) > 0.05; }
    function inControl(el) { return el.matches(Q_CONTROL) || !!(el.parentElement && el.parentElement.closest(Q_CONTROL)); }
    function ownText(el) { var t = ""; el.childNodes.forEach(function (n) { if (n.nodeType === 3) t += n.textContent; }); return t.replace(/\s+/g, " ").trim(); }
    function textRect(el) { var r = doc.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect(); }
    function overlapX(a, b) { return Math.min(a.right, b.right) - Math.max(a.left, b.left); }
    function lineCount(el) {
      var max = 0, w = doc.createTreeWalker(el, NodeFilter.SHOW_TEXT), n;
      while ((n = w.nextNode())) {
        if (!n.textContent.trim()) continue;
        var r = doc.createRange(); r.selectNodeContents(n);
        var lines = [];
        Array.prototype.forEach.call(r.getClientRects(), function (q) { if (q.width > 1 && !lines.some(function (l) { return q.top < l.bottom - 2 && q.bottom > l.top + 2; })) lines.push(q); });
        max = Math.max(max, lines.length);
      }
      return max;
    }
    function boxKind(el) {
      if (inControl(el)) return null;
      var r = el.getBoundingClientRect(); if (r.width < 120 || r.height < 40) return null;
      var cs = getComputedStyle(el);
      var sides = ["Top", "Right", "Bottom", "Left"].filter(function (s) { return parseFloat(cs["border" + s + "Width"]) >= 1 && cs["border" + s + "Style"] !== "none" && parseColor(cs["border" + s + "Color"]).a > 0.05; }).length;
      if (sides >= 3) return "border";
      if (cs.boxShadow && cs.boxShadow !== "none") return "shadow";
      var bg = parseColor(cs.backgroundColor);
      if (bg.a > 0.05 && parseFloat(cs.borderTopLeftRadius) >= 2 && el.parentElement && colorDiff(bg, effBg(el.parentElement)) > 6) return "fill";
      return null;
    }
    function checkBoxes(els, report) {
      var boxes = new Map();
      els.forEach(function (el) { var k = boxKind(el); if (k) boxes.set(el, k); });
      // A frame as big as the simulated window is the app frame, not a design box.
      var cr = canvas.getBoundingClientRect();
      boxes.forEach(function (kind, el) { var r = el.getBoundingClientRect(); if (r.width >= cr.width * 0.9 && r.height >= Math.min(cr.height, window.innerHeight) * 0.6) boxes.delete(el); });
      var inner = new Map();
      boxes.forEach(function (kind, el) {
        var p = getComputedStyle(el).position;
        if (p === "absolute" || p === "fixed") return; // menus, popovers and dialogs float above, they are not nested boxes
        for (var a = el.parentElement; a && a !== canvas.parentElement; a = a.parentElement) {
          if (boxes.has(a)) { if (!inner.has(a)) inner.set(a, []); inner.get(a).push(el); break; }
        }
      });
      inner.forEach(function (list, outer) {
        report("nested-box", outer, "Holds " + list.length + " framed block(s) (" + list.map(function (e) { return boxes.get(e); }).join(", ") + ") inside its own " + boxes.get(outer) + " frame. Consider grouping with spacing unless the nested frame clarifies the structure.");
      });
      return boxes;
    }
    function checkDividers(els, boxes, items, report) {
      var lines = [];
      els.forEach(function (el) {
        if (inControl(el) || boxes.has(el) || el.closest("table")) return;
        var r = el.getBoundingClientRect(), cs = getComputedStyle(el);
        if (r.width < 40) return;
        if (el.tagName === "HR" || (r.height <= 3 && parseColor(cs.backgroundColor).a > 0.05 && !el.children.length)) { lines.push({ el: el, y: r.top + r.height / 2, x1: r.left, x2: r.right }); return; }
        if (["Left", "Right"].some(function (s) { return parseFloat(cs["border" + s + "Width"]) >= 1 && cs["border" + s + "Style"] !== "none"; })) return;
        ["Top", "Bottom"].forEach(function (s) {
          if (parseFloat(cs["border" + s + "Width"]) >= 1 && cs["border" + s + "Style"] !== "none" && parseColor(cs["border" + s + "Color"]).a > 0.05) {
            lines.push({ el: el, y: s === "Top" ? r.top : r.bottom, x1: r.left, x2: r.right, side: s });
          }
        });
      });
      function group(el) { for (var a = el.parentElement; a && a !== canvas; a = a.parentElement) { if (boxes.has(a)) return a; } return canvas; }
      var byParent = new Map(), rowParents = new Set();
      lines.forEach(function (ln) { if (!ln.side) return; var p = ln.el.parentElement; if (!byParent.has(p)) byParent.set(p, []); byParent.get(p).push(ln); });
      byParent.forEach(function (list, p) { if (list.length >= 3) { rowParents.add(p); report("divider-rows", p, list.length + " separator lines between items in one group. Use spacing between items; keep row lines for data tables."); } });
      lines.forEach(function (ln) {
        if (ln.side && rowParents.has(ln.el.parentElement)) return;
        var box = group(ln.el);
        var above = -Infinity, below = Infinity, nAbove = 0, nBelow = 0;
        items.forEach(function (it) {
          if (!box.contains(it.el) || Math.min(it.r.right, ln.x2) - Math.max(it.r.left, ln.x1) <= 0) return;
          if (it.r.bottom <= ln.y + 0.5) { nAbove++; above = Math.max(above, it.r.bottom); }
          else if (it.r.top >= ln.y - 0.5) { nBelow++; below = Math.min(below, it.r.top); }
        });
        var twin = lines.some(function (o) {
          if (o === ln || Math.abs(o.y - ln.y) > 12 || Math.min(o.x2, ln.x2) - Math.max(o.x1, ln.x1) <= 0) return false;
          var lo = Math.min(o.y, ln.y), hi = Math.max(o.y, ln.y);
          return !items.some(function (it) { return it.r.top >= lo && it.r.bottom <= hi; });
        });
        var gA = Math.round(ln.y - above), gB = Math.round(below - ln.y);
        if (twin) report("divider-double", ln.el, "Two lines sit next to each other with nothing between them. Remove one.");
        else if (!nAbove || !nBelow) report("divider-edge", ln.el, "A line at the " + (nAbove ? "bottom" : "top") + " edge of its group with nothing on the other side. Remove it.");
        else if (gA >= 24 && gB >= 24) report("divider-spaced", ln.el, "Spacing already separates these groups (" + gA + "px above, " + gB + "px below), so the line adds nothing.");
      });
    }
    function checkText(items, report) {
      var texts = items.filter(function (it) { return it.text && !it.el.closest(Q_EXEMPT_TEXT); });
      if (!texts.length) return;
      var sizes = texts.map(function (t) { return t.fs; }).sort(function (a, b) { return a - b; });
      var median = sizes[Math.floor(sizes.length / 2)];
      var contrasts = texts.map(function (t) { return t.contrast; }).sort(function (a, b) { return a - b; });
      var body = contrasts[Math.floor(contrasts.length * 0.75)];
      texts.forEach(function (t) {
        t.muted = t.contrast < body * 0.6;
        t.heading = /[A-Za-z一-鿿]{2,}/.test(t.text) && (/^H[1-6]$/.test(t.el.tagName) || t.el.getAttribute("role") === "heading" || t.fs >= median * 1.2);
      });
      function isData(t) { return /^[^:]{1,30}:\s/.test(t.text) || / · /.test(t.text); } // "Label: value" and "a · b" status lines
      function name(el) { return '"' + (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 30) + '"'; }
      var flagged = new Set();
      texts.forEach(function (hd) {
        if (!hd.heading) return;
        texts.forEach(function (t) {
          if (t === hd || t.heading || flagged.has(t) || isData(t)) return;
          if (overlapX(t.r, hd.r) <= 0 && Math.abs(t.r.left - hd.r.left) > 4) return;
          if (t.el.closest("nav, [aria-label*=readcrumb], a, [role=link]") || t.el.querySelector("a, button, [role=link]")) return;
          var below = t.r.top - hd.r.bottom, above = hd.r.top - t.r.bottom;
          if (below >= -2 && below <= 16 && t.fs < hd.fs && (t.muted || /[.!?。]$/.test(t.text)) && t.text.length >= 12) {
            flagged.add(t); report("subtitle", t.el, "A subtitle under the heading " + name(hd.el) + ". Keep useful context. Mark consequences or conditions next to the control with data-db-explain.");
          } else if (above >= -2 && above <= 12 && t.fs < hd.fs && t.text.length <= 30 && (t.cs.textTransform === "uppercase" || parseFloat(t.cs.letterSpacing) > 0.5 || t.muted)) {
            flagged.add(t); report("eyebrow", t.el, "A small label above the heading " + name(hd.el) + ". Delete it; show hierarchy with size, weight and spacing.");
          }
        });
      });
      var fields = items.filter(function (it) { return it.el.matches("input, select, textarea"); });
      texts.forEach(function (t) {
        if (flagged.has(t) || !t.muted) return;
        var field = fields.find(function (f) { var g = t.r.top - f.r.bottom; return g >= -1 && g <= 10 && overlapX(t.r, f.r) > 0; });
        if (field) { report("field-hint", t.el, "Hint text under a field. Delete it unless it states a rule or consequence; then mark it data-db-explain."); return; }
        if (!isData(t) && t.text.length >= 40 && t.text.split(" ").length >= 6) report("description", t.el, "A muted sentence that describes the interface. Delete it unless it states a consequence or condition; then mark it data-db-explain.");
      });
    }
    function inView(el, r) {
      if (r.top < 0 || r.left < 0 || r.bottom > window.innerHeight || r.right > window.innerWidth) return false;
      for (var a = el.parentElement; a && a !== doc.body; a = a.parentElement) {
        var cs = getComputedStyle(a); if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
        var c = a.getBoundingClientRect(); if (r.top < c.top - 1 || r.bottom > c.bottom + 1 || r.left < c.left - 1 || r.right > c.right + 1) return false;
      }
      return true;
    }
    function checkRender(items, report, full) {
      // Alignment and wrapping are judged with normal text; +35% text is only checked for overlap.
      if (full) {
        var sorted = items.slice().sort(function (a, b) { return a.r.top - b.r.top; });
        sorted.forEach(function (a, i) {
          for (var j = i + 1; j < sorted.length; j++) {
            var b = sorted[j], gap = b.r.top - a.r.bottom;
            if (gap > 24) break;
            if (gap < 0 || a.el.matches("svg, img") || b.el.matches("svg, img")) continue;
            var d = Math.abs(a.r.left - b.r.left);
            if (d > 1 && d <= 4) report("misaligned", b.el, "Its left edge is " + d.toFixed(1) + "px off from the item above it; align them.");
          }
        });
      }
      if (full) items.forEach(function (it) {
        if (it.el.matches("button, [role=button], [role=tab], [role=menuitem], a[href]")) {
          var n = lineCount(it.el);
          if (n > 1) report("wrap", it.el, "The control's label wraps onto " + n + " lines. Shorten it or give it room.");
        }
      });
      items.forEach(function (it) {
        if (!it.text) return;
        var r = textRect(it.el);
        if (!inView(it.el, r)) { it.el.scrollIntoView({ block: "center", inline: "nearest" }); r = textRect(it.el); if (!inView(it.el, r)) return; }
        function hitByOther(r) {
          return [0.2, 0.5, 0.8].some(function (f) {
            var hit = doc.elementFromPoint(r.left + r.width * f, r.top + r.height / 2);
            return hit && hit !== it.el && !it.el.contains(hit) && !hit.contains(it.el) && canvas.contains(hit) && !isOurs(hit);
          });
        }
        if (!hitByOther(r)) return;
        it.el.scrollIntoView({ block: "center", inline: "nearest" }); // sticky bars cover text only at some scroll positions
        r = textRect(it.el);
        if (inView(it.el, r) && hitByOther(r)) report("covered", it.el, "Another element is drawn on top of this text.");
      });
    }
    function rowName(b) { return (b.getAttribute("aria-label") || b.textContent || "").trim(); }
    function checkSecondary(report) {
      var marked = Array.prototype.filter.call(canvas.querySelectorAll("[data-db-secondary]"), function (el) { return !isOurs(el) && el.parentElement && el.parentElement.getClientRects().length; });
      if (marked.length) {
        var focused = doc.activeElement;
        var freeze = doc.createElement("style"); // read the end state of reveal transitions without waiting for them
        freeze.textContent = "*,*::before,*::after{transition:none!important;animation:none!important}";
        doc.head.appendChild(freeze);
        marked.forEach(function (el) {
          if (doc.activeElement && doc.activeElement !== doc.body && doc.activeElement.blur) doc.activeElement.blur();
          var cs = getComputedStyle(el);
          if (cs.display === "none" || el.tabIndex < 0) { report("secondary-unreachable", el, "This action cannot be reached with Tab. Provide a focusable control."); return; }
          if (cs.visibility !== "hidden" && effOpacity(el) > 0.05) { report("secondary-visible", el, "Repeated row action is visible. Keep it visible for touch or frequent use."); }
          var sibs = Array.prototype.filter.call(el.parentElement.children, function (c) { return c !== el; });
          var before = sibs.map(function (s) { return s.getBoundingClientRect(); });
          el.focus({ preventScroll: true });
          if (doc.activeElement !== el) { report("secondary-unreachable", el, "Cannot take keyboard focus while hidden. Hide it with opacity: 0 and make it a button or link."); return; }
          if (getComputedStyle(el).visibility === "hidden" || effOpacity(el) <= 0.5) report("secondary-no-focus", el, "Stays hidden while it has keyboard focus. Reveal it with :focus-within on the row as well as :hover.");
          if (sibs.some(function (s, k) { var a = before[k], b = s.getBoundingClientRect(); return Math.abs(a.left - b.left) > 1 || Math.abs(a.top - b.top) > 1; })) report("secondary-shift", el, "Revealing it moves the content beside it. Keep its space reserved.");
          el.blur();
        });
        freeze.remove();
        if (focused && focused.focus && focused !== doc.body) focused.focus({ preventScroll: true });
      }
      // Repeated per-row actions without the mark, always shown.
      var groups = new Map();
      Array.prototype.forEach.call(canvas.querySelectorAll("button, [role=button]"), function (b) {
        if (isOurs(b) || b.closest("[data-db-secondary], [role=menu], table thead") || !qVisible(b)) return;
        var label = rowName(b); if (!label) return;
        for (var row = b.parentElement; row && row !== canvas; row = row.parentElement) {
          var list = row.parentElement;
          if (!list) return;
          var rows = Array.prototype.filter.call(list.children, function (c) { return Array.prototype.some.call(c.querySelectorAll("button, [role=button]"), function (x) { return rowName(x) === label; }); });
          if (rows.length >= 3) { var key = list; if (!groups.has(key)) groups.set(key, {}); var g = groups.get(key); (g[label] = g[label] || []).push(b); return; }
        }
      });
      groups.forEach(function (byLabel) {
        Object.keys(byLabel).forEach(function (label) {
          if (byLabel[label].length >= 3) report("repeated-visible", byLabel[label][0], byLabel[label].length + " identical \"" + label.slice(0, 24) + "\" actions shown on every row. If it is secondary, mark it data-db-secondary and reveal it on hover and focus.");
        });
      });
    }
    // Probe observable outcomes. Native input and CSS hover need a browser walkthrough.
    function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
    var pointerAt = null;
    function firePointer(el, type, x, y, bubbles, related) {
      var Ctor = type.indexOf("pointer") === 0 && window.PointerEvent ? PointerEvent : MouseEvent;
      el.dispatchEvent(new Ctor(type, { bubbles: bubbles, cancelable: true, clientX: x, clientY: y, view: window, relatedTarget: related || null, pointerType: "mouse" }));
    }
    function ancestors(el) { var out = []; for (; el; el = el.parentElement) out.push(el); return out; }
    function pointerTo(x, y) {
      var t = doc.elementFromPoint(x, y);
      if (t && isOurs(t)) t = null;
      if (t !== pointerAt) {
        var prev = pointerAt;
        if (prev) {
          firePointer(prev, "pointerout", x, y, true, t); firePointer(prev, "mouseout", x, y, true, t);
          ancestors(prev).filter(function (a) { return !t || !a.contains(t); }).forEach(function (a) { firePointer(a, "pointerleave", x, y, false, t); firePointer(a, "mouseleave", x, y, false, t); });
        }
        if (t) {
          firePointer(t, "pointerover", x, y, true, prev); firePointer(t, "mouseover", x, y, true, prev);
          ancestors(t).filter(function (a) { return !prev || !a.contains(prev); }).reverse().forEach(function (a) { firePointer(a, "pointerenter", x, y, false, prev); firePointer(a, "mouseenter", x, y, false, prev); });
        }
        pointerAt = t;
      }
      if (t) { firePointer(t, "pointermove", x, y, true); firePointer(t, "mousemove", x, y, true); }
    }
    function glide(a, b, steps, each) {
      var i = 0;
      function next() {
        if (++i > steps) return Promise.resolve();
        pointerTo(a.x + (b.x - a.x) * i / steps, a.y + (b.y - a.y) * i / steps);
        if (each) each(i);
        return wait(16).then(next);
      }
      return next();
    }
    function subOf(item) {
      if (!item.matches("[aria-haspopup=menu],[aria-haspopup=true]")) return null;
      return doc.getElementById(item.getAttribute("aria-controls") || "") ||
        item.parentElement.querySelector(":scope > [role=menu]");
    }
    function shown(el) { return !!el && visible(el, getComputedStyle(el)); }
    function center(el) { var r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }
    function keyOn(el, key) {
      return el.dispatchEvent(new KeyboardEvent("keydown", { key: key, code: key, bubbles: true, cancelable: true }));
    }
    async function testMenu(root, report, notes) {
      var items = Array.from(root.querySelectorAll("[role=menuitem]")).filter(function (it) {
        return it.closest("[role=menu]") === root && shown(it) && !it.matches(":disabled,[aria-disabled=true]") && subOf(it);
      });
      var item = items[0], next = items[1];
      if (!item) { notes.push("Check dynamically mounted submenus by hand: " + describe(root)); return; }
      var sub = subOf(item), mode = item.dataset.dbMenu || root.dataset.dbMenu;
      var prior = doc.activeElement;
      root.scrollIntoView({ block: "center" });
      function activeIn(menu) {
        var el = doc.activeElement;
        var target = doc.getElementById(el.getAttribute("aria-activedescendant") || "") || el;
        return menu.contains(target) && shown(target) && effOpacity(target) > 0.05;
      }
      function closeMenu(trigger) {
        keyOn(doc.activeElement === doc.body ? trigger : doc.activeElement, "Escape");
        if (shown(subOf(trigger)) && mode !== "hover") trigger.click();
      }
      item.focus({ preventScroll: true });
      if (doc.activeElement === item) {
        keyOn(item, getComputedStyle(root).direction === "rtl" ? "ArrowLeft" : "ArrowRight");
        await wait(160);
        if (!shown(sub) && keyOn(item, "Enter") && !shown(sub) && item.matches("button,a[href]")) item.click();
        await wait(220);
      }
      if (!shown(sub) || !activeIn(sub)) {
        report("menu-keyboard", item, "Keyboard entry did not move focus to a visible submenu choice.");
      } else {
        keyOn(doc.activeElement, "Escape");
        await wait(250);
        if (shown(sub)) report("menu-exit", item, "Escape left the submenu open.");
        else if (!shown(doc.activeElement) || doc.activeElement !== item && (shown(root) || doc.activeElement === doc.body))
          report("menu-return", item, "Closing the submenu lost focus instead of returning to its trigger.");
      }
      if (shown(sub)) closeMenu(item);
      if (prior && prior.isConnected) prior.focus({ preventScroll: true });
      if (!shown(root)) { notes.push("Menu dismissed on Escape. Check pointer input for " + describe(item)); return; }
      var ac = center(item);
      if (!mode || mode === "hover") {
        pointerTo(ac.x, ac.y);
        await wait(650);
      }
      if (shown(sub)) {
        var r = sub.getBoundingClientRect(), a = item.getBoundingClientRect();
        var left = r.right <= a.left + 2;
        var start = { x: left ? a.left + 12 : a.right - 12, y: ac.y };
        var end = { x: left ? r.right - 14 : r.left + 14, y: r.top + r.height * 0.8 };
        var lost = false;
        pointerTo(start.x, start.y);
        await glide(start, end, 12, function () { if (!shown(sub)) lost = true; });
        await wait(350);
        if (lost || !shown(sub) || !sub.contains(doc.elementFromPoint(end.x, end.y)))
          report("menu-lost", item, "Moving diagonally to a choice closed or covered the submenu.");
        if (next) {
          var nc = center(next);
          pointerTo(nc.x, nc.y);
          await wait(700);
          if (shown(sub) || !shown(subOf(next))) report("menu-no-switch", next, "Moving to the next trigger did not reveal its choices.");
        }
        pointerTo(window.innerWidth - 4, window.innerHeight - 4);
        await wait(500);
      } else if (mode === "hover") {
        notes.push("Verify native hover and diagonal entry for " + describe(item) + ". Synthetic hover could not open it.");
      } else {
        if (mode === "touch") {
          ["pointerdown", "pointerup"].forEach(function (type) {
            item.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerType: "touch", clientX: ac.x, clientY: ac.y }));
          });
        }
        if (!shown(sub)) item.click();
        await wait(350);
        if (!shown(sub)) report("menu-open", item, "Could not reach submenu choices by activation. Check native input.");
        else closeMenu(item);
      }
    }
    function checkMenus(report, tested, notes) {
      var triggers = Array.prototype.filter.call(canvas.querySelectorAll("[aria-haspopup=menu]:not([role=menuitem]), [aria-haspopup=true]:not([role=menuitem])"), function (t) { return !isOurs(t) && qVisible(t) && t.getAttribute("aria-expanded") !== "true"; });
      function rootsNow() {
        return Array.prototype.filter.call(canvas.querySelectorAll("[role=menu]"), function (m) {
          return !(m.parentElement && m.parentElement.closest("[role=menu]")) && shown(m) && m.querySelector("[aria-haspopup]") && !tested.has(m);
        });
      }
      function testRoots() {
        return rootsNow().reduce(function (chain, m) {
          return chain.then(function () {
            tested.add(m);
            if (tested.size > MENU_LIMIT) { if (tested.size === MENU_LIMIT + 1) notes.push("Only the first " + MENU_LIMIT + " multi-level menus were sampled for interaction; check the rest by hand."); return; }
            return timersOk(notes).then(function (ok) { if (ok) return testMenu(m, report, notes); });
          });
        }, Promise.resolve());
      }
      function escape(target) { target.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true, cancelable: true })); }
      return triggers.reduce(function (chain, t) {
        return chain.then(function () {
          var before = snapshot();
          t.click();
          return wait(50).then(testRoots).then(function () {
            // Close whatever the click opened, so later checks see the page as it was.
            if (snapshot() !== before) t.click();
            if (snapshot() !== before) { escape(doc.activeElement || doc.body); escape(doc); }
            return wait(50).then(function () { if (snapshot() !== before) notes.push("Opening " + describe(t) + " to look for submenus changed the page, and it did not close again."); });
          });
        });
      }, testRoots());
    }
    var timerCheck = null, MENU_LIMIT = 6;
    function timersOk(notes) {
      // Background tabs slow timers to a second or more, which would make every delay look wrong.
      if (!timerCheck) {
        var t = Date.now();
        timerCheck = wait(50).then(function () {
          var ok = Date.now() - t < 150;
          if (!ok) notes.push("Menu behavior was not checked because the tab is in the background and its timers are slowed. Bring the tab to the front and run Self-check again.");
          return ok;
        });
      }
      return timerCheck;
    }
    function quality(found, where, full) {
      var reported = new Set();
      function report(type, el, detail) {
        var key = type + "|" + describe(el);
        if (reported.has(key)) return;
        reported.add(key); found(qLevel(type), type, describe(el), detail, where);
      }
      var els = Array.prototype.slice.call(canvas.querySelectorAll("*"), 0, 4000).filter(function (el) {
        return !/^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT)$/.test(el.tagName) && !isOurs(el) && qVisible(el);
      });
      var items = els.filter(function (el) { return el.matches(Q_FIELD) ? !(el.parentElement && el.parentElement.closest(Q_CONTROL)) : !inControl(el) && ownText(el).length > 0; })
        .map(function (el) {
          var cs = getComputedStyle(el), text = el.matches(Q_FIELD) ? "" : ownText(el);
          return { el: el, r: text ? textRect(el) : el.getBoundingClientRect(), text: text, cs: cs, fs: parseFloat(cs.fontSize), contrast: contrast(parseColor(cs.color), effBg(el)) };
        });
      if (full && !isHifi()) {
        var boxes = checkBoxes(els, report);
        checkDividers(els, boxes, items, report);
        checkText(items, report);
      }
      checkRender(items, report, full);
      if (full) checkSecondary(report);
      return report;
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
      if (meta.designSystem === "zoomkit" && (!window.customElements || !customElements.get("zk-button") ||
          !Array.from(canvas.querySelectorAll("*")).some(function (el) { return el.localName.startsWith("zk-") && el.matches(":defined"); }))) {
        found("error", "design-system", "#product-canvas", "Required ZoomKit components did not load.", { label: "Hi-fi", text: "normal text" });
      }
      var pairs = [];
      var partial = !!(options.scenarios || options.states);
      if (partial && ((options.scenarios || []).some(function (id) { return !scenarios.some(function (sc) { return sc.id === id; }); }) ||
          (options.states || []).some(function (st) { return !states.includes(st); }))) {
        return Promise.resolve({ failed: "Unknown scenario or state for preview." });
      }
      scenarios.forEach(function (sc) {
        if (options.scenarios && !options.scenarios.includes(sc.id)) return;
        states.forEach(function (st) { if (!options.states || options.states.includes(st)) pairs.push([sc, st]); });
      });
      if (!pairs.length) return Promise.resolve({ failed: "No selected views." });
      var tick = function () { return Promise.resolve(); }; // microtasks only: timers stall in background tabs
      var settle = options.settleMs > 0 ? function () { return new Promise(function (r) { setTimeout(r, options.settleMs); }); } : tick;
      var seen = {};
      var menuNotes = [], testedMenus = new Set(), scroll = { x: window.scrollX, y: window.scrollY };
      timerCheck = null;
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
              window.scrollTo(0, 0);
              var report = quality(found, where, !expand);
              if (!expand) return checkMenus(report, testedMenus, menuNotes);
            });
          });
        }, Promise.resolve());
      }
      return pass(false).then(function () { return pass(true); }).then(function () {
        scenarios.forEach(function (sc) {
          var base = sc.state ? sc.state.replace(/^state:/, "") : states[0];
          states.forEach(function (st) {
            if (st !== base && seen[sc.id + "|" + st] !== undefined && seen[sc.id + "|" + st] === seen[sc.id + "|" + base]) {
              found("warning", "same-as-default", "#product-canvas", "Looks exactly like " + (STATE_LABELS[base] || base) + "; this state may not be built.", { label: contextLabel(sc.id, st), text: "normal text" });
            }
          });
        });
        var vw = doc.documentElement.clientWidth;
        var notes = menuNotes.slice();
        if (!options.targetWidth && Math.abs(window.innerWidth - 1280) > 16) notes.push("The window is " + window.innerWidth + "px wide; resize it to 1280 for the width check.");
        var earlier = pageErrors.slice(0, errorsBefore).filter(function (m, i, all) { return all.indexOf(m) === i; });
        if (earlier.length) notes.push("Script errors before the check (on load or while clicking): " + earlier.slice(0, 3).join(" | "));
        pageErrors.length = errorsBefore; // errors the check itself triggered are already findings
        ui.scenario = before.scenario; ui.state = before.state;
        if (ui.expand !== before.expand) setExpand(before.expand);
        apply(true);
        window.scrollTo(scroll.x, scroll.y);
        list.sort(function (a, b) { return (a.level === "error" ? 0 : 1) - (b.level === "error" ? 0 : 1); });
        var errors = list.filter(function (f) { return f.level === "error"; }).length;
        lastAudit = {
          ok: errors === 0, partial: partial, viewport: { width: window.innerWidth, height: window.innerHeight, contentWidth: vw }, combinations: combos,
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
      ].concat(rows.length ? rows : [h("div", { class: "muted", text: "No layout or quality problems found. Still look at every view, and click through the flow to confirm every control responds." })]).concat([actions]));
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
    // A dashboard decision opens the actual scenario and highlights the control without invoking it.
    function highlightCheck() {
      if (location.hash.indexOf("#check?") !== 0) return;
      var params = new URLSearchParams(location.hash.slice(7));
      setScenario(params.get("scenario"));
      setState(params.get("state") || "normal");
      setTimeout(function () {
        var target = Array.prototype.find.call(canvas.querySelectorAll("[data-db-id]"), function (el) {
          return el.getAttribute("data-db-id") === params.get("control") && el.getClientRects().length;
        });
        if (!target) return;
        target.scrollIntoView({ block: "center" });
        target.animate([{outline: "3px solid currentColor"}, {outline: "3px solid transparent"}], 2500);
      }, 150);
    }
    window.addEventListener("hashchange", highlightCheck);
    if (location.hash.indexOf("#check?") === 0) return setTimeout(highlightCheck, 0);
    // Fire the initial state after the page's own scripts have attached listeners.
    setTimeout(function () { if (linked) goToPin(linked); else apply(true); }, 0);
  }

  // =====================================================================================
  // Wireframes decision bar
  // =====================================================================================
  function initWireframes() {
    var options = Array.isArray(meta.options) ? meta.options : [];
    if (options.length === 1 && !meta.__error) {
      window.DesignBrainStudio = { kind: "wireframes", decisionText: function () { return ""; } };
      return;
    }
    var metaError = meta.__error || (!options.length ? "db-meta needs options" : "");
    var decisionKey = "decision:" + JSON.stringify(options);
    var saved = store.get(decisionKey, null);
    var st = saved && typeof saved === "object" ? saved : { chosen: null, mix: {}, notes: {}, overall: "" };
    st.mix = st.mix || {}; st.notes = st.notes || {};
    function save() { store.set(decisionKey, st); }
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
      options.forEach(function (o) { if ((st.chosen === o.id || st.mix[o.id]) && st.notes[o.id]) lines.push("- Notes on " + optLabel(o) + ": " + st.notes[o.id]); });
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
