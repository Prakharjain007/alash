// Studio Slate Cull review app. Keyboard first: arrows move, P picks, X rejects, Space opens the
// big view, C compares the burst, A takes the suggestion for the burst.
"use strict";

const token = new URLSearchParams(location.search).get("t") || sessionStorage.getItem("cull-token");
if (token) {
  sessionStorage.setItem("cull-token", token);
  if (new URLSearchParams(location.search).has("t")) history.replaceState(null, "", location.pathname);
}
const $ = (id) => document.getElementById(id);

const BUCKETS = [
  ["ai_pick", "AI selected"],
  ["needs_review", "Needs review"],
  ["duplicate", "Duplicates"],
  ["blurred", "Blurred"],
  ["closed_eyes", "Closed eyes"],
  ["mid_speech", "Mid-speech"],
  ["exposure", "Exposure"],
  ["", "All photos"],
  ["undecided", "Not decided yet"],
  ["my_pick", "My picks"],
  ["my_reject", "My rejects"],
];
const FLAG_TEXT = { blurred: "Soft", closed_eyes: "Eyes", mid_speech: "Speech", exposure: "Exposure", duplicate: "Dup" };
const COLORS = { red: "#c2473b", yellow: "#d39b2a", green: "#5f9e4f", blue: "#4a7bbf", purple: "#8a5bb5" };

const S = { summary: null, photos: [], index: 0, view: "grid", filter: { bucket: "ai_pick" }, people: [], chapters: [], cameras: [], compare: [], cmpIndex: 0, detail: null, poll: null };

async function api(path, opts = {}) {
  const res = await fetch(path, {
    ...opts,
    headers: { "Content-Type": "application/json", "X-Cull-Token": token, ...(opts.headers || {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch { /* not json */ }
    throw new Error(typeof msg === "string" ? msg : "Something went wrong");
  }
  return res.json();
}
const img = (id, kind) => `/img/${id}/${kind}?t=${encodeURIComponent(token)}`;
const faceImg = (id, eyes) => `/img/face/${id}?t=${encodeURIComponent(token)}${eyes ? "&eyes=1" : ""}`;

function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 2200);
}
function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) node.append(kid.nodeType ? kid : document.createTextNode(kid));
  return node;
}
const fmtTime = (t) => (t ? new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");

// --- project ---------------------------------------------------------------------------------

async function openEvent(path) {
  try {
    S.summary = await api("/api/open", { method: "POST", body: { path } });
    $("empty").hidden = true;
    $("analyse-btn").disabled = false;
    $("profile").value = S.summary.profile || "balanced";
    await refreshAll();
    showView("grid");
    if (S.summary.pending > 0) toast(`${S.summary.pending} photos to analyse. Press Analyse.`);
  } catch (e) { toast(e.message); }
}

async function refreshAll() {
  S.summary = await api("/api/summary");
  $("project").textContent = `${S.summary.name} · ${S.summary.photos} photos`;
  $("project").title = S.summary.folder;
  $("export-btn").disabled = !S.summary.analysed;
  $("taste").textContent = S.summary.taste_blend > 0 ? `Your taste counts for ${Math.round(S.summary.taste_blend * 100)}% of the suggestions.` : "";
  renderBuckets();
  [S.people, S.chapters, S.cameras] = await Promise.all([api("/api/people"), api("/api/chapters"), api("/api/cameras")]);
  renderPeople(); renderChapters(); renderCameras();
  await loadPhotos();
}

function renderBuckets() {
  const c = S.summary?.counts || {};
  const all = S.summary?.analysed || 0;
  const undecided = all - (c.my_pick || 0) - (c.my_reject || 0);
  $("buckets").replaceChildren(...BUCKETS.map(([key, label]) => {
    const n = key === "" ? all : key === "undecided" ? undecided : c[key] || 0;
    const on = S.filter.bucket === key && S.filter.person === undefined && S.filter.chapter === undefined;
    return el("li", {}, el("button", { "aria-pressed": on ? "true" : "false", onclick: () => setFilter({ bucket: key }) },
      el("span", {}, label), el("span", { class: "count" }, String(n))));
  }));
}

function renderPeople() {
  if (!S.people.length) { $("people").replaceChildren(el("li", { class: "hint" }, "People appear after analysis.")); return; }
  $("people").replaceChildren(...S.people.slice(0, 40).map((p) => el("li", {},
    el("img", { src: faceImg(p.cover_face), alt: "" }),
    el("button", { class: "who", title: "Show their photos", onclick: () => setFilter({ person: p.id }) }, `${p.name || "Unnamed"} `, el("span", { class: "muted" }, `(${p.size})`)),
    el("button", { class: "ghost small", title: "Name", onclick: () => renamePerson(p) }, "✎"),
    el("button", { class: "star", "aria-pressed": p.vip ? "true" : "false", title: p.vip ? "VIP: counts for more" : "Mark as VIP", onclick: () => toggleVip(p) }, "★"))));
}
async function renamePerson(p) {
  const name = prompt("Name (bride, groom, mother…)", p.name || "");
  if (name === null) return;
  await api(`/api/people/${p.id}`, { method: "PUT", body: { name } });
  S.people = await api("/api/people");
  renderPeople();
}
async function toggleVip(p) {
  await api(`/api/people/${p.id}`, { method: "PUT", body: { vip: !p.vip } });
  toast(p.vip ? "No longer VIP" : `${p.name || "This person"} is a VIP: their photos count for more`);
  await refreshAll();
}

function renderChapters() {
  $("chapters").replaceChildren(...S.chapters.map((c) => el("li", {},
    el("button", { "aria-pressed": S.filter.chapter === c.id ? "true" : "false", onclick: () => setFilter({ chapter: c.id }), ondblclick: () => renameChapter(c), title: "Double-click to rename" },
      el("span", {}, c.name), el("span", { class: "count" }, String(c.photos))))));
}
async function renameChapter(c) {
  const name = prompt("Chapter name (Haldi, Mehendi, Pheras, Reception…)", c.name);
  if (!name) return;
  await api(`/api/chapters/${c.id}`, { method: "PUT", body: { name } });
  S.chapters = await api("/api/chapters");
  renderChapters();
}

function renderCameras() {
  $("cameras").replaceChildren(...S.cameras.map((c) => {
    const off = Math.round(c.offset || 0);
    const how = c.source === "main" ? "main camera" : c.source === "manual" ? "set by you" : c.source === "auto" ? "matched" : "not matched";
    const label = c.source === "main" ? "" : ` ${off >= 0 ? "+" : ""}${Math.floor(Math.abs(off) / 60) * Math.sign(off || 1)}m ${Math.abs(off) % 60}s`;
    return el("li", { class: "hint" }, `${c.camera.split("#")[0]} · ${c.photos} · ${how}${label}`);
  }));
}

// --- photos ----------------------------------------------------------------------------------

function setFilter(f) {
  S.filter = f;
  S.index = 0;
  renderBuckets(); renderChapters();
  loadPhotos();
  showView("grid");
}

async function loadPhotos() {
  const params = new URLSearchParams();
  if (S.filter.bucket) params.set("bucket", S.filter.bucket);
  if (S.filter.person !== undefined) params.set("person", S.filter.person);
  if (S.filter.chapter !== undefined) params.set("chapter", S.filter.chapter);
  S.photos = await api(`/api/photos?${params}`);
  S.index = Math.min(S.index, Math.max(0, S.photos.length - 1));
  const title = S.filter.person !== undefined ? `People: ${S.people.find((p) => p.id === S.filter.person)?.name || "Unnamed"}`
    : S.filter.chapter !== undefined ? S.chapters.find((c) => c.id === S.filter.chapter)?.name
    : BUCKETS.find(([k]) => k === (S.filter.bucket || ""))?.[1];
  $("view-title").textContent = title || "";
  $("view-count").textContent = `${S.photos.length} photos`;
  renderGrid();
  if (S.view === "loupe") renderLoupe();
}

function tile(p, i) {
  const badges = [];
  if (p.ai_label === "pick") badges.push(el("span", { class: "badge ai" }, "AI"));
  if (p.ai_label === "review") badges.push(el("span", { class: "badge rev" }, "Review"));
  for (const b of p.buckets) if (FLAG_TEXT[b]) badges.push(el("span", { class: "badge flag" }, FLAG_TEXT[b]));
  if (/VIP/.test(p.reason || "")) badges.push(el("span", { class: "badge vip" }, "VIP"));
  const node = el("div", {
    class: `tile${i === S.index ? " selected" : ""}${p.label ? " " + p.label : ""}`, tabindex: "-1", "data-i": i,
    onclick: () => select(i), ondblclick: () => { select(i); showView("loupe"); },
  },
    el("img", { src: img(p.id, "thumb"), alt: p.name, loading: "lazy", decoding: "async" }),
    el("div", { class: "badges" }, badges),
    p.label ? el("span", { class: `decision ${p.label}` }, p.label === "pick" ? "P" : "X") : null,
    el("div", { class: "meta" }, el("span", { class: "name", title: p.reason || "" }, p.name),
      el("span", {}, p.color ? el("span", { class: "dot", style: `background:${COLORS[p.color]}` }) : null, " ",
        el("span", { class: "stars" }, "★".repeat(p.rating || 0)))));
  return node;
}

function renderGrid() {
  const grid = $("grid");
  const nodes = [];
  let last = null;
  S.photos.forEach((p, i) => {
    if (S.filter.bucket === "" && p.burst !== last && last !== null) nodes.push(el("div", { class: "burst-sep" }, fmtTime(p.time)));
    last = p.burst;
    nodes.push(tile(p, i));
  });
  grid.replaceChildren(...nodes);
  if (!S.photos.length) grid.append(el("p", { class: "muted" }, S.summary?.analysed ? "Nothing here." : "Press Analyse to review this event."));
}

function updateTile(i) {
  const old = document.querySelector(`.tile[data-i="${i}"]`);
  if (old && S.photos[i]) old.replaceWith(tile(S.photos[i], i));
}

function select(i) {
  if (!S.photos.length) return;
  const prev = S.index;
  S.index = Math.max(0, Math.min(S.photos.length - 1, i));
  updateTile(prev); updateTile(S.index);
  document.querySelector(`.tile[data-i="${S.index}"]`)?.scrollIntoView({ block: "nearest" });
  if (S.view === "loupe") renderLoupe();
}

function showView(view) {
  S.view = view;
  $("grid-view").hidden = view !== "grid";
  $("loupe-view").hidden = view !== "loupe";
  $("compare-view").hidden = view !== "compare";
  if (view === "loupe") renderLoupe();
  if (view === "grid") document.querySelector(`.tile[data-i="${S.index}"]`)?.scrollIntoView({ block: "center" });
}

async function renderLoupe() {
  const p = S.photos[S.index];
  if (!p) return;
  const d = await api(`/api/photo/${p.id}`);
  S.detail = d;
  const stage = $("stage");
  stage.querySelector("img")?.remove();
  const big = el("img", { src: img(p.id, "preview"), alt: p.name });
  stage.prepend(big);
  big.onload = () => drawBoxes(big, d);
  const f = d.features || {};
  $("info").replaceChildren(
    el("h3", {}, p.name),
    el("div", { class: "why" }, d.ai_label === "pick" ? "Suggested keeper" : d.ai_label === "review" ? "Best of its burst, but check it" : "Not suggested",
      d.reason ? el("div", { class: "muted" }, d.reason) : null),
    el("dl", {},
      el("dt", {}, "Taken"), el("dd", {}, fmtTime(p.time)),
      el("dt", {}, "Camera"), el("dd", {}, (d.camera || "").split("#")[0]),
      el("dt", {}, "Settings"), el("dd", {}, [d.exposure, d.iso ? `ISO ${d.iso}` : ""].filter(Boolean).join(" · ") || "—"),
      el("dt", {}, "Burst"), el("dd", {}, `${d.burst.indexOf(p.id) + 1} of ${d.burst.length}`),
      el("dt", {}, "Same moment"), el("dd", {}, `${d.moment.length} frames`),
      el("dt", {}, "Faces"), el("dd", {}, String(d.faces.length)),
      el("dt", {}, "Sharpness"), el("dd", {}, f.sharpness ? Math.round(f.sharpness).toString() : "—"),
      el("dt", {}, "RAW"), el("dd", {}, d.raw_rel ? "Yes" : "No")),
    el("p", { class: "hint" }, "P pick · X reject · 1–5 stars · 6–9 colour · C compare burst · A take suggestion · Esc grid"));
  $("eyes").replaceChildren(...d.faces.filter((x) => x.size >= 40).slice(0, 8).map((x) => el("figure", {},
    el("img", { src: faceImg(x.id, true), alt: "Eyes" }),
    el("figcaption", {}, `${x.person || "Face"}${x.vip ? " ★" : ""} · ${x.blink >= 0.5 ? "eyes closed" : "eyes open"}`))));
}

function drawBoxes(image, d) {
  const box = $("boxes");
  box.replaceChildren();
  const r = image.getBoundingClientRect(), s = $("stage").getBoundingClientRect();
  const scale = r.width / image.naturalWidth;
  for (const f of d.faces) {
    const [x, y, w, h] = f.box;
    const bad = (f.blink ?? 0) >= 0.5 || (f.speech ?? 0) >= 0.45;
    const tags = [f.person, (f.blink ?? 0) >= 0.5 ? "closed" : null, (f.speech ?? 0) >= 0.45 ? "speaking" : null].filter(Boolean).join(" · ");
    box.append(el("div", { class: `facebox${bad ? " bad" : ""}`, style: `left:${r.left - s.left + x * scale}px;top:${r.top - s.top + y * scale}px;width:${w * scale}px;height:${h * scale}px` }, tags ? el("span", {}, tags) : null));
  }
}

async function openCompare() {
  const p = S.photos[S.index];
  if (!p) return;
  const d = await api(`/api/photo/${p.id}`);
  const ids = d.moment.length > d.burst.length ? d.moment : d.burst;
  S.compare = await Promise.all(ids.slice(0, 6).map((id) => api(`/api/photo/${id}`)));
  S.cmpIndex = Math.max(0, S.compare.findIndex((c) => c.id === p.id));
  $("compare-title").textContent = d.moment.length > d.burst.length ? `Same moment, ${d.moment.length} frames from ${new Set(S.compare.map((c) => c.camera)).size} cameras` : `Burst of ${d.burst.length}`;
  renderCompare();
  showView("compare");
}

function renderCompare() {
  $("compare").replaceChildren(...S.compare.map((c, i) => {
    const row = S.photos.find((p) => p.id === c.id);
    const label = row?.label;
    return el("div", { class: `cmp${i === S.cmpIndex ? " selected" : ""}`, onclick: () => { S.cmpIndex = i; renderCompare(); } },
      el("div", { class: "img" }, el("img", { src: img(c.id, "preview"), alt: c.rel })),
      el("div", { class: "eyes" }, c.faces.filter((x) => x.size >= 40).slice(0, 4).map((x) => el("img", { src: faceImg(x.id, true), alt: "Eyes" }))),
      el("div", { class: "foot" }, el("span", {}, c.ai_label === "pick" ? "AI pick" : c.ai_label === "review" ? "Check" : ""),
        el("span", { class: "muted" }, c.reason || ""),
        label ? el("span", { class: `decision ${label}`, style: "position:static" }, label === "pick" ? "P" : "X") : null));
  }));
}

// --- decisions ---------------------------------------------------------------------------------

async function decide(change, ids) {
  const target = ids || [S.view === "compare" ? S.compare[S.cmpIndex]?.id : S.photos[S.index]?.id].filter(Boolean);
  if (!target.length) return;
  await api("/api/decide", { method: "POST", body: { ids: target, ...change } });
  for (const p of S.photos) if (target.includes(p.id)) {
    if (change.clear) p.label = null; else if (change.label && change.label !== "keep") p.label = change.label;
    if (change.rating !== undefined && change.rating !== null) p.rating = change.rating;
    if (change.color && change.color !== "keep") p.color = change.color === "none" ? null : change.color;
  }
  if (S.view === "compare") renderCompare(); else updateTile(S.index);
  S.summary = await api("/api/summary");
  renderBuckets();
}

async function acceptBurst() {
  const id = S.view === "compare" ? S.compare[S.cmpIndex]?.id : S.photos[S.index]?.id;
  if (!id) return;
  const r = await api(`/api/accept-burst/${id}`, { method: "POST" });
  toast(r.picked.length ? `Kept ${r.picked.length} suggested photos` : "Review this burst manually.");
  await loadPhotos();
  S.summary = await api("/api/summary");
  renderBuckets();
  if (S.view === "compare") showView("grid");
}

async function undo() {
  const r = await api("/api/undo", { method: "POST" });
  toast(r.undone === "export" ? `Export undone: ${r.moved} files moved to the project bin` : r.undone ? "Undone" : "Nothing to undo");
  await refreshAll();
}

// --- analysis --------------------------------------------------------------------------------

async function analyse() {
  try {
    await api("/api/analyse", { method: "POST", body: { profile: $("profile").value, eco: $("eco").checked } });
    $("analyse-btn").textContent = "Stop";
    $("progress").hidden = false;
    poll();
  } catch (e) { toast(e.message); }
}
async function poll() {
  clearTimeout(S.poll);
  const p = await api("/api/progress");
  const pct = p.total ? Math.round((p.done / p.total) * 100) : p.stage === "done" ? 100 : 5;
  $("bar").style.width = `${pct}%`;
  const eta = p.per_second && p.total > p.done ? ` · about ${Math.ceil((p.total - p.done) / p.per_second / 60)} min left` : "";
  $("progress-text").textContent = p.stage === "analysing" ? `${p.done} of ${p.total} · ${p.per_second.toFixed(1)}/s on ${p.workers} cores${eta}` : p.message;
  if (p.running) { S.poll = setTimeout(poll, 700); return; }
  $("analyse-btn").textContent = "Analyse";
  if (p.errors) toast(`${p.errors} files couldn't be read; they're left out.`);
  await refreshAll();
  setTimeout(() => { $("progress").hidden = true; }, 4000);
}

// --- dialogs ---------------------------------------------------------------------------------

function dialog(...content) {
  $("dialog-body").replaceChildren(...content);
  $("dialog").showModal();
}
const close = () => $("dialog").close();

async function openDialog() {
  const recent = await api("/api/recent").catch(() => []);
  const input = el("input", { type: "text", placeholder: "D:\\Weddings\\Priya and Arjun", value: recent[0] || "" });
  dialog(el("h2", {}, "Open an event"),
    el("label", {}, "Event folder", input),
    el("div", { class: "row" },
      el("button", { type: "button", class: "ghost", onclick: async () => { const r = await api("/api/pick-folder", { method: "POST" }); if (r.path) input.value = r.path; } }, "Browse…"),
      el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"),
      el("button", { type: "button", class: "primary", onclick: () => { close(); openEvent(input.value); } }, "Open")),
    recent.length ? el("div", {}, el("p", { class: "hint" }, "Recent"), ...recent.map((r) => el("button", { type: "button", class: "link", onclick: () => { close(); openEvent(r); } }, r))) : null);
}

function ingestDialog() {
  const card = el("input", { type: "text", placeholder: "E:\\DCIM" });
  const event = el("input", { type: "text", value: S.summary?.folder || "" });
  const backup = el("input", { type: "text", placeholder: "Optional: F:\\Backup\\Weddings" });
  const sub = el("input", { type: "text", placeholder: "Optional: Day 1 Camera A" });
  const status = el("p", { class: "hint" });
  dialog(el("h2", {}, "Import a card"),
    el("p", { class: "hint" }, "Copies every photo and video, checks each copy against the card, and can write a second copy to another drive. The card is only read."),
    el("label", {}, "Card", card), el("label", {}, "Event folder", event), el("label", {}, "Backup drive", backup), el("label", {}, "Into folder", sub), status,
    el("div", { class: "row" },
      el("button", { type: "button", class: "ghost", onclick: close }, "Close"),
      el("button", { type: "button", class: "primary", onclick: async () => {
        try {
          await api("/api/ingest", { method: "POST", body: { card: card.value, event: event.value, backup: backup.value || null, subfolder: sub.value || null } });
          const tick = async () => {
            const s = await api("/api/ingest");
            status.textContent = s.running ? `Copying ${s.done} of ${s.total}…` : s.report ? `Done: ${s.report.copied} copied, ${s.report.skipped} already there, ${s.report.failed.length} failed. You can remove the card.` : "";
            if (s.running) setTimeout(tick, 600); else if (s.report && event.value) { await openEvent(event.value); }
          };
          tick();
        } catch (e) { status.textContent = e.message; }
      } }, "Import")));
}

function exportDialog() {
  const k = S.summary?.keepers || 0;
  const files = el("select", {}, el("option", { value: "both" }, "RAW and JPEG"), el("option", { value: "raw" }, "RAW only (JPEG when there's no RAW)"), el("option", { value: "jpeg" }, "JPEG only"));
  const useAi = el("input", { type: "checkbox" });
  const xmpBox = el("input", { type: "checkbox", checked: true });
  dialog(el("h2", {}, "Approve and export"),
    el("p", { class: "hint" }, `You have ${k} confirmed picks. Export copies them into the event’s "Culled" folder. Originals stay where they are. Undo moves the export to the project bin.`),
    el("label", {}, "Files", files),
    el("div", { class: "opts" }, el("label", {}, useAi, "Include AI picks I haven't decided on"), el("label", {}, xmpBox, "XMP sidecars for Lightroom, Capture One, Photo Mechanic")),
    el("div", { class: "row" },
      el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"),
      el("button", { type: "button", class: "primary", onclick: async () => {
        close();
        toast("Exporting…");
        const r = await api("/api/export", { method: "POST", body: { files: files.value, use_ai: useAi.checked, sidecars: xmpBox.checked } });
        toast(`${r.photos} photos exported to ${r.folder}${r.failed.length ? `, ${r.failed.length} failed` : ""}`);
      } }, "Export")));
}

function storyDialog() {
  const count = el("select", {}, ...[30, 60, 100, 150].map((n) => el("option", { value: n, selected: n === 60 }, `${n} photos`)));
  const perChapter = el("input", { type: "checkbox" });
  const preview = el("div", { class: "story" });
  let ids = [];
  dialog(el("h2", {}, "Wedding story"),
    el("p", { class: "hint" }, "Picks the strongest photos across your chapters in time order, favouring your picks, stars and VIPs, and never two of the same moment. Name chapters in the sidebar first (double-click)."),
    el("label", {}, "How many", count), preview,
    el("div", { class: "opts" }, el("label", {}, perChapter, "One folder per chapter")),
    el("div", { class: "row" },
      el("button", { type: "button", class: "ghost", onclick: close }, "Close"),
      el("button", { type: "button", class: "outline", onclick: async () => {
        ids = (await api("/api/highlights", { method: "POST", body: { count: Number(count.value) } })).ids;
        preview.replaceChildren(...ids.map((id) => el("img", { src: img(id, "thumb"), alt: "" })));
      } }, "Build"),
      el("button", { type: "button", class: "primary", onclick: async () => {
        if (!ids.length) { toast("Build the story first"); return; }
        const r = await api("/api/highlights/export", { method: "POST", body: { ids, per_chapter: perChapter.checked } });
        close(); toast(`${r.photos} photos copied to ${r.folder}`);
      } }, "Copy to Highlights")));
}

function syncDialog() {
  const current = S.photos[S.index];
  dialog(el("h2", {}, "Sync camera clocks by hand"),
    el("p", { class: "hint" }, "When a second camera's clock couldn't be matched automatically: choose one photo from the main camera, remember its name, then choose a photo of the same moment from the other camera and enter both names here."),
    el("label", {}, "Main camera photo", el("input", { type: "text", id: "anchor-a", value: current?.name || "" })),
    el("label", {}, "Same moment, other camera", el("input", { type: "text", id: "anchor-b" })),
    el("div", { class: "row" },
      el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"),
      el("button", { type: "button", class: "primary", onclick: async () => {
        const all = await api("/api/photos");
        const find = (name) => all.find((p) => p.name.toLowerCase() === name.trim().toLowerCase());
        const a = find($("anchor-a").value), b = find($("anchor-b").value);
        if (!a || !b) { toast("Photo not found: use the file names"); return; }
        const r = await api("/api/cameras/anchor", { method: "POST", body: { main_photo: a.id, other_photo: b.id } });
        close(); toast(`Clock set: ${Math.round(r.offset)} s`); await refreshAll();
      } }, "Sync")));
}

function helpDialog() {
  const keys = [["← → ↑ ↓", "Move"], ["Space / Enter", "Big view"], ["Esc", "Back to the grid"], ["P", "Pick (keep)"], ["X", "Reject"], ["U", "Clear the decision"],
    ["1–5", "Stars"], ["0", "Clear stars"], ["6 7 8 9", "Red, yellow, green, blue label"], ["C", "Compare the burst (or the same moment from every camera)"],
    ["A", "Take the suggestion for this burst"], ["Tab", "Next burst"], ["Ctrl+Z", "Undo"], ["?", "This help"]];
  dialog(el("h2", {}, "Keyboard"), el("div", { class: "keys" }, ...keys.flatMap(([k, v]) => [el("kbd", {}, k), el("span", {}, v)])),
    el("div", { class: "row" }, el("button", { type: "button", class: "primary", onclick: close }, "Close")));
}

// --- keyboard ----------------------------------------------------------------------------------

function columns() {
  const tiles = [...document.querySelectorAll(".tile")];
  if (tiles.length < 2) return 1;
  const top = tiles[0].offsetTop;
  return Math.max(1, tiles.findIndex((t) => t.offsetTop !== top));
}

document.addEventListener("keydown", (e) => {
  if ($("dialog").open || ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
  if (!S.summary) return;
  const k = e.key;
  if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === "z") { e.preventDefault(); undo(); return; }
  if (S.view === "compare") {
    if (k === "ArrowRight") { S.cmpIndex = Math.min(S.compare.length - 1, S.cmpIndex + 1); renderCompare(); }
    else if (k === "ArrowLeft") { S.cmpIndex = Math.max(0, S.cmpIndex - 1); renderCompare(); }
    else if (k === "Escape") showView("grid");
  } else {
    if (k === "ArrowRight") select(S.index + 1);
    else if (k === "ArrowLeft") select(S.index - 1);
    else if (k === "ArrowDown" && S.view === "grid") { e.preventDefault(); select(S.index + columns()); }
    else if (k === "ArrowUp" && S.view === "grid") { e.preventDefault(); select(S.index - columns()); }
    else if (k === " " || k === "Enter") { e.preventDefault(); showView(S.view === "loupe" ? "grid" : "loupe"); }
    else if (k === "Escape") showView("grid");
    else if (k === "Tab") {
      e.preventDefault();
      const burst = S.photos[S.index]?.burst;
      const next = S.photos.findIndex((p, i) => i > S.index && p.burst !== burst);
      if (next >= 0) select(next);
    }
  }
  const lower = k.toLowerCase();
  if (lower === "p") decide({ label: "pick" }).then(() => S.view !== "compare" && select(S.index + 1));
  else if (lower === "x") decide({ label: "reject" }).then(() => S.view !== "compare" && select(S.index + 1));
  else if (lower === "u") decide({ clear: true, label: "keep" });
  else if (k >= "0" && k <= "5") decide({ rating: Number(k), label: "keep" });
  else if (k >= "6" && k <= "9") decide({ color: ["red", "yellow", "green", "blue"][Number(k) - 6], label: "keep" });
  else if (lower === "c" && S.view !== "compare") openCompare();
  else if (lower === "a") acceptBurst();
  else if (k === "?") helpDialog();
});

// --- start -----------------------------------------------------------------------------------

$("open-btn").onclick = openDialog;
$("empty-open").onclick = openDialog;
$("ingest-btn").onclick = ingestDialog;
$("help-btn").onclick = helpDialog;
$("undo-btn").onclick = undo;
$("export-btn").onclick = exportDialog;
$("story-btn").onclick = storyDialog;
$("sync-btn").onclick = syncDialog;
$("analyse-btn").onclick = async () => {
  const p = await api("/api/progress");
  if (p.running) { await api("/api/stop", { method: "POST" }); toast("Stopping. Finished photos are kept."); }
  else analyse();
};
$("profile").onchange = async () => {
  if (!S.summary?.analysed) return;
  S.summary = await api("/api/rescore", { method: "POST", body: { profile: $("profile").value, eco: false } });
  toast(`Sensitivity: ${$("profile").value}`);
  await refreshAll();
};
$("learn-btn").onclick = async () => {
  const r = await api("/api/learn", { method: "POST" });
  toast(r.trained ? `Learned from ${r.samples} of your decisions` : `Need at least 30 picks and rejects (have ${r.samples})`);
  await refreshAll();
};
$("people-help").onclick = () => toast("Star the couple and family: photos with VIPs count for more in the suggestions and the story.");
$("zoom").oninput = (e) => document.documentElement.style.setProperty("--tile", `${e.target.value}px`);
window.addEventListener("resize", () => { if (S.view === "loupe" && S.detail) { const i = $("stage").querySelector("img"); if (i) drawBoxes(i, S.detail); } });

(async () => {
  if (!token) { document.body.textContent = "Open the app from the link printed when it started."; return; }
  const recent = await api("/api/recent").catch(() => []);
  $("recent").replaceChildren(...recent.map((r) => el("li", {}, el("button", { class: "link", onclick: () => openEvent(r) }, r))));
  try { S.summary = await api("/api/summary"); $("empty").hidden = true; $("analyse-btn").disabled = false; await refreshAll(); showView("grid"); }
  catch { $("empty").hidden = false; }
})();
