"""Checks for the independent news archive, detail pages, and shared navigation."""

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import update_academic_site as site


class NewsUpdateTests(unittest.TestCase):
    def test_news_is_between_research_and_publications(self):
        self.assertEqual([label for label, _ in site.NAV_ITEMS], ["Home", "Research", "News", "Publications", "CV", "Teaching", "Contact"])
        for path in ("news/index.html", "news/chasam-school-2026/index.html"):
            self.assertTrue(site.active_for(path, "/news/"))
            self.assertIn('class="nav-link active" href=/news/>News</a>', site.nav_html(path))
            self.assertFalse(site.active_for(path, "/"))
        self.assertFalse(site.active_for("publication/index.html", "/news/"))

    def test_home_no_longer_contains_the_news_section(self):
        home = site.home_body()
        self.assertNotIn('id="news"', home)
        self.assertNotIn("CHASAM 2026", home)
        for content in ('id="papers"', 'id="contact"', "Research Directions"):
            self.assertIn(content, home)

    def test_each_archive_row_is_one_clickable_local_story(self):
        records = site.news_records()
        body = site.news_body()
        self.assertEqual(len({record["slug"] for record in records}), len(records))
        self.assertEqual(body.count('<article class="jp-news-row">'), len(records))
        for record in records:
            self.assertEqual(body.count(f'href="/news/{record["slug"]}/"'), 1)
            self.assertIn(f'id="news-title-{record["slug"]}"', body)
            self.assertIn(record["date_label"], body)
        self.assertNotIn('href="/publication/', body)

    def test_story_rows_do_not_contain_nested_links(self):
        class LinkParser(HTMLParser):
            depth = 0
            nested = False

            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    self.nested = self.nested or self.depth > 0
                    self.depth += 1

            def handle_endtag(self, tag):
                if tag == "a":
                    self.depth -= 1

        parser = LinkParser()
        parser.feed(site.news_body())
        self.assertFalse(parser.nested)
        self.assertEqual(parser.depth, 0)

    def test_detail_pages_keep_original_copy_and_previous_next_links(self):
        records = site.news_records()
        for index, record in enumerate(records):
            body = site.news_detail_body(record, records)
            self.assertIn(record["body_html"], body)
            self.assertIn('href="/news/"', body)
            if index > 0:
                self.assertIn(f'href="/news/{records[index - 1]["slug"]}/"', body)
            if index + 1 < len(records):
                self.assertIn(f'href="/news/{records[index + 1]["slug"]}/"', body)
            self.assertEqual("Newer news" in body, index > 0)
            self.assertEqual("Older news" in body, index + 1 < len(records))

    def test_monthly_labels_match_in_archive_detail_and_search(self):
        search = {row[0]: row for row in json.loads(site.read("profile-search.json"))}
        records = site.news_records()
        for prefix, column in (("", 3), ("zh/", 5)):
            archive = site.read(prefix + "news/index.html")
            self.assertNotIn(site.RETIRED_NEWS_SLUG, archive)
            for record in records:
                slug = record["slug"]
                month = record["date"][:7]
                day = datetime.strptime(month, "%Y-%m")
                label = f"{day.year}年{day.month}月" if prefix else day.strftime("%B %Y")
                url = f"/news/{slug}/"
                with self.subTest(prefix=prefix, slug=slug):
                    markup = f'<time datetime="{month}">{label}</time>'
                    self.assertIn(markup, archive.split(f'href="/{prefix}news/{slug}/"', 1)[1].split("</a>", 1)[0])
                    self.assertIn(markup, site.read(prefix + url.lstrip("/") + "index.html"))
                    self.assertEqual(search[url][column], label)

    def test_dates_and_nobel_credit_in_news_copy(self):
        news = {row["slug"]: row for row in site.news_records()}
        self.assertEqual(news["christmas-dinner-2026"]["date"], "2026-12-13")
        self.assertEqual(news["acs-energy-letters-photostability-2026"]["date"], "2026-01")
        self.assertEqual(news["iodide-perovskite-dftb-parameters-2025"]["date"], "2025-02")
        for slug, start in (
            ("christmas-dinner-2026", "On 13 December 2026"),
            ("nanomaterials-editorial-board-2025", "On 11 September 2025"),
            ("emrs-spring-meeting-strasbourg-2025", "From 26 to 30 May 2025"),
            ("nanomaterials-special-issue-2024", "17 April 2024"),
            ("matsus-barcelona-2024", "From 4 to 8 March 2024"),
            ("gdr-name-rennes-2023", "From 8 to 10 November 2023"),
            ("micromachines-special-issue-2023", "28 April 2023"),
        ):
            self.assertTrue(site.news_plain_text(news[slug]["body_html"]).startswith(start), slug)
        for prefix, award in (("", "2023 Nobel Prize in Chemistry"), ("zh/", "2023 年诺贝尔化学奖")):
            page = site.read(prefix + "news/matsus-barcelona-2024/index.html")
            caption = page.split("<figcaption", 1)[1].split("</figcaption>", 1)[0]
            self.assertIn("Moungi G. Bawendi", caption)
            self.assertIn(award, caption)

    def test_plain_text_preview_preserves_link_and_emphasis_spacing(self):
        self.assertEqual(site.news_plain_text('<p>Published in <em>Nano Letters</em>.</p><p>Read <a href="/">more</a>.</p>'), "Published in Nano Letters. Read more.")

    def test_figures_and_captions_do_not_change_archive_excerpts(self):
        body = '<p>Original news.</p><figure><a href="/photo.jpg"><img src="/photo.jpg" alt="Photo"></a><figcaption>Photo caption.</figcaption></figure><p>Another paragraph.</p>'
        self.assertEqual(site.news_plain_text(body), "Original news. Another paragraph.")
        caption = "CHASAM 2026 group photograph."
        records = site.news_records()
        item = next(record for record in records if record["slug"] == "chasam-school-2026")
        self.assertIn(caption, site.news_detail_body(item, records))
        self.assertNotIn(caption, site.news_body())

    def test_invalid_or_duplicate_records_fail_before_writing_pages(self):
        item = {"slug": "valid-news", "title": "Title", "date": "2026-01", "body_html": "<p>News.</p>"}
        cases = [[item, item], [{**item, "slug": "../outside"}], [{**item, "body_html": ""}]]
        cases.extend([[{**item, "date": value}] for value in ("", "2026", "2026-13", "2026-02-29")])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "news.json"
            with patch.object(site, "NEWS_DATA_JSON", path):
                for records in cases:
                    with self.subTest(records=records):
                        path.write_text(json.dumps(records))
                        with self.assertRaises(ValueError):
                            site.news_records()

    def test_news_metadata_removes_inherited_cv_dates_and_article_schema(self):
        source = '<head><meta property="article:published_time" content="2025-06-06T00:00:00Z"><meta property="article:modified_time" content="2025-06-06T00:00:00Z"><meta property="og:updated_time" content="2026-05-03"><script type=application/ld+json>{"@type":"ScholarlyArticle"}</script></head>'
        for record in [None] + site.news_records():
            output = site.news_page_metadata(source, record)
            self.assertNotIn("2025-06-06", output)
            self.assertNotIn("2026-05-03", output)
            self.assertNotIn("ScholarlyArticle", output)
            schema = json.loads(output.split('type="application/ld+json">', 1)[1].split('</script>', 1)[0])
            if record and len(record["date"]) == 10:
                self.assertEqual(schema["datePublished"], record["date"])
            else:
                self.assertNotIn("datePublished", schema)
            self.assertIn('"@type":"BlogPosting"' if record else '"@type":"CollectionPage"', output)
            self.assertEqual(site.news_page_metadata(output, record), output)

    def test_news_generation_reuses_header_footer_and_is_repeatable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            template = root / "experience/index.html"
            template.parent.mkdir()
            template.write_text('<html><head><title>CV</title><meta name=description content="CV"><link rel=canonical href=https://junkejiang.com/experience/></head><body><header>' + site.nav_html("experience/index.html") + '</header><div class=page-body>Old CV</div><div class=page-footer>Shared footer</div></body></html>')
            with patch.object(site, "ROOT", root):
                site.generate_news_pages()
                first = {path: path.read_bytes() for path in (root / "news").rglob("index.html")}
                retired = root / "news" / site.RETIRED_NEWS_SLUG / "index.html"
                self.assertEqual(len(first), 2 + len(site.news_records()))
                for prefix in ("", "zh/"):
                    redirect = (root / prefix / retired.relative_to(root)).read_text()
                    self.assertIn('content="noindex"', redirect)
                    self.assertIn(f'url=/{prefix}news/#news-title-emrs-spring-meeting-strasbourg-2025"', redirect)
                for path in first:
                    if path == retired:
                        continue
                    text = path.read_text()
                    self.assertIn("Shared footer", text)
                    self.assertIn('class="nav-link active" href=/news/>News</a>', text)
                    self.assertIn(site.PROFILE_STYLESHEET, text)
                    self.assertIn('href=https://junkejiang.com/' + path.parent.relative_to(root).as_posix() + '/', text)
                    self.assertNotIn("Old CV", text)
                site.generate_news_pages()
                self.assertEqual(first, {path: path.read_bytes() for path in first})

    def test_news_sitemap_additions_preserve_existing_entries_without_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sitemap = root / "sitemap.xml"
            original = '<url><loc>https://junkejiang.com/</loc><lastmod>2026-05-03</lastmod></url>'
            retired = f"<url><loc>{site.SITE_URL}/news/{site.RETIRED_NEWS_SLUG}/</loc></url>"
            sitemap.write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + original + retired + '</urlset>')
            with patch.object(site, "ROOT", root):
                site.sync_news_sitemap_entries()
                first = sitemap.read_bytes()
                site.sync_news_sitemap_entries()
            self.assertEqual(sitemap.read_bytes(), first)
            self.assertIn(original, sitemap.read_text())
            document = ET.fromstring(sitemap.read_text())
            urls = [item.text for item in document.findall("{*}url/{*}loc")]
            self.assertEqual(set(urls), {
                "https://junkejiang.com/",
                "https://junkejiang.com/news/",
                *(f'https://junkejiang.com/news/{record["slug"]}/' for record in site.news_records()),
            })
            self.assertEqual(len(set(urls)), len(urls))

    def test_news_photos_only_appear_in_the_assigned_stories(self):
        class ImageParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.images = []

            def handle_starttag(self, tag, attrs):
                if tag == "img":
                    self.images.append(dict(attrs))

        expected = {
            "christmas-dinner-2026": [("/media/news/christmas-dinner-2026/christmas-lights.jpg", "1706", "1280")],
            "chasam-school-2026": [("/media/news/chasam-school-2026/group-photo.jpg", "1600", "1200")],
            "university-of-york-2026": [("/media/news/university-of-york-2026/lakeside-view.jpg", "1919", "1080")],
            "nanomaterials-editorial-board-2025": [
                ("/media/news/nanomaterials-editorial-board-2025/welcome.png", "1200", "630"),
                ("/media/news/nanomaterials-editorial-board-2025/profile.png", "1556", "346"),
            ],
            "nanomaterials-special-issue-2024": [
                ("/media/news/nanomaterials-special-issue-2024/guest-editors.png", "1935", "813"),
            ],
            "matsus-barcelona-2024": [
                ("/media/news/matsus-barcelona-2024/bawendi-quantum-dots.jpg", "2275", "1280"),
                ("/media/news/matsus-barcelona-2024/herz-energy-materials.jpg", "2275", "1280"),
                ("/media/news/matsus-barcelona-2024/barcelona-harbour.jpg", "2275", "1280"),
            ],
            "micromachines-special-issue-2023": [
                ("/media/news/micromachines-special-issue-2023/guest-editors.png", "1935", "813"),
            ],
            "gdr-name-rennes-2023": [("/media/news/gdr-name-rennes-2023/rennes-talk.png", "1280", "960")],
            "xian-visit-2024": [
                ("/media/news/xian-visit-2024/xian-at-night.png", "685", "735"),
                ("/media/news/xian-visit-2024/shaanxi-dinner.jpg", "1706", "1280"),
            ],
            "emrs-fall-meeting-warsaw-2023": [
                ("/media/news/emrs-fall-meeting-warsaw-2023/with-prof-tao.jpg", "2281", "1280"),
                ("/media/news/emrs-fall-meeting-warsaw-2023/palace-of-culture-and-science.jpg", "720", "1280"),
            ],
        }
        records = site.news_records()
        self.assertNotIn("<img", site.news_body())
        for record in records:
            body = site.news_detail_body(record, records)
            parser = ImageParser()
            parser.feed(body)
            with self.subTest(slug=record["slug"]):
                self.assertEqual(
                    [(image["src"], image["width"], image["height"]) for image in parser.images],
                    expected.get(record["slug"], []),
                )
                for image in parser.images:
                    self.assertTrue(image["alt"])
                    self.assertEqual(image["loading"], "lazy")
                    self.assertTrue((site.ROOT / image["src"].lstrip("/")).is_file())
            for tag in ("<video", "<iframe"):
                self.assertNotIn(tag, body)


if __name__ == "__main__":
    unittest.main()
