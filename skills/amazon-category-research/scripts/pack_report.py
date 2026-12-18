#!/usr/bin/env python3
"""Package static category reports and their local assets into one offline HTML."""
import argparse
import base64
import binascii
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import quote, unquote, urlsplit

VOID = set("br hr img col wbr".split())
TAGS = set("""
article section header footer nav figure figcaption address aside h1 h2 h3 h4 h5 h6
p div span a ul ol li dl dt dd details summary blockquote q table caption colgroup
thead tbody tfoot tr th td pre code samp kbd strong b em i small sup sub mark
time abbr u s del ins br hr img col wbr
""".split())
IMAGE_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif", ".avif": "image/avif",
}
IMAGE_EXT = {mime: ext for ext, mime in IMAGE_TYPES.items() if ext != ".jpeg"}
ASSET_CSS = re.compile(r"url\s*\(|image-set\s*\(|@import|\\", re.I)


def required_string(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing string: {key}")
    return value


def markup_body(raw):
    for portion in ("main", "body"):
        match = re.search(rf"<{portion}\b[^>]*>(.*?)</{portion}\s*>", raw, re.I | re.S)
        if match:
            return match.group(1)
    return raw


def data_uri(content, mime):
    return "data:" + mime + ";base64," + base64.b64encode(content).decode("ascii")


def string_attr(attrs):
    return "".join(f' {k}="{escape(v, quote=True)}"' if v is not None else " " + k
                   for k, v in attrs.items())


def valid_image(mime, content):
    return {
        "image/jpeg": content.startswith(b"\xff\xd8\xff"),
        "image/png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP",
        "image/gif": content[:6] in (b"GIF87a", b"GIF89a"),
        "image/avif": content[4:8] == b"ftyp" and any(x in content[:32] for x in (b"avif", b"avis")),
    }.get(mime, False)


class SourceInfo(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.section_stack = []
        self.sections = {}
        self.h2 = None

    def handle_starttag(self, tag, attrs):
        ident = dict(attrs).get("id")
        if ident is not None:
            if not ident or any(c.isspace() for c in ident) or ident in self.ids:
                raise ValueError(f"Invalid or repeated source ID: {ident}")
            self.ids.add(ident)
        if tag == "section":
            self.section_stack.append(ident)
        if tag == "h2" and self.section_stack:
            current = self.section_stack[-1]
            if current and current not in self.sections:
                self.h2 = current
                self.sections[current] = ""

    def handle_endtag(self, tag):
        if tag == "h2":
            self.h2 = None
        if tag == "section" and self.section_stack:
            self.section_stack.pop()

    def handle_data(self, data):
        if self.h2:
            self.sections[self.h2] += data

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)


class Package:
    def __init__(self, input_path):
        self.base = input_path.parent
        self.manifest = json.loads(input_path.read_text(encoding="utf-8-sig"))
        self.title = required_string(self.manifest, "title")
        self.image_paths = self.manifest.get("images", {})
        if not isinstance(self.image_paths, dict):
            raise ValueError("images must map source strings to local files")
        self.image_cache = {}
        self.attachments = {}
        self.reports = {}
        self.report_ids = set()
        self.paths = {input_path}
        for item in self.manifest.get("attachments", []):
            path = self.local_path(self.base, required_string(item, "path"))
            if path in self.attachments:
                raise ValueError(f"Repeated attachment: {path}")
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.suffix.lower() == ".xlsx":
                mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            self.attachments[path] = {
                "id": f"file-{len(self.attachments)+1}", "label": required_string(item, "label"),
                "name": path.name, "uri": data_uri(path.read_bytes(), mime),
            }
        for item in self.manifest["reports"]:
            key = required_string(item, "id")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in self.report_ids:
                raise ValueError(f"Invalid or duplicate report ID: {key}")
            path = self.local_path(self.base, required_string(item, "html"))
            if path in self.reports:
                raise ValueError(f"Repeated report: {path}")
            source = markup_body(path.read_text(encoding="utf-8-sig"))
            info = SourceInfo()
            info.feed(source)
            self.reports[path] = {
                "id": "report-" + key, "title": required_string(item, "title"),
                "source": source, "info": info,
            }
            self.report_ids.add(key)
        if not self.reports:
            raise ValueError("At least one report is required")

    def local_path(self, base, name):
        path = (base / name).resolve()
        self.paths.add(path)
        if not path.is_file():
            raise ValueError(f"Local file not found: {path}")
        return path

    @staticmethod
    def anchor_name(report, ident):
        return report["id"] + "--" + ident

    def rewrite_link(self, path, link):
        split = urlsplit(link)
        if split.scheme.lower() in {"http", "https", "mailto", "tel"}:
            return link, None
        if split.scheme or split.netloc or split.query:
            raise ValueError(f"Unsupported link in {path.name}: {link}")
        target = (path.parent / unquote(split.path)).resolve() if split.path else path
        if target in self.attachments and not split.fragment:
            ident = self.attachments[target]["id"]
            return "#" + ident, ident
        if target not in self.reports:
            raise ValueError(f"Link needs a packaged report or attachment in {path.name}: {link}")
        report = self.reports[target]
        ident = unquote(split.fragment)
        if ident and ident not in report["info"].ids:
            raise ValueError(f"Anchor not found in {target.name}: {link}")
        return "#" + quote(self.anchor_name(report, ident) if ident else report["id"]), None

    def embed_image(self, path, src):
        cache_key = (path.parent, src)
        if cache_key in self.image_cache:
            return self.image_cache[cache_key]
        if src.startswith("data:"):
            header, sep, value = src.partition(",")
            mime = header.removeprefix("data:").removesuffix(";base64")
            if not sep or not header.endswith(";base64") or mime not in IMAGE_EXT:
                raise ValueError(f"Unsupported embedded image in {path.name}")
            try:
                content = base64.b64decode(value, validate=True)
            except binascii.Error as exc:
                raise ValueError(f"Invalid Base64 image in {path.name}") from exc
            name = "image-" + hashlib.sha256(content).hexdigest()[:10] + IMAGE_EXT[mime]
        else:
            split = urlsplit(src)
            if src in self.image_paths:
                image_path = self.local_path(self.base, self.image_paths[src])
            elif split.scheme or split.netloc or split.query or split.fragment:
                raise ValueError(f"Supply a local image mapping for {src}")
            else:
                image_path = self.local_path(path.parent, unquote(split.path))
            mime = IMAGE_TYPES.get(image_path.suffix.lower())
            content = image_path.read_bytes()
            name = image_path.name
        if not valid_image(mime, content):
            raise ValueError(f"Invalid or unsupported image: {name}")
        record = data_uri(content, mime), name
        self.image_cache[cache_key] = record
        return record


class StaticHTML(HTMLParser):
    def __init__(self, package, path, report):
        super().__init__(convert_charrefs=True)
        self.package, self.path, self.report = package, path, report
        self.parts = []
        self.stack = []
        self.image_count = 0

    def handle_starttag(self, tag, attrs):
        if tag not in TAGS:
            raise ValueError(f"Convert <{tag}> to static report content in {self.path.name}")
        fields = dict(attrs)
        for key in fields:
            if key.startswith("on") or key in {"srcset", "poster", "background", "ping", "srcdoc"}:
                raise ValueError(f"Remove the {key} attribute from <{tag}> in {self.path.name}")
            if (key == "src" and tag != "img") or (key == "href" and tag != "a"):
                raise ValueError(f"Unexpected resource attribute {key} in {self.path.name}")
        if ASSET_CSS.search(fields.get("style") or ""):
            raise ValueError(f"Inline style uses an unsupported resource in {self.path.name}")
        if "id" in fields:
            fields["id"] = self.package.anchor_name(self.report, fields["id"])
        for key in ("aria-describedby", "aria-labelledby", "aria-controls", "headers"):
            if fields.get(key):
                fields[key] = " ".join(self.package.anchor_name(self.report, s) for s in fields[key].split())
        if tag == "a" and fields.get("href"):
            fields["href"], attachment = self.package.rewrite_link(self.path, fields["href"])
            if attachment:
                fields["data-pack-attachment"] = attachment
        if tag == "img":
            self.add_image(fields)
            return
        if tag == "table":
            self.parts.append('<div class="scroll-table">')
        self.parts.append("<" + tag + string_attr(fields) + ">")
        if tag not in VOID:
            self.stack.append(tag)

    def add_image(self, fields):
        src = fields.get("src")
        if not src:
            raise ValueError(f"Image source missing in {self.path.name}")
        uri, name = self.package.embed_image(self.path, src)
        self.image_count += 1
        fields.update(src=uri, loading="lazy", alt=fields.get("alt") or name)
        fields["data-pack-image"] = name
        self.parts.append("<img" + string_attr(fields) + ">")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            raise ValueError(f"Close the HTML tags explicitly in {self.path.name}, near </{tag}>")
        self.stack.pop()
        self.parts.append("</" + tag + ">")
        if tag == "table":
            self.parts.append("</div>")

    def handle_data(self, data):
        self.parts.append(escape(data, quote=False))

    def result(self):
        self.feed(self.report["source"])
        self.close()
        if self.stack:
            raise ValueError(f"Unclosed tags in {self.path.name}: {self.stack}")
        return "".join(self.parts)


def link(ident, title):
    return f'<a href="#{quote(ident)}">{escape(title)}</a>'


def report_markup(package, path, report):
    parser = StaticHTML(package, path, report)
    body = parser.result()
    sections = "".join(
        link(package.anchor_name(report, ident), " ".join(title.split()))
        for ident, title in report["info"].sections.items() if title.strip()
    )
    nav = (
        '<nav class="chapter-bar" aria-label="报告章节">'
        f'<strong>{link(report["id"], report["title"])}</strong>'
        f'<div>{sections}</div></nav>'
    )
    html = (
        f'<article class="report" id="{report["id"]}"><h1>{escape(report["title"])}</h1>'
        f'{nav}{body}</article>'
    )
    return html, parser.image_count

CSS = """
:root{--global:52px;--chapter:52px;--ink:#17303d;--muted:#526879;--line:#d5e2e8;--teal:#075e5c;font:16px/1.58 system-ui,'Microsoft YaHei UI',sans-serif;color:var(--ink);scroll-padding-top:calc(var(--global) + var(--chapter) + 8px)}
*{box-sizing:border-box}body{margin:0;background:#f2f6f8}a{color:var(--teal)}
a:focus-visible,button:focus-visible,img:focus-visible{outline:2px solid #098481;outline-offset:2px}
.banner,article{max-width:1480px;margin:auto}.banner{padding:20px 20px 8px}
.banner p{color:var(--muted);margin:.2rem 0 0}.banner h1{margin:0;font-size:clamp(24px,3vw,38px)}
.topbar,.chapter-bar{position:sticky;display:flex;align-items:center;gap:10px;background:#fff;border-bottom:1px solid var(--line);padding:8px max(14px,4vw)}
.topbar{top:0;z-index:9}.chapter-bar{top:var(--global);z-index:8;background:#eef6f6}
.topbar>div,.chapter-bar div{display:flex;gap:5px;overflow-x:auto;white-space:nowrap;min-width:0}
.chapter-bar strong{font-size:14px}.chapter-bar strong a{text-decoration:none}
.topbar a,.chapter-bar div a,button,.dialog-actions a{padding:5px 8px;border-radius:5px;font:inherit;text-decoration:none;flex:none}
a[aria-current]{background:#cfe8e6;font-weight:650}.topbar [download]{border:1px solid #b8d0cf}
article[hidden]{display:none}.report>h1{margin:18px max(14px,4vw) 8px;font-size:clamp(22px,3vw,34px)}
.report section{margin:14px clamp(10px,3vw,40px);padding:clamp(12px,2vw,24px);background:#fff;border:1px solid var(--line);border-radius:8px}
.report section h2{margin:0 0 10px;font-size:clamp(21px,3vw,28px)}
.report p{margin:8px 0 12px}.muted,small{color:var(--muted)}
.table-wrap,.scroll-table{max-width:100%;overflow:auto;margin:10px 0}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:7px 9px;border:1px solid var(--line);vertical-align:top}th{background:#ebf3f6;text-align:left}
details{margin:5px 0;padding:5px 0}summary{cursor:pointer}.cards,.grid,.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:12px}
.card,.form-card{border:1px solid var(--line);padding:10px;border-radius:6px}.card h3,.form-card h3{margin:4px 0 6px}
.report img{max-width:100%;height:auto;object-fit:contain;cursor:zoom-in}
.form-media{display:block;text-align:center}.form-media img{max-height:220px}.term-chinese,.term-english,.cn-product{display:block}
.review-source{padding-left:.35em}.review-bilingual, .cn-feature{padding:4px 0}
dialog{width:min(1080px,96vw);max-height:92dvh;padding:0;border:1px solid var(--line);border-radius:8px;color:var(--ink)}
dialog::backdrop{background:#082233d9}.dialog-actions{display:flex;align-items:center;flex-wrap:wrap;gap:6px;padding:8px}
.dialog-actions strong{margin-right:auto}button,.dialog-actions a{border:1px solid var(--line);background:#fff;color:var(--teal);cursor:pointer}
.viewport{height:72dvh;overflow:auto;background:#eef4f6}.viewport img{display:block;max-width:none;height:auto;margin:auto}
@media(max-width:760px){.topbar,.chapter-bar{display:grid;gap:3px}.topbar a,.chapter-bar div a{font-size:13px}}
@media print{.topbar,.chapter-bar,dialog{display:none}.report[hidden]{display:block}}
"""

JS = """
(() => {
  const top = document.getElementById("pack-top");
  const reports = [...document.querySelectorAll(".report")];
  const dialog = document.getElementById("pack-view");
  const image = document.getElementById("pack-full");
  const view = document.getElementById("pack-viewport");
  let active = reports[0], ratio = 1, opener = null;

  function updateSize() {
    document.documentElement.style.setProperty("--global", top.offsetHeight + "px");
    document.documentElement.style.setProperty("--chapter", active.querySelector(".chapter-bar").offsetHeight + "px");
  }
  function route() {
    let decoded = "";
    try { decoded = decodeURIComponent(location.hash.slice(1)); } catch {}
    const target = document.getElementById(decoded);
    active = target?.closest(".report") || reports[0];
    reports.forEach(report => { report.hidden = report !== active; });
    top.querySelectorAll("a[href^='#report-']").forEach(a => {
      if (a.hash === "#" + active.id) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    updateSize();
    if (target) requestAnimationFrame(() => target.scrollIntoView({block:"start"}));
  }
  function markChapter() {
    const bar = active.querySelector(".chapter-bar");
    const threshold = top.offsetHeight + bar.offsetHeight + 20;
    const links = [...bar.querySelectorAll("div a")];
    let current = links[0];
    links.forEach(link => {
      const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      if (target.getBoundingClientRect().top <= threshold) current = link;
    });
    links.forEach(link => {
      if (link === current) link.setAttribute("aria-current","location");
      else link.removeAttribute("aria-current");
    });
  }
  function fit() {
    if (!image.naturalWidth) return;
    const width = Math.min(image.naturalWidth, view.clientWidth - 24);
    image.style.width = Math.max(32, Math.round(width * ratio)) + "px";
    document.getElementById("pack-scale").textContent = Math.round(ratio * 100) + "%";
  }
  function openPhoto(target) {
    opener = target;
    ratio = 1;
    image.alt = target.alt;
    image.src = target.src;
    document.getElementById("pack-photo-label").textContent = target.alt;
    const link = document.getElementById("pack-photo-download");
    link.href = target.src;
    link.download = target.dataset.packImage;
    dialog.showModal();
    fit();
  }
  document.querySelectorAll("img[data-pack-image]").forEach(photo => {
    photo.setAttribute("role","button");
    photo.tabIndex = 0;
    photo.setAttribute("aria-label", "放大图片：" + photo.alt);
    photo.addEventListener("click", e => { e.preventDefault(); openPhoto(photo); });
    photo.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openPhoto(photo); }
    });
  });
  function saveEmbedded(link) {
    const [metadata, content] = link.getAttribute("href").split(",", 2);
    const mime = metadata.slice(5, -7);
    const bytes = Uint8Array.from(atob(content), c => c.charCodeAt(0));
    const uri = URL.createObjectURL(new Blob([bytes], {type:mime}));
    const copy = document.createElement("a");
    copy.href = uri;
    copy.download = link.download;
    copy.hidden = true;
    document.body.append(copy);
    copy.click();
    copy.remove();
    setTimeout(() => URL.revokeObjectURL(uri), 10000);
  }
  document.querySelectorAll(".topbar a[download], #pack-photo-download").forEach(link => {
    link.addEventListener("click", e => {
      e.preventDefault();
      if (link.getAttribute("href")?.startsWith("data:")) saveEmbedded(link);
    });
  });
  document.querySelectorAll("[data-pack-attachment]").forEach(link => {
    link.addEventListener("click", e => {
      e.preventDefault();
      document.getElementById(link.dataset.packAttachment).click();
    });
  });
  image.addEventListener("load", fit);
  document.getElementById("pack-minus").addEventListener("click", () => { ratio=Math.max(1,ratio-.25);fit(); });
  document.getElementById("pack-plus").addEventListener("click", () => { ratio=Math.min(4,ratio+.25);fit(); });
  document.getElementById("pack-scale").addEventListener("click", () => { ratio=1;fit(); });
  document.getElementById("pack-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => opener?.focus({preventScroll:true}));
  window.addEventListener("hashchange", () => { route(); markChapter(); });
  window.addEventListener("resize", () => { updateSize(); fit(); markChapter(); });
  let queued = false;
  window.addEventListener("scroll", () => {
    if (!queued) requestAnimationFrame(() => { queued=false;markChapter(); });
    queued = true;
  },{passive:true});
  route();
  markChapter();
})();
"""


def build(package):
    same_site = "".join(link(r["id"], r["title"]) for r in package.reports.values())
    files = "".join(
        '<a'+string_attr({"id": a["id"], "href": a["uri"], "download": a["name"]})+">"
        +escape(a["label"])+"</a>" for a in package.attachments.values()
    )
    all_reports = [report_markup(package, path, r) for path, r in package.reports.items()]
    reports = "".join(html for html, _ in all_reports)
    info = "图片和附件内嵌在文件中。原商品和评论链接需联网打开。"
    security = (
        "default-src 'none'; img-src data:; script-src 'unsafe-inline'; "
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    )
    dialog = """
    <dialog id="pack-view" aria-labelledby="pack-photo-label">
      <div class="dialog-actions"><strong id="pack-photo-label">商品图</strong>
        <button id="pack-minus" type="button">缩小</button>
        <button id="pack-scale" type="button">100%</button>
        <button id="pack-plus" type="button">放大</button>
        <a id="pack-photo-download" download>下载图片</a>
        <button id="pack-close" type="button">关闭</button>
      </div><div class="viewport" id="pack-viewport"><img id="pack-full" alt=""></div>
    </dialog>"""
    title = escape(package.title)
    html = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta http-equiv="Content-Security-Policy" content="{escape(security,quote=True)}">'
        f'<title>{title}</title><style>{CSS}</style></head><body>'
        f'<header class="banner"><h1>{title}</h1><p>{info}</p></header>'
        f'<nav id="pack-top" class="topbar" aria-label="报告与附件"><div>{same_site}</div>'
        + (f"<div>{files}</div>" if files else "") + "</nav>"
        f"<main>{reports}</main>{dialog}<script>{JS}</script></body></html>"
    )
    return html, sum(count for _, count in all_reports)


def write_report(output, html):
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
              prefix=".category-report-", dir=output.parent, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(html)
        os.replace(temp, output)
    finally:
        if temp and temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    try:
        if out.suffix.lower() != ".html":
            raise ValueError("Output must be an .html file")
        package = Package(args.manifest.resolve())
        html, images = build(package)
        if out in package.paths:
            raise ValueError("Output would overwrite a source file")
        write_report(out, html)
        print(json.dumps({"reports":len(package.reports), "images":images,
                          "attachments":len(package.attachments), "bytes":out.stat().st_size}))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()

