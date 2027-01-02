/* INTERPRETING. Plain rules, the same ones as kafemanteia/strategy.py, plus the text in Greek and English.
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
    return { ...s, name: data.symbols[s.symbol].name, name_en: data.symbols[s.symbol].name_en, meanings, score, timing: rule.timing || null, split: tones.includes("positive") && tones.includes("negative") };
  });
  const combinations = [], used = new Map(symbols.map(r => [r.id, r]));
  for (const c of data.combinations) {
    const [first, second] = c.symbols;
    if (c.effect === "softens_negative") { for (const r of symbols) if (r.symbol === first && symbols.some(x => lead(x) === "negative")) combinations.push({ ids: [r.id], text: c.text, en: c.en, tone: c.tone, source: c.source, softens: true }); continue; }
    if (c.effect !== "meaning") continue;
    for (const a of shapes) for (const b of shapes)
      if (a.id !== b.id && a.symbol === first && b.symbol === second && a.zone === b.zone && hoursApart(a.clock, b.clock) <= limits.neighbour_hours && (used.has(a.id) || used.has(b.id)))
        combinations.push({ ids: [a.id, b.id], text: c.text, en: c.en, tone: c.tone, source: c.source });
  }
  const good = symbols.filter(r => lead(r) === "positive"), bad = symbols.filter(r => lead(r) === "negative");
  const sum = list => list.reduce((t, r) => t + r.score, 0), g = sum(good), b = combinations.some(c => c.softens) ? 0 : sum(bad);
  return {
    symbols, combinations, outcome, tension: good.length && bad.length ? [good[0], bad[0]] : null, quiet: symbols.length < limits.min_symbols,
    mood: !g && !b ? "calm" : g >= 2 * b ? "bright" : b >= 2 * g ? "cautious" : "mixed",
  };
}

/* --- the words --- */

const upper = (t, l) => t.charAt(0).toLocaleUpperCase(l) + t.slice(1), lower = (t, l) => t.charAt(0).toLocaleLowerCase(l) + t.slice(1), end = t => t.replace(/[.\s]+$/, "");
const SIDE = c => [5, 6, 7].includes(c) ? "near" : [8, 9, 10].includes(c) ? "left" : [2, 3, 4].includes(c) ? "right" : "far";
const MANY = new Set("insect cherries grapes wings clouds hills rocks drops line dot number letter music_notes scissors fire".split(" ")); // English names that take no "a"
const thing = r => r.symbol === "sea" ? "the sea" : MANY.has(r.symbol) ? lower(r.name_en, "en") : (/^([aeiou]|hour)/i.test(r.name_en) ? "an " : "a ") + lower(r.name_en, "en");

const WORDS = {
  el: {
    side: { near: "από τη μεριά του χερουλιού", left: "αριστερά", right: "δεξιά", far: "απέναντι από το χερούλι" },
    zone: { rim: "ψηλά, κοντά στο χείλος", walls: "στη μέση του τοιχώματος", bottom: "κάτω στον πάτο", handle: "δίπλα στο χερούλι" },
    seen: ["σχηματίζεται κάτι σαν", "ξεχωρίζει κάτι σαν", "φαίνεται κάτι σαν", "έχει καθίσει κάτι σαν", "μου κάνει για κάτι σαν"],
    when: { past: "εκεί που κάθονται τα περασμένα,", present: "εκεί που διαβάζουμε τα τωρινά,", near_future: "εκεί που διαβάζουμε τα επόμενα," },
    mood: { bright: "ανοιχτόκαρδο φλιτζάνι σου έτυχε.", mixed: "γλυκόπικρο φλιτζάνι, σαν τον μέτριο.", cautious: "φλιτζάνι που θέλει λίγη προσοχή, όχι στενοχώρια.", calm: "ήσυχο φλιτζάνι, δεν φωνάζει." },
    note: "Για διασκέδαση. Η καφεμαντεία είναι λαϊκή παράδοση, δεν προβλέπει το μέλλον.",
    silent: "Το φλιτζάνι σου σήμερα είναι πολύ ήσυχο, παιδί μου. Δεν ξεχώρισα κανένα σχήμα που να ξέρω τι λέει, και δεν θα σου βγάλω λόγια από το μυαλό μου. Δες στο «Τι είδα» μερικά σημάδια που κάτι μου θυμίζουν, και πες μου εσύ τι βλέπεις.",
    name: r => r.name, like: r => lower(r.name, "el"), and: " και ", says: m => m.text, voice: "voice",
    quote: (a, b) => `Οι παλιοί λένε: «${a}».` + (b ? ` Λένε όμως και το ανάποδο: «${b}».` : ""),
    gently: " Πάρ' το σαν συμβουλή να προσέχεις, όχι σαν κακό μαντάτο.",
    slow: where => `Για εκείνο το σχήμα, ${where}: μη βιαστείς, πρώτα κοίτα καλά και μετά αποφάσισε.`,
    keep: where => `Εκείνο το σχήμα, ${where}, κράτα το στο μυαλό σου και δώσε του χώρο.`,
    open: (names, mood) => `Για να δούμε, παιδί μου… ${names}: ${mood}`,
    few: n => `${n === 1 ? "Ένα σχήμα μόνο" : "Δύο σχήματα μόνο"} ξεχώρισα, οπότε θα τα πούμε λίγα και καλά.`,
    angel: "Κι έχεις κι έναν άγγελο εδώ μέσα, που μαλακώνει ό,τι βαρύ είδαμε.",
    together: q => `Κι αυτά τα δύο που κάθονται κοντά, οι παλιοί τα διάβαζαν μαζί: «${q}».`,
    pull: (a, b) => `${upper(a.name, "el")} από τη μια, ${lower(b.name, "el")} από την άλλη: τραβάνε αντίθετα, κι εσύ θα διαλέξεις ποιο θ' ακούσεις πρώτο.`,
    clear: "Ψηλά στο χείλος δεν ξεχώρισα κάτι καθαρό, οπότε τα επόμενα τα αφήνουμε ανοιχτά.",
    advice: a => `Άκου και μια συμβουλή από μένα. ${a}`,
    wishHeavy: "Άντε, ό,τι καλό είδαμε να μείνει, κι ό,τι βαρύ να φύγει στον νεροχύτη μαζί με το κατακάθι!",
    wish: "Άντε, παιδί μου, ελαφρύς ο δρόμος σου και βαρύς ο καφές σου!",
  },
  en: {
    side: { near: "on the handle side", left: "on the left", right: "on the right", far: "opposite the handle" },
    zone: { rim: "up high, near the rim", walls: "halfway up the side", bottom: "down at the bottom", handle: "right by the handle" },
    seen: ["there is something like", "I can make out something like", "I see something like", "there sits something like", "it looks to me like"],
    when: { past: "where the past settles,", present: "where we read the present,", near_future: "where we read what comes next," },
    mood: { bright: "you have drawn a light-hearted cup.", mixed: "a bittersweet cup, like a medium-sweet coffee.", cautious: "a cup that asks for a little care, not worry.", calm: "a quiet cup, it doesn't shout." },
    note: "For entertainment. Coffee reading is a folk tradition, it does not predict the future.",
    silent: "Your cup is very quiet today, my dear. I couldn't make out any shape I know how to read, and I won't make up words for you. Look under \"What I saw\" for a few marks that remind me of something, and tell me what you see.",
    name: r => r.name_en, like: thing, and: " and ", says: m => m.en, voice: "voice_en",
    quote: (a, b) => `The old readers say: “${a}.”` + (b ? ` But they also say the opposite: “${b}.”` : ""),
    gently: " Take it as advice to be careful, not as bad news.",
    slow: where => `About that shape ${where}: don't rush, look well first and decide after.`,
    keep: where => `That shape ${where}, keep it in mind and give it room.`,
    open: (names, mood) => `Let's see, my dear… ${names}: ${mood}`,
    few: n => `I could make out only ${n === 1 ? "one shape" : "two shapes"}, so we'll keep it short and sweet.`,
    angel: "And you have an angel in here too, who softens whatever heavy we saw.",
    together: q => `And these two that sit close, the old readers read them together: “${q}.”`,
    pull: (a, b) => `${upper(a.name_en, "en")} on one side, ${lower(b.name_en, "en")} on the other: they pull in opposite directions, and you will choose which one to listen to first.`,
    clear: "Up by the rim I couldn't make out anything clear, so what comes next we leave open.",
    advice: a => `And here is a word of advice from me. ${a}`,
    wishHeavy: "There now, may the good we saw stay, and the heavy go down the sink with the grounds!",
    wish: "There now, my dear, may your road be light and your coffee strong!",
  },
};
const placeText = (zone, clock, lang = "el") => WORDS[lang].zone[zone] + (zone === "bottom" || zone === "handle" ? "" : `, ${WORDS[lang].side[SIDE(clock)]}`);

/** Our line for this symbol, most specific first: by place, by feature, in general. Without one, the source speaks for itself. */
function voice(r, data, lang) {
  const w = WORDS[lang], lines = data[w.voice], key = [`${r.symbol}@${r.zone}`, ...r.attributes.map(a => `${r.symbol}#${a}`), r.symbol].find(k => lines[k]);
  if (key) return { say: lines[key][0], advice: lines[key][1] };
  const [first, ...rest] = r.meanings, other = rest.find(m => m.tone === opposite[first.tone]), heavy = first.tone === "negative";
  return { say: w.quote(end(w.says(first)), other && end(w.says(other))) + (heavy ? w.gently : ""), advice: heavy ? w.slow(w.zone[r.zone]) : w.keep(w.zone[r.zone]) };
}

/** The reading, as sentences that each carry the ids of the figures behind them. */
function write(strategy, data, lang = "el") {
  const { symbols, combinations, tension, mood, quiet } = strategy, w = WORDS[lang], out = [];
  if (!symbols.length) return [{ section: "mood", text: w.silent, ids: [] }];
  const add = (section, text, ids) => out.push({ section, text, ids });
  const two = symbols.slice(0, 2), names = two.map((r, i) => (i ? lower : upper)(w.name(r), lang)).join(w.and);
  add("mood", w.open(names, w.mood[mood]), two.map(r => r.id));
  if (quiet) add("mood", w.few(symbols.length), symbols.map(r => r.id));
  const order = { past: 0, present: 1, null: 2, near_future: 3 }, told = new Set();
  [...symbols].sort((a, b) => order[a.timing] - order[b.timing]).forEach((r, i) => {
    const section = r.timing === "near_future" ? "near_future" : "past_present", when = r.timing && !told.has(r.timing) ? ` ${w.when[r.timing]}` : "";
    told.add(r.timing);
    add(section, `${upper(placeText(r.zone, r.clock, lang), lang)},${when} ${w.seen[i % w.seen.length]} ${w.like(r)}. ${voice(r, data, lang).say}`, [r.id]);
  });
  for (const c of combinations) add("past_present", c.softens ? w.angel : w.together(end(w.says(c))), c.ids);
  if (tension) add("past_present", w.pull(...tension), tension.map(r => r.id));
  if (!told.has("near_future")) add("near_future", w.clear, []);
  const about = tension ? tension[1] : symbols[0];
  add("advice", w.advice(voice(about, data, lang).advice), [about.id]);
  add("wish", symbols.some(r => lead(r) === "negative") ? w.wishHeavy : w.wish, symbols.map(r => r.id));
  const at = ["mood", "past_present", "near_future", "advice", "wish"];
  return out.map((s, i) => [s, i]).sort((a, b) => at.indexOf(a[0].section) - at.indexOf(b[0].section) || a[1] - b[1]).map(e => e[0]);
}

const Tell = { interpret, write, chooseMeanings, placeText, note: lang => WORDS[lang].note };
if (typeof module !== "undefined") module.exports = Tell;
