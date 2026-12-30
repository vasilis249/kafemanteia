/* The page: photo in, circle, scan in the background, results that the person can correct. Nothing is sent anywhere. */
(() => {
const $ = id => document.getElementById(id), svg = (tag, a) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in a) e.setAttribute(k, a[k]); return e; };
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const { R, PAD, SIZE } = See, LIMIT = 0.35, MOST = 8, ASK = 5, LONG = 1600; // below LIMIT the page asks instead of naming
const HELP = $("aim-help").textContent, HUES = { chosen: "#c92a1e", other: "#15438f" };
let photo, circle, handle = 180, map, spots = [], data, workers, busy = 0;

const show = id => { for (const s of ["start", "aim", "wait", "result"]) $(s).hidden = s !== id; };
const problem = text => { $("problem").textContent = text || ""; };

async function ready() {
  if (workers) return;
  const [d, about, net] = await Promise.all([fetch("data.json").then(r => r.json()), fetch("net.json").then(r => r.json()), fetch("net.bin").then(r => { if (!r.ok) throw Error(); return r.arrayBuffer(); })]);
  data = d;
  workers = Array.from({ length: Math.min(4, Math.max(1, (navigator.hardwareConcurrency || 2) - 1)) }, () => { const w = new Worker("see.js"); w.postMessage({ net, about }); return w; });
}
const ask = (worker, job, tick) => new Promise((done, fail) => {
  worker.onmessage = ({ data: m }) => "done" in m ? tick?.(m.done) : done(m);
  worker.onerror = e => { e.preventDefault(); fail(Error("worker")); };
  worker.postMessage(job);
});

/* --- the photo and the circle --- */

async function open(blob, at = 180) {
  if (!blob) return;
  problem();
  const url = URL.createObjectURL(blob), img = new Image();
  try { img.src = url; await img.decode(); } catch { URL.revokeObjectURL(url); return problem("Δεν μπόρεσα να ανοίξω αυτή τη φωτογραφία. Δοκίμασε JPG ή PNG."); }
  if (Math.min(img.naturalWidth, img.naturalHeight) < 400) { URL.revokeObjectURL(url); return problem("Η φωτογραφία είναι πολύ μικρή για να ξεχωρίσω σχήματα. Βγάλε μια μεγαλύτερη."); }
  const k = Math.min(1, LONG / Math.max(img.naturalWidth, img.naturalHeight));
  photo = $("pic"); photo.width = Math.round(img.naturalWidth * k); photo.height = Math.round(img.naturalHeight * k);
  photo.getContext("2d").drawImage(img, 0, 0, photo.width, photo.height); URL.revokeObjectURL(url);
  const s = 240 / Math.max(photo.width, photo.height), c = shrink(photo, Math.round(photo.width * s), Math.round(photo.height * s)), found = See.findCup(c.getContext("2d").getImageData(0, 0, c.width, c.height).data, c.width, c.height);
  circle = { x: found.x / s, y: found.y / s, r: found.r / s }; handle = at;
  $("radius").value = circle.r / Math.min(photo.width, photo.height) * 100; $("handle").value = handle;
  $("aim-help").textContent = HELP; $("aim-help").className = "";
  show("aim"); ring(); $("aim").scrollIntoView({ block: "start" });
  ready().catch(() => {}); // start loading while the person checks the circle
}
/** Shrinks in halves, so that fine grounds do not turn into noise. */
function shrink(from, w, h) {
  let c = from;
  while (c.width > 2 * w) c = draw(c, Math.round(c.width / 2), Math.round(c.height / 2));
  return draw(c, w, h);
}
const draw = (from, w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; const g = c.getContext("2d", { willReadFrequently: true }); g.imageSmoothingQuality = "high"; g.drawImage(from, 0, 0, w, h); return c; };

function ring() {
  const o = $("ring"), a = handle * Math.PI / 180, w = photo.width / 100;
  o.setAttribute("viewBox", `0 0 ${photo.width} ${photo.height}`);
  o.replaceChildren(svg("circle", { cx: circle.x, cy: circle.y, r: circle.r, fill: "none", stroke: "#fff", "stroke-width": w }), svg("circle", { cx: circle.x, cy: circle.y, r: circle.r, fill: "none", stroke: "#15438f", "stroke-width": w * .45 }),
    svg("circle", { cx: circle.x + Math.sin(a) * circle.r, cy: circle.y - Math.cos(a) * circle.r, r: w * 2.6, fill: "#c92a1e", stroke: "#fff", "stroke-width": w * .5 }));
}
const move = (dx, dy) => { circle.x = Math.min(photo.width, Math.max(0, circle.x + dx)); circle.y = Math.min(photo.height, Math.max(0, circle.y + dy)); ring(); };
let last = null;
$("fit").addEventListener("pointerdown", e => { last = [e.clientX, e.clientY]; $("fit").setPointerCapture(e.pointerId); });
$("fit").addEventListener("pointermove", e => { if (!last) return; const k = photo.width / $("fit").clientWidth; move((e.clientX - last[0]) * k, (e.clientY - last[1]) * k); last = [e.clientX, e.clientY]; });
for (const t of ["pointerup", "pointercancel"]) $("fit").addEventListener(t, () => { last = null; });
$("ring").addEventListener("keydown", e => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (d) { e.preventDefault(); move(d[0] * photo.width / 100, d[1] * photo.width / 100); } });
$("radius").oninput = e => { circle.r = e.target.value / 100 * Math.min(photo.width, photo.height); ring(); };
$("handle").oninput = e => { handle = +e.target.value; ring(); };

/* --- reading it --- */

$("read").onclick = async () => {
  if (busy) return; busy = 1; show("wait"); $("bar").value = 0;
  try {
    await ready();
    const k = R / circle.r, cup = $("cup"); cup.width = cup.height = SIZE;
    const s = Math.min(1, 2 * k), src = s < 1 ? shrink(photo, Math.round(photo.width * s), Math.round(photo.height * s)) : photo, f = src.width / photo.width, g = cup.getContext("2d", { willReadFrequently: true });
    g.imageSmoothingQuality = "high"; g.setTransform(k / f, 0, 0, k / f, R + PAD - circle.x * k, R + PAD - circle.y * k); g.drawImage(src, 0, 0); g.setTransform(1, 0, 0, 1, 0, 0);
    map = See.groundMap(g.getImageData(0, 0, SIZE, SIZE).data);
    const far = workers.map(() => 0), parts = workers.length;
    const found = (await Promise.all(workers.map((w, part) => ask(w, { job: "scan", map, part, parts }, d => { far[part] = d; $("bar").value = Math.min(...far) * .85; })))).flatMap(m => m.found);
    $("bar").value = .88;
    const { chosen, asked } = await ask(workers[0], { job: "choose", map, found, limit: LIMIT, most: MOST, ask: ASK });
    spots = [...chosen.map(s => settle(s)), ...asked.map(s => settle(s, "unclear"))];
    show("result"); tell(); $("told").focus({ preventScroll: true }); scrollTo(0, 0);
  } catch { workers?.forEach(w => w.terminate()); workers = null; show("aim"); alertAim("Κάτι δεν πήγε καλά και δεν τελείωσα. Δοκίμασε ξανά."); }
  busy = 0;
};
const alertAim = t => { $("aim-help").textContent = t; $("aim-help").className = "err"; };

/** A found spot with its place, and the name the person settles on. */
function settle(s, symbol = s.likeness >= LIMIT ? s.candidates[0].symbol : "unclear") { return { ...s, ...See.place(s, handle), size: See.size(s.side), symbol, byHand: false }; }
const strength = s => s.byHand ? "το είδες εσύ" : s.symbol === "unclear" ? "δεν μπήκε στην ανάγνωση" : s.likeness >= .6 ? "μοιάζει πολύ" : s.likeness >= .45 ? "μοιάζει" : "με λίγη φαντασία";

function tell() {
  spots.forEach((s, i) => { s.id = "s" + (i + 1); });
  const shapes = spots.map(s => ({ id: s.id, symbol: s.symbol, zone: s.zone, clock: s.clock, size: s.size, confidence: s.byHand ? 1 : s.likeness, attributes: See.features(s.symbol, s.angle) }));
  const strategy = Tell.interpret(shapes, data), sentences = Tell.write(strategy, data), box = $("text");
  box.replaceChildren(...["mood", "past_present", "near_future", "advice", "wish"].map(n => sentences.filter(s => s.section === n).map(s => s.text).join(" ")).filter(Boolean).map(t => el("p", t)));
  $("note").textContent = Tell.NOTE;
  pins(strategy); list(strategy);
}

function pins(strategy) {
  $("pins").replaceChildren(...spots.map((s, i) => {
    const hue = strategy.outcome[s.id] === "chosen" ? HUES.chosen : HUES.other, r = s.side * .5, g = svg("g", { class: "pin" }), n = svg("text", { x: s.x + r * .71, y: s.y - r * .71 }); n.textContent = i + 1;
    g.append(svg("circle", { cx: s.x, cy: s.y, r, stroke: "#fff", style: "stroke-width:6" }), svg("circle", { cx: s.x, cy: s.y, r, stroke: hue, ...(s.symbol === "unclear" && { "stroke-dasharray": "7 6" }) }), svg("circle", { cx: s.x + r * .71, cy: s.y - r * .71, r: 14, style: `fill:${hue};stroke:#fff;stroke-width:2` }), n);
    g.addEventListener("click", e => { e.stopPropagation(); $("saw").children[i].querySelector("select").focus(); });
    return g;
  }));
}

const WHY = { chosen: "", weaker: "Δεν μπήκε στην ανάγνωση: κρατάω τα πέντε πιο δυνατά.", "same again": "Το ίδιο σχήμα υπάρχει ήδη στην ανάγνωση.", "no meaning": "Δεν μπήκε στην ανάγνωση: δεν έχουμε γι' αυτό σημασία που να λέμε εδώ.", unclear: "" };
function list(strategy) {
  const byName = Object.entries(data.symbols).sort((a, b) => a[1].name.localeCompare(b[1].name, "el"));
  $("saw").replaceChildren(...spots.map((s, i) => {
    const li = el("li"), pic = document.createElement("canvas"), side = el("div"), pick = document.createElement("select"), option = (id, text) => { const o = el("option", text); o.value = id; o.selected = id === s.symbol; return o; };
    pic.width = pic.height = 128; pic.getContext("2d").drawImage($("cup"), s.x - s.side / 2, s.y - s.side / 2, s.side, s.side, 0, 0, 128, 128);
    const near = el("optgroup"), all = el("optgroup"), first = s.candidates.map(c => c.symbol); near.label = "Μοιάζει με"; all.label = "Όλα τα σύμβολα";
    near.append(...first.map(id => option(id, data.symbols[id].name))); all.append(...byName.filter(([id]) => !first.includes(id)).map(([id, v]) => option(id, v.name)));
    pick.append(option("unclear", "Δεν βλέπω κάτι"), near, all); pick.setAttribute("aria-label", `Σχήμα ${i + 1}`);
    const choose = id => { s.symbol = id; s.byHand = id !== "unclear"; s.asked = true; tell(); $("saw").children[i].querySelector("select").focus(); };
    pick.onchange = () => choose(pick.value);
    if (s.symbol === "unclear" && !s.asked) { // too weak to name: ask
      const maybe = el("div", null, "maybe"); maybe.append(el("b", "Κάτι ξεχωρίζει εδώ. Σου θυμίζει…"), ...first.map(id => { const b = el("button", data.symbols[id].name); b.type = "button"; b.onclick = () => choose(id); return b; }));
      side.append(maybe);
    }
    side.append(pick, el("small", [`${i + 1}. ${Tell.placeText(s.zone, s.clock)}`, strength(s)].filter(Boolean).join(" · "))); if (WHY[strategy.outcome[s.id]]) side.append(el("br"), el("small", WHY[strategy.outcome[s.id]]));
    li.append(pic, side);
    const used = strategy.symbols.find(r => r.id === s.id);
    if (used) {
      const more = el("details"); more.append(el("summary", "Τι λένε οι πηγές"));
      for (const m of used.meanings) { const q = el("blockquote", `«${m.text}» `), a = el("a", data.sources[m.source].title); a.href = data.sources[m.source].url; a.rel = "noopener noreferrer"; a.target = "_blank"; q.append(a); more.append(q); }
      li.append(more);
    }
    return li;
  }));
}

/* the person points at something */
$("map").addEventListener("click", async e => {
  if (busy) return; const b = $("map").getBoundingClientRect(), x = (e.clientX - b.left) / b.width * SIZE, y = (e.clientY - b.top) / b.height * SIZE;
  if (Math.hypot(x - R - PAD, y - R - PAD) > R * .95) return;
  busy = 1;
  try {
    const { looks } = await ask(workers[0], { job: "point", map, spots: See.SIDES.flatMap(side => [false, true].map(flip => ({ x, y, side, angle: 0, flip }))) });
    const best = looks.sort((a, b) => b.likeness - a.likeness)[0]; spots.push(settle(best)); tell(); $("saw").lastElementChild.querySelector("select").focus();
  } catch { $("tap").textContent = "Δεν μπόρεσα να κοιτάξω εκεί. Δοκίμασε ξανά."; }
  busy = 0;
});

$("copy").onclick = async e => { const b = e.target; try { await navigator.clipboard.writeText([...$("text").children].map(p => p.textContent).join("\n\n") + "\n\n" + Tell.NOTE); b.textContent = "Αντιγράφηκε"; } catch { b.textContent = "Δεν επιτράπηκε"; } setTimeout(() => { b.textContent = "Αντιγραφή"; }, 1800); };
for (const b of document.querySelectorAll(".again")) b.onclick = () => { spots = []; show("start"); scrollTo(0, 0); };
for (const id of ["camera", "file"]) $(id).onchange = e => { open(e.target.files[0]); e.target.value = ""; };
$("example").onclick = async () => { try { const r = await fetch("../app/example-cup.jpg"); if (!r.ok) throw Error(); open(await r.blob(), 90); } catch { problem("Το παράδειγμα δεν φορτώθηκε."); } };
})();
