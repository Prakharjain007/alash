// Studio Slate Cull review app.
"use strict";

const token = new URLSearchParams(location.search).get("t") || sessionStorage.getItem("cull-token");
if (token) {
  sessionStorage.setItem("cull-token", token);
  if (new URLSearchParams(location.search).has("t")) history.replaceState(null, "", location.pathname);
}
const $ = (id) => document.getElementById(id);

const BUCKETS = [
  ["final", "Final Selection"],
  ["all", "All Photos"],
  ["ai_pick", "AI suggestions"],
  ["needs_review", "Needs review"],
  ["duplicate", "Duplicates"],
  ["blurred", "Blurred"],
  ["closed_eyes", "Closed eyes"],
  ["mid_speech", "Possible mid-speech"],
  ["exposure", "Exposure"],
  ["no_subject", "No subject"],
  ["framing", "Framing"],
  ["undecided", "Uncategorized"],
  ["my_reject", "My rejects"],
];
// The catalog requires a positive integer before it can build or edit the selection.
const NO_DELIVERY_TARGET = Number.MAX_SAFE_INTEGER;
const deliveryTarget = (summary) => summary.final_limit === NO_DELIVERY_TARGET ? null : summary.final_limit;

const EXPOSURE_BUCKETS = [["overexposure", "Overexposed"], ["underexposure", "Underexposed"]];
const REVIEW_BUCKETS = new Set([...BUCKETS.slice(2), ...EXPOSURE_BUCKETS].map(([key]) => key));
const FLAG_TEXT = { blurred: "Soft", closed_eyes: "Eyes", mid_speech: "Possible speech", overexposure: "Overexposed", underexposure: "Underexposed", duplicate: "Dup", no_subject: "No subject", framing: "Framing" };
const SHOT_TEXT = { portrait: "Portrait", group: "Group", candid: "Candid", detail: "Detail", wide: "Wide" };
const COLORS = { red: "#c2473b", yellow: "#d39b2a", green: "#5f9e4f", blue: "#4a7bbf", purple: "#8a5bb5" };

const S = { summary: null, photos: [], index: 0, view: "grid", filter: { bucket: "final" }, people: [], chapters: [], cameras: [], compare: [], cmpIndex: 0, detail: null, poll: null };

async function api(path, opts = {}) {
  const res = await fetch(path, {
    ...opts,
    headers: { "Content-Type": "application/json", "X-Cull-Token": token, ...(opts.headers || {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch { /* not json */ }
    const error = new Error(typeof msg === "string" ? msg : "Something went wrong");
    error.status = res.status;
    throw error;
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
    S.filter = { bucket: "final" };
    S.index = 0;
    setHome(false);
    $("analyse-btn").disabled = false;
    $("profile").value = S.summary.profile || "balanced";
    renderCriteria();
    await refreshAll();
    openWorkspace("overview");
    labelTether(await api("/api/tether").catch(() => null));
  } catch (e) { toast(e.message); }
}

function renderSummary() {
  const summary = S.summary;
  $("event-header").hidden = false;
  $("layout").classList.add("has-event");
  for (const id of ["side", "filters-btn", "undo-btn", "export-btn", "workflow-btn", "tether-btn"]) $(id).hidden = false;
  $("resume-event").hidden = false;
  $("resume-name").textContent = summary.name;
  $("project").textContent = summary.name;
  $("project").title = summary.folder;
  $("project-count").textContent = `${summary.photos.toLocaleString()} ${summary.photos === 1 ? "photo" : "photos"}`;
  const target = deliveryTarget(summary);
  $("selection-progress").textContent = target == null
    ? `${summary.final_count.toLocaleString()} selected`
    : `${summary.final_count.toLocaleString()} of ${target.toLocaleString()} selected`;
  $("selection-limit-btn").textContent = target == null ? "Set photo limit" : "Edit limit";
  renderFinalChapters();
  $("taste").textContent = summary.taste_blend > 0 ? `Your taste counts for ${Math.round(summary.taste_blend * 100)}% of the suggestions.` : "";
  renderBuckets();
}

function renderCriteria() {
  const criteria = S.summary?.criteria || {};
  for (const box of $("criteria").querySelectorAll("[data-criterion]")) box.checked = criteria[box.dataset.criterion] !== false;
}

async function refreshAll() {
  S.summary = await api("/api/summary");
  renderSummary();
  renderCriteria();
  [S.people, S.chapters, S.cameras] = await Promise.all([api("/api/people"), api("/api/chapters"), api("/api/cameras")]);
  renderPeople(); renderChapters(); renderCameras(); renderFinalChapters();
  await loadPhotos();
}

function renderBuckets() {
  const counts = S.summary?.counts || {};
  const focused = document.activeElement?.dataset.bucket;
  function item([key, label]) {
    const count = key === "all" ? S.summary?.photos || 0 : key === "final" ? S.summary?.final_count || 0 : counts[key] || 0;
    const on = !S.workspace && S.filter.bucket === key;
    return el("li", { class: key === "final" || key === "all" ? "key-bucket" : "review-bucket" },
      el("button", { type: "button", "data-bucket": key, "aria-current": on ? "page" : null, onclick: () => setFilter({ bucket: key }) },
        el("span", { class: "bucket-label" }, ACTION_ICONS[key] ? actionIcon(key) : null, label),
        el("span", { class: "count" }, count.toLocaleString())),
      key === "exposure" ? el("ul", { class: "exposure-subcategories", "aria-label": "Exposure subcategories" },
        EXPOSURE_BUCKETS.map(item)) : null);
  }
  $("buckets").replaceChildren(...BUCKETS.map(item));
  if (focused) $("buckets").querySelector(`[data-bucket="${focused}"]`)?.focus();
}

function renderPeople() {
  $("priority-people").disabled = !S.people.length;
  if (!S.people.length) { $("people").replaceChildren(el("li", { class: "hint" }, "People appear after analysis.")); return; }
  $("people").replaceChildren(...S.people.slice(0, 40).map((p) => el("li", {},
    el("img", { src: faceImg(p.cover_face), alt: "", width: 34, height: 34, loading: "lazy" }),
    el("button", { class: "who", "aria-pressed": String(S.filter.person === p.id), title: "Show their photos", onclick: () => setFilter({ person: p.id }) }, el("span", { class: "person-name", title: p.name || "Unnamed" }, p.name || "Unnamed"), el("span", { class: "count" }, p.photo_count.toLocaleString())),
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

function renderFinalChapters() {
  const select = $("final-chapter");
  select.replaceChildren(el("option", { value: "" }, "All chapters"), ...S.chapters.map((chapter) =>
    el("option", { value: chapter.id }, chapter.name)));
  select.value = S.filter.bucket === "final" ? S.filter.chapter ?? "" : "";
  if (select.selectedIndex < 0) select.value = "";
}

function setFilter(f) {
  S.workspace = null;
  S.clusterView = false;
  S.swipeReview = false;
  renderWorkspaceNav();
  S.filter = f;
  renderFinalChapters();
  S.index = 0;
  S.photos = [];
  $("grid").replaceChildren(el("div", { class: "grid-empty" }, "Loading photos…"));
  renderBuckets(); renderPeople(); renderChapters();
  if ($("filters-btn").getAttribute("aria-expanded") === "true") {
    toggleFilters(false);
    $("filters-btn").focus();
  }
  showView("grid");
  return loadPhotos().catch((e) => {
    renderGrid();
    toast(e.message);
  });
}

async function loadPhotos() {
  const request = ++loadPhotos.request;
  const params = new URLSearchParams();
  if (S.filter.bucket) params.set("bucket", S.filter.bucket);
  if (S.filter.person !== undefined) params.set("person", S.filter.person);
  if (S.filter.chapter !== undefined) params.set("chapter", S.filter.chapter);
  const photos = await api(`/api/photos?${params}`);
  if (request !== loadPhotos.request) return;
  S.photos = photos;
  const final = S.filter.bucket === "final";
  $("cluster-btn").hidden = S.filter.bucket !== "all" && S.filter.bucket !== "duplicate";
  $("cluster-btn").setAttribute("aria-pressed", String(Boolean(S.clusterView)));
  $("shortlist-toolbar").hidden = !final;
  const shortlist = S.summary;
  const unfilled = shortlist?.final_limit != null && shortlist.final_limit < shortlist.photos
    && shortlist.final_count > 0 && shortlist.final_count < shortlist.final_limit && !shortlist.pending && !shortlist.final_people_first;
  $("shortlist-notice").hidden = !final || !unfilled;
  if (final && unfilled) {
    $("shortlist-notice-text").textContent = `${shortlist.final_count} selected. Review flagged photos to add more up to your limit of ${shortlist.final_limit}.`;
  }
  if (final && $("final-group").value === "chapter") {
    const chapterOrder = new Map(S.chapters.map((chapter, index) => [chapter.id, index]));
    S.photos.sort((a, b) =>
      (chapterOrder.get(a.chapter) ?? Infinity) - (chapterOrder.get(b.chapter) ?? Infinity));
  }
  S.index = Math.min(S.index, Math.max(0, S.photos.length - 1));
  const title = S.filter.person !== undefined ? `People: ${S.people.find((p) => p.id === S.filter.person)?.name || "Unnamed"}`
    : final ? "Final Selection"
    : S.filter.chapter !== undefined ? S.chapters.find((c) => c.id === S.filter.chapter)?.name
    : [...BUCKETS, ...EXPOSURE_BUCKETS].find(([k]) => k === S.filter.bucket)?.[1];
  $("view-title").textContent = title || "";
  $("view-purpose").textContent = final ? "The photos you will export."
    : S.filter.bucket === "ai_pick" ? "Candidate keepers. Open Final Selection to see what will be exported." : "";
  $("view-count").textContent = `${S.photos.length.toLocaleString()} ${S.photos.length === 1 ? "photo" : "photos"}`;
  renderGrid();
  if (S.view === "loupe") renderLoupe().catch((error) => toast(error.message));
}

loadPhotos.request = 0;

function reviewable(photo) {
  return !photo.error && photo.analysed !== 0;
}

function currentPhoto() {
  return S.view === "compare" ? S.compare[S.cmpIndex] : S.photos[S.index];
}

// Font Awesome Free 7.3.1 by Fonticons, Inc. SVG icons licensed under CC BY 4.0.
// https://fontawesome.com/license/free
const ACTION_ICONS = {
  overview: { viewBox: "0 0 512 512", path: "M0 256a256 256 0 1 1 512 0 256 256 0 1 1 -512 0zM288 96a32 32 0 1 0 -64 0 32 32 0 1 0 64 0zM256 416c35.3 0 64-28.7 64-64 0-16.2-6-31.1-16-42.3l69.5-138.9c5.9-11.9 1.1-26.3-10.7-32.2s-26.3-1.1-32.2 10.7L261.1 288.2c-1.7-.1-3.4-.2-5.1-.2-35.3 0-64 28.7-64 64s28.7 64 64 64zM176 144a32 32 0 1 0 -64 0 32 32 0 1 0 64 0zM96 288a32 32 0 1 0 0-64 32 32 0 1 0 0 64zm352-32a32 32 0 1 0 -64 0 32 32 0 1 0 64 0z" },
  inbox: { viewBox: "0 0 512 512", path: "M232.5 5.2c14.9-6.9 32.1-6.9 47 0l218.6 101c8.5 3.9 13.9 12.4 13.9 21.8s-5.4 17.9-13.9 21.8l-218.6 101c-14.9 6.9-32.1 6.9-47 0L13.9 149.8C5.4 145.8 0 137.3 0 128s5.4-17.9 13.9-21.8L232.5 5.2zM48.1 218.4l164.3 75.9c27.7 12.8 59.6 12.8 87.3 0l164.3-75.9 34.1 15.8c8.5 3.9 13.9 12.4 13.9 21.8s-5.4 17.9-13.9 21.8l-218.6 101c-14.9 6.9-32.1 6.9-47 0L13.9 277.8C5.4 273.8 0 265.3 0 256s5.4-17.9 13.9-21.8l34.1-15.8zM13.9 362.2l34.1-15.8 164.3 75.9c27.7 12.8 59.6 12.8 87.3 0l164.3-75.9 34.1 15.8c8.5 3.9 13.9 12.4 13.9 21.8s-5.4 17.9-13.9 21.8l-218.6 101c-14.9 6.9-32.1 6.9-47 0L13.9 405.8C5.4 401.8 0 393.3 0 384s5.4-17.9 13.9-21.8z" },
  coverage: { viewBox: "0 0 512 512", path: "M256 0a64 64 0 1 1 0 128 64 64 0 1 1 0-128zm96 312c0 25-12.7 47-32 59.9l0 92.1c0 26.5-21.5 48-48 48l-32 0c-26.5 0-48-21.5-48-48l0-92.1C172.7 359 160 337 160 312l0-40c0-53 43-96 96-96s96 43 96 96l0 40zM96 32a56 56 0 1 1 0 112 56 56 0 1 1 0-112zm16 240l0 32c0 32.5 12.1 62.1 32 84.7l0 75.3c0 1.2 0 2.5 .1 3.7-8.5 7.6-19.7 12.3-32.1 12.3l-32 0c-26.5 0-48-21.5-48-48l0-56.6C12.9 364.4 0 343.7 0 320l0-32c0-53 43-96 96-96 12.7 0 24.8 2.5 35.9 6.9-12.6 21.4-19.9 46.4-19.9 73.1zM368 464l0-75.3c19.9-22.5 32-52.2 32-84.7l0-32c0-26.7-7.3-51.6-19.9-73.1 11.1-4.5 23.2-6.9 35.9-6.9 53 0 96 43 96 96l0 32c0 23.7-12.9 44.4-32 55.4l0 56.6c0 26.5-21.5 48-48 48l-32 0c-12.3 0-23.6-4.6-32.1-12.3 0-1.2 .1-2.5 .1-3.7zM416 32a56 56 0 1 1 0 112 56 56 0 1 1 0-112z" },
  storyboard: { viewBox: "0 0 448 512", path: "M0 96C0 60.7 28.7 32 64 32l320 0c35.3 0 64 28.7 64 64l0 320c0 35.3-28.7 64-64 64L64 480c-35.3 0-64-28.7-64-64L0 96zM48 368l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16l-32 0c-8.8 0-16 7.2-16 16zm304-16c-8.8 0-16 7.2-16 16l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16l-32 0zM48 240l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16l-32 0c-8.8 0-16 7.2-16 16zm304-16c-8.8 0-16 7.2-16 16l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16l-32 0zM48 112l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16L64 96c-8.8 0-16 7.2-16 16zM352 96c-8.8 0-16 7.2-16 16l0 32c0 8.8 7.2 16 16 16l32 0c8.8 0 16-7.2 16-16l0-32c0-8.8-7.2-16-16-16l-32 0z" },
  all: { viewBox: "0 0 576 512", path: "M96 96c0-35.3 28.7-64 64-64l320 0c35.3 0 64 28.7 64 64l0 256c0 35.3-28.7 64-64 64l-320 0c-35.3 0-64-28.7-64-64L96 96zM24 128c13.3 0 24 10.7 24 24l0 296c0 8.8 7.2 16 16 16l360 0c13.3 0 24 10.7 24 24s-10.7 24-24 24L64 512c-35.3 0-64-28.7-64-64L0 152c0-13.3 10.7-24 24-24zm168 32a32 32 0 1 0 0-64 32 32 0 1 0 0 64zm196.5 11.5c-4.4-7.1-12.1-11.5-20.5-11.5s-16.1 4.4-20.5 11.5l-56.3 92.1-24.5-30.6c-4.6-5.7-11.4-9-18.7-9s-14.2 3.3-18.7 9l-64 80c-5.8 7.2-6.9 17.1-2.9 25.4S174.8 352 184 352l272 0c8.7 0 16.7-4.7 20.9-12.3s4.1-16.8-.5-24.3l-88-144z" },
  final: { viewBox: "0 0 512 512", path: "M256 512a256 256 0 1 1 0-512 256 256 0 1 1 0 512zM374 145.7c-10.7-7.8-25.7-5.4-33.5 5.3L221.1 315.2 169 263.1c-9.4-9.4-24.6-9.4-33.9 0s-9.4 24.6 0 33.9l72 72c5 5 11.8 7.5 18.8 7s13.4-4.1 17.5-9.8L379.3 179.2c7.8-10.7 5.4-25.7-5.3-33.5z" },
  event: { viewBox: "0 0 576 512", path: "M56 225.6L32.4 296.2 32.4 96c0-35.3 28.7-64 64-64l138.7 0c13.8 0 27.3 4.5 38.4 12.8l38.4 28.8c5.5 4.2 12.3 6.4 19.2 6.4l117.3 0c35.3 0 64 28.7 64 64l0 16-365.4 0c-41.3 0-78 26.4-91.1 65.6zM477.8 448L99 448c-32.8 0-55.9-32.1-45.5-63.2l48-144C108 221.2 126.4 208 147 208l378.8 0c32.8 0 55.9 32.1 45.5 63.2l-48 144c-6.5 19.6-24.9 32.8-45.5 32.8z" },
  add: {
    viewBox: "0 0 448 512",
    path: "M256 64c0-17.7-14.3-32-32-32s-32 14.3-32 32l0 160-160 0c-17.7 0-32 14.3-32 32s14.3 32 32 32l160 0 0 160c0 17.7 14.3 32 32 32s32-14.3 32-32l0-160 160 0c17.7 0 32-14.3 32-32s-14.3-32-32-32l-160 0 0-160z",
  },
  move: {
    viewBox: "0 0 512 512",
    path: "M502.6 278.6c12.5-12.5 12.5-32.8 0-45.3l-160-160c-12.5-12.5-32.8-12.5-45.3 0s-12.5 32.8 0 45.3L402.7 224 32 224c-17.7 0-32 14.3-32 32s14.3 32 32 32l370.7 0-105.4 105.4c-12.5 12.5-12.5 32.8 0 45.3s32.8 12.5 45.3 0l160-160z",
  },
  remove: {
    viewBox: "0 0 448 512",
    path: "M0 256c0-17.7 14.3-32 32-32l384 0c17.7 0 32 14.3 32 32s-14.3 32-32 32L32 288c-17.7 0-32-14.3-32-32z",
  },
  hide: {
    viewBox: "0 0 384 512",
    path: "M55.1 73.4c-12.5-12.5-32.8-12.5-45.3 0s-12.5 32.8 0 45.3L147.2 256 9.9 393.4c-12.5 12.5-12.5 32.8 0 45.3s32.8 12.5 45.3 0L192.5 301.3 329.9 438.6c12.5 12.5 32.8 12.5 45.3 0s12.5-32.8 0-45.3L237.8 256 375.1 118.6c12.5-12.5 12.5-32.8 0-45.3s-32.8-12.5-45.3 0L192.5 210.7 55.1 73.4z",
  },
  check: {
    viewBox: "0 0 448 512",
    path: "M434.8 70.1c14.3 10.4 17.5 30.4 7.1 44.7l-256 352c-5.5 7.6-14 12.3-23.4 13.1s-18.5-2.7-25.1-9.3l-128-128c-12.5-12.5-12.5-32.8 0-45.3s32.8-12.5 45.3 0l101.5 101.5 234-321.7c10.4-14.3 30.4-17.5 44.7-7.1z",
  },
};

function actionIcon(name) {
  const { viewBox, path: outline } = ACTION_ICONS[name];
  const ns = "http://www.w3.org/2000/svg";
  const icon = document.createElementNS(ns, "svg");
  icon.setAttribute("viewBox", viewBox);
  icon.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", outline);
  icon.append(path);
  return icon;
}

function finalActions(photo, allowCategory = true) {
  if (!reviewable(photo)) return null;
  const selected = Boolean(photo.final_selected);
  const bucket = S.filter.bucket;
  const inCategory = allowCategory && REVIEW_BUCKETS.has(bucket);
  const action = inCategory ? "Move to Final" : selected ? "Remove from Final" : "Add to Final";
  return el("div", { class: "photo-actions" },
    el("button", {
      type: "button", class: selected && !inCategory ? "outline remove-final" : "primary", "data-action": "final",
      "aria-label": `${action} Selection: ${photo.name || photo.rel}`,
      onclick: (event) => { event.stopPropagation(); changeFinal(photo, inCategory || !selected, inCategory ? bucket : undefined); },
      ondblclick: (event) => event.stopPropagation(),
    }, actionIcon(inCategory ? "move" : selected ? "remove" : "add"), action),
    inCategory ? el("button", {
      type: "button", class: "ghost", "data-action": "hide",
      "aria-label": `Remove from this category: ${photo.name || photo.rel}`,
      onclick: (event) => { event.stopPropagation(); removeFromCategory(photo, bucket); },
      ondblclick: (event) => event.stopPropagation(),
    }, actionIcon("hide"), "Remove from category") : null);
}

async function changeFinal(photo, selected, bucket) {
  if (!photo || !reviewable(photo)) return;
  if (S.summary?.final_limit == null) {
    selectionDialog({ startAnalysis: true });
    return;
  }
  try {
    S.summary = await api(`/api/final-selection/${photo.id}`, {
      method: "POST", body: { selected, ...(selected && bucket ? { bucket } : {}) },
    });
    photo.final_selected = selected;
    const compared = S.compare.find((frame) => frame.id === photo.id);
    if (compared) compared.final_selected = selected;
    renderSummary();
    await loadPhotos();
    if (S.view === "compare") renderCompare();
    toast(selected ? "Added to Final Selection" : "Removed from Final Selection");
  } catch (e) { toast(e.message); }
}

async function removeFromCategory(photo, bucket) {
  try {
    S.summary = await api(`/api/categories/${photo.id}/hide`, { method: "POST", body: { bucket } });
    renderSummary();
    await loadPhotos();
    toast("Removed from this category");
  } catch (e) { toast(e.message); }
}

// Everything a tile shows. A tile whose signature is unchanged is kept as it is.
function tileSignature(p) {
  return JSON.stringify([p.id, p.name, p.label, p.rating, p.color, p.final_selected, p.ai_label, p.buckets,
    p.reason, p.error, p.analysed, p.shot, p.pick_tags, S.filter.bucket]);
}

function markTile(node, i) {
  node.dataset.i = i;
  node.classList.toggle("selected", i === S.index);
  node.querySelector(".tile-media")?.setAttribute("tabindex", i === S.index ? "0" : "-1");
}

function tile(p, i) {
  const badges = [];
  if (p.ai_label === "pick") badges.push(el("span", { class: "badge ai" }, "AI"));
  if (p.ai_label === "review") badges.push(el("span", { class: "badge rev" }, "Review"));
  for (const b of p.buckets) if (FLAG_TEXT[b]) badges.push(el("span", { class: "badge flag" }, FLAG_TEXT[b]));
  if (/VIP/.test(p.reason || "")) badges.push(el("span", { class: "badge vip" }, "VIP"));
  // Handlers read the tile's current position, so renderGrid can reuse an unchanged tile (and its
  // loaded thumbnail) when photos before it come and go.
  const node = el("div", {
    class: `tile${i === S.index ? " selected" : ""}${p.label ? " " + p.label : ""}`, "data-slot": "card", tabindex: "-1", "data-i": i, "data-photo-id": p.id,
    "data-sig": tileSignature(p),
    title: [SHOT_TEXT[p.shot], p.reason, p.pick_tags?.length ? "In Final: " + p.pick_tags.join(", ") : ""].filter(Boolean).join(" · ") || null,
    onclick: () => select(Number(node.dataset.i)),
  },
    el("button", { type: "button", class: "tile-media", tabindex: i === S.index ? "0" : "-1",
      "aria-label": `${reviewable(p) ? "Preview" : "Select"} ${p.name}`,
      onclick: (event) => { event.stopPropagation(); select(Number(node.dataset.i)); if (reviewable(p)) showView("loupe", true); } },
      reviewable(p) ? el("img", { src: img(p.id, "thumb"), alt: p.name, loading: "lazy", decoding: "async" })
        : el("span", { class: "file-status", title: p.error || null }, p.error ? "Unreadable file" : "Waiting for analysis"),
      p.final_selected && (S.filter.bucket !== "final" || p.label === "pick")
        ? el("span", { class: "final-badge" }, actionIcon("check"), p.label === "pick" && S.filter.bucket === "final" ? "Manual pick" : "In Final") : null,
      badges.length ? el("span", { class: "badges" }, badges) : null,
      p.label === "reject" ? el("span", { class: "decision reject", title: "Rejected" }, actionIcon("hide")) : null),
    el("div", { class: "tile-body", "data-slot": "card-content" },
      el("div", { class: "meta" }, el("span", { class: "name", title: p.name }, p.name),
        el("span", { class: "tile-rating" }, p.color ? el("span", { class: "dot", style: `background:${COLORS[p.color]}` }) : null,
          p.rating ? el("span", { class: "stars", "aria-label": `${p.rating} stars` }, "★".repeat(p.rating)) : null)),
      el("div", { "data-slot": "card-footer" }, finalActions(p))));
  return node;
}

function renderGrid() {
  const grid = $("grid");
  if (S.clusterView) {
    renderClusters(grid);
    return;
  }
  const nodes = [];
  const existing = new Map();
  for (const node of grid.querySelectorAll(".tile")) existing.set(node.dataset.photoId, node);
  const grouped = S.filter.bucket === "final" && S.filter.chapter === undefined && $("final-group").value === "chapter" && S.chapters.length > 0;
  const chapterNames = new Map(S.chapters.map((chapter) => [chapter.id, chapter.name]));
  const chapterCounts = new Map();
  if (grouped) {
    for (const photo of S.photos) chapterCounts.set(photo.chapter, (chapterCounts.get(photo.chapter) || 0) + 1);
  }
  S.photos.forEach((p, i) => {
    if (grouped && (i === 0 || p.chapter !== S.photos[i - 1].chapter)) {
      nodes.push(el("div", { class: "shortlist-chapter" }, el("h3", {}, chapterNames.get(p.chapter) || "Unassigned"),
        el("span", { class: "muted" }, `${chapterCounts.get(p.chapter)} selected`)));
    }
    const kept = existing.get(String(p.id));
    if (kept && kept.dataset.sig === tileSignature(p)) {
      markTile(kept, i);
      nodes.push(kept);
    } else nodes.push(tile(p, i));
  });
  const focusedTile = document.activeElement?.closest?.(".tile");
  const content = document.createDocumentFragment();
  for (const node of nodes) content.append(node);
  grid.replaceChildren(content);
  if (focusedTile && focusedTile.isConnected) focusedTile.querySelector(".tile-media")?.focus({ preventScroll: true });
  updateReviewControls();
  if (!S.photos.length) {
    const message = S.filter.bucket === "final"
      ? S.summary?.final_limit == null ? "Analyse the event to start building Final Selection."
        : S.summary?.final_people_first ? "After analysis, choose important people or rebuild automatic picks to create the shortlist."
        : S.summary?.analysed ? "Select photos from your review tabs." : "Final Selection will fill after analysis."
      : S.summary?.analysed ? "There are no photos in this category." : "Press Analyse to review this event.";
    const action = S.filter.bucket === "final" && S.summary?.analysed
      ? el("button", { type: "button", class: "outline", onclick: () => setFilter({ bucket: "all" }) }, "Browse all photos")
      : null;
    grid.append(el("div", { class: "grid-empty" }, el("p", {}, message), action));
  }
}

function updateTile(i) {
  const old = document.querySelector(`.tile[data-i="${i}"]`);
  if (!old || !S.photos[i]) return;
  const focused = old.contains(document.activeElement);
  const fresh = tile(S.photos[i], i);
  old.replaceWith(fresh);
  if (focused) fresh.querySelector(".tile-media")?.focus({ preventScroll: true });
}

function feedbackActions(photo) {
  const pickLabel = photo.label === "pick" ? "Confirmed keeper" : "Confirm keeper";
  const rejectLabel = photo.label === "reject" ? "Rejected" : "Reject photo";
  async function record(label) {
    try {
      await decide({ label }, [photo.id]);
      await loadPhotos();
      toast(label === "pick" ? "Keeper confirmed" : "Photo rejected");
    } catch (error) { toast(error.message); }
  }
  return el("div", { class: "feedback-actions" },
    el("button", { type: "button", class: "outline", disabled: photo.label === "pick",
      onclick: () => record("pick") }, pickLabel),
    el("button", { type: "button", class: "outline", disabled: photo.label === "reject",
      onclick: () => record("reject") }, rejectLabel));
}

function updateReviewControls() {
  const photo = currentPhoto();
  const frames = S.view === "compare" ? S.compare : S.photos;
  const index = S.view === "compare" ? S.cmpIndex : S.index;
  $("active-photo").textContent = photo ? `${index + 1} / ${frames.length.toLocaleString()} · ${photo.name || photo.rel}` : "No photo selected";
  $("frame-position").textContent = photo ? `${index + 1} of ${frames.length.toLocaleString()}` : "";
  $("preview-btn").disabled = !photo || !reviewable(photo);
  $("compare-btn").disabled = !photo || !reviewable(photo);
  $("prev-photo").disabled = S.index <= 0;
  $("next-photo").disabled = S.index >= S.photos.length - 1;
  $("prev-frame").disabled = S.cmpIndex <= 0;
  $("next-frame").disabled = S.cmpIndex >= S.compare.length - 1;
}

function select(i) {
  if (!S.photos.length) return;
  const prev = S.index;
  S.index = Math.max(0, Math.min(S.photos.length - 1, i));
  const wasOnPhoto = document.activeElement?.classList.contains("tile-media");
  if (prev !== S.index) {
    for (const i of [prev, S.index]) {
      const node = document.querySelector(`.tile[data-i="${i}"]`);
      if (node) markTile(node, i);
    }
  }
  const tile = document.querySelector(`.tile[data-i="${S.index}"]`);
  if (wasOnPhoto) tile?.querySelector(".tile-media").focus({ preventScroll: true });
  tile?.scrollIntoView({ block: "nearest" });
  updateReviewControls();
  if (S.view === "loupe") renderLoupe().catch((error) => toast(error.message));
}

function showView(view, focus = false) {
  if (view === "loupe" && (!S.photos[S.index] || !reviewable(S.photos[S.index]))) return;
  S.view = view;
  $("grid-view").hidden = view !== "grid";
  $("loupe-view").hidden = view !== "loupe";
  $("compare-view").hidden = view !== "compare";
  $("workspace-view").hidden = view !== "workspace";
  $("review-status").hidden = view === "workspace" || !S.summary;
  $("pick-shortcut-text").textContent = view === "compare" ? "Mark to keep" : "Add to Final";
  $("battle-shortcut").hidden = view === "compare";
  $("next-group-shortcut").hidden = view !== "compare";
  $("swipe-actions").hidden = view !== "loupe" || !S.swipeReview;
  updateReviewControls();
  if (view === "loupe") renderLoupe().catch((e) => toast(e.message));
  const tile = document.querySelector(`.tile[data-i="${S.index}"]`);
  if (view === "grid") tile?.scrollIntoView({ block: "nearest" });
  if (focus) {
    const control = view === "grid" ? tile?.querySelector(".tile-media") || $("grid")
      : $(view === "loupe" ? "loupe-back" : "compare-back");
    control.focus({ preventScroll: true });
  }
}

function toggleFilters(open) {
  $("layout").classList.toggle("filters-open", open);
  $("filters-btn").setAttribute("aria-expanded", String(open));
  if (open) ($("buckets").querySelector("[aria-current]") || $("buckets").querySelector("button"))?.focus();
}

async function renderLoupe() {
  const p = S.photos[S.index];
  const stage = $("stage");
  stage.querySelector(".stage-message")?.remove();
  if (!p || !reviewable(p)) {
    stage.querySelector("img")?.remove();
    stage.prepend(el("p", { class: "stage-message" }, p?.error ? "This photo could not be read." : p ? "This photo is waiting for analysis." : "No photo selected."));
    $("boxes").replaceChildren();
    $("info").replaceChildren();
    $("eyes").replaceChildren();
    $("eyes").hidden = true;
    return;
  }
  // Show the review copy at once; the details follow. Keep the image when only the details
  // changed (after a decision), so the big view never flickers.
  let big = stage.querySelector("img");
  if (big?.dataset.photoId !== String(p.id)) {
    big?.remove();
    $("boxes").replaceChildren();
    big = el("img", { src: img(p.id, "preview"), alt: p.name, "data-photo-id": p.id });
    stage.prepend(big);
  }
  prefetchNeighbours();
  const d = await api(`/api/photo/${p.id}`);
  if (S.photos[S.index]?.id !== p.id || S.view !== "loupe") return;
  S.detail = d;
  const shown = big;
  if (shown.complete && shown.naturalWidth) drawBoxes(shown, d);
  else shown.onload = () => drawBoxes(shown, d);
  const f = d.features || {};
  const histogram = typeof f.luminance_median === "number"
    ? el("div", { class: "hint" },
      `${f.subject_median !== undefined ? "Subject" : "Frame"} histogram · ${Math.round(100 * (f.subject_shadows ?? f.shadows))}% clipped shadows · ${Math.round(100 * (f.subject_highlights ?? f.highlights))}% clipped highlights`,
      typeof f.exposure_bias === "number" ? el("div", {}, `EXIF compensation ${f.exposure_bias > 0 ? "+" : ""}${f.exposure_bias.toFixed(1)} EV`) : null)
    : null;
  const folder = S.summary.folder;
  const windowsPath = /^[a-z]:[\\/]|^\\\\/i.test(folder);
  const sourcePath = folder.replace(/[\\/]+$/, "") + (windowsPath ? "\\" + d.rel.replaceAll("/", "\\") : "/" + d.rel);
  $("info").replaceChildren(
    el("h3", {}, p.name),
    el("div", { class: "source-path" }, el("span", {}, "File path"), el("div", {}, sourcePath)),
    el("div", { class: "why" }, d.ai_label === "pick" ? "Suggested keeper" : d.ai_label === "review" ? "Best of its burst, but check it" : "Not suggested",
      d.reason ? el("div", { class: "muted" }, d.reason) : null,
      d.pick_tags?.length ? el("div", { class: "pick-tags", "aria-label": "Why it is in Final Selection" },
        ...d.pick_tags.map((tag) => el("span", {}, tag))) : null),
    d.score != null ? el("details", {}, el("summary", {}, "What Slate checked"),
      el("div", { class: "hint" }, "Ranking score " + Number(d.score).toFixed(2)),
      histogram,
      el("div", { class: "hint" }, d.faces.length ?
        d.faces.filter((face) => face.size >= 40).length + " faces large enough for the eye inspection panel" :
        "No detected faces. Review subject focus at full size."),
      d.similar.length > 1 ? el("div", { class: "hint" }, d.similar.length + " frames flagged as visually similar") : null) : null,
    el("dl", {},
      el("dt", {}, "Taken"), el("dd", {}, fmtTime(p.time)),
      el("dt", {}, "Camera"), el("dd", {}, (d.camera || "").split("#")[0]),
      el("dt", {}, "Settings"), el("dd", {}, [d.exposure, d.iso ? `ISO ${d.iso}` : ""].filter(Boolean).join(" · ") || "—"),
      el("dt", {}, "Burst"), el("dd", {}, `${d.burst.indexOf(p.id) + 1} of ${d.burst.length}`),
      el("dt", {}, "Same moment"), el("dd", {}, `${d.moment.length} frames`),
      el("dt", {}, "Faces"), el("dd", {}, String(d.faces.length)),
      el("dt", {}, "Shot"), el("dd", {}, SHOT_TEXT[d.shot] || "—"),
      el("dt", {}, "Sharpness"), el("dd", {}, f.sharpness ? Math.round(f.sharpness).toString() : "—"),
      el("dt", {}, "RAW"), el("dd", {}, d.raw_rel ? "Yes" : "No")),
    finalActions(p),
    feedbackActions(p),
    el("p", { class: "hint" }, "P add to Final · X reject · 1–5 stars · 6–9 colour · C compare burst · Esc grid"));
  const faces = d.faces.filter((x) => x.size >= 40).slice(0, 8);
  $("eyes").hidden = !faces.length;
  $("eyes").replaceChildren(...faces.map((x) => el("figure", {},
    el("img", { src: faceImg(x.id, true), alt: "Eyes" }),
    el("figcaption", {}, `${x.person || "Face"}${x.vip ? " ★" : ""} · ${x.blink == null ? "eyes not checked" : x.blink >= 0.5 ? "closed-eye cue" : "no closed-eye cue"}`))));
}

// Warm the browser cache with the next and previous review copies, so arrow keys show the next
// photo without waiting for it.
function prefetchNeighbours() {
  for (const i of [S.index + 1, S.index - 1, S.index + 2]) {
    const photo = S.photos[i];
    if (photo && reviewable(photo)) new Image().src = img(photo.id, "preview");
  }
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
  const photo = S.photos[S.index];
  if (!photo || !reviewable(photo)) return;
  if (S.summary?.final_limit == null) { selectionDialog(); return; }
  const origin = S.view;
  const groupKey = (p) => p.duplicate_of != null ? `d${p.duplicate_of}` : p.moment != null ? `m${p.moment}` : p.burst != null ? `b${p.burst}` : `p${p.id}`;
  const seen = new Set([groupKey(photo)]);
  const queue = S.photos.slice(S.index + 1).filter((row) => {
    const key = groupKey(row);
    if (!reviewable(row) || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  if (await loadBattle(photo, () => S.view === origin && S.photos[S.index]?.id === photo.id)) {
    S.compareReturn = origin;
    S.battleQueue = queue;
    showView("compare", true);
    $("compare").querySelector(".selected")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  } else if (S.view === origin) toast("No similar frames to compare for this photo.");
}

async function loadBattle(photo, isCurrent) {
  const detail = await api(`/api/photo/${photo.id}`);
  const grouped = detail.moment.length > detail.burst.length ? detail.moment : detail.burst;
  const ids = detail.similar?.length > 1 ? detail.similar : grouped;
  if (ids.length < 2) return false;
  const start = Math.max(0, Math.min(ids.indexOf(photo.id) - 2, ids.length - 6));
  const frames = await Promise.all(ids.slice(start, start + 6).map((id) => id === photo.id ? detail : api(`/api/photo/${id}`)));
  if (!isCurrent()) return false;
  S.battleAnchor = photo.id;
  S.compare = frames;
  S.battlePicks = new Set();
  S.cmpIndex = Math.max(0, frames.findIndex((frame) => frame.id === photo.id));
  $("compare-title").textContent = `Battle Mode · ${ids.length} similar frames`;
  renderCompare();
  return true;
}

function updateBattlePicks() {
  const count = S.battlePicks.size;
  const target = deliveryTarget(S.summary);
  const tally = target == null ? S.summary.final_count : `${S.summary.final_count} / ${target}`;
  $("battle-picks").textContent = count ? `${count} to keep · ${tally} currently in Final`
    : "Choose one or more frames to keep";
  $("battle-save").disabled = !count || S.battleBusy;
  $("battle-skip").disabled = S.battleBusy;
}

function renderCompare() {
  $("compare").replaceChildren(...S.compare.map((c, i) => {
    const row = S.photos.find((p) => p.id === c.id);
    const label = row?.label;
    const checked = S.battlePicks.has(c.id);
    return el("div", { class: `cmp${i === S.cmpIndex ? " selected" : ""}` },
      el("label", { class: "battle-frame-choice" }, el("input", { type: "checkbox", checked,
        "aria-label": `Keep ${c.rel}`, onchange: (event) => {
          if (event.target.checked) S.battlePicks.add(c.id);
          else S.battlePicks.delete(c.id);
          updateBattlePicks();
        } }), "Keep frame"),
      el("div", { class: "img", onclick: () => selectFrame(i) }, el("img", { src: img(c.id, "preview"), alt: c.rel })),
      el("div", { class: "eyes" }, c.faces.filter((x) => x.size >= 40).slice(0, 4).map((x) => el("img", { src: faceImg(x.id, true), alt: "Eyes" }))),
      el("div", { class: "foot" }, el("span", {}, c.ai_label === "pick" ? "AI pick" : c.ai_label === "review" ? "Check" : ""),
        el("span", { class: "muted" }, c.reason || ""),
        c.final_selected ? el("span", {}, label === "pick" ? "Manual pick" : "In Final")
          : label === "reject" ? el("span", {}, "Rejected") : null));
  }));
  updateBattlePicks();
}

async function advanceBattle(save) {
  if (S.battleBusy || (save && !S.battlePicks.size)) return;
  S.battleBusy = true;
  updateBattlePicks();
  const anchor = S.battleAnchor;
  try {
    if (save) {
      S.summary = await api(`/api/battle/${anchor}`, { method: "POST", body: { ids: [...S.battlePicks], compared: S.compare.map((frame) => frame.id) } });
      renderSummary();
      await loadPhotos();
      toast("Battle picks saved");
    }
    while (S.view === "compare" && S.battleQueue.length) {
      const row = S.battleQueue.shift();
      if (await loadBattle(row, () => S.view === "compare" && S.battleAnchor === anchor)) {
        updateReviewControls();
        $("compare").querySelector(".selected")?.scrollIntoView({ block: "nearest", inline: "nearest" });
        return;
      }
    }
    if (S.view === "compare") {
      showView("grid", true);
      toast("No more groups in this category.");
    }
  } catch (error) { toast(error.message); }
  finally { S.battleBusy = false; updateBattlePicks(); }
}

function selectFrame(index) {
  S.cmpIndex = Math.max(0, Math.min(S.compare.length - 1, index));
  renderCompare();
  updateReviewControls();
  $("compare").querySelector(".selected")?.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function renderWorkspaceNav() {
  for (const button of $("workspace-nav").querySelectorAll("button")) {
    if (button.dataset.workspace === S.workspace) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
}

function workspaceAction(label, count, onclick, description, iconName, primary = false) {
  return el("button", { type: "button", class: `workspace-action${primary ? " workspace-primary" : ""}`, "data-slot": "card", onclick },
    iconName ? el("span", { class: "workspace-icon" }, actionIcon(iconName)) : null,
    el("span", { class: "workspace-action-text", "data-slot": "card-content" },
      el("strong", {}, label), description ? el("small", {}, description) : null),
    el("span", { class: "workspace-action-end" },
      count == null ? null : el("span", { class: "count" }, count.toLocaleString()),
      actionIcon("move")));
}

function photoMosaic(photos) {
  if (!photos.length) return null;
  return el("div", { class: "photo-mosaic", "aria-hidden": "true" },
    photos.map((photo) => el("img", { src: img(photo.id, "thumb"), alt: "", loading: "lazy", decoding: "async" })));
}

function selectionPanel(summary) {
  const selected = summary.final_count;
  const limit = deliveryTarget(summary);
  const remaining = limit == null ? 0 : Math.max(0, limit - selected);
  return el("section", { class: "selection-panel", "aria-labelledby": "selection-panel-title" },
    el("h3", { id: "selection-panel-title" }, "Final Selection"),
    el("p", { class: "selection-tally" }, el("strong", {}, selected.toLocaleString()),
      limit == null ? " selected" : ` / ${limit.toLocaleString()} photos`),
    limit == null ? null : el("progress", {
      max: limit, value: Math.min(selected, limit), "aria-label": "Photos selected toward the delivery limit",
    }),
    el("p", { class: "selection-remaining" }, limit == null ? "The photos you will export."
      : remaining ? `${remaining.toLocaleString()} slots available` : "Photo limit reached"),
    el("button", { class: "outline", type: "button", onclick: () => setFilter({ bucket: "final" }) },
      "Open Final Selection", actionIcon("move")));
}

function backupCatalogDialog() {
  const folder = el("input", { type: "text", required: true });
  const status = el("p", { class: "hint", role: "status" });
  const previews = el("input", { type: "checkbox", checked: true });
  const save = el("button", { type: "button", class: "primary", onclick: async () => {
    if (!folder.reportValidity()) return;
    save.disabled = true;
    status.textContent = "Verifying backup…";
    try {
      const backup = await api("/api/catalog-backup", { method: "POST", body: { folder: folder.value.trim(), include_previews: previews.checked } });
      status.textContent = `Backup verified: ${backup.path}`;
    } catch (error) {
      status.textContent = error.message;
    } finally {
      save.disabled = false;
    }
  } }, "Back up catalog");
  dialog(el("h2", {}, "Back up catalog"),
    el("p", { class: "hint" }, "Saves picks, ratings, edits and analysis. Back up your photos separately."),
    el("label", {}, "Existing backup folder outside the event", folder),
    el("label", { class: "field-inline check" }, previews, "Include review previews"), status,
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Close"), save));
}

function recoverCatalogDialog(relink = false) {
  const directory = el("input", { type: "text", required: true });
  const backup = el("input", { type: "text", required: true });
  const replace = el("input", { type: "checkbox" });
  const status = el("p", { role: "status" });
  const run = el("button", { type: "button", class: "primary", onclick: async () => {
    if (!directory.reportValidity() || (!relink && !backup.reportValidity())) return;
    run.disabled = true;
    status.textContent = "Checking the catalog and originals…";
    try {
      const result = await api(relink ? "/api/catalog-relink" : "/api/catalog-restore", {
        method: "POST", body: relink ? { path: directory.value.trim() }
          : { folder: directory.value.trim(), backup: backup.value.trim(), replace_registration: replace.checked },
      });
      close();
      await openEvent(result.folder);
      if (relink && result.relink.missing) toast(`${result.relink.missing} originals still missing.`);
    } catch (error) { status.textContent = error.message; }
    finally { run.disabled = false; }
  } }, relink ? "Verify and relink" : "Restore catalog");
  dialog(el("h2", {}, relink ? "Relink event originals" : "Restore a Slate catalog"),
    relink ? null : el("label", {}, "Backup folder or catalog.db path", backup),
    el("label", {}, relink ? "New originals folder" : "Originals folder path, even if offline", directory), status,
    relink ? null : el("label", { class: "field-inline check" }, replace, "Open the restored copy in place of an existing local catalog"),
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"), run));
}
$("restore-catalog-btn").onclick = () => recoverCatalogDialog();

async function holdCatalogOffline() {
  try {
    S.summary = await api("/api/catalog-keep-offline", { method: "POST", body: {} });
    void openWorkspace("overview");
    toast("Catalog and available previews are now stored on this computer.");
  } catch (error) { toast(error.message); }
}

async function mountShotChecklist(root) {
  const panel = el("section", { class: "coverage-section" });
  root.append(panel);
  const status = el("p", { role: "status" });
  const content = el("div", { class: "workspace-list" });
  const customers = el("div", { class: "row" });
  panel.append(el("h3", {}, "Must-have shots"), customers, status, content);
  let results;
  const fields = ["id", "title", "function", "crew", "due", "people", "confirmed_by_studio", "confirmed_by_couple"];
  const editable = () => results.items.map(row => Object.fromEntries(fields.map(key => [key, row[key]])));
  async function request(path, method, body) {
    for (const button of panel.querySelectorAll("button")) button.disabled = true;
    try {
      results = await api(path, { method, body });
      if (panel.isConnected) render();
      status.textContent = results.notice || "";
    } catch (error) { status.textContent = error.message; }
    finally { for (const button of panel.querySelectorAll("button")) button.disabled = false; }
  }
  const put = items => request("/api/shot-checklist", "PUT", { items });
  const evidence = (id, body) => request(`/api/shot-checklist/${id}/evidence`, "PUT", body);
  const button = (label, action) => el("button", { type: "button", class: "outline", onclick: action }, label);
  const itemRow = (title, fn = "") => ({ id: crypto.randomUUID(), title, function: fn, crew: "",
    due: null, people: [], confirmed_by_studio: false });
  function render() {
    const input = el("input", { type: "text", maxlength: 160, placeholder: "e.g. Couple with both families" });
    customers.replaceChildren(
      button("Load booking checklist", () => request("/api/shot-checklist/sync", "POST", {})),
      button("Sync with booking", () => request("/api/shot-checklist/sync?send=true", "POST", {})),
      button("Check client gallery", () => request("/api/shot-checklist/delivery", "POST", {})),
      !results.items.length ? button("Add wedding template", () =>
        put(results.template.map(([title, fn]) => itemRow(title, fn)))) : null);
    content.replaceChildren(el("div", { class: "row" }, el("label", {}, "Required shot", input),
      button("Add shot", () => { if (input.value.trim()) void put([...editable(), itemRow(input.value.trim())]); })));
    if (results.delivery_checked) content.append(el("p", { class: "hint" },
      "Gallery visibility last checked " + new Date(results.delivery_checked * 1000).toLocaleString()));
    for (const shot of results.items) {
      const crew = el("input", { type: "text", maxlength: 120, value: shot.crew });
      const fn = el("select", {}, el("option", { value: "" }, "Any function"),
        ...["jaimala", "baraat", "haldi", "mehendi", "mandir", "lagun", "pheras", "sangeet", "portraits", "stage", "ceremony"].map(
          name => el("option", { value: name }, name)));
      fn.value = shot.function;
      const people = el("select", { multiple: true, size: Math.min(5, Math.max(2, results.people.length)) },
        ...results.people.map(person => el("option", { value: person.id, selected: shot.people.includes(person.id) }, person.name)));
      const studio = el("input", { type: "checkbox", checked: shot.confirmed_by_studio });
      const due = el("input", { type: "datetime-local" });
      if (shot.due) {
        const time = new Date(shot.due);
        due.value = new Date(time.getTime() - time.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
      }
      const file = el("input", { type: "text", placeholder: "Function/photo.JPG" });
      const title = el("input", { type: "text", value: shot.title, maxlength: 160 });
      const proof = shot.proof;
      const candidates = shot.candidates.map(candidate => el("div", { class: "coverage-card" },
        el("img", { src: img(candidate.id, "thumb"), alt: "", loading: "lazy" }),
        el("div", {}, el("strong", {}, candidate.file), el("p", { class: "hint" }, candidate.reasons.join(" · ")),
          button("Confirm this frame", () => evidence(shot.id, { photo: candidate.id })))));
      content.append(el("details", { class: "coverage-section" },
        el("summary", {}, shot.title + " · " + shot.status + (shot.crew ? " · " + shot.crew : "")),
        el("div", { class: "workspace-list" },
          el("p", { class: "hint" }, [shot.confirmed_by_couple ? "Confirmed by the couple" : "Awaiting couple confirmation",
            shot.remote_captured && !shot.proof ? "Crew reported captured · link evidence to verify" : null].filter(Boolean).join(" · ")),
          proof ? el("div", { class: "coverage-card" }, el("img", { src: img(proof.id, "thumb"), alt: "" }),
            el("div", {}, el("strong", {}, proof.file),
              el("p", {}, [proof.selected ? "In Final Selection" : "Outside Final Selection",
                proof.original_available ? "Original online" : "Original offline",
                proof.verified_backup ? "Verified backup recorded" : "Backup unverified",
                proof.saved_edit ? "Edit saved" : "No individual edit",
                proof.exported ? "Gallery export available" : "Gallery export unverified",
                "Gallery: " + proof.delivery].join(" · ")),
              !proof.selected ? button("Add to Final Selection", async () => {
                try {
                  await api(`/api/final-selection/${proof.id}`, { method: "POST", body: { selected: true } });
                  await refreshAll();
                } catch (error) { status.textContent = error.message; }
              }) : null,
              button("Remove evidence", () => evidence(shot.id, {})))) : null,
          candidates.length ? el("p", { class: "hint" }, "Possible matches. Confirm the exact moment or family group.") : null,
          ...candidates, el("label", {}, "Link a frame by its event-relative filename", file),
          button("Confirm filename", () => { if (file.value.trim()) return evidence(shot.id, { file: file.value.trim() }); }),
          el("details", {}, el("summary", {}, "Edit checklist item"), el("label", {}, "Shot name", title),
            el("label", {}, "Function", fn), el("label", {}, "Crew assignment", crew),
            el("label", {}, "Review by", due), results.people.length ? el("label", {}, "Required people", people) : null,
            el("label", { class: "field-inline check" }, studio, "Studio confirmed requirement"),
            button("Save item", () => {
              if (!title.value.trim()) return;
              return put(editable().map(item => item.id !== shot.id ? item : {
                ...item, title: title.value.trim(), function: fn.value, crew: crew.value.trim(),
                due: due.value ? new Date(due.value).toISOString() : null, confirmed_by_studio: studio.checked,
                people: Array.from(people.selectedOptions, option => Number(option.value)),
              }));
            }),
            button("Remove item", () => put(editable().filter(item => item.id !== shot.id)))))));
    }
  }
  try {
    results = await api("/api/shot-checklist");
    if (panel.isConnected) render();
  } catch (error) { status.textContent = error.message; }
}

async function editFinalPicks(mode) {
  await setFilter({ bucket: "final" });
  if (S.filter.bucket === "final" && S.view === "grid" && S.photos.length) {
    showView("loupe", true);
    await openPhotoEditor(mode);
  }
}

async function openWorkspace(workspace, focusHeading = false) {
  if (!S.summary) return;
  S.workspace = workspace;
  S.clusterView = false;
  S.swipeReview = false;
  renderWorkspaceNav();
  renderBuckets();
  showView("workspace");
  if ($("filters-btn").getAttribute("aria-expanded") === "true") toggleFilters(false);
  const root = $("workspace-view");
  root.dataset.workspace = workspace;
  const counts = S.summary.counts;
  const heading = { overview: "Project overview", inbox: "Smart review", coverage: "Coverage", storyboard: "Storyboard" };
  const headingNode = el("h2", { tabindex: "-1" }, heading[workspace]);
  const moveFocus = focusHeading || root.contains(document.activeElement);
  const list = el("div", { class: "workspace-list" });
  root.replaceChildren(headingNode, list);
  if (moveFocus) headingNode.focus();
  if (workspace === "overview") {
    const stats = [
      ["Analysed", S.summary.analysed], ["AI suggestions", counts.ai_pick || 0],
      ["Needs review", counts.needs_review || 0],
    ];
    list.before(el("dl", { class: "overview-stats" }, stats.map(([label, count]) =>
      el("div", {}, el("dt", {}, label), el("dd", {}, count.toLocaleString())))));
    const { analysed, photos, pending, final_count: finalCount } = S.summary;
    const needsAnalysis = pending > 0 || analysed === 0;
    const analyseStep = workspaceAction("Analyse photos", pending || null, () => $("analyse-btn").click(),
      pending ? "Scan photos that are waiting for analysis" : "Read the event and suggest keepers", "overview", needsAnalysis);
    analyseStep.id = "workflow-analyse";
    analyseStep.disabled = !photos || Boolean(S.analysisRunning);
    const reviewStep = workspaceAction("Review flagged photos", counts.needs_review || 0, () => openWorkspace("inbox"),
      "Compare alternatives and recover important shots", "inbox", !needsAnalysis && Boolean(counts.needs_review));
    reviewStep.disabled = !analysed;
    const coverageStep = workspaceAction("Check coverage", null, () => openWorkspace("coverage"),
      "Check functions, chapters, and important people", "coverage", !needsAnalysis && !counts.needs_review);
    coverageStep.disabled = !analysed;
    const editStep = workspaceAction("AI Edit", null, () => editFinalPicks("edit"),
      "Tone, colour and crop for selected photos", "final");
    const retouchStep = workspaceAction("AI Retouch", null, () => editFinalPicks("retouch"),
      "Skin smoothing, spot healing and background blur", "final");
    editStep.disabled = retouchStep.disabled = !finalCount;
    const exportStep = workspaceAction("Review and export", null, exportDialog,
      "Connect a Slate booking, export, and upload selected JPEGs", "move");
    list.append(analyseStep, reviewStep, coverageStep, editStep, retouchStep, exportStep);
    const shortcuts = el("div", { class: "workspace-list overview-shortcuts" },
      workspaceAction("All photographs", photos, () => setFilter({ bucket: "all" }), "Browse the complete event", "all"),
      workspaceAction("Analysis preferences", null, () => {
        dialog(el("h2", {}, "Analysis preferences"),
          el("label", {}, "Sensitivity", el("select", { onchange: (event) => { $("profile").value = event.target.value; } },
            ...Array.from($("profile").options, (option) => el("option", { value: option.value, selected: option.value === $("profile").value }, option.textContent)))),
          el("div", { class: "row" }, el("button", { type: "button", class: "primary", onclick: close }, "Done")));
      }, "Set sensitivity before analysis", "overview"),
    );
    shortcuts.append(workspaceAction("Back up catalog", null, backupCatalogDialog,
      "Save a verified copy of decisions and edits", "overview"));
    if (S.summary.local_catalog) shortcuts.append(workspaceAction("Relink originals", null, () => recoverCatalogDialog(true),
      "Point this catalog to the moved event or reconnected drive", "overview"));
    else shortcuts.append(workspaceAction("Keep available offline", null, holdCatalogOffline,
      "Store this catalog and its review previews on this computer", "overview"));
    if (!S.summary.originals_online) root.append(el("p", { role: "status" },
      "Originals are offline. Review and rate available previews, then relink before export."));
    const panel = selectionPanel(S.summary);
    const steps = el("ol", { class: "workspace-list workflow-steps", role: "list", "aria-label": "Event workflow" },
      [...list.children].map((button) => el("li", {}, button)));
    list.replaceWith(el("div", { class: "overview-deck" }, steps, panel), shortcuts);
    const deck = steps.parentElement;
    if (S.summary.final_count) {
      const selected = await api("/api/photos?bucket=final").catch(() => []);
      if (S.workspace !== workspace || !deck.isConnected || !selected.length) return;
      const covers = [selected[0], selected[Math.floor(selected.length / 2)], selected.at(-1)];
      panel.prepend(photoMosaic([...new Map(covers.map((photo) => [photo.id, photo])).values()]));
    }
  } else if (workspace === "inbox") {
    list.append(
      workspaceAction("Needs review", counts.needs_review || 0, () => setFilter({ bucket: "needs_review" }), "Check uncertain picks and quality flags", "inbox"),
      workspaceAction("Battle Mode", counts.duplicate || 0, () => startBattleQueue().catch((error) => toast(error.message)), "Compare similar shots and choose the keepers", "all"),
      workspaceAction("One-photo review", counts.needs_review || 0, () => startSwipe(), "Keep, reject, or skip one photo at a time", "storyboard"),
      workspaceAction("Exposure exceptions", counts.exposure || 0, () => setFilter({ bucket: "exposure" }), "Check flagged shadows and highlights", "overview"),
    );
    if (S.summary.errors) {
      const retry = workspaceAction("Retry unreadable photos", S.summary.errors,
        () => analyse({ retryFailed: true }).catch((error) => toast(error.message)),
        "Retry after reconnecting the drive or replacing an unreadable file", "inbox");
      retry.disabled = Boolean(S.analysisRunning);
      list.append(retry);
    }
    list.after(el("button", { type: "button", class: "outline workflow-continue", onclick: () => openWorkspace("coverage") }, "Check coverage"));
    try {
      const rows = await api("/api/photos?bucket=all");
      if (S.workspace !== workspace || !list.isConnected) return;
      const represented = new Set(rows.filter((row) => row.final_selected && row.moment != null).map((row) => row.moment));
      const missing = new Map();
      for (const row of rows) {
        if (!reviewable(row) || row.label === "reject" || row.moment == null || represented.has(row.moment)) continue;
        const prior = missing.get(row.moment);
        if (!prior || (row.score ?? -Infinity) > (prior.score ?? -Infinity)) missing.set(row.moment, row);
      }
      if (missing.size) list.prepend(workspaceAction("Moments with no keeper", missing.size, () => {
        S.workspace = null;
        renderWorkspaceNav();
        renderBuckets();
        S.swipeReview = true;
        S.photos = [...missing.values()].sort((a, b) =>
          Number(/VIP/.test(b.reason || "")) - Number(/VIP/.test(a.reason || ""))
          || (b.score ?? -Infinity) - (a.score ?? -Infinity));
        S.index = 0;
        showView("loupe", true);
      }, "Review the best available frame from each unrepresented moment", "inbox", true));
    } catch (error) { toast(error.message); }
  } else if (workspace === "coverage") {
    void mountShotChecklist(root);
    list.append(workspaceAction("Choose important people", S.people.filter((person) => person.vip).length,
      priorityPeopleDialog, "Prioritise selected people when rebuilding automatic picks", "coverage", true));
    if (S.summary.final_count) list.append(workspaceAction("AI Edit", null, () => editFinalPicks("edit"),
      "Open selected photos in the viewer to save individual edits", "final"));
    try {
      const [selected, functions] = await Promise.all([api("/api/photos?bucket=final"), api("/api/function-coverage")]);
      if (S.workspace !== workspace || !list.isConnected) return;
      const names = { jaimala: "Jaimala", baraat: "Baraat", mehendi: "Mehendi", haldi: "Haldi",
        mandir: "Mandir", lagun: "Lagun", pheras: "Pheras", sangeet: "Sangeet",
        portraits: "Portraits", stage: "Stage", ceremony: "Ceremony" };
      root.append(el("section", { class: "coverage-section" }, el("h3", {}, "Wedding functions"),
        functions.length ? el("ul", {}, functions.map((item) =>
          el("li", {}, `${names[item.name]} · ${item.selected ? `${item.selected} selected of ${item.photos}` : `No picks yet · ${item.photos} photos`}`)))
          : el("p", { class: "hint" }, "Name the event chapters or source folders to check coverage by function.")));
      if (S.chapters.length) {
        const byChapter = new Map();
        for (const photo of selected) {
          if (!byChapter.has(photo.chapter)) byChapter.set(photo.chapter, []);
          byChapter.get(photo.chapter).push(photo);
        }
        const chapters = el("div", { class: "coverage-grid" }, S.chapters.map((chapter) => {
          const picks = byChapter.get(chapter.id) || [];
          return el("button", { type: "button", class: "coverage-card", onclick: () => setFilter(picks.length ? { bucket: "final", chapter: chapter.id } : { chapter: chapter.id }) },
            picks.length ? photoMosaic([picks[0]]) : el("span", { class: "coverage-placeholder" }, actionIcon("all")),
            el("span", { class: "coverage-card-info" }, el("strong", {}, chapter.name),
              el("small", {}, picks.length ? `${picks.length} selected / ${chapter.photos} photos` : `No picks yet · ${chapter.photos} photos`)));
        }));
        root.append(el("section", { class: "coverage-section" }, el("h3", {}, "Event chapters"), chapters));
      }
      const priority = S.people.filter((person) => person.vip);
      if (priority.length) {
        const rows = await Promise.all(priority.map(async (person) => {
          const picks = await api(`/api/photos?bucket=final&person=${person.id}`);
          return workspaceAction(person.name || "Unnamed priority person", picks.length,
            () => setFilter({ bucket: "final", person: person.id }), `${picks.length} selected from ${person.photo_count} photos`, "coverage");
        }));
        if (S.workspace === workspace && list.isConnected) {
          root.append(el("section", { class: "coverage-section" }, el("h3", {}, "Important people"),
            el("div", { class: "workspace-list" }, rows)));
        }
      }
    } catch (error) { toast(error.message); }
  } else {
    list.append(workspaceAction("Build wedding highlights", null, storyDialog, "Choose a smaller story set across the event", "storyboard", true),
      workspaceAction("Export final selection", S.summary.final_count, exportDialog, "Export originals or editing metadata", "final"));
    const selected = await api("/api/photos?bucket=final").catch(() => []);
    if (S.workspace !== workspace || !list.isConnected) return;
    const strip = el("div", { class: "storyboard-strip" });
    for (const chapter of S.chapters) {
      const cover = selected.find((photo) => photo.chapter === chapter.id);
      if (cover) strip.append(el("button", { type: "button", class: "outline", onclick: () => setFilter({ bucket: "final", chapter: chapter.id }) },
        el("img", { src: img(cover.id, "thumb"), alt: "" }), chapter.name));
    }
    if (strip.childElementCount) root.append(strip);
  }
}

async function startBattleQueue() {
  await setFilter({ bucket: "duplicate" });
  if (!S.photos.length) { toast("No duplicate groups to compare."); return; }
  await openCompare();
}

function renderClusters(grid) {
  const groups = new Map();
  S.photos.forEach((photo, index) => {
    if (!reviewable(photo)) return;
    const key = photo.moment ?? photo.burst;
    if (key == null) return;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push([photo, index]);
  });
  const cards = [...groups.values()].filter((frames) => frames.length > 1 || S.filter.bucket === "duplicate").map((frames) => {
    const [photo, index] = frames.find(([row]) => row.ai_label === "pick") || frames[0];
    const title = S.filter.bucket === "duplicate" ? photo.name : `${frames.length} similar frames`;
    return el("button", { type: "button", class: "outline cluster-card", onclick: () => {
      S.index = index;
      openCompare().catch((error) => toast(error.message));
    } }, el("img", { src: img(photo.id, "thumb"), alt: photo.name, loading: "lazy" }), title);
  });
  grid.replaceChildren(...(cards.length ? cards : [el("p", { class: "grid-empty" }, "No similar-photo groups in this view.")]));
}

async function startSwipe() {
  await setFilter({ bucket: "needs_review" });
  if (!S.photos.length) { toast("No photos need review."); return; }
  S.swipeReview = true;
  showView("loupe", true);
}

async function swipeDecision(label) {
  const photo = currentPhoto();
  if (!photo || S.swipeBusy) return;
  S.swipeBusy = true;
  try {
    if (label) await decide({ label }, [photo.id]);
    if (S.index + 1 < S.photos.length) select(S.index + 1);
    else openWorkspace("inbox");
  } catch (error) { toast(error.message); }
  finally { S.swipeBusy = false; }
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
  renderSummary();
}

async function undo() {
  let r;
  try { r = await api("/api/undo", { method: "POST" }); } catch (error) { toast(error.message); return; }
  await refreshAll();
  if (S.workspace) openWorkspace(S.workspace);
  // Return to the photo the undone change was about, so the next key acts on it again.
  const ids = r.photos || [];
  const at = S.photos.findIndex((photo) => ids.includes(photo.id));
  if (at >= 0 && S.view !== "workspace") select(at);
  const name = ids.length === 1 && at >= 0 ? ` on ${S.photos[at].name}` : ids.length > 1 ? ` on ${ids.length} photos` : "";
  const what = { decide: `Undid the last decision${name}`, category_hide: "Returned the photo to its category",
    final_configure: "Restored the previous Final Selection settings" };
  toast(r.undone === "export" ? `Export undone: ${r.moved} files moved to the project bin`
    : r.undone ? what[r.undone] || "Undone" : "Nothing to undo");
}

// --- analysis --------------------------------------------------------------------------------

async function analyse({ retryFailed = false } = {}) {
  if (!S.summary?.photos) { toast("Import or open a folder with photos first."); return; }
  if (S.summary.final_limit == null) {
    S.summary = await api("/api/final-selection", {
      method: "POST", body: { limit: NO_DELIVERY_TARGET, populate: true },
    });
    renderSummary();
  }
  await api("/api/analyse", { method: "POST", body: { profile: $("profile").value, eco: $("eco").checked, retry_failed: retryFailed } });
  await poll();
}

function analysisControls(running) {
  S.analysisRunning = running;
  if ($("workflow-analyse")) $("workflow-analyse").disabled = running || !S.summary?.photos;
  $("analyse-btn").textContent = running ? "Stop analysis" : "Analyse";
  for (const id of ["profile", "eco", "learn-btn", "sync-btn", "selection-limit-btn", "rebuild-final", "priority-people"]) $(id).disabled = running;
  for (const box of $("criteria").querySelectorAll("[data-criterion]")) box.disabled = running;
  if (!S.people.length) $("priority-people").disabled = true;
}

async function poll() {
  clearTimeout(S.poll);
  let p;
  try {
    p = await api("/api/progress");
  } catch {
    $("progress").hidden = false;
    $("bar").removeAttribute("value");
    $("progress-text").textContent = "Connection interrupted. Checking analysis again…";
    S.poll = setTimeout(poll, 2000);
    return;
  }

  analysisControls(p.running);
  const counted = (p.stage === "analysing" || p.stage === "models") && p.total > 0;
  const eta = counted && p.per_second > 0 && p.done < p.total
    ? ` · about ${Math.ceil((p.total - p.done) / p.per_second / 60)} min left` : "";
  const label = p.stage === "analysing" ? "Reading photos" : "Running AI models";
  $("progress").hidden = p.stage === "idle" && !p.running;
  $("bar").hidden = p.stage === "error" || p.stage === "cancelled";
  if (counted) $("bar").value = Math.min(100, 100 * p.done / p.total);
  else if (p.stage === "done") $("bar").value = 100;
  else $("bar").removeAttribute("value");
  $("progress-text").textContent = counted ? `${label} · ${p.done} of ${p.total}${eta}` : p.message || "Starting analysis…";

  if (p.running) {
    S.poll = setTimeout(poll, 700);
    return;
  }
  if (p.errors) toast(`${p.errors} files couldn't be read; they're left out.`);
  try {
    await refreshAll();
    if (S.view === "workspace") openWorkspace(S.workspace);
  } catch (error) { toast(error.message); }
  if (p.stage === "done") S.poll = setTimeout(() => { $("progress").hidden = true; }, 4000);
}

// --- dialogs ---------------------------------------------------------------------------------

function dialog(...content) {
  const title = content.find((item) => item?.tagName === "H2");
  if (title) title.id = "dialog-title";
  $("dialog-body").replaceChildren(...content);
  if (!$("dialog").open) $("dialog").showModal();
}
const close = () => $("dialog").close();

function priorityPeopleDialog() {
  const selected = new Set(S.people.filter((person) => person.vip).map((person) => person.id));
  const status = el("p", { class: "dialog-status", role: "status" });
  const apply = el("button", { type: "button", class: "primary", onclick: async () => {
    apply.disabled = true;
    try {
      await api("/api/priority-people", { method: "PUT", body: { ids: [...selected] } });
      close();
      await refreshAll();
      if (S.workspace === "coverage") openWorkspace("coverage");
      toast("Important people saved. Automatic picks updated.");
    } catch (error) { status.textContent = error.message; }
    finally { apply.disabled = false; }
  } }, "Apply and rebuild");
  const people = S.people.map((person, index) => el("label", { class: "person-choice" },
    el("input", { type: "checkbox", checked: selected.has(person.id), onchange: (event) => {
      if (event.target.checked) selected.add(person.id);
      else selected.delete(person.id);
    } }),
    el("img", { src: faceImg(person.cover_face), alt: "", loading: "lazy" }),
    el("span", {}, person.name || `Person ${index + 1}`,
      el("small", { class: "muted" }, `${person.photo_count} ${person.photo_count === 1 ? "photo" : "photos"}`))));
  dialog(el("h2", {}, "Choose important people"),
    el("p", { class: "hint" }, "Give these people priority. Cull still looks for group photos and coverage across the event."),
    el("div", { class: "priority-people-list" }, people), status,
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"), apply));
}

function rebuildFinalDialog() {
  const limit = S.summary?.final_limit;
  if (limit == null) { selectionDialog({ startAnalysis: true }); return; }
  const status = el("p", { class: "dialog-status", role: "status" });
  const rebuild = el("button", { type: "button", class: "primary", onclick: async () => {
    rebuild.disabled = true;
    try {
      await api("/api/final-selection", { method: "POST", body: { limit, populate: true } });
      close();
      await refreshAll();
      toast("Automatic picks rebuilt");
    } catch (error) { status.textContent = error.message; }
    finally { rebuild.disabled = false; }
  } }, "Rebuild picks");
  dialog(el("h2", {}, "Rebuild automatic picks"), el("p", {},
    "Slate reserves room for identified wedding functions, then favours main moments and important people. Your manual picks and removals are kept."),
    status, el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"), rebuild));
}

function selectionDialog({ startAnalysis = false } = {}) {
  if (!S.summary) return;
  const initial = S.summary.final_limit == null;
  const target = deliveryTarget(S.summary);
  const peopleFirst = el("input", { type: "checkbox" });
  const input = el("input", { id: "selection-limit", type: "number", min: "1", max: NO_DELIVERY_TARGET - 1, step: "1", required: true,
    value: target ?? "", placeholder: "e.g. 300" });
  const status = el("p", { class: "dialog-status", role: "status" });
  const apply = el("button", { id: "apply-selection-limit", type: "button", class: "primary", onclick: save },
    target == null ? "Set limit" : "Save limit");
  dialog(el("h2", {}, target == null ? "Set your final photo limit" : "Edit final photo limit"),
    el("p", { class: "hint" }, initial
      ? "Cull fills Final Selection with its strongest picks, up to this limit."
      : "The limit caps how many photos your final selection can hold."),
    el("label", {}, "Maximum photos", input),
    initial ? el("div", { class: "opts" }, el("label", {}, peopleFirst, "Choose important people before building picks")) : null,
    status,
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Cancel"), apply));
  input.focus();
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); save(); }
  });

  async function save() {
    if (apply.disabled || !input.reportValidity()) return;
    apply.disabled = true;
    status.textContent = "";
    try {
      S.summary = await api("/api/final-selection", {
        method: "POST", body: { limit: Number(input.value), populate: initial, people_first: initial && peopleFirst.checked },
      });
      close();
      S.filter = { bucket: "final" };
      S.index = 0;
      renderSummary();
      await loadPhotos();
      showView("grid");
      if (startAnalysis && S.summary.pending > 0) await analyse();
    } catch (e) { status.textContent = e.message; }
    finally { apply.disabled = false; }
  }
}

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

function labelTether(t) {
  $("tether-btn").textContent = t?.running ? `Watching · ${t.ingested.toLocaleString()} imported` : "Tethered shooting";
}

function tetherDialog() {
  const watch = el("input", { type: "text", placeholder: "C:\Users\You\Pictures\EOS Utility" });
  const backup = el("input", { type: "text", placeholder: "Optional: F:\Backup\Weddings" });
  const sub = el("input", { type: "text", placeholder: "Default: Tethered and today’s date" });
  const form = el("div", {}, el("label", {}, "Camera folder (where the tether software saves)", watch),
    el("label", {}, "Backup drive", backup), el("label", {}, "Into folder", sub));
  const figures = el("dl", { class: "tether-figures" });
  const picks = el("div", { class: "tether-picks", "aria-label": "Latest suggestions" });
  const status = el("p", { class: "dialog-status", role: "status" });
  const action = el("button", { type: "button", class: "primary" }, "Start watching");
  let running = false, scored = -1, timer = null;
  const waiting = el("p", { class: "hint", role: "status" });
  const figure = (label, value) => [el("div", {}, el("dt", {}, label), el("dd", {}, value.toLocaleString()))];
  function render(t) {
    running = t.running;
    labelTether(t);
    form.hidden = running;
    action.textContent = running ? "Stop watching" : "Start watching";
    if (!running) { watch.value ||= t.watch || ""; backup.value ||= t.backup || ""; sub.value ||= t.subfolder || ""; }
    figures.replaceChildren(...figure("Captured", t.seen), ...figure("Imported", t.ingested),
      ...(t.backup ? figure("Backed up", t.backed_up) : []), ...figure("Scored", t.scored));
    picks.replaceChildren(...(t.suggestions.length ? [el("p", { class: "hint" }, "Latest suggestions")] : []),
      ...t.suggestions.map((p) => el("img", { src: img(p.id, "thumb"), alt: p.rel, title: p.rel, loading: "lazy" })));
    status.textContent = t.failed.length ? `Not imported: ${t.failed[t.failed.length - 1]}` : "";
    waiting.textContent = running && t.waiting ? `${t.waiting} still being written by the camera software` : running && t.analysing ? "Scoring new frames…" : "";
    if (scored >= 0 && t.scored > scored) refreshAll().catch(() => {});
    scored = t.scored;
  }
  async function tick() {
    if (!$("dialog").open || !$("dialog-body").contains(action)) return;
    try { render(await api("/api/tether")); } catch (e) { status.textContent = e.message; }
    timer = setTimeout(tick, 1500);
  }
  action.onclick = async () => {
    action.disabled = true;
    try {
      render(running ? await api("/api/tether", { method: "DELETE" })
        : await api("/api/tether", { method: "POST", body: { watch: watch.value, backup: backup.value || null, subfolder: sub.value || null } }));
    } catch (e) { status.textContent = e.message; }
    finally { action.disabled = false; }
  };
  dialog(el("h2", {}, "Tethered shooting"),
    el("p", { class: "hint" }, "Point Slate at the folder your camera software saves into. Each finished frame is copied into this event (and the backup drive), checked by checksum, then scored. The camera folder is only read."),
    form, figures, waiting, picks, status,
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: () => { clearTimeout(timer); close(); } }, "Close"), action));
  tick();
}

async function exportDialog() {
  const files = el("select", { id: "export-format" }, el("option", { value: "both" }, "Original RAW and JPEG"),
    el("option", { value: "raw" }, "Original RAW (JPEG if no RAW)"),
    el("option", { value: "jpeg" }, "Original JPEG"),
    el("option", { value: "edited" }, "Finished JPEG copies"),
    el("option", { value: "tiff" }, "Finished TIFF copies"),
    el("option", { value: "webp" }, "Finished WebP copies"),
    el("option", { value: "png" }, "Finished PNG copies"),
    el("option", { value: "gallery" }, "Client gallery JPEGs by function"));
  const xmp = el("input", { type: "checkbox", checked: true });
  const editor = el("select", {}, el("option", { value: "lightroom" }, "Lightroom / Camera Raw (includes tone and crop)"),
    el("option", { value: "metadata" }, "Capture One / Photo Mechanic (ratings, labels and keywords)"));
  const editorField = el("label", {}, "XMP handoff", editor);
  const autoTone = el("input", { type: "checkbox", checked: true });
  const skin = el("input", { type: "number", min: 0, max: 100, value: 0 });
  const batchPortrait = el("select", { id: "batch-portrait" }, el("option", { value: "" }, "Quick smoothing"));
  const skinField = el("label", {}, "Skin smoothing (0–100, 0 turns it off)", skin);
  batchPortrait.onchange = () => { skinField.hidden = Boolean(batchPortrait.value); };
  const look = el("select", {}, el("option", { value: "" }, "Neutral"));
  const crop = el("select", {}, ...["original", "3:2", "4:5", "1:1", "16:9"].map(ratio =>
    el("option", { value: ratio }, ratio === "original" ? "Original" : ratio)));
  const faceCrop = el("input", { type: "checkbox", checked: true });
  const longest = el("input", { type: "number", min: 256, max: 30000, placeholder: "Full size" });
  const quality = el("input", { type: "number", min: 50, max: 100, value: 95, required: true });
  const sizeField = el("label", {}, "Maximum long edge in pixels", longest);
  const qualityField = el("label", {}, "Quality", quality);
  const batchValues = () => ({ auto_tone: autoTone.checked, skin: Number(skin.value), portrait_preset: batchPortrait.value || null,
    look: look.value || "Neutral", crop: crop.value, face_crop: faceCrop.checked });
  const saveBatch = el("button", { type: "button", class: "outline", onclick: async () => {
    if (!skin.reportValidity()) return;
    try {
      await api("/api/batch-edit", { method: "PUT", body: batchValues() });
      status.textContent = "Saved event defaults for photos without individual adjustments.";
    } catch (error) { status.textContent = error.message; }
  } }, "Save as event defaults");
  const edits = el("div", { hidden: true },
    el("p", { class: "hint" }, "Saved edits and retouch settings take priority in their own workflows. JPEG uses white behind cutouts."),
    el("label", { class: "field-inline check" }, autoTone, "Auto-adjust exposure and warmth"),
    el("label", {}, "Colour look", look), el("label", {}, "Crop ratio", crop),
    el("label", { class: "field-inline check" }, faceCrop, "Frame detected faces"),
    el("label", { for: "batch-portrait" }, "Portrait retouch", batchPortrait), skinField, saveBatch, sizeField, qualityField);
  const folder = el("input", { type: "text", placeholder: "Default: event’s Culled folder" });
  const status = el("p", { role: "status", class: "hint" });
  const checks = el("div");
  const handoff = el("section", { class: "delivery-handoff", "aria-label": "Client gallery handoff" });
  const booking = el("input", { type: "url", value: S.summary.booking_link || "", placeholder: "Paste a booking’s Photos link" });
  const linkStatus = el("p", { role: "status", class: "hint" });
  const bookingPhotos = el("a", { class: "outline booking-photos-link", hidden: !S.summary.booking_link,
    href: S.summary.booking_link, target: "_blank", rel: "noopener noreferrer" }, "Open booking Photos");
  const saveLink = el("button", { class: "outline", type: "button", onclick: async () => {
    if (!booking.reportValidity()) return;
    saveLink.disabled = true;
    try {
      const result = await api("/api/booking-link", { method: "PUT", body: { url: booking.value } });
      S.summary.booking_link = result.url;
      booking.value = result.url || "";
      bookingPhotos.hidden = !result.url;
      if (result.url) bookingPhotos.href = result.url;
      else bookingPhotos.removeAttribute("href");
      linkStatus.textContent = result.url ? "Booking linked to this event." : "Booking link cleared.";
    } catch (error) {
      linkStatus.textContent = error.message;
    } finally {
      saveLink.disabled = false;
    }
  } }, "Save booking link");
  const exportFolders = el("div");
  const code = el("input", { type: "password", autocomplete: "off", placeholder: "Paste connection code" });
  const query = el("input", { type: "search", maxlength: 150, placeholder: "Booking, client or number" });
  const book = el("select", {});
  const cloudStatus = el("p", { role: "status", class: "hint" });
  const uploadStatus = el("p", { role: "status", class: "hint" });
  const go = el("button", { type: "button", class: "primary", disabled: true }, "Upload gallery JPEGs privately");
  const more = el("button", { type: "button", class: "outline", hidden: true }, "Load more");
  const search = el("button", { type: "button", class: "outline" }, "Search bookings");
  const results = el("div", { hidden: true }, el("label", {}, "Find a booking or client", query),
    el("div", { class: "row" }, search, more), el("label", {}, "Upload to booking", book));
  const connect = el("button", { type: "button", class: "outline" }, "Connect Slate web");
  const direct = el("button", { type: "button", class: "primary", disabled: true }, "Export and upload privately");
  const album = el("button", { type: "button", class: "outline", disabled: true }, "Export submitted album picks");
  const albumLayout = el("select", {},
    el("option", { value: "" }, "Originals only"),
    el("option", { value: "single" }, "One photo per page"),
    el("option", { value: "pair" }, "Two photos per page"));
  const albumStatus = el("p", { role: "status", class: "hint" });
  let albumBusy = false;
  let delivery = {};
  let exporting = false;
  let offset = 0;
  let currentQuery = "";
  let uploadTimer;
  const updateUpload = () => {
    go.disabled = exporting || !delivery.exported || delivery.failed > 0 || delivery.running || !book.value;
    go.textContent = delivery.exported ? "Upload " + delivery.exported + " JPEGs privately" : "Upload gallery JPEGs privately";
    direct.disabled = exporting || delivery.running || !book.value || !S.summary.final_count;
    album.disabled = albumBusy || !book.value;
  };
  async function loadBookings({ append = false, quiet = false, connecting = false } = {}) {
    if (search.disabled) return;
    if (connecting && !code.value.trim()) {
      code.focus();
      cloudStatus.textContent = "Paste the connection code from Slate web.";
      return;
    }
    search.disabled = more.disabled = connect.disabled = true;
    try {
      const term = append ? currentQuery : connecting ? "" : query.value.trim();
      const page = connecting ?
        await api("/api/slate/connection", { method: "POST", body: { token: code.value.trim() } }) :
        await api("/api/slate/bookings?" + new URLSearchParams({ q: term, offset: append ? offset : 0 }));
      const chosen = book.value || (S.summary.booking_link || "").split("/bookings/")[1]?.split("?")[0];
      if (!append) book.replaceChildren(el("option", { value: "" }, "Choose a booking"));
      for (const item of page.items) {
        book.append(el("option", { value: item.id },
          [item.title, item.client_name, item.first_date, item.number].filter(Boolean).join(" · ")));
      }
      if (chosen && [...book.options].some((option) => option.value === chosen)) book.value = chosen;
      offset = page.offset + page.items.length;
      currentQuery = term;
      more.hidden = offset >= page.total;
      cloudStatus.textContent = page.total ? offset + " of " + page.total + " bookings loaded." : "No bookings found.";
      results.hidden = false;
      if (connecting) code.value = query.value = "";
      updateUpload();
    } catch (error) {
      if (!quiet) cloudStatus.textContent = error.message;
    } finally {
      search.disabled = more.disabled = connect.disabled = false;
    }
  }
  search.onclick = () => loadBookings();
  query.onkeydown = (event) => {
    if (event.key === "Enter") { event.preventDefault(); loadBookings(); }
  };
  more.onclick = () => loadBookings({ append: true });
  connect.onclick = () => loadBookings({ connecting: true });
  book.onchange = updateUpload;
  async function pollUpload() {
    clearTimeout(uploadTimer);
    try {
      delivery = await api("/api/slate/upload");
      if (!uploadStatus.isConnected) return;
      if (delivery.error) uploadStatus.textContent = delivery.done + " of " + delivery.total + " sent. " + delivery.error;
      else if (delivery.running) uploadStatus.textContent =
        (delivery.rendering ? "Rendering " : "Uploading ") + delivery.done + " of " + delivery.total + "…";
      else if (delivery.total) uploadStatus.textContent = delivery.done + " sent. Check processing in the booking’s Photos tab, then show the folders in the gallery when ready.";
      else uploadStatus.textContent = delivery.exported ? delivery.exported + " gallery JPEGs ready." :
        "Export Client gallery JPEGs by function to continue.";
      if (delivery.url) {
        S.summary.booking_link = delivery.url;
        bookingPhotos.href = delivery.url;
        bookingPhotos.hidden = false;
      }
      if (delivery.running) uploadTimer = setTimeout(pollUpload, 800);
    } catch (error) { uploadStatus.textContent = error.message; }
    updateUpload();
  }
  async function sendGallery(renderFirst) {
    go.disabled = direct.disabled = true;
    try {
      await api("/api/slate/upload", { method: "POST", body: {
        booking_id: book.value, render_first: renderFirst, ...batchValues(),
      } });
      await pollUpload();
    } catch (error) {
      uploadStatus.textContent = error.message;
      updateUpload();
    }
  }
  go.onclick = () => sendGallery(false);
  direct.onclick = () => sendGallery(true);
  album.onclick = async () => {
    albumBusy = true;
    updateUpload();
    albumStatus.textContent = "Matching submitted picks and exporting…";
    try {
      const result = await api("/api/slate/album", {
        method: "POST", body: { booking_id: book.value, layout: albumLayout.value },
      });
      albumStatus.replaceChildren(el("span", {}, result.matched + " picks copied to " + result.folder),
        result.missing.length ? el("ul", {}, result.missing.map((name) => el("li", {}, name))) : null);
    } catch (error) {
      albumStatus.textContent = error.message;
    } finally {
      albumBusy = false;
      updateUpload();
    }
  };
  handoff.append(el("h3", {}, "Send to the client gallery"),
    el("p", { class: "hint" }, "In a Slate web booking, open Photos and copy the Slate Cull connection code. Uploads arrive in private folders."),
    el("label", {}, "Slate connection code", code), el("div", { class: "row" }, connect,
      el("a", { class: "link", href: "https://app.studioslate.in/bookings", target: "_blank", rel: "noopener noreferrer" }, "Open Slate bookings")),
    cloudStatus, results, uploadStatus, el("div", { class: "row" }, direct, go, bookingPhotos),
    el("details", {}, el("summary", {}, "Submitted album picks"),
      el("label", {}, "Album page layout", albumLayout), album, albumStatus),
    el("details", {}, el("summary", {}, "Manual handoff"), exportFolders,
      el("label", {}, "Booking Photos link", booking), el("div", { class: "row" }, saveLink), linkStatus));
  const copyPath = (path, label) => el("button", { type: "button", class: "outline", onclick: async () => {
    try { await navigator.clipboard.writeText(path); toast("Folder path copied"); }
    catch { toast("Select and copy the folder path from the export result."); }
  } }, label);
  const start = el("button", { type: "button", class: "primary" }, "Start export");
  const update = (job) => {
    exporting = job.running;
    start.disabled = job.running || !S.summary.final_count;
    updateUpload();
    if (job.running) status.textContent = job.total ? `Exporting ${job.done} of ${job.total}…` : "Preparing export…";
    if (job.error) status.textContent = job.error;
    if (job.result) {
      const r = job.result;
      status.textContent = `${r.photos} photos exported to ${r.folder}`;
      for (const failure of r.failed) status.append(el("span", { style: "display:block" }, failure));
      const groups = r.function_folders || [];
      exportFolders.replaceChildren(groups.length ? el("ul", { class: "delivery-folders" },
        groups.map((group) => el("li", {}, el("span", {}, `${group.name} · ${group.photos} ${group.photos === 1 ? "photo" : "photos"}`),
          copyPath(group.path, `Copy ${group.name} folder path`))))
        : copyPath(r.folder, "Copy export folder path"));
    }
  };
  const pollExport = async () => {
    try {
      const job = await api("/api/export-job");
      if (!status.isConnected) return;
      update(job);
      if (job.running) setTimeout(pollExport, 700);
      else await pollUpload();
    } catch (error) {
      status.textContent = error.message;
      start.disabled = false;
    }
  };
  files.onchange = () => {
    const rendered = ["edited", "gallery", "tiff", "webp", "png"].includes(files.value);
    edits.hidden = !rendered;
    editorField.hidden = rendered || !xmp.checked;
    sizeField.hidden = files.value === "gallery";
    qualityField.hidden = !["edited", "webp"].includes(files.value);
    xmp.disabled = files.value === "gallery";
  };
  xmp.onchange = files.onchange;
  start.onclick = async () => {
    if (!edits.hidden && (!skin.reportValidity() || !longest.reportValidity() || !quality.reportValidity())) return;
    start.disabled = true;
    try {
      update(await api("/api/export-job", { method: "POST", body: {
        files: files.value, sidecars: xmp.checked, folder: folder.value.trim() || null,
        ...batchValues(), editor: editor.value,
        max_edge: longest.value ? Number(longest.value) : null, quality: Number(quality.value),
      } }));
      await pollExport();
    } catch (error) {
      status.textContent = error.message;
      start.disabled = false;
    }
  };
  dialog(el("h2", {}, "Review and export"),
    el("p", { class: "hint" }, `${S.summary?.final_count || 0} photos in Final Selection. Exports create copies.`),
    checks, el("label", { for: "export-format" }, "Files", files), edits, el("label", {}, "Destination folder", folder),
    el("label", { class: "field-inline check" }, xmp, "Include XMP metadata"), editorField, status, handoff,
    el("div", { class: "row" }, el("button", { type: "button", class: "ghost", onclick: close }, "Close"), start));
  try {
    const [functions, preflight] = await Promise.all([api("/api/function-coverage"), api("/api/export-preflight")]);
    const missing = functions.filter((item) => !item.selected).map((item) => item.name);
    const warnings = [];
    if (missing.length) warnings.push(`No selected photos for ${missing.join(", ")}.`);
    if (S.summary?.pending) warnings.push(`${S.summary.pending} photos are waiting for analysis.`);
    if (S.summary?.errors) warnings.push(`${S.summary.errors} photos could not be read.`);
    if (preflight.missing.length) {
      warnings.push(`${preflight.missing.length} selected source files are unavailable. Check the event drive before exporting.`);
      const paths = el("details", {}, el("summary", {}, "Unavailable source files"),
        el("ul", {}, preflight.missing.map((path) => el("li", {}, path))));
      checks.append(paths);
    }
    if (preflight.coverage_open?.length) warnings.push("Unresolved must-have shots: " + preflight.coverage_open.join(", ") + ".");
    if (warnings.length) checks.append(el("ul", {}, warnings.map((warning) => el("li", {}, warning))),
      el("button", { type: "button", class: "link", onclick: () => { close(); openWorkspace("coverage"); } }, "Check coverage"));
  } catch (error) {
    checks.textContent = `Coverage check unavailable. ${error.message}`;
  }
  void loadBookings({ quiet: true });
  Promise.all([api("/api/edit-styles"), api("/api/batch-edit")]).then(([styles, batch]) => {
    addLooks(look, styles, "Neutral");
    look.value = Array.from(look.options).some(option => option.value === batch.look) ? batch.look : "";
    autoTone.checked = batch.auto_tone;
    skin.value = batch.skin;
    batchPortrait.append(...styles.portrait_presets.map(name => el("option", { value: name }, name)));
    batchPortrait.value = batch.portrait_preset || "";
    batchPortrait.onchange();
    crop.value = batch.crop;
    faceCrop.checked = batch.face_crop;
  }).catch(() => {});
  await pollExport();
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
  const keys = [["← → ↑ ↓", "Move"], ["Space / Enter", "Big view"], ["Esc", "Back to the grid"], ["P", "Add to Final Selection"], ["X", "Reject or remove from Final"], ["U", "Clear the decision"],
    ["1–5", "Stars"], ["0", "Clear stars"], ["6 7 8 9", "Red, yellow, green, blue label"], ["C", "Compare the burst (or the same moment from every camera)"],
    ["B", "Next burst"], ["Ctrl+Z", "Undo"], ["?", "This help"]];
  dialog(el("h2", {}, "Keyboard"), el("div", { class: "keys" }, ...keys.flatMap(([k, v]) => [el("kbd", {}, k), el("span", {}, v)])),
    el("div", { class: "row" },
      el("button", { type: "button", class: "outline", onclick: copyLaunchLink }, "Copy launch link"),
      el("button", { type: "button", class: "primary", onclick: close }, "Close")));
}

async function copyLaunchLink() {
  const url = new URL("/", location.origin);
  url.searchParams.set("t", token);
  try {
    await navigator.clipboard.writeText(url.href);
    close();
    toast("Launch link copied. Paste it into your other browser.");
  } catch {
    const input = el("input", { type: "text", readonly: true, value: url.href, "aria-label": "Launch link" });
    dialog(el("h2", {}, "Open in another browser"), el("p", {}, "Copy this link and paste it into your other browser."),
      input, el("div", { class: "row" }, el("button", { type: "button", class: "primary", onclick: close }, "Close")));
    input.focus();
    input.select();
  }
}

function showLaunchRequired() {
  document.querySelector(".top").hidden = true;
  $("side").hidden = true;
  $("empty").replaceChildren(
    el("h1", {}, "Open Cull with its launch link"),
    el("p", {}, "Paste the full link from the Cull launcher, including the part after ?t=."),
    el("p", {}, "If Cull is already open in another browser, open Shortcuts and choose Copy launch link."),
  );
}

// --- keyboard ----------------------------------------------------------------------------------

function adjacentGridRow(direction) {
  const tiles = Array.from($("grid").querySelectorAll(".tile"));
  const current = tiles[S.index];
  if (!current) return S.index;
  const row = current.offsetTop;
  const next = direction > 0
    ? tiles.find((tile) => tile.offsetTop > row)
    : tiles.slice(0, S.index).findLast((tile) => tile.offsetTop < row);
  if (!next) return S.index;
  return tiles.reduce((closest, tile, index) =>
    tile.offsetTop === next.offsetTop
      && Math.abs(tile.offsetLeft - current.offsetLeft) < Math.abs(tiles[closest].offsetLeft - current.offsetLeft)
      ? index : closest, Number(next.dataset.i));
}

document.addEventListener("keydown", (e) => {
  const active = document.activeElement;
  if ($("dialog").open || $("develop-dialog").open || active?.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(active?.tagName)) return;
  const k = e.key;
  const lower = k.toLowerCase();
  if (k === "Escape" && $("filters-btn").getAttribute("aria-expanded") === "true") {
    toggleFilters(false);
    $("filters-btn").focus();
    return;
  }
  if (k === "?" && !e.ctrlKey && !e.metaKey && !e.altKey) { helpDialog(); return; }
  if (!S.summary || document.body.classList.contains("is-home")) return;
  if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === "z") { e.preventDefault(); undo(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey || S.view === "workspace") return;
  if (k === "Escape" && S.view !== "grid") {
    if (S.view === "loupe" && S.swipeReview) { openWorkspace("inbox"); return; }
    showView(S.view === "compare" ? S.compareReturn : "grid", true);
    return;
  }
  if (["BUTTON", "A"].includes(active?.tagName) && !active.classList.contains("tile-media") && !active.closest(".viewer-toolbar")) return;
  if ((k === " " || k === "Enter") && active?.closest(".viewer-toolbar")) return;
  if (k.startsWith("Arrow")) e.preventDefault();
  if (S.view === "compare") {
    // Compare has its own P, Enter and N; X, U, stars and colours fall through to the frame in focus.
    if (k === "ArrowRight") selectFrame(S.cmpIndex + 1);
    else if (k === "ArrowLeft") selectFrame(S.cmpIndex - 1);
    else if (lower === "p") {
      const frame = S.compare[S.cmpIndex];
      if (S.battlePicks.has(frame.id)) S.battlePicks.delete(frame.id);
      else S.battlePicks.add(frame.id);
      renderCompare();
    } else if (k === "Enter" && !active?.closest("button")) advanceBattle(true);
    else if (lower === "n") advanceBattle(false);
    if (k.startsWith("Arrow") || k === "Enter" || lower === "p" || lower === "n") return;
  } else {
    if (k === "ArrowRight") select(S.index + 1);
    else if (k === "ArrowLeft") select(S.index - 1);
    else if (k === "ArrowDown" && S.view === "grid") { e.preventDefault(); select(adjacentGridRow(1)); }
    else if (k === "ArrowUp" && S.view === "grid") { e.preventDefault(); select(adjacentGridRow(-1)); }
    else if (k === " " || k === "Enter") { e.preventDefault(); showView(S.view === "loupe" ? "grid" : "loupe", true); }
    else if (k.toLowerCase() === "b") {
      e.preventDefault();
      const burst = S.photos[S.index]?.burst;
      const next = S.photos.findIndex((p, i) => i > S.index && p.burst !== burst);
      if (next >= 0) select(next);
    }
  }
  if (lower === "p") {
    const photo = currentPhoto();
    if (photo && !photo.final_selected) changeFinal(photo, true, REVIEW_BUCKETS.has(S.filter.bucket) && S.view !== "compare" ? S.filter.bucket : undefined);
  } else if (lower === "x") {
    const photo = currentPhoto();
    if (photo?.final_selected) changeFinal(photo, false);
    else if (photo && reviewable(photo)) decide({ label: "reject" }).then(() => S.view !== "compare" && select(S.index + 1)).catch((error) => toast(error.message));
  }
  else if (lower === "u") decide({ clear: true, label: "keep" });
  else if (k >= "0" && k <= "5") decide({ rating: Number(k), label: "keep" });
  else if (k >= "6" && k <= "9") decide({ color: ["red", "yellow", "green", "blue"][Number(k) - 6], label: "keep" });
  else if (lower === "c" && S.view !== "compare") openCompare().catch((error) => toast(error.message));
});

// --- start -----------------------------------------------------------------------------------

$("filters-btn").onclick = () => {
  const open = $("filters-btn").getAttribute("aria-expanded") !== "true";
  toggleFilters(open);
};
$("final-chapter").onchange = (event) => {
  const chapter = event.target.value;
  setFilter(chapter ? { bucket: "final", chapter: Number(chapter) } : { bucket: "final" });
};
$("final-group").onchange = () => loadPhotos().catch((error) => toast(error.message));
$("rebuild-final").onclick = rebuildFinalDialog;
$("shortlist-review").onclick = () => setFilter({ bucket: "needs_review" });
$("priority-people").onclick = priorityPeopleDialog;
$("preview-btn").onclick = () => showView("loupe", true);
$("loupe-back").onclick = () => S.swipeReview ? openWorkspace("inbox") : showView("grid", true);
for (const button of $("workspace-nav").querySelectorAll("button")) {
  button.prepend(actionIcon(button.dataset.workspace));
  button.onclick = () => openWorkspace(button.dataset.workspace);
}
$("cluster-btn").onclick = () => {
  S.clusterView = !S.clusterView;
  $("cluster-btn").setAttribute("aria-pressed", String(S.clusterView));
  renderGrid();
};
let touchStart;
$("stage").addEventListener("touchstart", (event) => {
  touchStart = S.swipeReview && event.touches.length === 1 ? event.touches[0] : null;
}, { passive: true });
$("stage").addEventListener("touchend", (event) => {
  if (!touchStart || !S.swipeReview) return;
  const end = event.changedTouches[0];
  const dx = end.clientX - touchStart.clientX;
  const dy = end.clientY - touchStart.clientY;
  touchStart = null;
  if (Math.abs(dx) >= 72 && Math.abs(dx) > 1.5 * Math.abs(dy)) swipeDecision(dx > 0 ? "pick" : "reject");
}, { passive: true });
$("stage").addEventListener("touchcancel", () => { touchStart = null; });
$("swipe-reject").onclick = () => swipeDecision("reject");
$("swipe-next").onclick = () => swipeDecision();
$("swipe-keep").onclick = () => swipeDecision("pick");
$("battle-save").onclick = () => advanceBattle(true);
$("battle-skip").onclick = () => advanceBattle(false);
$("battle-zoom").onclick = () => {
  const on = $("compare").classList.toggle("zoom-faces");
  $("battle-zoom").setAttribute("aria-pressed", String(on));
  $("battle-zoom").textContent = on ? "Show full photos" : "Zoom faces";
};
$("compare-back").onclick = () => showView(S.compareReturn, true);
$("prev-photo").onclick = () => select(S.index - 1);
$("next-photo").onclick = () => select(S.index + 1);
$("compare-btn").onclick = () => openCompare().catch((error) => toast(error.message));
$("prev-frame").onclick = () => selectFrame(S.cmpIndex - 1);
$("next-frame").onclick = () => selectFrame(S.cmpIndex + 1);
$("home-btn").onclick = () => setHome(true, true);
$("resume-btn").onclick = () => setHome(false, true);
$("open-btn").prepend(actionIcon("event"));
$("open-btn").onclick = openDialog;
$("empty-open").onclick = openDialog;
$("ingest-btn").onclick = ingestDialog;
$("empty-import").onclick = ingestDialog;
$("tether-btn").onclick = tetherDialog;
$("help-btn").onclick = helpDialog;
$("undo-btn").onclick = undo;
$("export-btn").onclick = exportDialog;
$("workflow-btn").onclick = () => openWorkspace("overview", true);
$("selection-limit-btn").onclick = () => selectionDialog({ startAnalysis: true });
$("story-btn").onclick = storyDialog;
$("sync-btn").onclick = syncDialog;
$("analyse-btn").onclick = async () => {
  if ($("analyse-btn").disabled) return;
  $("analyse-btn").disabled = true;
  try {
    const p = await api("/api/progress");
    if (p.running) {
      await api("/api/stop", { method: "POST" });
      toast("Stopping. Finished photos are kept.");
    } else {
      await analyse();
    }
  } catch (error) { toast(error.message); }
  finally { $("analyse-btn").disabled = false; }
};
$("profile").onchange = async () => {
  if (!S.summary?.analysed) return;
  S.summary = await api("/api/rescore", { method: "POST", body: { profile: $("profile").value, eco: false } });
  toast(`Sensitivity: ${$("profile").value}`);
  await refreshAll();
};
for (const box of $("criteria").querySelectorAll("[data-criterion]")) {
  box.onchange = async () => {
    if (!S.summary) return;
    try {
      S.summary = await api("/api/criteria", { method: "PUT", body: { [box.dataset.criterion]: box.checked } });
      renderCriteria();
      await refreshAll();
      toast(`${box.parentElement.textContent.trim()}: ${box.checked ? "on" : "off"}`);
    } catch (e) { box.checked = !box.checked; toast(e.message); }
  };
}
$("learn-btn").onclick = async () => {
  try {
    const r = await api("/api/learn", { method: "POST" });
    await refreshAll();
    $("taste").textContent = r.pairwise_trained
      ? `Learned shot preferences from ${r.battles} Battle Mode decisions. Rebuild automatic picks to apply them.`
      : r.trained ? `Learned from ${r.samples} decisions. Rebuild automatic picks to update Final Selection.`
      : `Keep and reject photos to train (${r.samples}/30 decisions), or review similar shots in Battle Mode (${r.battles}/12 decisions).`;
  } catch (error) { toast(error.message); }
};
$("people-help").onclick = () => toast("Star the couple and family: photos with VIPs count for more in the suggestions and the story.");
$("zoom").oninput = (e) => document.documentElement.style.setProperty("--tile", `${e.target.value}px`);
window.addEventListener("resize", () => { if (S.view === "loupe" && S.detail) { const i = $("stage").querySelector("img"); if (i) drawBoxes(i, S.detail); } });

const homeSurface = $("empty");
const homeMotion = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
let homeLightFrame;
function clearHomeLight() {
  cancelAnimationFrame(homeLightFrame);
  homeSurface.style.removeProperty("--home-x");
  homeSurface.style.removeProperty("--home-y");
}
homeSurface.addEventListener("pointermove", (event) => {
  if (event.pointerType !== "mouse" || !homeMotion.matches) return;
  cancelAnimationFrame(homeLightFrame);
  homeLightFrame = requestAnimationFrame(() => {
    const bounds = homeSurface.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    homeSurface.style.setProperty("--home-x", `${100 * (event.clientX - bounds.left) / bounds.width}%`);
    homeSurface.style.setProperty("--home-y", `${100 * (event.clientY - bounds.top) / bounds.height}%`);
  });
});
homeSurface.addEventListener("pointerleave", clearHomeLight);
homeMotion.addEventListener("change", clearHomeLight);

function setHome(home, focus = false) {
  if (home) toggleFilters(false);
  document.body.classList.toggle("is-home", home);
  $("empty").hidden = !home;
  if (home) refreshRecent().catch(() => { $("recent-status").textContent = "Recent events are unavailable."; });
  if (focus) $(home ? "home-title" : "home-btn").focus();
}

async function refreshRecent() {
  const recent = (await api("/api/recent")).filter((path) => path !== S.summary?.folder);
  $("recent-status").textContent = recent.length ? "" : "Events you open will appear here.";
  $("recent").replaceChildren(...recent.map((path) => {
    const folder = path.replace(/[/\\]+$/, "").split(/[/\\]/).pop() || path;
    return el("li", {}, el("button", { type: "button", title: path, onclick: () => openEvent(path) },
      actionIcon("event"),
      el("span", { class: "recent-text" }, el("strong", {}, folder), el("span", {}, path)),
      el("span", { class: "recent-arrow", "aria-hidden": "true" }, "›")));
  }));
}

(async () => {
  if (!token) { showLaunchRequired(); return; }
  try {
    S.summary = await api("/api/summary");
    $("analyse-btn").disabled = false;
    await refreshAll();
    openWorkspace("overview");
    const progress = await api("/api/progress");
    if (progress.running || progress.stage === "error") void poll();
  } catch (error) {
    if (error.status === 403) {
      sessionStorage.removeItem("cull-token");
      showLaunchRequired();
      return;
    }
  }
  refreshRecent().catch(() => { $("recent-status").textContent = "Recent events are unavailable."; });
})();

const editDialog = $("develop-dialog");
const editPreview = $("develop-preview");
const editStatus = $("develop-status");
const developModes = {
  edit: { title: "AI Edit", fields: ["exposure", "warmth", "contrast", "highlights", "shadows", "saturation", "crop", "face_crop"] },
  retouch: { title: "AI Retouch", fields: ["skin", "background", "spots", "background_colour", "background_asset", "cutout", "face_effects", "portrait_settings"] },
};
const editKeys = ["exposure", "warmth", "contrast", "highlights", "shadows", "saturation", "skin", "background"];
let editState = null;
let editTimer;

function savedModes(recipe) {
  if (!recipe) return [];
  if (recipe.edit_modes) return recipe.edit_modes;
  return Object.keys(developModes).filter(mode => developModes[mode].fields.some(field => {
    const value = recipe[field];
    return field === "crop" ? Boolean(value && value !== "original") : Array.isArray(value) ? value.length : Boolean(value);
  }));
}

const updateButton = $("updates-btn");

function updateBadge(info) {
  updateButton.hidden = !info.enabled;
  updateButton.textContent = info.offer ? "Update available" : "Updates";
}

updateButton.onclick = () => {
  const status = el("p", { role: "status" });
  const action = el("button", { type: "button", class: "outline" }, "Check for updates");
  const installer = el("a", { class: "primary", hidden: true,
    href: "/api/updates/installer?t=" + encodeURIComponent(token) }, "Save verified installer");
  async function pollUpdates() {
    try {
      const info = await api("/api/updates");
      if (!status.isConnected) return;
      updateBadge(info);
      installer.hidden = !info.ready;
      action.disabled = info.checking || info.downloading;
      action.textContent = info.offer && !info.ready ? "Download and verify" : "Check for updates";
      action.onclick = async () => {
        action.disabled = true;
        try {
          await api(info.offer && !info.ready ? "/api/updates/stage" : "/api/updates/check", { method: "POST" });
          void pollUpdates();
        } catch (error) { status.textContent = error.message; action.disabled = false; }
      };
      if (info.downloading) status.textContent = "Downloading and verifying · " +
        Math.floor(100 * info.downloaded / info.offer.size) + "%";
      else if (info.checking) status.textContent = "Checking the release channel…";
      else status.textContent = info.error || (info.ready ? "Installer verified. Save it, then close Slate Cull before installing."
        : info.offer ? "Version " + info.offer.version + " is available." : "Installed version " + info.current);
      if (info.checking || info.downloading) setTimeout(pollUpdates, 750);
    } catch (error) { status.textContent = error.message; }
  }
  dialog(el("h2", {}, "Desktop updates"), status, action, installer,
    el("button", { type: "button", class: "ghost", onclick: close }, "Close"));
  void pollUpdates();
};

if (token) void api("/api/updates").then(async info => {
  updateBadge(info);
  if (!info.enabled) return;
  await api("/api/updates/check?automatic=true", { method: "POST" });
  async function refreshUpdateBadge() {
    const info = await api("/api/updates");
    updateBadge(info);
    if (info.checking) setTimeout(() => { void refreshUpdateBadge().catch(() => {}); }, 1000);
  }
  await refreshUpdateBadge();
}).catch(() => {});

function initialEdit(state) {
  const recipe = state.options.saved;
  const values = { ...state.options.defaults };
  for (const mode of savedModes(recipe)) {
    for (const key of developModes[mode].fields) values[key] = recipe[key];
  }
  return values;
}

function addLooks(select, styles, prompt) {
  const previous = select.value;
  select.replaceChildren(el("option", { value: "" }, prompt),
    ...styles.built_in.map(name => el("option", { value: name }, name)),
    ...styles.saved.map(name => el("option", { value: name }, name)),
    ...(styles.examples ? [el("option", { value: "learned" }, "Learned style (" + styles.examples + " examples)")] : []));
  if (Array.from(select.options).some(option => option.value === previous)) select.value = previous;
}

function editValues() {
  const values = {};
  for (const key of editKeys) {
    const control = $("develop-" + key);
    values[key] = Number(control.value);
    $("develop-" + key + "-value").textContent = control.value;
  }
  const mode = $("develop-background-mode").value;
  return { ...values, crop: $("develop-crop").value, face_crop: $("develop-face-crop").checked,
    portrait_settings: portraitValues(),
    spots: editState.spots, face_effects: editState.effects,
    background_colour: mode === "colour" ? $("develop-colour").value : null,
    background_asset: mode === "image" ? $("develop-background-asset").value || null : null, cutout: mode === "cutout" };
}

const portraitTexture = { fine: "Fine texture", medium: "Small uneven areas", broad: "Broad tone variation",
  protection: "Detail protection", feather: "Mask feather", opacity: "Effect opacity" };
const portraitTone = { brightness: "Skin brightness", warmth: "Skin warmth", contrast: "Skin contrast" };
const portraitFields = [...Object.keys(portraitTexture), ...Object.keys(portraitTone)];
for (const [container, fields] of [["portrait-texture", portraitTexture], ["portrait-tone", portraitTone]]) {
  for (const [key, label] of Object.entries(fields)) {
    const id = "portrait-" + key;
    const output = el("output", { for: id });
    const slider = el("input", { id, type: "range", min: key in portraitTone ? -100 : 0, max: 100, value: 0 });
    slider.oninput = () => {
      output.textContent = slider.value;
      $("portrait-preset").value = "custom";
      queueEditPreview();
    };
    $(container).append(el("label", { for: id }, label, output, slider));
  }
}

function portraitValues() {
  if (!$("portrait-preset").value) return null;
  const values = Object.fromEntries(portraitFields.map(key => [key, Number($("portrait-" + key).value)]));
  const face = $("portrait-face").value;
  return { ...values, face_box: face === "all" ? null : face === "saved" ? editState.savedPortraitFace : editState.options.faces[Number(face)] };
}

function setPortraitControls(settings) {
  for (const key of portraitFields) {
    $("portrait-" + key).value = settings?.[key] ?? 0;
    $("portrait-" + key).previousElementSibling.textContent = $("portrait-" + key).value;
  }
  $("portrait-controls").hidden = !$("portrait-preset").value;
  $("quick-skin-field").hidden = Boolean($("portrait-preset").value);
}

function loadPortrait(state, settings) {
  const presets = state.options.portrait_presets;
  const canUse = state.options.retouch && state.options.faces.length;
  const choices = Object.keys(presets).map(name => el("option", { value: name, disabled: !canUse }, name));
  $("portrait-preset").replaceChildren(el("option", { value: "" }, "Quick smoothing"), ...choices,
    el("option", { value: "custom", hidden: true }, "Custom portrait"));
  $("portrait-preset").value = settings ? Object.keys(presets).find(name =>
    portraitFields.every(key => (presets[name][key] ?? 0) === (settings[key] ?? 0))) || "custom" : "";
  const faces = state.options.faces;
  const faceSelect = $("portrait-face");
  faceSelect.replaceChildren(el("option", { value: "all" }, "All detected faces"),
    ...faces.map((box, index) => el("option", { value: index },
      "Face " + (index + 1) + " · " + Math.round((box[0] + box[2] / 2) * 100) + "% from left")));
  state.savedPortraitFace = settings?.face_box || null;
  if (state.savedPortraitFace) {
    const index = faces.findIndex(box => sameFace(box, state.savedPortraitFace));
    if (index === -1) faceSelect.append(el("option", { value: "saved" }, "Previously selected face"));
    faceSelect.value = index === -1 ? "saved" : String(index);
  }
  setSkinMask(state, false);
  setPortraitControls(settings);
}

function setSkinMask(state, showing) {
  state.showSkinMask = showing;
  $("portrait-mask").setAttribute("aria-pressed", String(showing));
  $("portrait-mask").textContent = showing ? "Hide skin mask" : "Show skin mask";
}

function selectedFace() {
  return editState.options.faces[Number($("develop-face").value)];
}

function sameFace(first, second) {
  return first.every((value, index) => Math.abs(value - second[index]) < 0.001);
}

function showFaceControls() {
  const box = selectedFace();
  const effect = editState.effects.find(item => sameFace(item.box, box));
  for (const key of ["light", "eyes"]) {
    const control = $("develop-face-" + key);
    control.value = effect?.[key] || 0;
    $("develop-face-" + key + "-value").textContent = control.value;
  }
}

function loadEditControls(state, recipe) {
  loadPortrait(state, recipe?.portrait_settings);
  for (const key of editKeys) $("develop-" + key).value = recipe?.[key] ?? 0;
  $("develop-crop").value = recipe?.crop ?? "original";
  $("develop-face-crop").checked = recipe?.face_crop ?? false;
  $("develop-background-mode").value = recipe?.cutout ? "cutout" : recipe?.background_colour ? "colour"
    : recipe?.background_asset ? "image" : "original";
  $("develop-colour").value = recipe?.background_colour || "#ece5dc";
  $("develop-colour-field").hidden = !recipe?.background_colour;
  $("develop-background-images").hidden = !recipe?.background_asset;
  $("develop-background-asset").replaceChildren(el("option", { value: "" }, "Choose an image"),
    ...state.backgrounds.map(item => el("option", { value: item.id }, item.name)));
  $("develop-background-asset").value = recipe?.background_asset || "";
  $("develop-background").disabled = !state.options.retouch || $("develop-background-mode").value !== "original";
  $("develop-faces").hidden = !state.options.faces.length;
  $("develop-face").replaceChildren(...state.options.faces.map((box, index) => el("option", { value: index },
    "Face " + (index + 1) + " · " + Math.round((box[0] + box[2] / 2) * 100) + "% from left")));
  if (state.options.faces.length) showFaceControls();
}

async function editedImage(state, fullSize, signal) {
  const response = await fetch("/api/develop/" + state.id + "?full_size=" + fullSize + "&skin_mask=" +
    Boolean(!fullSize && state.showSkinMask && !state.before), {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Cull-Token": token },
    body: JSON.stringify(editValues()),
    signal,
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(typeof error.detail === "string" ? error.detail : "Could not render this photo.");
  }
  const blob = await response.blob();
  return { url: URL.createObjectURL(blob), extension: blob.type === "image/png" ? "png" : "jpg" };
}

function showEditPreview(state) {
  editPreview.src = state.before || !state.url ? img(state.id, "preview") : state.url;
  $("develop-before").setAttribute("aria-pressed", String(state.before));
  $("develop-before").textContent = state.before ? "Show edits" : "Show original";
  $("develop-spot").setAttribute("aria-pressed", String(Boolean(state.heal)));
  $("develop-spot-help").hidden = !state.heal;
  $("develop-unspot").disabled = !state.spots.length;
  editPreview.classList.toggle("heal-mode", Boolean(state.heal));
  const markers = $("develop-markers");
  markers.replaceChildren();
  if (state.mode !== "retouch" || !state.before) return;
  if (state.inspectFace && state.options.faces.length) {
    const [x, y, w, h] = selectedFace().map(value => value * 100 + "%");
    markers.append(el("span", { class: "develop-face-marker", style: `left:${x};top:${y};width:${w};height:${h}` }));
  }
  for (const candidate of state.candidates || []) {
    const [x, y] = candidate.point;
    markers.append(el("button", { type: "button", "aria-label": "Heal suggested spot " + candidate.number,
      style: `left:${x * 100}%;top:${y * 100}%`, onclick: () => healCandidate(state, candidate) }, candidate.number));
  }
}

function healCandidate(state, candidate) {
  if (state.spots.length >= 20) {
    editStatus.textContent = "This photo supports up to 20 spots.";
    return;
  }
  state.spots.push(candidate.point);
  state.candidates = state.candidates.filter(item => item !== candidate);
  state.before = false;
  showEditPreview(state);
  $("develop-spot-results").textContent = state.candidates.length
    ? "Show original to review the remaining suggestions." : "All suggested spots reviewed.";
  queueEditPreview();
}

function queueEditPreview() {
  const state = editState;
  editValues();
  clearTimeout(editTimer);
  state.request?.abort();
  const request = new AbortController();
  state.request = request;
  editStatus.textContent = "Updating preview…";
  editTimer = setTimeout(async () => {
    try {
      const { url } = await editedImage(state, false, request.signal);
      if (editState !== state || request.signal.aborted) {
        URL.revokeObjectURL(url);
        return;
      }
      if (state.url) URL.revokeObjectURL(state.url);
      state.url = url;
      showEditPreview(state);
      editStatus.textContent = "";
    } catch (error) {
      if (editState === state && !request.signal.aborted) editStatus.textContent = error.message;
    }
  }, 240);
}

async function openPhotoEditor(mode) {
  const photo = currentPhoto();
  if (!photo || editDialog.open || $("develop-btn").disabled || $("retouch-btn").disabled) return;
  const event = S.summary.folder;
  $("develop-btn").disabled = $("retouch-btn").disabled = true;
  try {
    const [options, backgrounds] = await Promise.all([api("/api/develop/" + photo.id), api("/api/edit-backgrounds")]);
    if (S.view !== "loupe" || S.summary?.folder !== event || currentPhoto()?.id !== photo.id) return;
    const title = developModes[mode].title;
    editState = { id: photo.id, options, mode, backgrounds, spots: options.saved?.spots || [], effects: options.saved?.face_effects || [] };
    $("develop-title").textContent = title;
    $("develop-edit-controls").hidden = mode !== "edit";
    $("develop-retouch-controls").hidden = mode !== "retouch";
    $("develop-recipe").textContent = "Save " + title + " settings";
    $("develop-reset").textContent = "Clear " + title + " settings";
    $("develop-name").textContent = options.name;
    loadEditControls(editState, initialEdit(editState));
    $("develop-reset").hidden = !savedModes(options.saved).includes(mode);
    $("develop-skin").disabled = !options.retouch;
    $("develop-background-mode").disabled = !options.retouch;
    $("develop-suggest-spots").disabled = !options.retouch || !options.faces.length;
    $("develop-spot-results").replaceChildren();
    $("develop-background-file").value = "";
    $("develop-brush").value = ".012";
    $("develop-look-name").value = "";
    $("develop-look").replaceChildren(el("option", { value: "" }, "Choose a look"));
    $("develop-model").hidden = options.retouch;
    $("develop-save").disabled = false;
    editValues();
    showEditPreview(editState);
    editStatus.textContent = "";
    editDialog.showModal();
    if (mode === "edit") {
      const state = editState;
      api("/api/edit-styles").then(styles => {
        if (editState === state) addLooks($("develop-look"), styles, "Choose a look");
      }).catch(error => { if (editState === state) editStatus.textContent = error.message; });
    }
    if (options.saved || options.defaults) queueEditPreview();
  } catch (error) {
    toast(error.message);
  } finally {
    $("develop-btn").disabled = $("retouch-btn").disabled = false;
  }
}
$("develop-btn").onclick = () => openPhotoEditor("edit");
$("retouch-btn").onclick = () => openPhotoEditor("retouch");

$("portrait-preset").onchange = () => {
  const name = $("portrait-preset").value;
  if (name !== "custom") setPortraitControls(editState.options.portrait_presets[name]);
  if (!name) setSkinMask(editState, false);
  editState.heal = editState.before = false;
  queueEditPreview();
};
$("portrait-face").onchange = () => {
  editState.heal = editState.before = false;
  queueEditPreview();
};
$("portrait-mask").onclick = () => {
  const state = editState;
  state.heal = state.before = false;
  setSkinMask(state, !state.showSkinMask);
  queueEditPreview();
};

for (const key of editKeys) $("develop-" + key).oninput = queueEditPreview;
$("develop-crop").onchange = queueEditPreview;
$("develop-face-crop").onchange = queueEditPreview;
$("develop-colour").oninput = queueEditPreview;
$("develop-background-mode").onchange = () => {
  const mode = $("develop-background-mode").value;
  $("develop-colour-field").hidden = mode !== "colour";
  $("develop-background-images").hidden = mode !== "image";
  $("develop-background").disabled = mode !== "original";
  queueEditPreview();
};
$("develop-background-asset").onchange = queueEditPreview;
$("develop-background-file").onchange = async () => {
  const state = editState;
  const file = $("develop-background-file").files[0];
  if (!file) return;
  try {
    const response = await fetch("/api/edit-backgrounds?name=" + encodeURIComponent(file.name.slice(0, 100)),
      { method: "POST", headers: { "X-Cull-Token": token }, body: file });
    const saved = await response.json();
    if (!response.ok) throw new Error(saved.detail || "The background could not be saved.");
    const backgrounds = await api("/api/edit-backgrounds");
    if (editState !== state) return;
    state.backgrounds = backgrounds;
    $("develop-background-asset").replaceChildren(...backgrounds.map(item => el("option", { value: item.id }, item.name)));
    $("develop-background-asset").value = saved.id;
    queueEditPreview();
  } catch (error) { if (state === editState) editStatus.textContent = error.message; }
  finally { if (state === editState) $("develop-background-file").value = ""; }
};
$("develop-face").onchange = () => {
  showFaceControls();
  editState.inspectFace = editState.before = true;
  showEditPreview(editState);
};
for (const key of ["light", "eyes"]) $("develop-face-" + key).oninput = () => {
  const state = editState;
  const box = selectedFace();
  const effect = { box, light: Number($("develop-face-light").value), eyes: Number($("develop-face-eyes").value) };
  state.effects = state.effects.filter(item => !sameFace(item.box, box));
  if (effect.light || effect.eyes) state.effects.push(effect);
  state.before = state.inspectFace = false;
  showFaceControls();
  queueEditPreview();
};
$("develop-look").onchange = async () => {
  const state = editState;
  const name = $("develop-look").value;
  if (!name) return;
  try {
    const values = await api(`/api/develop/${state.id}/look`, { method: "POST", body: { name } });
    if (editState !== state || $("develop-look").value !== name) return;
    for (const key of Object.keys(values)) $("develop-" + key).value = values[key];
    queueEditPreview();
  } catch (error) { if (editState === state) editStatus.textContent = error.message; }
};

async function changeStyle(method, name = "") {
  const state = editState;
  try {
    const styles = await api(`/api/develop/${state.id}/style`, {
      method, ...(method === "POST" ? { body: { ...editValues(), name } } : {}),
    });
    if (state !== editState) return;
    addLooks($("develop-look"), styles, "Choose a look");
    editStatus.textContent = name ? `Saved ${name} for this event.` : `${styles.examples} examples in this event’s learned style.`;
  } catch (error) { if (state === editState) editStatus.textContent = error.message; }
}
$("develop-look-save").onclick = () => {
  const name = $("develop-look-name").value.trim();
  if (name) void changeStyle("POST", name);
  else $("develop-look-name").focus();
};
$("develop-learn").onclick = () => changeStyle("POST");
$("develop-unlearn").onclick = () => changeStyle("DELETE");

$("develop-suggest-spots").onclick = async () => {
  const state = editState;
  const button = $("develop-suggest-spots");
  button.disabled = true;
  try {
    const { spots } = await api(`/api/develop/${state.id}/spots`);
    if (state !== editState) return;
    state.candidates = spots.map((point, index) => ({ point, number: index + 1 }));
    state.before = Boolean(spots.length);
    state.heal = false;
    state.inspectFace = false;
    showEditPreview(state);
    $("develop-spot-results").textContent = spots.length ? "Choose a numbered marker to heal that spot." : "No confident spots found.";
  } catch (error) { if (state === editState) editStatus.textContent = error.message; }
  finally { if (state === editState) button.disabled = false; }
};
$("develop-spot").onclick = () => {
  if (editState.showSkinMask) {
    setSkinMask(editState, false);
    queueEditPreview();
  }
  editState.heal = !editState.heal;
  editState.before = editState.heal;
  showEditPreview(editState);
};
editPreview.onclick = (event) => {
  if (!editState?.heal || editState.spots.length >= 20) return;
  const box = editPreview.getBoundingClientRect();
  const point = [(event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height]
    .map((value) => Math.max(0, Math.min(1, value)));
  editState.spots.push([...point, Number($("develop-brush").value)]);
  $("develop-unspot").disabled = false;
  queueEditPreview();
};
$("develop-unspot").onclick = () => {
  editState.spots.pop();
  $("develop-unspot").disabled = !editState.spots.length;
  queueEditPreview();
};
$("develop-auto").onclick = () => {
  $("develop-exposure").value = editState.options.exposure;
  $("develop-warmth").value = editState.options.warmth;
  queueEditPreview();
};
$("develop-before").onclick = () => {
  if (editState.showSkinMask) {
    setSkinMask(editState, false);
    queueEditPreview();
  }
  editState.heal = false;
  editState.before = !editState.before;
  showEditPreview(editState);
};
$("develop-recipe").onclick = async () => {
  const state = editState;
  try {
    const recipe = { ...editValues(), edit_modes: [...new Set([...savedModes(state.options.saved), state.mode])] };
    await api(`/api/develop/${state.id}/recipe`, { method: "PUT", body: recipe });
    if (editState !== state) return;
    state.options.saved = recipe;
    $("develop-reset").hidden = false;
    editStatus.textContent = "Settings saved for finished photo exports.";
  } catch (error) {
    if (editState === state) editStatus.textContent = error.message;
  }
};
$("develop-reset").onclick = async () => {
  const state = editState;
  try {
    const recipe = { ...(state.options.saved || {}) };
    for (const key of developModes[state.mode].fields) delete recipe[key];
    recipe.edit_modes = savedModes(state.options.saved).filter(mode => mode !== state.mode);
    await api(`/api/develop/${state.id}/recipe`, recipe.edit_modes.length ? { method: "PUT", body: recipe } : { method: "DELETE" });
    if (editState !== state) return;
    state.spots = recipe.spots || [];
    state.effects = recipe.face_effects || [];
    state.options.saved = recipe;
    loadEditControls(state, initialEdit(state));
    $("develop-reset").hidden = true;
    queueEditPreview();
  } catch (error) {
    if (editState === state) editStatus.textContent = error.message;
  }
};
$("develop-save").onclick = async () => {
  const state = editState;
  const button = $("develop-save");
  button.disabled = true;
  try {
    const { url, extension } = await editedImage(state, true);
    if (editState === state) {
      const link = document.createElement("a");
      link.href = url;
      link.download = state.options.name.replace(/\.[^.]+$/, "") + "-edited." + extension;
      link.click();
      toast("Edited copy ready");
    }
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    if (editState === state) editStatus.textContent = error.message;
  } finally {
    if (editState === state) button.disabled = false;
  }
};
editDialog.addEventListener("close", () => {
  clearTimeout(editTimer);
  editState.request?.abort();
  editPreview.removeAttribute("src");
  if (editState.url) URL.revokeObjectURL(editState.url);
  editState = null;
});
