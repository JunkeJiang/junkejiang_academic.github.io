"""Static page shell and localised mirrors for the personal academic website."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlsplit

CHINESE_NAME = "蒋珺柯"


def icon(name: str) -> str:
    return (
        f'<svg class="jp-icon icon-{name}" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24">'
        f'<use href="/media/profile-icons.svg#{name}"></use></svg>'
    )


def cv_downloads(zh: bool) -> str:
    english = ("/uploads/resume.pdf", "en", "English CV", "English CV (2026, PDF)")
    chinese = ("/uploads/resume-zh.pdf", "zh-Hans", "中文简历", "中文简历（2026 年，PDF）")
    downloads = (chinese, english) if zh else (english, chinese)
    return "\n      ".join(
        f'<a class="jp-button{"" if i == 0 else " jp-button--ghost"}" href="{url}" '
        f'lang="{lang}" hreflang="{lang}" type="application/pdf" title="{title}" '
        f'aria-label="{title}" target="_blank" rel="noopener">'
        f'{icon("download")}{label}</a>'
        for i, (url, lang, label, title) in enumerate(downloads)
    )


def header(nav: str, url: str, zh: bool) -> str:
    language = "en" if zh else "zh-Hans"
    target = url if zh else "/zh" + url
    label = "English" if zh else "中文"
    return f'''<a href="#content" class="jp-skip">Skip to content</a>
<header class="jp-header" id="site-header">
  <nav class="jp-container jp-navbar" aria-label="Main navigation">
    <a class="jp-brand" href="/">{icon("boxes")}Junke Jiang</a>
    <input type="checkbox" class="jp-sr-only" id="nav-toggle" aria-label="Menu" aria-controls="nav-menu">
    <label class="jp-tool jp-menu-toggle" for="nav-toggle" title="Menu">{icon("menu")}{icon("x")}</label>
    {nav}
    <div class="jp-tools">
      <a class="jp-language" href="{target}" lang="{language}" hreflang="{language}" title="{label}">{icon("globe")}{label}</a>
      <button class="jp-tool jp-search-open" aria-label="Search" title="Search" aria-haspopup="dialog" hidden>{icon("search")}</button>
      <button class="jp-tool jp-theme" aria-label="Dark mode" title="Dark mode" hidden>{icon("moon")}{icon("sun")}</button>
    </div>
  </nav>
</header>
<dialog class="jp-search" aria-labelledby="search-title">
  <div class="jp-search-heading">
    <h2 id="search-title">Search</h2>
    <button class="jp-tool jp-search-close" aria-label="Close search" title="Close search">{icon("x")}</button>
  </div>
  <input type="search" id="site-query" aria-label="Search this site" placeholder="Search pages, news and publications" autofocus>
  <p class="jp-search-count" role="status"></p>
  <ul class="jp-search-results"></ul>
</dialog>'''


def footer() -> str:
    return f'''<div class=page-footer><footer class="jp-container jp-footer">
  <div><p>© 2026 Junke Jiang. This work is licensed under <a href="https://creativecommons.org/licenses/by-nc-nd/4.0" rel="noopener noreferrer" target="_blank">CC BY NC ND 4.0</a></p>
  <p>Published with <a href="https://hugoblox.com/?utm_campaign=poweredby" target="_blank" rel="noopener">Hugo Blox Builder</a> — the free, <a href="https://github.com/HugoBlox/hugo-blox-builder" target="_blank" rel="noopener">open source</a> website builder that empowers creators.</p></div>
  <a class="jp-tool" href="#top" title="Back to top" aria-label="Back to top">{icon("arrow-up")}</a>
</footer></div>'''


def page_body(page: str) -> str:
    """Keep the original article, without the old theme's example sidebar or search overlay."""
    match = re.search(r'(<div class="page-body[^"]*"[^>]*>.*?)(?=<div class="?page-footer"?>)', page, re.S)
    if not match:
        raise ValueError("Missing generated page body")
    return match[1].rstrip()


def article_layout(body: str, items: list[dict], index: int) -> str:
    # Old Hugo sidebars and pagination include example slugs outside the reviewed archive.
    main = re.search(r"<main\b[^>]*>(.*?)</main>", body, re.S)[1]
    main, legacy_links, _ = main.partition('<div class="pt-1 no-prose w-full">')
    if legacy_links:
        main += "</div></div>"
    main = re.sub(r'^<a class="jp-back".*?</a>', "", main)
    main = main.split('<nav class="jp-neighbours"', 1)[0]
    main = main.replace("junkejiang.github.io%2F", "junkejiang.com%2F")
    main = re.sub(r'<a href=/publication_types/[\w-]+/>([^<]+)</a>', r'\1', main)
    links = []
    for pos, kind, label in ((index + 1, "older", "Older publication"), (index - 1, "newer", "Newer publication")):
        if 0 <= pos < len(items):
            other = items[pos]
            links.append(
                f'<a class="jp-news-{kind}" href="{html.escape(other["href"])}">'
                f'<span>{label}</span><strong>{html.escape(other["title"])}</strong></a>'
            )
    return (
        '<div class="page-body jp-page jp-detail"><main class="jp-narrow">'
        f'<a class="jp-back" href="/publication/">{icon("arrow-left")}Publications</a>'
        + main
        + '<nav class="jp-neighbours" aria-label="More publications">' + "".join(links) + "</nav>"
        + "</main></div>"
    )


def page_head(page, url, domain, stylesheet):
    """Retain publication-specific SEO and structured data, replacing only shared theme assets."""
    canonical = "/research/" if url == "/projects/" else url
    head = page.split("</head>", 1)[0]
    # Hugo's old Pagefind index isn't deployed. Load the local search instead.
    head = re.sub(r'<link type=text/css rel=stylesheet href=/dist/pagefind/.*?</script><script async defer src=https://buttons.github.io/buttons.js></script>', '', head, flags=re.S)
    head = re.sub(r'<link rel=(?:alternate hreflang=[^ >]+|canonical) href=[^>]+>', '', head)
    head = re.sub(r'<link rel=stylesheet href="/css/(?:profile-polish|visitors)\.css[^"]*">|<script defer src="/js/profile\.js[^"]*"></script>', '', head)
    head = re.sub(r'<link rel=preload [^>]+data-profile>', '', head)
    head = re.sub(r'<script>document.addEventListener\("DOMContentLoaded",function\(\)\{let e=document.querySelectorAll\("li input.*?</script>', '', head, flags=re.S)
    head = re.sub(r'<style>@font-face\{font-family:inter var;.*?</style>', '', head)
    if url == "/":
        head += '<link rel=preload as=image href=/media/crystal-lattice.png data-profile>'
    if url == "/":
        stylesheet += "-social"
    elif url == "/experience/":
        stylesheet += "-cv"
    visitor_css = '<link rel=stylesheet href="/css/visitors.css">' if url in {"/", "/visitors/"} else ""
    script_version = "visitors-2" if visitor_css else "profile-2"
    return (
        head
        + f'<link rel=canonical href={domain}{canonical}>'
        + f'<link rel=alternate hreflang=en-us href={domain}{canonical}>'
        + f'<link rel=alternate hreflang=zh-Hans href={domain}/zh{canonical}>'
        + f'<link rel=alternate hreflang=x-default href={domain}{canonical}>'
        + f'<link rel=stylesheet href="{stylesheet}">'
        + visitor_css
        + f'<script defer src="/js/profile.js?v={script_version}"></script></head>'
    )


def localized_head(head, title, description, canonical):
    head = head.replace("<html lang=en-us", '<html lang="zh-Hans"')
    head = head.replace('property="og:locale" content="en-us"', 'property="og:locale" content="zh_CN"')
    head = re.sub(r'<link rel=canonical href=[^>]+>', f'<link rel=canonical href={canonical}>', head)
    head = re.sub(r'<title>.*?</title>', lambda _: f'<title>{html.escape(title)}</title>', head)
    for attr, value in (("name=description", description), ('property="og:description"', description),
                        ('property="og:url"', canonical), ('property="og:title"', title)):
        head = re.sub(rf'<meta {attr} content(?:="[^"]*")?>',
                      lambda _: f'<meta {attr} content="{html.escape(value)}">', head)

    def schema(match):
        data = json.loads(match[1])
        data["inLanguage"] = "zh-Hans"
        if "url" in data:
            data["url"] = canonical
        if isinstance(data.get("mainEntityOfPage"), dict):
            data["mainEntityOfPage"]["@id"] = canonical
        if data.get("isPartOf", {}).get("@type") == "CollectionPage":
            data["isPartOf"]["url"] = canonical.rsplit("/news/", 1)[0] + "/news/"
        for field in ("headline", "name"):
            if field in data:
                data[field] = title.removesuffix(" | Junke Jiang")
        if "description" in data:
            data["description"] = description
        value = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        return f'<script type="application/ld+json">{value}</script>'

    return re.sub(r'<script type="?application/ld\+json"?>(.*?)</script>', schema, head, flags=re.S)


def write_if_changed(path, text):
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def translate(text: str, words: dict[str, str]) -> str:
    """Only translate reviewed strings and templates, never arbitrary substrings of citations."""
    if text in words:
        return words[text]
    if re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", text):
        try:
            day = datetime.strptime(text, "%b %d, %Y")
            return f"{day.year}年{day.month}月{day.day}日"
        except ValueError:
            pass
    if re.fullmatch(r"[A-Z][a-z]+ \d{4}", text):
        for fmt in ("%B %Y", "%b %Y"):
            try:
                date = datetime.strptime(text, fmt)
                return f"{date.year}年{date.month}月"
            except ValueError:
                continue
    if re.fullmatch(r"\d+ publications?", text):
        return text.split()[0] + " 篇"
    if text.startswith("Suggested from shared publication tags: "):
        tags = text.split(": ", 1)[1].rstrip(".").split(", ")
        return "共同标签：" + "、".join(words.get(t, t) for t in tags) + "。"
    for label in ("Corresponding authors", "Corresponding author", "Equal contribution"):
        if text.startswith(label + ": "):
            return words[label] + "：" + text.removeprefix(label + ": ").removesuffix(".") + "。"
    if text.startswith("Publication thumbnail for "):
        return "论文配图：" + text.removeprefix("Publication thumbnail for ")
    if text.endswith(" visual marker"):
        key = text.removesuffix(" visual marker")
        return words.get(key, key) + "配图"
    return text


class ChineseHTML(HTMLParser):
    """Render a static counterpart; only rewrite links that point to another translated page."""

    def __init__(self, urls, words):
        super().__init__()
        self.urls, self.words = urls, words
        self.out = []
        self.original_paragraph = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "p":
            self.original_paragraph = values.get("translate") == "no"
        for key, value in attrs:
            if key == "href" and "hreflang" not in values and value.startswith("/"):
                if urlsplit(value).path in self.urls:
                    values[key] = "/zh" + value
            elif key in ("alt", "aria-label", "title", "placeholder") and value:
                values[key] = translate(value, self.words)
        rendered = "".join(
            f' {key}="{html.escape(value)}"' if value is not None else f" {key}"
            for key, value in values.items()
        )
        self.out.append(f"<{tag}{rendered}>")

    def handle_endtag(self, tag):
        if tag == "p":
            self.original_paragraph = False
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        # A short abstract can coincide with a translated archive excerpt.
        if self.original_paragraph:
            self.out.append(html.escape(data))
            return
        key = data.strip()
        if not key:
            self.out.append(data)
            return
        converted = translate(key, self.words)
        self.out.append(html.escape(data.replace(key, converted, 1), quote=False))


def chinese(source, urls, words):
    parser = ChineseHTML(urls, words)
    parser.feed(source)
    parser.close()
    # Keep English word spaces, but join adjacent Chinese phrases across inline links.
    markup = re.sub(r"(?<=[一-鿿]) (<a [^>]+>)(?=[一-鿿])", r"\1", "".join(parser.out))
    markup = re.sub(r"(?<=[一-鿿])(</a>) (?=[一-鿿])", r"\1", markup)
    return (markup
            .replace("</em>.</p>", "</em>。</p>")
            .replace("</em>, <em>", "</em>、<em>"))


def chinese_identity(markup):
    """Localise only the personal masthead, profile and contact, never a byline."""
    name = f'{CHINESE_NAME} <span lang="en">Junke Jiang</span>'
    return (markup
            .replace('</svg>Junke Jiang</a>', f'</svg><span>{name}</span></a>', 1)
            .replace('<h1 class="jp-title">Junke Jiang</h1>', f'<h1 class="jp-title">{name}</h1>', 1)
            .replace('<h3>Junke Jiang</h3>', f'<h3>{name}</h3>', 1)
            .replace('alt="Junke Jiang"', f'alt="{CHINESE_NAME} Junke Jiang"'))


def site_index(root, records, news, words, plain_text):
    """A small same-origin index. Search terms work in either language, without a remote service."""
    entries = []
    sections = [
        ("/", "Home", f"{CHINESE_NAME} Junke Jiang University of York 约克大学"),
        ("/research/", "Research", ""),
        ("/news/", "News", "conferences 新闻 学术会议"),
        ("/publication/", "Publications", "articles thesis DOI 成果 博士论文"),
        ("/experience/", "CV", "experience education appointments awards 简历 学历 工作经历"),
        ("/teaching/", "Teaching", "mentoring courses 教学 指导"),
        ("/#contact", "Contact", "collaborations email 邮箱 合作"),
        ("/visitors/", "Visitor Map", "visits countries regions statistics 访问统计 国家 地区"),
    ]
    for url, title, keywords in sections:
        if url in {"/research/", "/experience/", "/teaching/"}:
            for base in (root, root / "zh"):
                page = (base / url.lstrip("/") / "index.html").read_text(encoding="utf-8")
                # Only index the content sections, not profile links or the CV contact block.
                sections_html = page_body(page).partition("</section>")[2]
                keywords += " " + plain_text(sections_html)
        entries.append([url, title, words[title], "", keywords])
    for item in news:
        title = item["title"]
        preview = plain_text(item["body_html"])
        entries.append([f'/news/{item["slug"]}/', title, words.get(title, title), item["date_label"],
                        preview + " " + words[preview], translate(item["date_label"], words)])
    for pub in records:
        tags = [pub["topic"], *pub["tags"]]
        terms = [*tags, pub["summary"]]
        keywords = [pub["authors"], pub["doi"], pub["publication_date"], str(pub["year"]),
                    *terms, *(words[t] for t in terms if t in words)]
        entries.append([pub["href"], pub["title"], "", pub["venue"], " ".join(keywords)])
    write_if_changed(root / "profile-search.json", json.dumps(entries, ensure_ascii=False, indent=1) + "\n")


def generate(root: Path, domain: str, stylesheet: str, navigation, news, plain_text, records):
    words = json.loads((root / "tools/profile_zh.json").read_text(encoding="utf-8"))
    pages = ["/", "/research/", "/projects/", "/news/", "/publication/", "/experience/", "/teaching/", "/visitors/"]
    stories = {f'/news/{item["slug"]}/': item for item in news}
    publications = {item["href"]: i for i, item in enumerate(records) if item.get("href")}
    urls = dict.fromkeys([*pages, *stories, *publications])
    for item in news:
        original = plain_text(item["body_html"])
        words[original] = plain_text(chinese(item["body_html"], urls, words))
    for url in urls:
        rel = url.lstrip("/") + "index.html"
        page = (root / rel).read_text(encoding="utf-8")
        head = page_head(page, url, domain, stylesheet)
        body = page_body(page)
        if url in publications:
            body = article_layout(body, records, publications[url])
        if "<main" not in body:
            body = body.replace('<div class="page-body jp-page">', '<div class="page-body jp-page"><main>', 1)
            body = body.removesuffix("</div>") + "</main></div>"
        body = re.sub(r'<div class="page-body([^"]*)"(?: id="content" tabindex="-1")?>',
                      r'<div class="page-body\1" id="content" tabindex="-1">', body, count=1)
        title = html.unescape(re.search(r"<title>(.*?)</title>", head)[1])
        desc = re.search(r'<meta name=description content="([^"]*)">', head)
        description = html.unescape(desc[1]) if desc else ""
        nav = navigation(rel)
        shell = '<body class="jp-site" id=top>'
        en_page = head + shell + header(nav, url, False) + body + footer() + "</body></html>\n"
        write_if_changed(root / rel, en_page)
        zh_title = words.get(title, title)
        zh_desc = words.get(description, description)
        if url in stories:
            original = stories[url]["title"]
            zh_title = words.get(original, original) + " | Junke Jiang"
        elif url in publications:
            record = records[publications[url]]
            zh_desc = translate(record["summary"], words)
        canonical = domain + "/zh" + ("/research/" if url == "/projects/" else url)
        zh_head = localized_head(head, zh_title, zh_desc, canonical)
        if url == "/experience/":
            body = body.replace(cv_downloads(False), cv_downloads(True))
        markup = chinese_identity(chinese(header(nav, url, True) + body + footer(), urls, words))
        if url in publications:
            # Share widgets carry the article URL inside an encoded query parameter.
            markup = markup.replace(quote(domain + url, safe=""), quote(canonical, safe=""))
        write_if_changed(root / "zh" / rel, zh_head + shell + markup + "</body></html>\n")
    site_index(root, records, news, words, plain_text)
    sitemap = root / "sitemap.xml"
    if sitemap.is_file():
        source = sitemap.read_text(encoding="utf-8")
        source = re.sub(rf'<url><loc>{re.escape(domain)}/zh/[^<]*</loc></url>', "", source)
        entries = "".join(f"<url><loc>{domain}{url}</loc></url>" for url in pages
                          if url != "/projects/" and f"<loc>{domain}{url}</loc>" not in source)
        entries += "".join(f"<url><loc>{domain}/zh{url}</loc></url>" for url in urls if url != "/projects/")
        write_if_changed(sitemap, source.replace("</urlset>", entries + "</urlset>"))
