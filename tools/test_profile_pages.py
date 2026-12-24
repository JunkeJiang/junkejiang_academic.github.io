"""Regression checks for the generated bilingual, static public profile."""

import html
import json
import re
import unittest
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

import profile_pages as profile
import update_academic_site as site


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = Counter()
        self.refs = []
        self.alternates = {}
        self.images = []
        self.language = ""
        self.switch = ""
        self.canonical = ""
        self.source = path.read_text(encoding="utf-8")
        self.feed(self.source)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id"):
            self.ids[values["id"]] += 1
        if tag == "html":
            self.language = values["lang"]
        if tag == "link" and values.get("rel") == "canonical":
            self.canonical = values["href"]
        if tag == "link" and "hreflang" in values:
            self.alternates[values["hreflang"]] = values["href"]
        if tag == "a" and values.get("class") == "jp-language":
            self.switch = values["href"]
        if tag == "img":
            self.images.append(values["src"])
        for attr in ("href", "src"):
            if values.get(attr):
                self.refs.append(values[attr])


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pubs = site.publication_records(include_selected=True)
        cls.news = site.news_records()
        cls.urls = ["/", "/research/", "/projects/", "/news/", "/publication/", "/experience/", "/teaching/", "/visitors/"]
        cls.urls += [row["href"] for row in cls.pubs]
        cls.urls += [f'/news/{row["slug"]}/' for row in cls.news]
        cls.pages = {url: Page(site.ROOT / url.lstrip("/") / "index.html")
                     for original in cls.urls for url in (original, "/zh" + original)}
        cls.words = json.loads(site.read("tools/profile_zh.json"))

    def test_pairs_and_canonical_addresses(self):
        for url in self.urls:
            with self.subTest(url=url):
                en, zh = self.pages[url], self.pages["/zh" + url]
                canonical = "/research/" if url == "/projects/" else url
                self.assertEqual((en.language, zh.language), ("en-us", "zh-Hans"))
                self.assertEqual((en.switch, zh.switch), ("/zh" + url, url))
                self.assertEqual(en.canonical, site.SITE_URL + canonical)
                self.assertEqual(zh.canonical, site.SITE_URL + "/zh" + canonical)
                self.assertEqual(en.alternates, zh.alternates)
                self.assertEqual(en.alternates["zh-Hans"], zh.canonical)
                self.assertEqual(en.alternates["en-us"], en.canonical)
                self.assertEqual(en.images, zh.images)
                for page in (en, zh):
                    self.assertEqual(page.source.count("<main"), 1)
                    self.assertEqual(page.source.split("<main", 1)[1].split("</main>")[0].count("<h1"), 1)
                    for href in page.refs:
                        if "junkejiang.com%2F" in href:
                            self.assertIn(page.canonical, unquote(href))
                self.assertIn(profile.CHINESE_NAME, zh.source)
                self.assertNotIn(profile.CHINESE_NAME, en.source)

    def test_internal_links_assets_and_fragments(self):
        symbols = {
            f"/media/{name}": {item.get("id") for item in ElementTree.parse(site.ROOT / "media" / name).iter()}
            for name in ("profile-icons.svg", "social-icons.svg")
        }
        for url, page in self.pages.items():
            with self.subTest(url=url):
                self.assertFalse([key for key, n in page.ids.items() if n > 1])
                self.assertEqual(page.ids["nav-menu"], 1)
                self.assertEqual(page.ids["content"], 1)
                for ref in page.refs:
                    dest = urlsplit(urljoin(site.SITE_URL + url, ref))
                    if dest.netloc != urlsplit(site.SITE_URL).netloc:
                        continue
                    target = unquote(dest.path)
                    self.assertFalse(target.endswith((".bib", "publication.zip")), (url, ref))
                    if target.endswith("/"):
                        self.assertIn(target, self.pages, (url, ref))
                        if dest.fragment:
                            self.assertIn(unquote(dest.fragment), self.pages[target].ids, (url, ref))
                        if ref != page.switch and not ref.startswith("https:"):
                            self.assertEqual(url.startswith("/zh/"), target.startswith("/zh/"), (url, ref))
                    else:
                        self.assertTrue((site.ROOT / target.lstrip("/")).is_file(), (url, ref))
                        if target in symbols:
                            self.assertIn(dest.fragment, symbols[target])

    def test_chinese_content_and_citations(self):
        for item in self.news:
            self.assertIn(item["title"], self.words)
            article = self.pages[f'/zh/news/{item["slug"]}/'].source
            self.assertIn(self.words[item["title"]], article)
        for record in self.pubs:
            with self.subTest(slug=record["slug"]):
                if record["summary"]:
                    self.assertIn(record["summary"], self.words)
                for tag in [record["topic"], *record["tags"]]:
                    self.assertTrue(tag in self.words or tag == "DFTB", tag)
                english = self.pages[record["href"]].source
                chinese = self.pages["/zh" + record["href"]].source
                if record["doi"]:
                    self.assertIn(record["doi"], english)
                    self.assertIn(record["doi"], chinese)
                if record["abstract"]:
                    paragraphs = r'publication-abstract-heading">[^<]*</h2>(.*?)</section>'
                    self.assertEqual(re.search(paragraphs, english, re.S)[1],
                                     re.search(paragraphs, chinese, re.S)[1])

    def test_publication_filters_follow_archive_date_and_order(self):
        for url in ("/publication/", "/zh/publication/"):
            cards = re.findall(r'id="pub-([^"]+)" data-topic="[^"]+" data-year="(\d+)"', self.pages[url].source)
            expected = [(p["slug"], str(site.publication_sort_key(p)[0])) for p in self.pubs]
            self.assertCountEqual(cards, expected)
            self.assertEqual([x for x in cards if x[0] not in site.THESIS_SLUGS],
                             [x for x in expected if x[0] not in site.THESIS_SLUGS])

    def test_author_superscripts_follow_citations_in_both_languages(self):
        archive = {p["slug"]: p for p in self.pubs}
        selected = {p["slug"]: p for p in site.selected_publication_records()}

        def byline(markup):
            without_roles = re.sub(r'<sup class="jp-author-role" [^>]+>([#*])</sup>', r"\1", markup)
            self.assertNotRegex(without_roles, r"</?sup\b")
            return html.unescape(re.sub(r"<[^>]+>", "", without_roles)).replace(", ", ",").split(",")

        for prefix in ("", "/zh"):
            listing = self.pages[prefix + "/publication/"].source
            home = self.pages[prefix + "/"].source
            cards = dict(re.findall(r'<article [^>]*id="([^"]+)"[^>]*>.*?<p class="jp-pub-authors">(.*?)</p>',
                                    listing, re.S))
            for label in ("Equal contribution", "Corresponding author"):
                explanation = self.words[label] if prefix else label
                self.assertIn(f'aria-label="{explanation}"', listing)
                self.assertIn(f'aria-label="{explanation}"', home)
            for slug, pub in archive.items():
                with self.subTest(slug=slug, prefix=prefix):
                    names = pub["authors"].split(", ")
                    marks = [("#" if n in pub["equal_contributors"] else "") +
                             ("*" if n in pub["corresponding_authors"] else "") for n in names]
                    expected = [n + mark for n, mark in zip(names, marks)]
                    detail = self.pages[prefix + pub["href"]].source.split("</h1>", 1)[1].split("·</span>", 2)[1]
                    self.assertEqual(byline(detail.replace(">Others<", ">others<")), expected)
                    self.assertEqual(byline(cards["pub-" + slug]), expected)
                    if "related-pub-" + slug in cards:
                        self.assertEqual(byline(cards["related-pub-" + slug]), expected)
                    if slug in selected:
                        labels = selected[slug]["author_labels"]
                        short = [n + mark for n, mark in zip(labels, marks)]
                        self.assertEqual(byline(cards["selected-pub-" + slug]), short)
                        if prefix + pub["href"] in self.pages[prefix + "/"].refs:
                            authors = home.split(f'href="{prefix}{pub["href"]}"', 1)[1].split("<p>", 1)[1].split("</p>", 1)[0]
                            self.assertEqual(byline(authors), short)

    def test_cv_epsrc_project_uses_only_the_page_language(self):
        for prefix, project in (
            ("", "Contributed to the EPSRC-funded project Tailoring structure–property relationships in "
                 "metal halide perovskites at an atomistic level."),
            ("/zh", "参与英国工程与自然科学研究理事会（EPSRC）资助的项目：金属卤化物钙钛矿构效关系的原子尺度调控。"),
        ):
            page = self.pages[prefix + "/experience/"].source
            self.assertEqual(page.count("EPSRC"), 1)
            self.assertIn(f">{project}</p>", page)

    def test_cv_distinguishes_project_contributions_from_leadership(self):
        for prefix, heading, contributed, led in (
            ("", "Collaborative projects", "Contributed to ", "Led a Guangxi"),
            ("/zh", "合作项目", "参与", "主持广西"),
        ):
            cv = self.pages[prefix + "/experience/"].source
            section = cv.split(f"<h3>{heading}</h3>", 1)[1].split("</li>", 1)[0]
            entries = re.findall(r"<p[^>]*>(.*?)</p>", section)
            for name in ("EPSRC", "PHANTASTIC", "PeroCUBE", "POLLOC", "CSER"):
                with self.subTest(prefix=prefix, project=name):
                    entry, = [line for line in entries if name in line]
                    self.assertTrue(entry.startswith(contributed), entry)
            self.assertEqual(sum(line.startswith(led) for line in entries), 1)

    def test_cv_distinguishes_the_two_rennes_appointments(self):
        for prefix, visiting, postdoc, research in (
            ("", "Nov 2022–Oct 2026", "Nov 2022–Aug 2025", "first-principles calculations and experimental data"),
            ("/zh", "2022 年 11 月至 2026 年 10 月", "2022 年 11 月至 2025 年 8 月", "第一性原理计算和实验数据"),
        ):
            cv = self.pages[prefix + "/experience/"].source
            appointments = cv.split('class="jp-timeline"', 1)[1].split("</section>", 1)[0]
            self.assertIn(research, cv.split('id="research-profile"', 1)[1].split("</section>", 1)[0])
            self.assertIn(f'{visiting}</div><div><h3>' + ("客座研究员" if prefix else "Guest Researcher"), appointments)
            affiliation = "雷恩国立应用科学学院 FOTON 研究所" if prefix else "Institut FOTON, INSA Rennes"
            self.assertRegex(appointments, rf'{postdoc}</div><div><h3>[^<]*{affiliation}</h3>')
            for name in ("PyTorch", "GPUMD", "gnuplot", "ChemDraw"):
                self.assertIn(name, cv)

    def test_one_cv_download_per_language(self):
        uploads = site.ROOT / "uploads"
        for directory in (uploads, site.ROOT / "author" / "junke-jiang"):
            self.assertEqual(list(directory.glob("CV-Junke Jiang-*.pdf")), [])
        english_cv = (uploads / "resume.pdf").read_bytes()
        chinese_cv = (uploads / "resume-zh.pdf").read_bytes()
        self.assertTrue(english_cv.startswith(b"%PDF-"))
        self.assertTrue(chinese_cv.startswith(b"%PDF-"))
        self.assertNotEqual(english_cv, chinese_cv)
        downloads = ["/uploads/resume.pdf", "/uploads/resume-zh.pdf"]
        for prefix in ("", "/zh"):
            cv = self.pages[prefix + "/experience/"]
            self.assertEqual([ref for ref in cv.refs if ref.endswith(".pdf")],
                             downloads[::-1] if prefix else downloads)

    def test_cv_degrees_and_doctoral_appointments(self):
        for prefix, degrees, employment, doctorate, course in (
            ("", ("PhD in Applied Physics", "MSc in Mechatronic Engineering",
                  "BEng in Microelectronics Manufacturing Engineering"),
             "Sep 2017–Aug 2021", "Sep 2017–Oct 2021", "Finite Element Modeling"),
            ("/zh", ("应用物理学博士", "工学硕士（机械电子工程）", "工学学士（微电子制造工程）"),
             "2017 年 9 月至 2021 年 8 月", "2017 年 9 月至 2021 年 10 月", "有限元建模"),
        ):
            cv = self.pages[prefix + "/experience/"].source
            for label in (*degrees, "First Class Honours", "Research Associate", "Bálint Aradi", "Thomas Frauenheim"):
                self.assertIn(label, cv)
            role = "初级研究员" if prefix else "Junior Researcher"
            self.assertRegex(cv, rf'{employment}</div><div><h3><strong class="jp-cv-role">{role}</strong> · [^<]*NWO')
            york = "英国约克大学" if prefix else "University of York"
            self.assertIn(f'<h3><span class="jp-cv-role">Research Associate</span> · {york}</h3>', cv)
            if prefix:
                self.assertNotIn("Junior Researcher", cv)
            self.assertIn(doctorate + '</div><div><h3>' + ("博士研究人员" if prefix else "Doctoral Researcher"), cv)
            self.assertIn(f"<h2>{course}</h2>", self.pages[prefix + "/teaching/"].source)

    def test_cv_editorial_roles_link_to_local_news_and_matching_publisher(self):
        stories = ("nanomaterials-editorial-board-2025", "nanomaterials-special-issue-2024",
                   "micromachines-special-issue-2023")
        for prefix in ("", "/zh"):
            page = self.pages[prefix + "/experience/"].source
            section = page.split('id="editorial-and-reviewing"', 1)[1].split("</li>", 1)[0]
            self.assertIn("<h3>学术兼职</h3>" if prefix else "<h3>Academic Service</h3>", section)
            self.assertIn("Early Career Editorial Board Member", section)
            self.assertIn("青年编委" if prefix else "Guest Editor", section)
            self.assertIn("超过 50 种期刊" if prefix else "more than 50 journals", section)
            self.assertNotIn("Frontiers in Materials", section)
            for slug in stories:
                with self.subTest(prefix=prefix, slug=slug):
                    url = f"{prefix}/news/{slug}/"
                    publisher, = [ref for ref in self.pages[url].refs if ref.startswith("https://www.mdpi.com/")]
                    entry, = [p for p in section.split("</p>") if f'href="{url}"' in p]
                    self.assertIn(f'href="{publisher}"', entry)

    def test_tag_filters_count_archive_cards_only(self):
        expected = Counter(site.anchor_id(tag) for row in self.pubs if not site.is_thesis_record(row)
                           for tag in set(row["tags"]))
        for url in ("/publication/", "/zh/publication/"):
            with self.subTest(url=url):
                source = self.pages[url].source
                chips = re.findall(r'<a class="jp-tag" data-tag="([^"]+)"[^>]*>[^<]*<span>(\d+)</span>', source)
                self.assertCountEqual([(tag, int(count)) for tag, count in chips], expected.items())
                archive = source.split('id="publication-archive"', 1)[1]
                self.assertEqual(Counter(re.findall(r'<span class="jp-tag" data-tag="([^"]+)"', archive)), expected)

    def test_academic_profile_links(self):
        links = {
            "university-of-york": "https://www.york.ac.uk/physics-engineering-technology/people/?name_interests_filter=Junke%20Jiang",
            "researchgate": "https://www.researchgate.net/profile/Junke-Jiang?ev=hdr_xprf",
        }
        for prefix in ("", "/zh"):
            for path, count in (("/", 2), ("/experience/", 1)):
                page = self.pages[prefix + path]
                groups = page.source.split('class="jp-social-links"')[1:]
                self.assertEqual(len(groups), count, prefix + path)
                for group in groups:
                    profiles = group.split("</div>", 1)[0].split("</a>")
                    for icon, url in links.items():
                        with self.subTest(page=prefix + path, icon=icon):
                            anchor, = [a for a in profiles if f'href="{url}"' in a]
                            self.assertIn(f'href="/media/social-icons.svg#{icon}"', anchor)
                            self.assertIn('target="_blank" rel="noopener"', anchor)

    def test_profile_and_research_illustrations(self):
        images = [item["image"] for item in site.RESEARCH_DIRECTIONS]
        for prefix in ("", "/zh"):
            hero = self.pages[prefix + "/"].source.split('class="jp-hero jp-profile"', 1)[1].split("</section>", 1)[0]
            self.assertIn(site.CURRENT_TITLE, hero)
            self.assertIn('href="#contact"', hero)
            self.assertNotIn(site.CURRENT_EMAIL, hero)
            for url in ("/", "/research/", "/projects/"):
                with self.subTest(url=prefix + url):
                    actual = self.pages[prefix + url].images
                    self.assertEqual([src for src in actual if src.startswith("/media/research/")], images)

    def test_research_directions_match_across_home_cv_and_research(self):
        anchors = [
            "efficient-electronic-structure-methods",
            "grain-boundary-defects-and-machine-learning-force-fields",
            "perovskite-stability-phase-transitions-and-formation",
            "optoelectronic-and-dielectric-properties",
        ]
        self.assertEqual([item["id"] for item in site.RESEARCH_DIRECTIONS], anchors)
        for prefix in ("", "/zh"):
            target = prefix + "/research/#"
            for url in ("/", "/experience/"):
                refs = self.pages[prefix + url].refs
                self.assertEqual([ref for ref in refs if ref.startswith(target)], [target + key for key in anchors])
            cv = self.pages[prefix + "/experience/"].source
            self.assertLess(cv.index('id="research-profile"'), cv.index('class="jp-timeline"'))
            for item in site.RESEARCH_DIRECTIONS:
                title = self.words[item["title"]] if prefix else item["title"]
                self.assertIn(f'>{title}</a>', cv)
                for url in ("/research/", "/projects/"):
                    page = self.pages[prefix + url]
                    self.assertIn(f"<h2>{title}</h2>", page.source)
                    for label, href in item["links"]:
                        self.assertIn(prefix + href, page.refs)
                        self.assertIn(self.words[label] if prefix else label, page.source)

    def test_home_leads_with_both_dftb_papers(self):
        for prefix in ("", "/zh"):
            papers = [link for link in self.pages[prefix + "/"].refs
                      if re.fullmatch(prefix + r"/publication/[^/]+/", link)]
            self.assertEqual(papers[:2], [prefix + "/publication/jiang-2026-constructing/",
                                          prefix + "/publication/jiang-2025-flexible/"])
            self.assertEqual(len(set(papers)), 5)

    def test_visitor_map_is_bilingual_and_local_to_the_two_views(self):
        for prefix, title in (("", "Visitor Map"), ("/zh", "访客地图")):
            home = self.pages[prefix + "/"]
            detail = self.pages[prefix + "/visitors/"]
            self.assertIn(prefix + "/visitors/", home.refs)
            self.assertIn(prefix + "/#visitor-map", detail.refs)
            self.assertIn('<details class="jp-vision" open>', home.source)
            self.assertIn('<h1 class="jp-title">' + title + '</h1>', detail.source)
            self.assertNotIn('property="article:', detail.source)
            self.assertNotIn('class="jp-days"', home.source)
            self.assertIn('class="jp-days"', detail.source)
            for view in (home, detail):
                self.assertEqual(view.refs.count("/css/visitors.css"), 1)
                self.assertEqual(view.source.count('class="jp-world"'), 1)
                self.assertIn('class="jp-visit-data" hidden', view.source)
                self.assertNotIn("/media/visitor-atlas.json", view.refs)
            self.assertNotIn("/css/visitors.css", self.pages[prefix + "/publication/"].refs)

    def test_visitor_atlas_has_valid_land_and_region_coordinates(self):
        atlas = json.loads(site.read("media/visitor-atlas.json"))
        self.assertTrue({"GB", "CN", "US", "NL", "DE", "FR"} <= atlas["regions"].keys())
        self.assertNotIn("ZZ", atlas["regions"])
        self.assertEqual(len(atlas["regions"]), 250)
        for key, (x, y) in atlas["regions"].items():
            self.assertRegex(key, "^[A-Z]{2}$")
            self.assertTrue(-180 <= x <= 180 and -90 <= y <= 90)
        for row in atlas["rows"]:
            self.assertEqual(len(row), 2 * len(atlas["rows"]))
            self.assertFalse(set(row) - {" ", "."})
        self.assertIn(".", "".join(atlas["rows"]))

    def test_search_and_sitemap(self):
        search = json.loads(site.read("profile-search.json"))
        indexed = [row[0] for row in search]
        self.assertCountEqual(indexed, [url for url in self.urls if url != "/projects/"] + ["/#contact"])
        matches = {row[0]: row[4] for row in search}
        self.assertIn("晶界", matches["/research/"])
        self.assertIn("Eindhoven", matches["/experience/"])
        self.assertIn("晶界", matches["/experience/"])
        self.assertIn("有限元", matches["/teaching/"])
        self.assertFalse([row[0] for row in search if "@" in " ".join(row)])
        root = ElementTree.parse(site.ROOT / "sitemap.xml")
        urls = Counter(node.text for node in root.findall(".//{*}loc"))
        for page in self.pages.values():
            self.assertEqual(urls[page.canonical], 1, page.canonical)
        self.assertEqual(sum(n for u, n in urls.items() if u.startswith(site.SITE_URL + "/zh/")), len(self.urls) - 1)

    def test_article_layout_is_repeatable(self):
        for i, paper in enumerate(self.pubs):
            original = profile.page_body(self.pages[paper["href"]].source)
            updated = profile.article_layout(original, self.pubs, i)
            self.assertEqual(updated, profile.article_layout(updated, self.pubs, i))


if __name__ == "__main__":
    unittest.main()
