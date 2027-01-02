# The scanner without a key

The code in `scan/` reads a cup inside the browser, for the customer page in `app/`. The iPhone app in `ios/` uses the same
steps: `See.swift` is `see.js` in Swift, and `tell.js` runs as it is. No API key, no server, no upload. For entertainment only.

## How it works

1. **The cup.** It finds the rim as a circle. The person can move it and marks where the handle is.
2. **Is it readable?** Photos that are too dark, blurred or show no coffee are turned away. Limits: `[scan]` in `config.toml`.
   They were set on the rendered example cup, not on real photos.
3. **The grounds.** It separates grounds from china and evens out shadows.
4. **The figures.** It goes over the cup at four sizes, upright and turned towards the rim, looking at dark figures and at
   white gaps. A small network (263,000 numbers, 256 KB) compares each spot with 54 figures or "nothing".
5. **Naming or asking.** A likeness of at least 0.35 gets a name. Otherwise the page shows up to five marks that stand
   out and asks what they look like. It never forces a name.
6. **The meaning.** `tell.js` follows the same rules as `strategy.py`. A test compares the two on 150 random cups.
7. **The text.** Fixed lines from `voice.json` and `voice_en.json`, marked `editorial`: they only reword the sourced meanings. For symbols
   without a line, the page quotes the source. The English of the quotes is our translation (`meanings_en.json`).

The person can change any name, choose from all 191 symbols, or tap a spot the page missed.

## How well it sees

Measured by hiding figures the network had never seen in cups, five per cup. Repeat with `tools/net/whole_test.py`.

| | 100 invented cups | the texture of one real cup, 100 times |
|---|---|---|
| Hidden figures it found | 298 of 465 (64%) | 62% of 459 |
| Hidden figures it named right | 176 of 465 (38%) | 36% of 459 |
| Of the names it gave, right | 176 of 339 (52%) | 55% of 299 |
| Of the names marked "μοιάζει πολύ" (0.6 or more), right | 74% of 149 | 77% of 146 |
| Names given to cups with no figure | 18 in 100 cups | none, but that is one cup |

So about every second name is wrong. The page says so by showing how strong each likeness is.

What this does not tell us:

- **The figures were drawn, not poured.** They are doodles by people, made to look like grounds. Real shapes are vaguer.
- **The example cup.** It was drawn with a bird and a ring. The page names them a boat and a crescent.
- **One real cup.** We have a single real photo. The page named nothing in it and asked about five marks. One cup is
  not a measurement.
- "Right" means the figure we hid. In a real cup two people may see different things in the same spot.

## The network

Trained on doodles from [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset) by Google
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), changed to look like coffee grounds. Heart, arrow, cross,
forked line, path, anchor and question mark are drawn by our own code. The textures and the cups are invented by code
too. No photo was used in training. The credit must stay on the page.

To make it again (about half an hour on four cores), in `tools/net/` with `pip install tensorflow-cpu`:

```
python grounds.py                                      # doodles and textures: data.npz
python train.py 10                                     # net.npz
for i in 1 2 3 4; do python mine.py 10$i 50 net.npz m1_$i.npz & done; wait   # collect its mistakes in whole cups
python tune.py 2 net.npz net_b.npz m1_*.npz            # learn from them
for i in 1 2 3 4; do python mine.py 20$i 55 net_b.npz m2_$i.npz & done; wait
python tune.py 5 net_b.npz net_c.npz m1_*.npz m2_*.npz
for i in 1 2 3 4; do python mine.py 30$i 55 net_c.npz m3_$i.npz & done; wait
BASE=70000 python tune.py 4 net_c.npz net_d.npz m1_*.npz m2_*.npz m3_*.npz
python whole_test.py net_d.npz                         # the table above, first column
python pack.py net_d.npz ../../scan
```

The result will not be identical: `mine.py` works for a fixed time, and we improved it a little between the rounds.

If you change how `see.js` cuts out or chooses spots, change `cups.py` too. They must do the same thing.
