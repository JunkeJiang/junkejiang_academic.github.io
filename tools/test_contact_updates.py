"""Keep the work address readable without publishing a direct mailto link."""

import unittest

import update_academic_site as site


class ContactUpdateTests(unittest.TestCase):
    def test_homepage_hero_links_to_contact_without_exposing_email(self):
        hero = site.home_body().split("</section>", 1)[0]
        self.assertIn('href="#contact">Contact</a>', hero)
        self.assertNotIn(site.CURRENT_EMAIL, hero)
        self.assertNotIn("mailto:", hero)

    def test_homepage_keeps_one_work_email_with_research_scope(self):
        body = site.home_body()
        contact = body.split('id="contact"', 1)[1]
        self.assertEqual(body.count(site.PUBLIC_EMAIL), 1)
        self.assertIn(f'Work email: <span>{site.PUBLIC_EMAIL}</span>', contact)
        self.assertNotIn(site.CURRENT_EMAIL, body)
        for topic in ("research collaborations", "academic enquiries", "efficient electronic-structure methods",
                      "energy materials", "machine-learning interatomic potentials",
                      "or related topics", "collaborations with experimental researchers"):
            self.assertIn(topic, contact)

    def test_bilingual_contact_and_cv_display_only_masked_address(self):
        for prefix in ("", "zh/"):
            for path in ("index.html", "experience/index.html"):
                with self.subTest(page=prefix + path):
                    page = site.read(prefix + path)
                    self.assertEqual(page.count("junke.jiang [at] york.ac.uk"), 1)
                    self.assertNotIn(site.CURRENT_EMAIL, page)

    def test_legacy_links_go_to_contact_and_share_links_keep_working(self):
        share = 'href="mailto:?subject=Paper"'
        for address in (site.OLD_EMAIL, site.CURRENT_EMAIL):
            source = f'<a href="mailto:{address}">{address}</a><a {share}>Email</a>'
            expected = f'<a href="/#contact">{site.PUBLIC_EMAIL}</a><a {share}>Email</a>'
            self.assertEqual(site.mask_contact_email(source), expected)
            self.assertEqual(site.mask_contact_email(expected), expected)

    def test_public_site_omits_raw_work_email(self):
        # GitHub Pages publishes the tools directory alongside the HTML.
        address = site.CURRENT_EMAIL.lower().encode()
        for path in site.ROOT.rglob("*"):
            if path.suffix not in {".html", ".xml", ".json", ".js", ".py", ".bak", ".csv", ".md"}:
                continue
            if any(part.startswith(".") or part == "node_modules" for part in path.relative_to(site.ROOT).parts):
                continue
            with self.subTest(path=path):
                self.assertEqual(path.read_bytes().lower().count(address), 0)


if __name__ == "__main__":
    unittest.main()
