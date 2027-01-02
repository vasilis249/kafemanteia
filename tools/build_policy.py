"""Writes app/iphone.html from the texts of the iPhone app: the privacy policy, terms and support address that App Store Connect
asks links for. Run it after any change in ios/Kafemanteia/Resources/content.json or el.json."""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXTS = ROOT / "ios/Kafemanteia/Resources"
STYLE = """body{margin:0;background:#fff;color:#1f120c;font:17px/1.55 system-ui,sans-serif}main{max-width:720px;margin:0 auto;padding:24px 20px 60px}
h1,h2,h3{font-family:ui-serif,Georgia,serif;line-height:1.2}h1{margin-top:56px;padding-top:20px;border-top:2px solid #b9d6d7}h3{margin:28px 0 8px}a{color:#15438f}.draft{background:#e3f1f1;border-radius:12px;padding:14px}nav{display:flex;gap:16px;flex-wrap:wrap}"""


def page():
    content, greek = json.loads((TEXTS / "content.json").read_text()), json.loads((TEXTS / "el.json").read_text())
    owner = content["owner"]
    out = []
    for lang in ("en", "el"):
        t = lambda s: escape(s if lang == "en" else greek[s])  # noqa: E731
        name = "Coffee Fortune Reading" if lang == "en" else greek["Coffee Fortune Reading"]
        out.append(f'<div lang="{lang}"><h2>{escape(name)}: iPhone</h2><nav>' + "".join(f'<a href="#{k}-{lang}">{t(v)}</a>' for k, v in (("privacy", "Privacy Policy"), ("terms", "Terms of Use"), ("support", "User support"))) + "</nav>")
        for key in ("privacy", "terms"):
            out.append(f'<h1 id="{key}-{lang}">{t(content[key]["title"])}</h1><p>{t("Last updated: {date}").replace("{date}", content["terms_date"])}</p>')
            if not all(owner.values()):
                out.append(f'<p class="draft">{t("Draft. The owner’s details are not filled in yet, so this page is not complete.")}</p>')
            for kind, *rest in content[key]["blocks"]:
                if kind == "owner":
                    out += [f"<p>{t(label)}: <b>{escape(owner[k]) or t('[not filled in yet]')}</b></p>" for label, k in (("Name", "name"), ("Address", "address"), ("Country", "country"), ("Email", "email"))]
                elif kind == "a":
                    out.append(f'<p><a href="{escape(rest[1])}" rel="noopener noreferrer">{t(rest[0])}</a></p>')
                else:
                    open_, close = {"h": ("<h3>", "</h3>"), "b": ("<p><b>", "</b></p>"), "li": ("<p>• ", "</p>"), "p": ("<p>", "</p>")}[kind]
                    out.append(open_ + t(rest[0]) + close)
        mail = f'<a href="mailto:{escape(owner["email"])}">{escape(owner["email"])}</a>' if owner["email"] else t("The support address is not filled in yet.")
        out.append(f'<h1 id="support-{lang}">{t("User support")}</h1><p>{t("Email us about a purchase, a photo that won’t open, or a reading that went wrong.")}</p><p>{mail}</p></div>')
    body = "\n".join(out)
    return f"""<!DOCTYPE html>
<!-- Made by tools/build_policy.py from the texts of the iPhone app. Do not edit by hand. -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><meta name="referrer" content="no-referrer">
<title>Coffee Fortune Reading for iPhone: privacy, terms, support</title><style>{STYLE}</style></head><body><main>
{body}
</main></body></html>
"""


if __name__ == "__main__":
    (ROOT / "app/iphone.html").write_text(page())
