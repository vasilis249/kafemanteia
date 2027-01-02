# Coffee Fortune Reading app

The customer page: history, photo guide, scanner, pricing, support, privacy policy and terms. For entertainment only.
There is no build step and no server of ours. It needs the `scan/` folder next to it.

- **Scanner.** It runs the code in `../scan/` in the browser, so it needs no API key. The photo never leaves the device; the
  Content-Security-Policy in `index.html` blocks it. How well it sees: [docs/scan.md](../docs/scan.md).
- **Languages.** Greek and English. The page asks the first time it opens, remembers the answer, and has a button to switch. The
  English in `index.html` and `app.js` is the key; `el.js` holds the Greek.
- **Balance.** One free reading per device. The browser keeps the mark, also when the person deletes their data. Clearing the
  browser, a private window or another browser gives a new one: a web page cannot prevent that. A reading is used only when the scanner names at least one shape. Dark, blurred or coffee-free photos are turned away.
- **Payments** do not exist yet, and nothing is connected to the App Store. The steps can be looked at, but no reading is added.
  Open the page with `?test` in the address (`app/?test#pricing`) to try purchases that do add readings, kept apart from the rest.
- **Confirm screen.** After the two boxes, a last screen says in large letters that there are no refunds, and asks to confirm or
  cancel. It holds the only Cancel button: the owner decided that a purchase cannot be cancelled afterwards.
- **Refunds.** The buyer ticks a separate box to ask for access at once and give up the 14-day right to cancel, and can save a
  confirmation with the exact words.
- `fonts/` holds the fonts, so that no visitor is sent to Google. `example-cup.jpg` is computer-rendered, not a photo.

## Before going live

1. Fill in `OWNER` at the top of `app.js`: legal name, address, country, email. Until then both legal pages say "Draft".
2. Have a lawyer read the privacy policy and the terms. They were not written by one.
3. When payments are real: replace what `dyes` does in `app.js`, and remove the line that clears test purchases. If anything is
   ever sold outside the App Store, ask the lawyer about the cancel button that EU law asks for after a purchase.
4. If the terms change, change the date in `index.html`, `el.js` and `TERMS` in `app.js`. The app then asks for consent again.
5. If anything is ever sent off the device, the privacy policy is no longer true. Change it first.
