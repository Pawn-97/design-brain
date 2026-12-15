// Explorations are local HTML drafts. Requirement pages show the saved copy, even after the draft is gone.
const explorationByName = name => DATA.explorations.find(d => d.name === name);
const explorationTerms = draft => [draft.title, draft.name, ...draft.links.map(id => {
  const r = reqById(id);
  return [r?.name, r?.record_id].join(" ");
})].join(" ").toLowerCase();
const matchesTerms = (hay, q) => q.trim().toLowerCase().split(/\s+/).every(term => hay.includes(term));
const explorationDialog = $("exploration-preview");

function explorationUrl(draft, requirement = "", thumbnail = false) {
  if (location.protocol === "file:") return requirement ? fileUrl(draft.path) : ".design-brain/drafts/" + draft.name + ".html";
  const folder = requirement ? reqById(requirement).folder : "";
  const params = new URLSearchParams({ name: draft.name, folder, v: draft.updated });
  return (thumbnail ? "/thumbnail?" : "/exploration?") + params;
}

function previewExploration(name, requirement = "") {
  const draft = requirement ? reqById(requirement)?.explorations?.find(d => d.name === name) : explorationByName(name);
  if (!draft) return;
  const url = explorationUrl(draft, requirement);
  explorationDialog.setAttribute("aria-label", draft.title);
  explorationDialog.innerHTML = `<div class="ex-preview-head"><strong>${esc(draft.title)}</strong>
    <a class="refresh" href="${attr(url)}" target="_blank" rel="noopener">${t("Open in new tab")} ↗</a>
    <button class="refresh" data-expand>${t("Full screen")}</button>
    <button class="ibtn" aria-label="${t("Close (Esc)")}" data-end-preview>✕</button></div>
    <iframe title="${attr(draft.title)}" sandbox="allow-scripts allow-modals" src="${attr(url)}"></iframe>`;
  explorationDialog.showModal();
}
explorationDialog.addEventListener("close", () => {
  explorationDialog.replaceChildren();
  explorationDialog.classList.remove("expanded");
});
explorationDialog.addEventListener("click", e => {
  if (e.target.closest("[data-end-preview]")) explorationDialog.close();
  if (e.target.closest("[data-expand]")) e.target.textContent = explorationDialog.classList.toggle("expanded")
    ? t("Exit full screen") : t("Full screen");
});

function explorationCard(d, requirement = "") {
  const preview = `data-preview-draft="${attr(d.name)}" data-snapshot="${attr(requirement)}"`;
  const image = location.protocol === "file:" ? "" : `<img alt="" loading="lazy" src="${attr(explorationUrl(d, requirement, true))}">`;
  const links = (d.links || []).map(id => {
    const r = reqById(id);
    return r ? `<a href="${attr(reqHash(id))}" title="${attr(r.name)}">↗ ${esc(r.name)}</a>` : "";
  }).join("");
  const actions = requirement
    ? `<button class="refresh" data-ex-action="unlink">${t("Unlink")}</button>`
    : `<details class="ex-menu"><summary aria-label="${attr(t("Actions for {name}", {name: d.title}))}">•••</summary>
        <div><button ${preview}>${t("Open preview")}</button>
        <button data-ex-action="rename">${t("Rename")}</button>
        <button data-ex-action="create">${t("Create requirement")}</button>
        <button data-ex-action="keep">${t("Link to requirement")}</button>
        <button data-ex-action="delete">${t("Delete")}</button></div></details>`;
  return `<article class="ex-card" data-ex-name="${attr(d.name)}" data-ex-req="${attr(requirement)}">
    <button class="ex-open" ${preview} aria-label="${attr(t("Preview {name}", {name: d.title}))}">
      <span class="ex-cover"><span>${t("Open preview")} ↗</span>${image}</span>
      <strong title="${attr(d.title)}">${esc(d.title)}</strong>
    </button>
    <div class="ex-meta"><time title="${attr(whenText(d.updated))}">${Date.now() - Date.parse(d.updated) < 60000 ? t("Just now") : ago(d.updated)}</time>${actions}</div>
    ${links ? `<div class="ex-links">${links}</div>` : ""}
  </article>`;
}
document.addEventListener("error", e => {
  if (e.target.matches?.(".ex-cover img")) e.target.remove();
}, true);

function renderExplorations() {
  const search = $("ex-query");
  search.setAttribute("aria-label", search.placeholder = t("Search explorations…"));
  $("ex-sort").setAttribute("aria-label", t("Sort explorations"));
  const list = DATA.explorations.filter(d => matchesTerms(explorationTerms(d), search.value));
  if ($("ex-sort").value === "title") list.sort((a, b) => a.title.localeCompare(b.title, language));
  $("ex-grid").innerHTML = list.map(d => explorationCard(d)).join("") || `<div class="empty">${DATA.explorations.length ?
    t("No matching records") : t("Ask the AI to try a design without creating a requirement. Your drafts will appear here.")}</div>`;
}
$("ex-query").addEventListener("input", renderExplorations);
$("ex-sort").addEventListener("change", renderExplorations);

function requirementExplorations(r) {
  if (!r.explorations?.length) return "";
  return `<section class="ex-section"><h2 class="pg-h2">${t("Design explorations")} (${r.explorations.length})
    <button class="refresh" data-ex-add="${attr(r.id)}">${t("＋ Link exploration")}</button></h2>
    <div class="ex-grid">${r.explorations.map(d => explorationCard(d, r.id)).join("")}</div></section>`;
}

function renderExplorationForm(body) {
  const {name, requirement, action} = view;
  const source = requirement ? reqById(requirement) : explorationByName(name);
  if (!source) return gone(body);
  const rename = action === "rename";
  const heading = rename ? t("Rename") : requirement ? t("Link exploration") : t("Link to requirement");
  const search = requirement ? t("Search explorations…") : t("Search requirements…");
  body.innerHTML = `<div class="wb-h"><h1>${heading}</h1><p>${esc(requirement ? source.name : source.title)}</p></div>
    <form class="form" id="ex-form">
    ${rename ? `<label>${t("Name")}<input name="title" required maxlength="200" value="${attr(source.title)}"></label>`
      : `<p class="pg-note">${t("Save a copy as a design reference. Later edits to the draft stay separate.")}</p>
        <input type="search" id="ex-filter" aria-label="${search}" placeholder="${search}"><div id="ex-choices"></div>`}
    <p class="form-error" role="alert" hidden></p>
    <div class="wb-acts"><button type="button" data-close-view>${t("Cancel")}</button>
    <button class="pri" type="submit">${rename ? t("Save") : t("Link exploration")}</button></div></form>`;
  if (!rename) {
    const options = requirement
      ? DATA.explorations.filter(d => !d.links.includes(requirement)).map(d => [d.name, d.title, whenText(d.updated)])
      : DATA.requirements.filter(r => r.folder && !source.links.includes(r.id))
        .sort((a,b) => (b.last_update ?? "").localeCompare(a.last_update ?? ""))
        .map(r => [r.id, r.name, [r.record_id, r.folder, t(r.column)].filter(Boolean).join(" · ")]);
    const filter = () => {
      const list = options.filter(row => matchesTerms(row.join(" ").toLowerCase(), $("ex-filter").value));
      $("ex-choices").innerHTML = list.map(([id,title,meta]) => `<label><input type="radio" required name="choice" value="${attr(id)}">
        <span>${esc(title)}<small>${esc(meta)}</small></span></label>`).join("") || `<p>${t("No matching records")}</p>`;
      body.querySelector("[type=submit]").disabled = !list.length;
    };
    $("ex-filter").addEventListener("input", filter);
    filter();
  }
  body.querySelector("input").focus();
}

document.addEventListener("submit", async e => {
  if (e.target.id !== "ex-form") return;
  e.preventDefault();
  const form = e.target, current = view, data = new FormData(form);
  const submit = form.querySelector("[type=submit]");
  submit.disabled = true;
  try {
    await post("/exploration", { action: current.action, title: data.get("title"),
      name: current.name || data.get("choice"), requirement: current.requirement || data.get("choice") }, {showError:false});
    if (view === current) closeView();
    toast(t("Saved"));
  } catch (err) {
    const error = form.querySelector(".form-error");
    error.textContent = err.message === "offline" ? t("Open the dashboard preview to save changes.") : err.message;
    error.hidden = false;
    submit.disabled = false;
  }
});
document.addEventListener("click", async e => {
  document.querySelectorAll(".ex-menu[open]").forEach(m => { if (!m.querySelector("summary").contains(e.target)) m.open = false; });
  const button = e.target.closest("[data-ex-action], [data-preview-draft], [data-ex-add]");
  if (!button) return;
  const {exAction: action, previewDraft, snapshot, exAdd} = button.dataset;
  if (previewDraft) return previewExploration(previewDraft, snapshot);
  if (exAdd) return openView({type:"exploration", action:"keep", requirement:exAdd});
  const {exName:name, exReq:requirement} = button.closest(".ex-card").dataset;
  if (action === "create") return openView({type:"new-requirement", exploration:name});
  if (action === "keep" || action === "rename") return openView({type:"exploration", action, name});
  const title = button.closest(".ex-card").querySelector("strong").textContent;
  const question = action === "delete" ? t("Delete “{name}”? Copies saved in requirements will stay.", {name:title})
    : t("Unlink “{name}”? This removes only this requirement’s copy.", {name:title});
  if (!confirm(question)) return;
  button.disabled = true;
  try {
    await post("/exploration", {action, name, requirement});
    toast(t("Removed"));
  } catch { button.disabled = false; }
});
