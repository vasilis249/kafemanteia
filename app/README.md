# Coffee Fortune Reading app

The customer page: history, photo guide, scanner, pricing, support, privacy policy and terms. For entertainment only.
There is no build step and no server of ours. It needs the `scan/` folder next to it.

- **Scanner.** It runs the code in `../scan/` in the browser, so it needs no API key. The photo never leaves the device; the
  Content-Security-Policy in `index.html` blocks it. How well it sees: [docs/scan.md](../docs/scan.md).
- **Languages.** Greek and English. The page asks the first time it opens, remembers the answer, and has a button to switch. The
  English in `index.html` and `app.js` is the key; `el.js` holds the Greek.
- **Balance.** A reading is used only when the scanner names at least one shape. Dark, blurred or coffee-free photos are turned away.
- **Payments** are in test mode. No money is taken, and nothing is connected to the App Store.
- **Refunds.** The buyer ticks a separate box to ask for access at once and give up the 14-day right to cancel, and can save a
  confirmation with the exact words.
- `fonts/` holds the fonts, so that no visitor is sent to Google. `example-cup.jpg` is computer-rendered, not a photo.

## Before going live

1. Fill in `OWNER` at the top of `app.js`: legal name, address, country, email. Until then both legal pages say "Draft".
2. Have a lawyer read the privacy policy and the terms. They were not written by one.
3. If the terms change, change the date in `index.html`, `el.js` and `TERMS` in `app.js`. The app then asks for consent again.
4. If anything is ever sent off the device, the privacy policy is no longer true. Change it first.
