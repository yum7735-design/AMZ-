"""Embed explicitly marked local media, then check a standalone UTF-8 HTML."""
import argparse
import base64
from collections import Counter
from html import escape
from html.parser import HTMLParser
import mimetypes
from pathlib import Path
import re
import sys
from urllib.parse import unquote, unquote_to_bytes, urlsplit


MEDIA_TYPES = {
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)\s]+))\s*\)""", re.I)
CSS_IMPORT = re.compile(r"""@import\s+(?:"([^"]*)"|'([^']*)')""", re.I)


class HtmlPass(HTMLParser):
    def __init__(self, source, asset_root=None):
        super().__init__(convert_charrefs=False)
        self.asset_root = asset_root
        self.offsets = [0] + [m.end() for m in re.finditer("\n", source)]
        self.ids = Counter()
        self.anchors = set()
        self.inline = {}
        self.errors = []
        self.replacements = []
        self.in_style = False
        self.feed(source)
        self.close()

    def embed(self, value):
        path = (self.asset_root / unquote(value.removeprefix("asset:"))).resolve()
        if not path.is_relative_to(self.asset_root) or not path.is_file():
            raise ValueError(f"asset path must identify a file inside the asset root: {value}")
        mime = MEDIA_TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0]
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime or 'application/octet-stream'};base64,{encoded}"

    def reference(self, value, label, navigation=False):
        value = value.strip()
        if value.startswith("#"):
            if len(value) > 1:
                self.anchors.add(unquote(value[1:]))
        elif value.startswith("data:"):
            if value in self.inline:
                return
            header, separator, data = value.partition(",")
            if not separator or not data:
                self.errors.append(f"{label} has an empty or invalid data URI")
                return
            try:
                payload = unquote_to_bytes(data)
                if header.lower().endswith(";base64"):
                    payload = base64.b64decode(payload, validate=True)
                mime = header[5:].split(";", 1)[0].lower()
                if mime == "image/png" and not payload.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError("PNG signature mismatch")
            except ValueError as exc:
                self.errors.append(f"{label} has invalid embedded data: {exc}")
                return
            self.inline[value] = mime or "text/plain"
        elif navigation and urlsplit(value).scheme in {"http", "https", "mailto", "tel"}:
            return
        elif value:
            self.errors.append(f"{label} uses a non-embedded reference: {value[:160]}")

    def style(self, css):
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        for pattern in [CSS_URL, CSS_IMPORT]:
            for match in pattern.finditer(css):
                self.reference(next(part for part in match.groups() if part is not None), "CSS")

    def handle_starttag(self, tag, attrs):
        self.visit(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self.visit(tag, attrs)
        if tag == "style":
            self.in_style = False

    def visit(self, tag, attrs):
        attrs = dict(attrs)
        if self.asset_root is not None:
            self.add_replacement(tag, attrs)
            return

        if attrs.get("id"):
            self.ids[attrs["id"]] += 1
        self.in_style = self.in_style or tag == "style"
        if attrs.get("style"):
            self.style(attrs["style"])
        for name in ["src", "poster", "background", "srcset", "imagesrcset"]:
            if attrs.get(name):
                if name.endswith("srcset"):
                    self.srcset(attrs[name], f"<{tag} {name}>")
                else:
                    self.reference(attrs[name], f"<{tag} {name}>")
        for name in ["href", "xlink:href"]:
            if attrs.get(name):
                self.reference(attrs[name], f"<{tag} {name}>", tag == "a" and "download" not in attrs)
        if tag == "object" and attrs.get("data"):
            self.reference(attrs["data"], "<object data>")
        if tag == "iframe" and attrs.get("srcdoc"):
            self.errors.append("iframe srcdoc needs a separate offline check")
        if tag == "meta" and (attrs.get("http-equiv") or "").lower() == "refresh":
            self.errors.append("meta refresh needs a separate offline check")

    def srcset(self, value, label):
        rest = re.sub(r"^[,\s]+", "", value)
        while rest:
            match = re.match(r"\S+", rest)
            url = match.group()
            self.reference(url.rstrip(","), label)
            rest = rest[match.end():]
            if not url.endswith(","):
                _, _, rest = rest.partition(",")
            rest = re.sub(r"^[,\s]+", "", rest)

    def add_replacement(self, tag, attrs):
        changed = False
        for name in ["src", "href", "poster"]:
            value = attrs.get(name)
            if value and value.startswith("asset:"):
                attrs[name] = self.embed(value)
                changed = True
        if changed:
            raw = self.get_starttag_text()
            line, column = self.getpos()
            start = self.offsets[line - 1] + column
            properties = "".join(
                f" {name}" if value is None else f' {name}="{escape(value, quote=True)}"'
                for name, value in attrs.items()
            )
            end = " />" if raw.endswith("/>") else ">"
            self.replacements.append((start, start + len(raw), f"<{tag}{properties}{end}"))

    def handle_data(self, data):
        if self.in_style and self.asset_root is None:
            self.style(data)

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False


def package(source, asset_root):
    changes = HtmlPass(source, asset_root.resolve()).replacements
    parts = []
    cursor = 0
    for start, stop, replacement in changes:
        parts.extend((source[cursor:start], replacement))
        cursor = stop
    return "".join(parts) + source[cursor:]


def validate(source):
    audit = HtmlPass(source)
    audit.errors.extend(f"duplicate ID: {key}" for key, count in audit.ids.items() if count > 1)
    audit.errors.extend(f"missing anchor: #{key}" for key in sorted(audit.anchors - audit.ids.keys()))
    if audit.errors:
        raise ValueError("\n".join(dict.fromkeys(audit.errors)))
    return Counter(audit.inline.values()), len(audit.anchors)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("pack", help="embed asset: URLs and validate before writing")
    pack.add_argument("source", type=Path)
    pack.add_argument("output", type=Path)
    pack.add_argument("--asset-root", type=Path)
    audit = commands.add_parser("validate", help="check embedded resources and same-page links")
    audit.add_argument("source", type=Path)
    args = cli.parse_args()
    try:
        source = args.source.read_text(encoding="utf-8-sig")
        if args.command == "pack":
            if args.source.resolve() == args.output.resolve():
                raise ValueError("choose an output path distinct from the source HTML")
            source = package(source, args.asset_root or args.source.parent)
        resources, anchors = validate(source)
        if args.command == "pack":
            args.output.write_text(source, encoding="utf-8", newline="\n")
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    summary = ", ".join(f"{count} {mime}" for mime, count in sorted(resources.items()))
    print(f"Embedded resource types: {summary or 'none'}. Unique same-page targets: {anchors}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
