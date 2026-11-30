const $ = (selector, el = document) => el.querySelector(selector);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

const LOW_CONFIDENCE = 0.8; // a split group below this asks the user to check the form type

const state = {
  hasKey: false, keyEnding: "", practice: false, formTypes: [], samples: [], credits: { split: 0, extract: 0 },
  view: "run",        // run | setup | key
  runScreen: "home",  // home | progress | review | done
  packet: null,       // the PDF picked on the home screen: { id, name, pages }
  runId: null, run: null,
  groups: [], page: 1,
  setupIndex: 0,
};

async function api(method, url, body) {
  const response = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Something went wrong");
  return data;
}

const formType = (id) => state.formTypes.find((f) => f.id === id);
const formName = (id) => formType(id)?.name ?? id;

function show() {
  const screen = state.view === "run" ? state.runScreen : state.view;
  document.querySelectorAll("section").forEach((s) => s.classList.toggle("on", s.id === screen));
  $("#nav").hidden = $("#practice").hidden = state.view === "key";
  $("#practice-toggle").checked = state.practice;
  $("#practice").classList.toggle("on", state.practice);
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("on", t.dataset.view === state.view));
}

// ---- API key

function leaveKeyScreen() {
  state.view = "run";
  $("#key-input").value = "";
  $("#key-error").textContent = "";
  loadHome();
  show();
}
$("#key-save").onclick = async () => {
  try {
    await api("POST", "/api/key", { key: $("#key-input").value });
    state.hasKey = true;
    leaveKeyScreen();
  } catch (e) {
    $("#key-error").textContent = e.message;
  }
};
$("#key-input").oninput = () => ($("#key-error").textContent = "");
$("#key-input").onkeydown = (e) => {
  if (e.key === "Enter") $("#key-save").click();
};
function changeKey() {
  state.view = "key";
  $("#key-cancel").hidden = false;
  $("#key-cancel").textContent = state.hasKey ? "Keep the current key" : "Stay in practice mode";
  show();
  $("#key-input").focus();
}
$("#change-key").onclick = changeKey;
$("#home-change-key").onclick = changeKey;
$("#key-cancel").onclick = leaveKeyScreen;

// ---- Practice mode

$("#practice-toggle").onchange = async (e) => {
  if (!e.target.checked && !state.hasKey) {
    e.target.checked = true; // the real thing needs a key first; saving one turns practice mode off
    changeKey();
    return;
  }
  state.practice = (await api("POST", "/api/practice", { on: e.target.checked })).practice;
  if (state.runScreen === "home") renderHome();
  show();
};

// ---- Home

const credits = (n) => `${n.toLocaleString()} credits`;

function renderHome() {
  const isSample = (p) => state.samples.some((s) => s.id === p.id);
  if (state.practice && state.packet && !isSample(state.packet)) state.packet = null; // practice mode only knows the samples
  const packet = state.packet;
  const ownFile = packet && !isSample(packet);
  $("#drop").classList.toggle("off", state.practice);
  $("#drop-off").hidden = !state.practice;
  $("#file").disabled = state.practice;
  $("#samples").innerHTML = state.samples
    .map((s) => `<div class="sample">
        <button data-sample="${s.id}" class="${s.id === packet?.id ? "selected" : ""}">${esc(s.label)}</button>
        <code>${esc(s.path)}</code>
        <button class="link-button inline open-pdf" data-open="${s.id}">Open PDF</button>
      </div>`)
    .join("");
  $("#drop-title").textContent = ownFile ? `${packet.name} · ${plural(packet.pages, "page")}` : "Drop a PDF packet here";
  $("#home-key").textContent = !state.hasKey ? "No API key saved." : state.keyEnding ? `API key ending in ${state.keyEnding}.` : "API key saved.";
  $("#home-change-key").textContent = state.hasKey ? "Change" : "Add one";
  $("#drop-supports").textContent = state.formTypes.length
    ? `Only supports: ${state.formTypes.map((f) => f.name).join(", ")}`
    : "No form types are set up yet. Add one in Setup.";
  if (state.practice) {
    $("#home-credits").textContent = "Practice mode: results are sample data, and no credits are used.";
  } else if (packet) {
    const split = packet.pages * state.credits.split;
    const extract = packet.pages * state.credits.extract;
    $("#home-credits").textContent =
      `About ${credits(split + extract)} for ${plural(packet.pages, "page")}: ${split.toLocaleString()} to split now, up to ${extract.toLocaleString()} to extract after you check the split`;
  } else {
    $("#home-credits").textContent = "";
  }
}

$("#samples").onclick = async (e) => {
  if (e.target.dataset.open) {
    try {
      await api("POST", `/api/packets/${e.target.dataset.open}/open`);
    } catch (error) {
      $("#home-note").textContent = error.message;
    }
    return;
  }
  const sample = state.samples.find((s) => s.id === e.target.dataset.sample);
  if (!sample) return;
  state.packet = { id: sample.id, name: sample.name, pages: sample.pages };
  $("#home-note").textContent = "";
  renderHome();
};

async function ownFile(file) {
  if (!file) return;
  $("#home-note").textContent = "";
  try {
    const response = await fetch(`/api/packets?name=${encodeURIComponent(file.name)}`, { method: "POST", body: file });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail);
    state.packet = data;
  } catch (e) {
    state.packet = null;
    $("#home-note").textContent = e.message || "Couldn't read that file.";
  }
  renderHome();
}
$("#file").onchange = (e) => ownFile(e.target.files[0]);
const drop = $("#drop");
drop.ondragover = (e) => { e.preventDefault(); if (!state.practice) drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); if (!state.practice) ownFile(e.dataTransfer.files[0]); };

$("#split").onclick = async () => {
  if (!state.packet) {
    $("#home-note").textContent = "Pick a packet first.";
    return;
  }
  try {
    state.runId = (await api("POST", "/api/runs", { packet: state.packet.id })).id;
  } catch (e) {
    $("#home-note").textContent = e.message;
    return;
  }
  state.runScreen = "progress";
  poll();
};

// ---- Progress

async function poll() {
  const run = (state.run = await api("GET", `/api/runs/${state.runId}`));
  if (run.status === "review") {
    state.groups = run.groups;
    state.page = run.groups[0]?.pages[0] ?? 1;
    state.runScreen = "review";
    renderReview();
  } else if (run.status === "done") {
    state.runScreen = "done";
    renderDone();
  } else {
    renderProgress();
    if (run.status !== "error") setTimeout(poll, 500);
  }
  show();
}

function renderProgress() {
  const run = state.run;
  $("#progress-file").textContent = run.file;
  $("#failed").hidden = run.status !== "error";
  $("#steps").hidden = $(".track").hidden = run.status === "error";
  if (run.status === "error") {
    $("#run-error").textContent = run.error;
    return;
  }
  const splitting = run.status === "splitting";
  const extracting = run.status === "extracting";
  const steps = [
    [splitting ? "active" : "done", splitting ? "Splitting the packet…" : `Split into ${plural(run.forms, "form")}`],
    [splitting ? "pending" : extracting ? "active" : "done",
      extracting ? `Extracting form ${run.done + 1} of ${run.forms}: ${formName(run.current)}…` : "Extract each form"],
    [run.status === "building" ? "active" : "pending", "Build the Excel"],
  ];
  $("#steps").innerHTML = steps.map(([cls, text]) => `<div class="step ${cls}"><span class="dot"></span>${esc(text)}</div>`).join("");
  const percent = splitting ? 8 : extracting ? 15 + (75 * run.done) / run.forms : 95;
  $("#track-fill").style.width = `${Math.round(percent)}%`;
}

// ---- Check the split

function ranges(pages) {
  const out = [];
  for (const p of pages) {
    const last = out[out.length - 1];
    if (last && p === last[1] + 1) last[1] = p;
    else out.push([p, p]);
  }
  return out;
}

// What, if anything, is off about a group: { level, text, parts }
function issue(group) {
  if (group.form_type === "skip") return { level: "skip", text: "These pages will be skipped." };
  if (group.confidence < LOW_CONFIDENCE && !group.checked)
    return { level: "bad", text: "Not sure about this one. Check the form type.", confirm: true };
  const expected = formType(group.form_type)?.pages;
  const n = group.pages.length;
  if (!expected || n === expected) return { level: "ok", text: `${plural(n, "page")}${expected ? ", as expected" : ""}` };
  const text = `${plural(n, "page")}, but this form is ${plural(expected, "page")}.`;
  if (n > expected && n % expected === 0)
    return { level: "warn", text: `${text} Likely ${n / expected} separate forms.`, parts: n / expected };
  return { level: "warn", text };
}

function renderReview() {
  const { groups, run } = state;
  const flagged = groups.filter((g) => ["warn", "bad"].includes(issue(g).level)).length;
  $("#review-sub").textContent =
    `${run.file} · ${plural(run.pages, "page")} · ${plural(groups.length, "group")} found · ` +
    (flagged ? `${flagged} need${flagged === 1 ? "s" : ""} a look` : "all look right");

  const options = (selected) =>
    [...state.formTypes.map((f) => [f.id, f.name]), ["skip", "Skip these pages"]]
      .map(([id, name]) => `<option value="${esc(id)}" ${id === selected ? "selected" : ""}>${esc(name)}</option>`)
      .join("");

  $("#groups").innerHTML = groups
    .map((g, i) => {
      const it = issue(g);
      const chips = ranges(g.pages)
        .map(([a, b]) => {
          const on = state.page >= a && state.page <= b ? "on" : "";
          return `<button class="chip ${on}" data-page="${a}">p. ${a === b ? a : `${a} to ${b}`}</button>`;
        })
        .join("");
      const flaggedGroup = it.level === "warn" || it.level === "bad";
      return `<div class="group ${it.level}" data-index="${i}">
        <div class="row">
          <select aria-label="Form type">${options(g.form_type)}</select>
          <span class="spacer"></span>
          <span class="pill ${g.confidence < LOW_CONFIDENCE ? "bad" : "ok"}">Confidence ${g.confidence.toFixed(2)}</span>
        </div>
        <div class="chips">${chips}${flaggedGroup ? "" : `<span class="sub">${esc(it.text)}</span>`}</div>
        ${flaggedGroup ? `<p class="issue">${esc(it.text)}</p>` : ""}
        ${it.parts ? `<button class="action" data-separate="${it.parts}">Separate into ${it.parts} forms</button>` : ""}
        ${it.confirm ? `<button class="action" data-confirm>The form type is right</button>` : ""}
      </div>`;
    })
    .join("");

  const assigned = groups.filter((g) => g.form_type !== "skip").reduce((n, g) => n + g.pages.length, 0);
  const skipped = groups.reduce((n, g) => n + g.pages.length, 0) - assigned;
  $("#assigned").textContent = `${assigned} of ${run.pages} pages assigned` + (skipped ? `, ${skipped} skipped` : "");
  $("#review-credits").textContent = run.practice
    ? "Practice run: no credits are used"
    : `Extracting ${plural(assigned, "page")} will use about ${credits(assigned * state.credits.extract)}`;
  renderPreview();
}

function renderPreview() {
  $("#preview-label").textContent = `Page ${state.page} of ${state.run.pages}`;
  $("#preview-img").src = `/api/runs/${state.runId}/pages/${state.page}`;
}

$("#groups").onclick = (e) => {
  const card = e.target.closest(".group");
  if (!card) return;
  const i = Number(card.dataset.index);
  const group = state.groups[i];
  if (e.target.dataset.page) {
    state.page = Number(e.target.dataset.page);
  } else if (e.target.dataset.separate) {
    const size = group.pages.length / Number(e.target.dataset.separate);
    const parts = [];
    for (let at = 0; at < group.pages.length; at += size) parts.push({ ...group, pages: group.pages.slice(at, at + size) });
    state.groups.splice(i, 1, ...parts);
  } else if ("confirm" in e.target.dataset) {
    group.checked = true;
  } else {
    return;
  }
  renderReview();
};
$("#groups").onchange = (e) => {
  const group = state.groups[Number(e.target.closest(".group").dataset.index)];
  group.form_type = e.target.value;
  group.checked = true;
  renderReview();
};

function turnPage(by) {
  state.page = Math.min(state.run.pages, Math.max(1, state.page + by));
  renderReview();
}
$("#prev").onclick = () => turnPage(-1);
$("#next").onclick = () => turnPage(1);

// Shows the home screen with the setup as the server has it now, so the supported forms are never stale
async function loadHome() {
  renderHome();
  if (saveTimer) await saveNow(); // an edit in Setup that hasn't been saved yet
  const s = await api("GET", "/api/state");
  Object.assign(state, { formTypes: s.form_types, hasKey: s.has_key, keyEnding: s.key_ending, practice: s.practice });
  renderHome();
  show();
}

function goHome() {
  state.runScreen = "home";
  state.runId = state.run = null;
  loadHome();
  show();
}
$("#restart").onclick = goHome;
$("#failed-restart").onclick = goHome;
$("#again").onclick = goHome;

$("#extract").onclick = async () => {
  const groups = state.groups.map(({ form_type, pages }) => ({ form_type, pages }));
  try {
    await api("POST", `/api/runs/${state.runId}/groups`, groups);
  } catch (e) {
    $("#review-credits").textContent = e.message;
    return;
  }
  state.runScreen = "progress";
  poll();
};

// ---- Done

function renderDone() {
  const { summary, forms } = state.run;
  const total = summary.green + summary.yellow + summary.red;
  $("#done-title").textContent = `${plural(total, "field")} extracted from ${plural(forms, "form")}`;
  $("#n-green").textContent = summary.green;
  $("#n-yellow").textContent = summary.yellow;
  $("#n-red").textContent = summary.red;
  $("#done-note").textContent =
    (state.run.practice ? "Practice run: these values are sample data, not read by Unsiloed. " : "") +
    (summary.blank ? `${plural(summary.blank, "field")} had no value on the form and ${summary.blank === 1 ? "is" : "are"} left uncolored. ` : "") +
    `Saved as ${state.run.excel} in ${state.run.folder}`;
  $("#done-source").textContent = state.run.source
    ? `Made from ${state.run.source}`
    : `Made from ${state.run.file}, the file you chose`;
}
const openExcel = (what) => async () => {
  try {
    await api("POST", `/api/runs/${state.runId}/open`, { what });
  } catch (e) {
    $("#done-note").textContent = e.message;
  }
};
$("#open-excel").onclick = openExcel("file");
$("#show-folder").onclick = openExcel("folder");
$("#open-packet").onclick = openExcel("packet");

// ---- Setup

let saveTimer;
async function saveNow() {
  clearTimeout(saveTimer);
  saveTimer = null;
  for (const form of state.formTypes)
    for (const field of form.fields)
      if (!field.key) field.key = field.name.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  await api("PUT", "/api/form-types", state.formTypes);
  $("#saved") && ($("#saved").textContent = "Saved");
}
function save() {
  clearTimeout(saveTimer);
  $("#saved") && ($("#saved").textContent = "Saving…");
  saveTimer = setTimeout(saveNow, 400);
}

function renderSetup() {
  const forms = state.formTypes;
  state.setupIndex = Math.min(state.setupIndex, forms.length - 1);
  $("#form-list").innerHTML = forms
    .map((f, i) => `<button class="form-item ${i === state.setupIndex ? "on" : ""}" data-index="${i}">${esc(f.name) || "Untitled"}</button>`)
    .join("");
  const form = forms[state.setupIndex];
  if (!form) {
    $("#editor").innerHTML = `<p class="sub">No form types yet. Add one, or reset to the K-1 defaults.</p>
      <div class="footer"><span class="spacer"></span><button data-act="reset">Reset to K-1 defaults</button></div>`;
    return;
  }
  const rows = form.fields
    .map((f, i) => `<div class="field" data-index="${i}">
        <input data-prop="name" value="${esc(f.name)}" placeholder="Box 1 ordinary income" aria-label="Field name">
        <select data-prop="type" aria-label="Type">
          <option value="number" ${f.type === "number" ? "selected" : ""}>Number</option>
          <option value="text" ${f.type === "text" ? "selected" : ""}>Text</option>
        </select>
        <input data-prop="description" value="${esc(f.description)}" placeholder="Optional hint, such as Part III box 1" aria-label="Hint">
        <button class="remove" data-act="remove-field" aria-label="Remove field">&times;</button>
      </div>`)
    .join("");
  $("#editor").innerHTML = `
    <label for="f-name">Name</label>
    <input id="f-name" data-form="name" value="${esc(form.name)}">
    <label for="f-desc">How to recognize it (used for Split)</label>
    <input id="f-desc" data-form="description" value="${esc(form.description)}" placeholder="Schedule K-1 (Form 1065), one page">
    <label for="f-pages">Pages per form</label>
    <input id="f-pages" class="pages-input" data-form="pages" type="number" min="1" value="${esc(form.pages)}">
    <div class="row" style="margin-top:12px">
      <label style="margin:0">Fields to extract (used for Extract): ${form.fields.length}</label>
      <span class="spacer"></span>
      <button class="link-button" data-act="paste">Paste JSON</button>
    </div>
    <div id="paste" class="paste" hidden>
      <textarea id="paste-text" placeholder='{ "properties": { "box_1": { "type": "number", "description": "Part III box 1" } } }'></textarea>
      <p id="paste-error" class="error"></p>
      <button data-act="use-json">Replace fields with this schema</button>
    </div>
    <div class="fields">
      <div class="field-head"><span>Field</span><span>Type</span><span>Hint</span><span></span></div>
      ${rows}
      <button class="link-button" data-act="add-field">+ Add field</button>
    </div>
    <div class="footer">
      <span id="saved" class="pill muted">Saved</span>
      <span class="spacer"></span>
      <button data-act="delete-form">Delete this form type</button>
      <button data-act="reset">Reset to K-1 defaults</button>
    </div>`;
}

$("#form-list").onclick = (e) => {
  if (!e.target.dataset.index) return;
  state.setupIndex = Number(e.target.dataset.index);
  renderSetup();
};
$("#add-form").onclick = () => {
  state.formTypes.push({ id: `form_${Date.now()}`, name: "New form", description: "", pages: 1, fields: [] });
  state.setupIndex = state.formTypes.length - 1;
  renderSetup();
  save();
  $("#f-name").select();
};

// typing updates the saved setup without redrawing, so the cursor stays put
$("#editor").oninput = (e) => {
  const form = state.formTypes[state.setupIndex];
  const el = e.target;
  if (el.dataset.form) {
    form[el.dataset.form] = el.dataset.form === "pages" ? Math.max(1, Number(el.value) || 1) : el.value;
    if (el.dataset.form === "name") $(`.form-item[data-index="${state.setupIndex}"]`).textContent = el.value || "Untitled";
  } else if (el.dataset.prop) {
    form.fields[Number(el.closest(".field").dataset.index)][el.dataset.prop] = el.value;
  } else {
    return;
  }
  save();
};

$("#editor").onclick = async (e) => {
  const act = e.target.dataset.act;
  const form = state.formTypes[state.setupIndex];
  if (act === "add-field") {
    form.fields.push({ key: "", name: "", type: "number", description: "" });
    renderSetup();
    $("#editor .field:last-of-type input").focus();
  } else if (act === "remove-field") {
    form.fields.splice(Number(e.target.closest(".field").dataset.index), 1);
    renderSetup();
  } else if (act === "paste") {
    $("#paste").hidden = !$("#paste").hidden;
    return;
  } else if (act === "use-json") {
    try {
      const schema = JSON.parse($("#paste-text").value);
      const props = schema.properties ?? schema;
      const fields = Object.entries(props).map(([key, p]) => ({
        key, name: key, type: ["number", "integer"].includes(p.type) ? "number" : "text", description: p.description ?? "",
      }));
      if (!fields.length) throw new Error();
      form.fields = fields;
      renderSetup();
    } catch {
      $("#paste-error").textContent = "That isn't a JSON schema with properties. Check it and try again.";
      return;
    }
  } else if (act === "delete-form") {
    if (!confirm(`Delete "${form.name}"?`)) return;
    state.formTypes.splice(state.setupIndex, 1);
    renderSetup();
  } else if (act === "reset") {
    if (!confirm("Replace all form types with the K-1 defaults?")) return;
    state.formTypes = await api("POST", "/api/form-types/reset");
    state.setupIndex = 0;
    renderSetup();
    return;
  } else {
    return;
  }
  save();
};

// ---- Start

$("#nav").onclick = (e) => {
  if (!e.target.dataset.view) return;
  state.view = e.target.dataset.view;
  if (state.view === "setup") renderSetup();
  else if (state.runScreen === "home") loadHome();
  else if (state.runScreen === "review") renderReview();
  show();
};

(async () => {
  const s = await api("GET", "/api/state");
  Object.assign(state, { hasKey: s.has_key, keyEnding: s.key_ending, practice: s.practice, formTypes: s.form_types, samples: s.samples, credits: s.credits });
  $("#key-file").textContent = s.key_file;
  $("#test-server").hidden = !s.test_server;
  state.view = "run"; // with no key saved, the app is in practice mode
  renderHome();
  show();
})();
