/* INTERPRETING. Plain rules, the same ones as kafemanteia/strategy.py, plus the Greek text.
   It gets the names and places of the figures. It never gets the photo. */

const opposite = { positive: "negative", negative: "positive" };
const hoursApart = (a, b) => a == null || b == null ? 0 : Math.min((a - b + 12) % 12, (b - a + 12) % 12);
const lead = r => r.meanings[0].tone;

/** Sourced meanings that fit the place and the visible features. Same order as choose_meanings() in Python. */
function chooseMeanings(shape, data, most = 3) {
  const rank = m => [m.zones || m.attribute ? 0 : 1, m.kind === "advice" ? 1 : 0, data.sources[m.source].rank];
  const fitting = data.symbols[shape.symbol].meanings
    .filter(m => (!m.zones || m.zones.includes(shape.zone)) && (!m.attribute || shape.attributes.includes(m.attribute)))
    .map((m, i) => ({ m, k: [...rank(m), i] })).sort((a, b) => a.k.reduce((d, v, i) => d || v - b.k[i], 0)).map(e => e.m);
  if (!fitting.length) return [];
  const picked = fitting.slice(0, 1), first = picked[0], line = m => data.sources[m.source].lineage;
  picked.push(...fitting.slice(1).filter(m => m.tone === opposite[first.tone]).slice(0, 1));
  for (const m of [...fitting.filter(m => line(m) !== line(first)), ...fitting]) if (picked.length < most && !picked.includes(m)) picked.push(m);
  return picked;
}

/** shapes: [{id, symbol, zone, clock, size, confidence, attributes}] */
function interpret(shapes, data) {
  const usable = [], outcome = {}, { weights, limits, rules } = data;
  for (const s of shapes) {
    if (!s.symbol || s.symbol === "unclear") { outcome[s.id] = "unclear"; continue; }
    const meanings = chooseMeanings(s, data);
    if (!meanings.length) { outcome[s.id] = "no meaning"; continue; }
    usable.push({ s, meanings, score: Math.round(s.confidence * weights.size[s.size] * weights.zone[s.zone] * 1000) / 1000 });
  }
  usable.sort((a, b) => b.score - a.score);
  const chosen = [], taken = new Set();
  for (const u of usable) {
    if (chosen.length === limits.max_symbols) outcome[u.s.id] = "weaker";
    else if (taken.has(u.s.symbol)) outcome[u.s.id] = "same again";
    else { outcome[u.s.id] = "chosen"; taken.add(u.s.symbol); chosen.push(u); }
  }
  const symbols = chosen.map(({ s, meanings, score }) => {
    const tones = meanings.map(m => m.tone), rule = rules[s.zone] || {};
    return { ...s, name: data.symbols[s.symbol].name, meanings, score, timing: rule.timing || null, split: tones.includes("positive") && tones.includes("negative") };
  });
  const combinations = [], used = new Map(symbols.map(r => [r.id, r]));
  for (const c of data.combinations) {
    const [first, second] = c.symbols;
    if (c.effect === "softens_negative") { for (const r of symbols) if (r.symbol === first && symbols.some(x => lead(x) === "negative")) combinations.push({ ids: [r.id], text: c.text, tone: c.tone, source: c.source, softens: true }); continue; }
    if (c.effect !== "meaning") continue;
    for (const a of shapes) for (const b of shapes)
      if (a.id !== b.id && a.symbol === first && b.symbol === second && a.zone === b.zone && hoursApart(a.clock, b.clock) <= limits.neighbour_hours && (used.has(a.id) || used.has(b.id)))
        combinations.push({ ids: [a.id, b.id], text: c.text, tone: c.tone, source: c.source });
  }
  const good = symbols.filter(r => lead(r) === "positive"), bad = symbols.filter(r => lead(r) === "negative");
  const sum = list => list.reduce((t, r) => t + r.score, 0), g = sum(good), b = combinations.some(c => c.softens) ? 0 : sum(bad);
  return {
    symbols, combinations, outcome, tension: good.length && bad.length ? [good[0], bad[0]] : null, quiet: symbols.length < limits.min_symbols,
    mood: !g && !b ? "calm" : g >= 2 * b ? "bright" : b >= 2 * g ? "cautious" : "mixed",
  };
}

/* --- the words --- */

const SIDES_EL = c => [5, 6, 7].includes(c) ? "από τη μεριά του χερουλιού" : [8, 9, 10].includes(c) ? "αριστερά" : [2, 3, 4].includes(c) ? "δεξιά" : "απέναντι από το χερούλι";
const ZONES_EL = { rim: "ψηλά, κοντά στο χείλος", walls: "στη μέση του τοιχώματος", bottom: "κάτω στον πάτο", handle: "δίπλα στο χερούλι" };
const placeText = (zone, clock) => zone === "bottom" || zone === "handle" ? ZONES_EL[zone] : `${ZONES_EL[zone]}, ${SIDES_EL(clock)}`;
const small = t => t.charAt(0).toLocaleLowerCase("el") + t.slice(1), big = t => t.charAt(0).toLocaleUpperCase("el") + t.slice(1);
const SEEN = ["σχηματίζεται κάτι σαν", "ξεχωρίζει κάτι σαν", "φαίνεται κάτι σαν", "έχει καθίσει κάτι σαν", "μου κάνει για κάτι σαν"];
const WHEN = { past: "εκεί που κάθονται τα περασμένα,", present: "εκεί που διαβάζουμε τα τωρινά,", near_future: "εκεί που διαβάζουμε τα επόμενα," };
const MOOD = { bright: "ανοιχτόκαρδο φλιτζάνι σου έτυχε.", mixed: "γλυκόπικρο φλιτζάνι, σαν τον μέτριο.", cautious: "φλιτζάνι που θέλει λίγη προσοχή, όχι στενοχώρια.", calm: "ήσυχο φλιτζάνι, δεν φωνάζει." };
const NOTE = "Για διασκέδαση. Η καφεμαντεία είναι λαϊκή παράδοση, δεν προβλέπει το μέλλον.";
const SILENT = "Το φλιτζάνι σου σήμερα είναι πολύ ήσυχο, παιδί μου. Δεν ξεχώρισα κανένα σχήμα που να ξέρω τι λέει, και δεν θα σου βγάλω λόγια από το μυαλό μου. Δες στο «Τι είδα» μερικά σημάδια που κάτι μου θυμίζουν, και πες μου εσύ τι βλέπεις.";

/** Our line for this symbol, most specific first: by place, by feature, in general. Without one, the source speaks for itself. */
function voice(r, data) {
  const keys = [`${r.symbol}@${r.zone}`, ...r.attributes.map(a => `${r.symbol}#${a}`), r.symbol], key = keys.find(k => data.voice[k]);
  if (key) return { say: data.voice[key][0], advice: data.voice[key][1] };
  const [first, ...rest] = r.meanings, other = rest.find(m => m.tone === opposite[first.tone]), end = t => t.replace(/[.\s]+$/, "");
  return {
    say: `Οι παλιοί λένε: «${end(first.text)}».` + (other ? ` Λένε όμως και το ανάποδο: «${end(other.text)}».` : "") + (first.tone === "negative" ? " Πάρ' το σαν συμβουλή να προσέχεις, όχι σαν κακό μαντάτο." : ""),
    advice: first.tone === "negative" ? `Για εκείνο το σχήμα, ${ZONES_EL[r.zone]}: μη βιαστείς, πρώτα κοίτα καλά και μετά αποφάσισε.` : `Εκείνο το σχήμα, ${ZONES_EL[r.zone]}, κράτα το στο μυαλό σου και δώσε του χώρο.`,
  };
}

/** The reading, as sentences that each carry the ids of the figures behind them. */
function write(strategy, data) {
  const { symbols, combinations, tension, mood, quiet } = strategy, out = [];
  if (!symbols.length) return [{ section: "mood", text: SILENT, ids: [] }];
  const add = (section, text, ids) => out.push({ section, text, ids });
  const two = symbols.slice(0, 2), names = two.map((r, i) => i ? small(r.name) : big(r.name)).join(" και ");
  add("mood", `Για να δούμε, παιδί μου… ${names}: ${MOOD[mood]}`, two.map(r => r.id));
  if (quiet) add("mood", symbols.length === 1 ? "Ένα σχήμα μόνο ξεχώρισα, οπότε θα τα πούμε λίγα και καλά." : "Δύο σχήματα μόνο ξεχώρισα, οπότε θα τα πούμε λίγα και καλά.", symbols.map(r => r.id));
  const order = { past: 0, present: 1, null: 2, near_future: 3 }, told = new Set();
  [...symbols].sort((a, b) => order[a.timing] - order[b.timing]).forEach((r, i) => {
    const section = r.timing === "near_future" ? "near_future" : "past_present", when = r.timing && !told.has(r.timing) ? ` ${WHEN[r.timing]}` : "";
    told.add(r.timing);
    add(section, `${big(placeText(r.zone, r.clock))},${when} ${SEEN[i % SEEN.length]} ${small(r.name)}. ${voice(r, data).say}`, [r.id]);
  });
  for (const c of combinations) add("past_present", c.softens ? "Κι έχεις κι έναν άγγελο εδώ μέσα, που μαλακώνει ό,τι βαρύ είδαμε." : `Κι αυτά τα δύο που κάθονται κοντά, οι παλιοί τα διάβαζαν μαζί: «${c.text.replace(/[.\s]+$/, "")}».`, c.ids);
  if (tension) add("past_present", `${big(tension[0].name)} από τη μια, ${small(tension[1].name)} από την άλλη: τραβάνε αντίθετα, κι εσύ θα διαλέξεις ποιο θ' ακούσεις πρώτο.`, tension.map(r => r.id));
  if (!told.has("near_future")) add("near_future", "Ψηλά στο χείλος δεν ξεχώρισα κάτι καθαρό, οπότε τα επόμενα τα αφήνουμε ανοιχτά.", []);
  const about = tension ? tension[1] : symbols[0];
  add("advice", `Άκου και μια συμβουλή από μένα. ${voice(about, data).advice}`, [about.id]);
  add("wish", symbols.some(r => lead(r) === "negative") ? "Άντε, ό,τι καλό είδαμε να μείνει, κι ό,τι βαρύ να φύγει στον νεροχύτη μαζί με το κατακάθι!" : "Άντε, παιδί μου, ελαφρύς ο δρόμος σου και βαρύς ο καφές σου!", symbols.map(r => r.id));
  const at = ["mood", "past_present", "near_future", "advice", "wish"];
  return out.map((s, i) => [s, i]).sort((a, b) => at.indexOf(a[0].section) - at.indexOf(b[0].section) || a[1] - b[1]).map(e => e[0]);
}

const Tell = { interpret, write, chooseMeanings, placeText, NOTE, SILENT };
if (typeof module !== "undefined") module.exports = Tell;
