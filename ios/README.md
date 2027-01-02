# The iPhone app

Open `ios/Kafemanteia.xcodeproj` in Xcode 26 or later. It runs on iPhones with iOS 17 or later. For entertainment only.

## Try it
1. In Xcode, pick an iPhone simulator at the top and press the play button.
2. Purchases in the simulator use `Products.storekit`, a pretend shop. No money is taken. If it says that the App Store is not answering,
   pick a simulator with iOS 26.2: on iOS 26.5 the pretend shop gave no products in our tests.
3. The simulator has no camera. Use "Choose a photo" or "Use the example cup".
4. For your own iPhone: click the project, then Signing & Capabilities, and choose your team.

GitHub also builds the app on a Mac and goes through it after every change (`.github/workflows/ios.yml`). The pictures of each screen are under
Actions, in the file `iphone-app`.

## Where things are
- `Scanner/See.swift` SEEING. The same steps as `scan/see.js`; change both together. A test compares them.
- `Scanner/Tell.swift` INTERPRETING. Runs `scan/tell.js` itself, with `scan/data.json`, so the rules exist once.
- `Model/Wallet.swift` Apple's in-app purchase. `Model/Ledger.swift` counts readings. `Model/Keychain.swift` remembers them when the app is deleted.
- `Resources/content.json` the long texts, the terms, the privacy policy and **the owner's details**. `Resources/el.json` the Greek for every English text.
  After a change there, run `python tools/build_policy.py`.

## Before the App Store
1. Join the Apple Developer Program. To sell, accept the Paid Apps agreement and give bank and tax details in App Store Connect.
2. Fill in `owner` in `Resources/content.json`, and run `python tools/build_policy.py`. Have a lawyer read both texts.
3. Choose the bundle identifier (now `com.kafemanteia.reading`) before the first upload. It cannot change later.
4. In App Store Connect create two in-app purchases with exactly these names:
   - `com.kafemanteia.reading.single`, consumable, one reading
   - `com.kafemanteia.reading.lifetime`, non-consumable, lifetime readings
5. Keep Apple's standard licence agreement there. Our terms say that it applies too.
6. Links that App Store Connect asks for, once the branch is merged: `app/iphone.html#privacy-en` and `app/iphone.html#support-en` on the web page.
7. App Privacy: the app collects no data.
8. In the European Union a seller must give an address, a phone number and an email, which Apple shows on the product page.
9. Test purchases on a real iPhone with a Sandbox account, and the camera with real cups.
10. Product > Archive, then Distribute App.

Apple does not accept new fortune-telling apps unless they are clearly different or better than what exists (guideline 4.3(b)). Say in the review
notes what is different here: the Greek tradition, every meaning with its source, the scanner that works on the phone, and corrections by the person.

## Known limits
- One free reading per phone. Erasing the whole phone gives a new one; only a server could prevent that.
- Single readings stay with the phone, or move with an encrypted backup. Apple does not restore consumables. Lifetime is restored.
- Apple lists refunded single readings only on iOS 18 and later. On iOS 17 such a reading is not taken back.
- The scanner often gets a name wrong. See `docs/scan.md`.
