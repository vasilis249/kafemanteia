/* SEEING. Runs in the browser, no key, nothing is sent anywhere.
   Finds the cup, separates grounds from china, and says which figures the grounds resemble.
   It knows the names of figures only. Meanings live in tell.js and data.json, and never come in here. */

const R = 300, PAD = 10, SIZE = 2 * R + 2 * PAD, LOOK = 48, EDGE = 0.94; // beyond EDGE lies the lip, often with a painted line

/* --- small image tools on Float32Array --- */

function boxBlur(src, w, h, radius) {
  const across = new Float32Array(w * h), out = new Float32Array(w * h), n = 2 * radius + 1;
  for (let y = 0; y < h; y++) {
    let sum = 0, row = y * w;
    for (let i = -radius; i <= radius; i++) sum += src[row + Math.min(w - 1, Math.max(0, i))];
    for (let x = 0; x < w; x++) { across[row + x] = sum / n; sum += src[row + Math.min(w - 1, x + radius + 1)] - src[row + Math.max(0, x - radius)]; }
  }
  for (let x = 0; x < w; x++) {
    let sum = 0;
    for (let i = -radius; i <= radius; i++) sum += across[Math.min(h - 1, Math.max(0, i)) * w + x];
    for (let y = 0; y < h; y++) { out[y * w + x] = sum / n; sum += across[Math.min(h - 1, y + radius + 1) * w + x] - across[Math.max(0, y - radius) * w + x]; }
  }
  return out;
}

/** Gaussian blur. Exact kernel when small, three box blurs when large. */
function blur(src, w, h, sigma) {
  if (sigma < 0.3) return src;
  if (sigma > 6) { const r = Math.max(1, Math.round((Math.sqrt(4 * sigma * sigma + 1) - 1) / 2)); return boxBlur(boxBlur(boxBlur(src, w, h, r), w, h, r), w, h, r); }
  const r = Math.ceil(3 * sigma), k = Array.from({ length: 2 * r + 1 }, (_, i) => Math.exp(-((i - r) ** 2) / (2 * sigma * sigma))), total = k.reduce((a, b) => a + b);
  const pass = (a, dx, dy) => {
    const out = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let v = 0;
      for (let i = -r; i <= r; i++) v += k[i + r] * a[Math.min(h - 1, Math.max(0, y + i * dy)) * w + Math.min(w - 1, Math.max(0, x + i * dx))];
      out[y * w + x] = v / total;
    }
    return out;
  };
  return pass(pass(src, 1, 0), 0, 1);
}

/* --- 1. the cup --- */

/** The warm dark brown of coffee on china. */
const brown = (red, green, blue) => red > green * 1.12 && green > blue * 1.05 && green > red * 0.38 && red + green + blue < 450;

/** The rim as a circle {x, y, r}, in pixels of the picture given. rgba: Uint8ClampedArray, best about 240 px wide. */
function findCup(rgba, w, h) {
  let grey = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) grey[i] = 0.3 * rgba[4 * i] + 0.5 * rgba[4 * i + 1] + 0.2 * rgba[4 * i + 2];
  grey = blur(grey, w, h, 1.4);
  const short = Math.min(w, h), rMin = Math.round(short * 0.2), rMax = Math.round(short * 0.62), edges = [];
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const gx = grey[y * w + x + 1] - grey[y * w + x - 1], gy = grey[(y + 1) * w + x] - grey[(y - 1) * w + x], m = Math.hypot(gx, gy);
    if (m > 5) edges.push([x, y, gx / m, gy / m, m]);
  }
  const strong = edges.map(e => e[4]).sort((a, b) => b - a)[Math.min(edges.length - 1, Math.floor(w * h * 0.16))] || 0;
  const kept = edges.filter(e => e[4] >= strong), votes = new Float32Array(w * h);
  // The china is brighter than what lies around it, so the centre is where the edge brightens.
  for (const [x, y, gx, gy] of kept) for (let r = rMin; r <= rMax; r++) {
    const cx = Math.round(x + gx * r), cy = Math.round(y + gy * r);
    if (cx >= 0 && cy >= 0 && cx < w && cy < h) votes[cy * w + cx] += 1 / r;
  }
  const smooth = blur(votes, w, h, Math.max(2, short / 50)), order = [...smooth.keys()].sort((a, b) => smooth[b] - smooth[a]).slice(0, 400), centres = [];
  for (const i of order) { const x = i % w, y = (i / w) | 0; if (centres.every(c => Math.hypot(c[0] - x, c[1] - y) > short / 30)) centres.push([x, y]); if (centres.length === 8) break; }
  let best = null;
  const tries = [];
  for (const [cx, cy] of centres) for (let dx = -4; dx <= 4; dx += 2) for (let dy = -4; dy <= 4; dy += 2) {
    const x0 = cx + dx, y0 = cy + dy, around = new Map();
    for (const [x, y, gx, gy] of kept) {
      const ex = x0 - x, ey = y0 - y, d = Math.hypot(ex, ey);
      if (d < rMin || d > rMax || (ex * gx + ey * gy) / d < 0.85) continue;
      const band = Math.round(d / 3), part = Math.floor((Math.atan2(ey, ex) / Math.PI + 1) * 36) % 72;
      if (!around.has(band)) around.set(band, new Set());
      around.get(band).add(part);
    }
    for (const [band, parts] of around) {
      const wide = new Set([...parts, ...(around.get(band + 1) || [])]);
      tries.push({ x: x0, y: y0, r: (band + 0.5) * 3, seen: wide.size / 72 });
    }
  }
  const most = Math.max(0, ...tries.map(t => t.seen));
  // Of the circles seen almost as completely as the best one, the largest is the rim; the inner ones are grounds.
  for (const t of tries) if (t.seen >= most * 0.82 && (!best || t.r * (0.6 + t.seen) > best.r * (0.6 + best.seen))) best = t;
  // On a saucer the largest circle is the saucer. Then the ring between it and the cup holds almost no coffee.
  const coffee = (c, from, to) => {
    let n = 0, found = 0;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const d = Math.hypot(x - c.x, y - c.y); if (d < from || d > to) continue;
      const i = 4 * (y * w + x); n++;
      if (brown(rgba[i], rgba[i + 1], rgba[i + 2])) found++;
    }
    return n ? found / n : 0;
  };
  const inner = [];
  if (best) for (let dx = -8; dx <= 8; dx += 2) for (let dy = -8; dy <= 8; dy += 2) {
    const c = { x: best.x + dx, y: best.y + dy }, around = new Map();
    for (const [x, y, gx, gy] of edges) { // here the edge may go either way: a cup on a white saucer is darker than what surrounds it
      const ex = c.x - x, ey = c.y - y, d = Math.hypot(ex, ey);
      if (d < best.r * 0.4 || d > best.r * 0.75 || Math.abs(ex * gx + ey * gy) / d < 0.85) continue;
      const band = Math.round(d / 2); if (!around.has(band)) around.set(band, new Set());
      around.get(band).add(Math.floor((Math.atan2(ey, ex) / Math.PI + 1) * 36) % 72);
    }
    for (const [band, parts] of around) if (parts.size > 54) inner.push({ ...c, r: band * 2 + 1, seen: parts.size / 72 });
  }
  const cup = inner.sort((a, b) => b.seen - a.seen).slice(0, 40).filter(c => coffee(c, c.r * 1.06, best.r * 0.95) < 0.04 && coffee(c, 0, c.r * 0.95) > 0.15).sort((a, b) => b.seen - a.seen || a.r - b.r)[0];
  if (cup) best = cup;
  return best && most > 0.35 ? { x: best.x, y: best.y, r: best.r, sure: best.seen } : { x: w / 2, y: h / 2, r: short * 0.42, sure: 0 };
}

/* --- 2. grounds and china --- */

/** What the picture inside the rim is like. rgba: SIZE x SIZE, cup centred at radius R. */
function quality(rgba) {
  const c = R + PAD, grey = new Float32Array(SIZE * SIZE), lights = [], steps = []; let coffee = 0;
  for (let i = 0; i < grey.length; i++) grey[i] = 0.3 * rgba[4 * i] + 0.59 * rgba[4 * i + 1] + 0.11 * rgba[4 * i + 2];
  const fine = blur(grey, SIZE, SIZE, 1), coarse = blur(grey, SIZE, SIZE, 4); // what lies between them is detail the eye needs; camera noise is finer
  for (let y = 1; y < SIZE - 1; y++) for (let x = 1; x < SIZE - 1; x++) {
    if (Math.hypot(x - c, y - c) > R * 0.9) continue;
    const i = y * SIZE + x; lights.push(grey[i]); steps.push(Math.abs(fine[i] - coarse[i]));
    if (brown(rgba[4 * i], rgba[4 * i + 1], rgba[4 * i + 2])) coffee++;
  }
  const at = (list, q) => Float32Array.from(list).sort()[Math.floor(q * (list.length - 1))];
  return { light: at(lights, 0.9), sharpness: 100 * at(steps, 0.98) / Math.max(1, at(lights, 0.95) - at(lights, 0.05)), coffee: coffee / lights.length };
}

/** Why this photo cannot be read, or null. limits: [scan] in config.toml. */
function problem(rgba, limits) {
  const q = quality(rgba);
  return q.light < limits.min_light ? "dark" : q.coffee < limits.min_coffee ? "nothing" : q.sharpness < limits.min_sharpness ? "blurry" : null;
}

/** rgba: SIZE x SIZE picture with the cup centred at radius R. Returns 1 for grounds, 0 for china, evened out for shadows. */
function groundMap(rgba) {
  const n = SIZE * SIZE, light = new Float32Array(n), inside = new Float32Array(n), c = R + PAD;
  for (let y = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++) {
    const i = y * SIZE + x;
    light[i] = 0.3 * rgba[4 * i] + 0.4 * rgba[4 * i + 1] + 0.6 * rgba[4 * i + 2]; // coffee is dark and has little blue
    inside[i] = Math.hypot(x - c, y - c) / R < EDGE ? 1 : 0;
  }
  const hist = (scale) => { const b = new Float64Array(400); let t = 0; for (let i = 0; i < n; i++) if (inside[i]) { b[Math.min(399, Math.max(0, Math.floor(light[i] * scale)))]++; t++; } return [b, t]; };
  const [all, total] = hist(1), at = q => { let s = 0; for (let i = 0; i < 400; i++) { s += all[i]; if (s >= q * total) return i; } return 399; };
  const hi = at(0.98), lo = Math.min(at(0.02), hi - 40); // on an almost clean cup, the shades of the china are not grounds
  for (let i = 0; i < n; i++) light[i] = Math.min(1, Math.max(0, (light[i] - lo) / (hi - lo)));
  const [b] = hist(255);
  let sum = 0, low = 0, count = 0, best = -1, cut = 0.5;
  for (let i = 0; i < 256; i++) sum += i * b[i];
  for (let i = 0; i < 256; i++) { // Otsu: the level that best splits dark from light
    count += b[i]; low += i * b[i];
    if (!count || count === total) continue;
    const gap = low / count - (sum - low) / (total - count), v = count * (total - count) * gap * gap;
    if (v > best) { best = v; cut = i / 255; }
  }
  const weighted = blur(light.map((v, i) => v * inside[i]), SIZE, SIZE, R * 0.13), weight = blur(inside, SIZE, SIZE, R * 0.13), out = new Float32Array(n);
  for (let i = 0; i < n; i++) if (inside[i]) out[i] = 1 / (1 + Math.exp((light[i] - (0.5 * cut + 0.5 * weighted[i] / Math.max(weight[i], 1e-3) - 0.015)) * 22));
  return out;
}

/** One spot as a small square picture, softened the way squinting does. flip: look at the white gaps instead.
    Returns false when no figure can be there: a dark figure needs china around it, a white one needs grounds. */
function look(soft, x, y, side, angle, flip, out, at) {
  const step = side / LOOK, a = angle * Math.PI / 180, c = Math.cos(a) * step, s = Math.sin(a) * step;
  let mean = 0, sq = 0, within = 0, grounds = 0;
  for (let v = 0; v < LOOK; v++) for (let u = 0; u < LOOK; u++) {
    const px = x + c * (u - 24) - s * (v - 24), py = y + s * (u - 24) + c * (v - 24), x0 = Math.floor(px), y0 = Math.floor(py), fx = px - x0, fy = py - y0;
    const g = (xx, yy) => xx < 0 || yy < 0 || xx >= SIZE || yy >= SIZE ? 0 : soft[yy * SIZE + xx];
    let p = (1 - fy) * ((1 - fx) * g(x0, y0) + fx * g(x0 + 1, y0)) + fy * ((1 - fx) * g(x0, y0 + 1) + fx * g(x0 + 1, y0 + 1));
    if (Math.hypot(px - R - PAD, py - R - PAD) < R * EDGE) { within++; grounds += p; if (flip) p = 1 - p; } else p = 0;
    out[at + v * LOOK + u] = p; mean += p; sq += p * p;
  }
  const n = LOOK * LOOK; mean /= n;
  const spread = Math.sqrt(Math.max(0, sq / n - mean * mean));
  for (let i = at; i < at + n; i++) out[i] = (out[i] - mean) / (spread + 0.05);
  const share = grounds / Math.max(within, 1);
  return within > n * 0.8 && spread > 0.08 && (flip ? share > 0.45 : share > 0.04 && share < 0.75);
}

/* --- 3. the network: four small convolution layers and two dense ones --- */

function loadNet(buffer, about) {
  const bytes = new Int8Array(buffer), net = { names: about.names };
  let at = 0;
  for (const { key, shape, scale } of about.layers) {
    const n = shape.reduce((a, b) => a * b), values = new Float32Array(n);
    for (let i = 0; i < n; i++) values[i] = bytes[at + i] * scale;
    net[key] = { shape, values }; at += n;
  }
  return net;
}

/** 3x3 convolution, relu, then the largest of each 2x2. Channels are kept together, so the inner loop runs straight through memory. */
function layer(input, size, inCh, kernel, bias) {
  const outCh = bias.length, half = size >> 1, out = new Float32Array(half * half * outCh), acc = new Float32Array(outCh);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    acc.set(bias);
    for (let ky = 0; ky < 3; ky++) {
      const iy = y + ky - 1; if (iy < 0 || iy >= size) continue;
      for (let kx = 0; kx < 3; kx++) {
        const ix = x + kx - 1; if (ix < 0 || ix >= size) continue;
        const from = (iy * size + ix) * inCh, ker = (ky * 3 + kx) * inCh * outCh;
        for (let i = 0; i < inCh; i++) {
          const v = input[from + i]; if (v === 0) continue;
          const k = ker + i * outCh;
          for (let o = 0; o < outCh; o++) acc[o] += v * kernel[k + o];
        }
      }
    }
    const to = ((y >> 1) * half + (x >> 1)) * outCh;
    for (let o = 0; o < outCh; o++) if (acc[o] > out[to + o]) out[to + o] = acc[o]; // out starts at 0: this is the relu too
  }
  return out;
}

function dense(input, weights, bias) {
  const n = bias.length, out = Float32Array.from(bias);
  for (let i = 0; i < input.length; i++) { const v = input[i]; if (v !== 0) for (let o = 0, k = i * n; o < n; o++, k++) out[o] += v * weights[k]; }
  return out;
}

/** How much one spot resembles each figure. The last number is "nothing". They add up to 1. */
function name(net, picture) {
  let x = picture, size = LOOK, ch = 1;
  for (let i = 0; i < 4; i++) { const b = net["b" + i].values; x = layer(x, size, ch, net["c" + i].values, b); size >>= 1; ch = b.length; }
  x = dense(x, net.d0.values, net.e0.values).map(v => v > 0 ? v : 0);
  x = dense(x, net.d1.values, net.e1.values);
  const top = Math.max(...x), e = x.map(v => Math.exp(v - top)), sum = e.reduce((a, b) => a + b);
  return e.map(v => v / sum);
}

/* --- 4. going over the whole cup --- */

const SIDES = [84, 118, 165, 232]; // from a small mark to a figure that fills a third of the cup

function* spots() {
  const c = R + PAD;
  for (const side of SIDES) {
    const step = side * 0.32, reach = R * EDGE - side * 0.36;
    for (let y = c - reach; y <= c + reach; y += step) for (let x = c - reach; x <= c + reach; x += step) {
      const d = Math.hypot(x - c, y - c); if (d > reach) continue;
      const outward = Math.atan2(x - c, c - y) * 180 / Math.PI; // the angle at which "up" points to the rim
      yield { x, y, side, angle: 0 };
      if (d > R * 0.35 && Math.abs(outward) > 25) yield { x, y, side, angle: outward };
    }
  }
}

function softened(map) { return Object.fromEntries(SIDES.map(s => [s, blur(map, SIZE, SIZE, 0.55 * s / LOOK)])); }

/** Looks at some of the spots (share `part` of `parts`, so that several workers can split them). */
function scan(net, map, part = 0, parts = 1, tick = () => {}) {
  const soft = softened(map), all = [...spots()], found = [], picture = new Float32Array(LOOK * LOOK), none = net.names.length;
  all.forEach((spot, i) => {
    if (i % parts !== part) return;
    for (const flip of [false, true]) {
      if (!look(soft[spot.side], spot.x, spot.y, spot.side, spot.angle, flip, picture, 0)) continue;
      const p = name(net, picture);
      let k = 0; for (let j = 1; j < none; j++) if (p[j] > p[k]) k = j;
      if (p[k] > 0.03) found.push({ ...spot, flip, first: p[k] });
    }
    if (i % 40 < parts) tick(i / all.length);
  });
  return found;
}

const NUDGES = [[0, 0, 1], [0.07, 0, 1], [-0.07, 0, 1], [0, 0.07, 1], [0, -0.07, 1], [0, 0, 1.12], [0, 0, 0.9]];

/** A real likeness survives a small nudge, an accident does not: average over a few of them. */
function lookTwice(net, soft, spot) {
  const nearest = soft[SIDES.reduce((a, b) => Math.abs(Math.log(b / spot.side)) < Math.abs(Math.log(a / spot.side)) ? b : a)], picture = new Float32Array(LOOK * LOOK), sum = new Float32Array(net.names.length + 1);
  for (const [dx, dy, zoom] of NUDGES) {
    look(nearest, spot.x + dx * spot.side, spot.y + dy * spot.side, spot.side * zoom, spot.angle, spot.flip, picture, 0);
    name(net, picture).forEach((v, i) => { sum[i] += v / NUDGES.length; });
  }
  const order = [...net.names.keys()].sort((a, b) => sum[b] - sum[a]).slice(0, 3);
  return { ...spot, likeness: sum[order[0]], candidates: order.map(i => ({ symbol: net.names[i], likeness: sum[i] })) };
}

/** Marks that stand out whatever they resemble: gaps among dense grounds and grounds on open china, thick and large first. */
function standouts(map) {
  const n = SIZE * SIZE, c = R + PAD, inside = i => Math.hypot(i % SIZE - c, ((i / SIZE) | 0) - c) < R * EDGE, dark = map.map(v => v > 0.5 ? 1 : 0), near = boxBlur(dark, SIZE, SIZE, 19), wide = boxBlur(dark, SIZE, SIZE, 60), found = [];
  const disc = r => { const o = []; for (let y = -r; y <= r; y++) for (let x = -r; x <= r; x++) if (x * x + y * y <= r * r + 1) o.push(y * SIZE + x); return o; };
  const every = (m, o) => m.map((v, i) => v && o.every(k => m[i + k]) ? 1 : 0), any = (m, o) => { const out = new Uint8Array(n); m.forEach((v, i) => { if (v) for (const k of o) out[i + k] = 1; }); return out; };
  for (const flip of [true, false]) {
    let mask = new Uint8Array(n);
    for (let i = 0; i < n; i++) mask[i] = inside(i) && (flip ? !dark[i] && near[i] > 0.35 && wide[i] > 0.35 : dark[i] && (near[i] < 0.35 || wide[i] < 0.22)) ? 1 : 0;
    mask = flip ? any(every(mask, disc(2)), disc(4)) : every(any(mask, disc(3)), disc(3));
    const deep = new Uint8Array(n); // how many times a pixel survives peeling: the thickness
    for (let m = mask, d = 1; d < 40 && m.some(v => v); d++) { m.forEach((v, i) => { if (v) deep[i] = d; }); m = every(m, disc(1)); }
    const seen = new Uint8Array(n);
    for (let i = 0; i < n; i++) if (mask[i] && !seen[i]) {
      const todo = [i]; seen[i] = 1; let area = 0, thick = 0, x0 = SIZE, x1 = 0, y0 = SIZE, y1 = 0;
      while (todo.length) {
        const j = todo.pop(), x = j % SIZE, y = (j / SIZE) | 0; area++; thick = Math.max(thick, deep[j]);
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        for (const k of [-1, 1, -SIZE, SIZE]) if (mask[j + k] && !seen[j + k]) { seen[j + k] = 1; todo.push(j + k); }
      }
      const length = Math.max(x1 - x0, y1 - y0);
      if (area > 80 && length < R * 0.9) found.push({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, side: Math.min(250, Math.max(70, length * 1.3)), flip, stands: Math.sqrt(area) * thick });
    }
  }
  return found.sort((a, b) => b.stands - a.stands).slice(0, 20);
}

/** Up to `most` marks worth asking about, away from the figures already named, each with the three names it is nearest to. */
function wonder(net, map, named, most) {
  const soft = softened(map), c = R + PAD, out = [];
  for (const s of standouts(map)) {
    if (out.length === most) break;
    if ([...named, ...out].some(k => Math.hypot(k.x - s.x, k.y - s.y) < 0.55 * Math.max(k.side, s.side))) continue;
    const outward = Math.hypot(s.x - c, s.y - c) > R * 0.35 ? Math.atan2(s.x - c, c - s.y) * 180 / Math.PI : 0;
    out.push([...new Set([0, outward])].map(angle => lookTwice(net, soft, { ...s, angle })).sort((a, b) => b.likeness - a.likeness)[0]);
  }
  return out;
}

/** The best few that do not lie on top of each other. */
function choose(net, map, found, limit, most) {
  const soft = softened(map), close = (a, b, share = 0.55) => Math.hypot(a.x - b.x, a.y - b.y) < share * Math.max(a.side, b.side), firm = [], kept = [], first = s => s.candidates[0].symbol;
  for (const s of [...found].sort((a, b) => b.first - a.first)) {
    if (firm.filter(k => close(k, s)).length >= 3) continue;
    firm.push(lookTwice(net, soft, s)); if (firm.length === 40) break;
  }
  for (const s of firm.sort((a, b) => b.likeness - a.likeness)) if (s.likeness >= limit && kept.length < most && !kept.some(k => close(k, s, first(k) === first(s) ? 1 : 0.55)) && kept.filter(k => first(k) === first(s)).length < 2) kept.push(s); // the same name twice side by side is one figure
  return kept;
}

/* --- 5. where it sits --- */

/** handle: direction of the handle in degrees, 0 = up in the photo, clockwise. Clock positions put the handle at 6. */
function place(spot, handle) {
  const c = R + PAD, d = Math.hypot(spot.x - c, spot.y - c) / R, turn = (Math.atan2(spot.x - c, c - spot.y) * 180 / Math.PI - handle + 180 + 720) % 360;
  const clock = Math.round(turn / 30) % 12 || 12;
  if (d < 0.35) return { zone: "bottom", clock: null };
  return { zone: clock >= 5 && clock <= 7 ? "handle" : d > 0.78 ? "rim" : "walls", clock };
}

/** Which way a pointed figure points, as somebody holding the cup sees it. */
function features(symbol, angle) {
  const a = ((angle % 360) + 360) % 360, way = a < 45 || a > 315 ? "points_up" : a > 135 && a < 225 ? "points_down" : "points_sideways";
  if (symbol === "arrow") return [way];
  if (symbol === "triangle") return way === "points_sideways" ? [] : [way];
  return symbol === "line" ? ["straight"] : symbol === "cross" ? ["upright"] : [];
}

const size = side => side < 100 ? "small" : side < 150 ? "medium" : "large";

const See = { R, PAD, SIZE, EDGE, SIDES, LOOK, blur, findCup, quality, problem, groundMap, softened, look, loadNet, name, scan, lookTwice, standouts, wonder, choose, place, features, size };
if (typeof module !== "undefined") module.exports = See;
if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
  let net;
  self.onmessage = ({ data: m }) => {
    if (m.net) { net = loadNet(m.net, m.about); return; }
    if (m.job === "scan") self.postMessage({ found: scan(net, m.map, m.part, m.parts, done => self.postMessage({ done })) });
    if (m.job === "choose") { const chosen = choose(net, m.map, m.found, m.limit, m.most); self.postMessage({ chosen, asked: wonder(net, m.map, chosen, Math.max(0, m.ask - chosen.length)) }); }
    if (m.job === "point") { const soft = softened(m.map); self.postMessage({ looks: m.spots.map(s => lookTwice(net, soft, s)) }); }
  };
}
