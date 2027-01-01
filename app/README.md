# Coffee Fortune Reading app

The customer-facing web page: history, photo guide, photo upload, pricing, support and disclaimer. For entertainment
only.

It is separate from the Python app in this repository and does not use it yet. There is no build step.

- **Languages**: Greek and English. The page asks the first time it opens, remembers the answer in the browser, and has a
  button to switch. The English text in `index.html` is the key; `el.js` holds the Greek for each line.
- **Readings** run only in the claude.ai copy of the page. Elsewhere, including GitHub Pages, it shows a sample reading and a link to
  the key-free page in `../scan/`, which works everywhere.
- **Payments** are in test mode. No money is taken.
- **Support email** (`SUPPORT_EMAIL` in `index.html`) is a placeholder.
- `example-cup.jpg` is computer-rendered, not a photo.
