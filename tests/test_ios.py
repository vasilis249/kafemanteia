"""The iPhone app in ios/, as far as it can be checked without a Mac. GitHub builds and tries the rest (.github/workflows/ios.yml)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IOS = ROOT / "ios/Kafemanteia"
SWIFT = {p.name: p.read_text() for p in IOS.rglob("*.swift")}
CODE = "\n".join(SWIFT.values())
GREEK = json.loads((IOS / "Resources/el.json").read_text())
CONTENT = json.loads((IOS / "Resources/content.json").read_text())


def texts():
    for key in ("history", "faq", "prepare", "photo", "places", "shapes"):
        yield from (t for pair in CONTENT[key] for t in pair)
    for key in ("privacy", "terms"):
        yield CONTENT[key]["title"]
        yield from (b[1] for b in CONTENT[key]["blocks"] if len(b) > 1)


def test_every_text_has_greek():
    wanted = set(re.findall(r'\bL\("((?:[^"\\]|\\.)+)"', CODE)) | set(texts())
    assert len(wanted) > 200 and not wanted - set(GREEK)
    assert all(re.search("[Α-Ωα-ωά-ώ]", v) for k, v in GREEK.items() if k not in ("Quick, Draw!", "CC BY 4.0", "Email"))
    for k, v in GREEK.items():
        assert sorted(re.findall(r"\{\w+\}", k)) == sorted(re.findall(r"\{\w+\}", v)), k


def test_the_photo_cannot_leave_the_phone():
    assert not re.search(r"URLSession|URLRequest|NWConnection|WKWebView|CFSocket|UIImageWriteToSavedPhotosAlbum", CODE)
    assert "JavaScriptCore" in SWIFT["Tell.swift"] and "UIKit" not in SWIFT["Tell.swift"]  # the rules never get the photo
    assert "if !keepPictures { e.picture = nil }" in SWIFT["Shelf.swift"]  # no picture is written unless asked for


def test_seeing_knows_no_meanings():
    assert "meaning" not in SWIFT["See.swift"].split("import Foundation", 1)[1].lower()


def test_how_readings_are_made_is_told_once():
    everything = CODE + json.dumps(CONTENT) + json.dumps(GREEK)
    assert not re.search("claude|anthropic", everything, re.I)
    assert [k for k in texts() if re.search(r"\bAI\b", k)] == [b[1] for b in CONTENT["privacy"]["blocks"] if "AI that runs on the phone" in b[-1]]


def test_nothing_is_bought_before_the_confirm_screen():
    view = SWIFT["PurchaseView.swift"]
    assert view.count('L("Cancel")') == 1 and view.count("wallet.buy(") == 1 and view.count("await pay()") == 1
    confirm = view[view.index("case .check:\n"):]
    assert confirm.index('L("Cancel")') < confirm.index("await pay()") < confirm.index("case .paying")
    assert 'L("No refunds.")' in view and "rights that the law does not let you give up" in view and "refunds that Apple gives" in view


def test_products_match_the_test_shop():
    shop = json.loads((ROOT / "ios/Products.storekit").read_text())["products"]
    assert {p["productID"] for p in shop} == set(re.findall(r'= "(com\.[\w.]+)"', SWIFT["Ledger.swift"]))
    assert {p["displayPrice"] for p in shop} == {"5.00", "99.99"}
    scheme = (ROOT / "ios/Kafemanteia.xcodeproj/xcshareddata/xcschemes/Kafemanteia.xcscheme").read_text()
    assert 'identifier="../../Products.storekit"' in scheme  # counted from project.xcworkspace inside the project


def test_the_web_copy_of_the_policy_is_up_to_date():
    sys.path.insert(0, str(ROOT / "tools"))
    from build_policy import page
    assert (ROOT / "app/iphone.html").read_text() == page()


def test_the_expected_answers_come_from_the_web_scanner():
    want = json.loads((ROOT / "ios/KafemanteiaTests/expected.json").read_text())
    names = json.loads((ROOT / "scan/net.json").read_text())["names"]
    assert len(want["chosen"]) >= 3 and all(n in names for s in want["chosen"] + want["asked"] for n in s["names"])
