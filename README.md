# JunkeJiang.github.io

A personal academic website for Junke Jiang. The site is based on the [theme-academic-cv theme](https://github.com/HugoBlox/theme-academic-cv) and was published with Hugo Blox Builder.

This repository contains the generated static site rather than the Hugo source tree. Its main pages are:

- `index.html` — homepage, research vision, selected publications, and contact.
- `research/index.html` — four research directions and methods, mirrored at `projects/index.html`.
- `news/index.html` and `news/*/index.html` — news archive and individual news pages.
- `publication/index.html` — selected publications plus the existing generated publication archive.
- `experience/index.html` — academic CV content adapted from the latest Chinese CV.
- `teaching/index.html` — teaching and future supervision interests.
- `visitors/index.html` — aggregate visitor geography and activity, linked from the homepage below Contact.
- `css/profile-polish.css` — site-specific layout and typography refinements layered on top of Hugo Blox.
- `tools/update_academic_site.py` — helper script used to apply the current static-page updates.

If the Hugo source files are restored later, prefer editing the source content and regenerating the site instead of editing the generated HTML directly.

## Bilingual Profile

The original paths are English. Each profile, news and reviewed publication page has a Simplified Chinese counterpart under `/zh/`. The language link works without JavaScript. With JavaScript enabled, it also carries over the current fragment and publication filters.

1. Edit the English source in `tools/update_academic_site.py`, `tools/news.json` or the reviewed publication sources below. Do not edit the generated Chinese HTML or `profile-search.json` by hand.
2. Add translations to `tools/profile_zh.json` using exact English text nodes as keys, including punctuation. For linked news prose, translate the text before, inside and after the link separately. The generator derives the Chinese archive excerpt from those same translations. Preserve citation titles, authors, journal names and original abstracts.
3. Regenerate and test from the repository root, then preview `/` and `/zh/` on the local server:

```sh
python3 tools/update_academic_site.py
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m http.server 8765 --bind 127.0.0.1
```

`tools/profile_pages.py` builds the common page layout, language links, Chinese mirrors, sitemap entries and local search index. `js/profile.js` adds search, publication filters and theme switching. The local Source Serif 4 font and Lucide icons are distributed with their licences in `dist/font/` and `media/`. The decorative homepage background is separate from the original figures in `media/research/`.

## Visitor Map

Preview `/#visitor-map`, `/visitors/` and their `/zh/` equivalents. Only loopback hosts use labelled sample data. The homepage loads the atlas when expanded. Only the production site uses the Cloudflare Worker configured in `js/profile.js`. See [setup, tests and data retention](tools/visitor-worker/README.md).

## News Updates

`tools/news.json` stores reviewed news in display order. Each item has a stable `slug`, a `title`, an ISO `date` and `body_html`. Use `YYYY-MM` for the archive month, or `YYYY-MM-DD` if the news publication day is known. The archive, detail heading and search results all display the month and year. Put confirmed event dates or ranges in the opening sentence, not in a separate date label. Never invent a day.

`python3 tools/update_academic_site.py` builds `/news/` and every `/news/<slug>/` detail page using the existing site header and footer, adds News between Research and Publications throughout the site, and registers the pages in the sitemap. The full news list is no longer part of the homepage. Each list item opens its local detail page, which has an archive link and older/newer navigation. New pages do not inherit the template's old CV/article dates or structured metadata.

No placeholder photos, videos, or expanded event accounts are generated. Author-supplied figures, photographs, captions, and video embeds can be added later inside the article content. The scoped news styles constrain future images and videos without changing publication-card styles. Run `python3 -m unittest discover -s tools -p 'test_*.py'` for news and publication regression checks.

## Publication Updates

`tools/publication_metadata_enriched.csv` and `tools/publication_assets_review.csv` are the reviewed sources of truth. Preserve their manually edited values and exclusions. For a new paper, add its approved metadata row, asset row, and internal `publication/<slug>/cite.bib`. The citation file stores full authors and journal details; optional `keywords` (semicolon-separated) and `summary` fields store reviewed tags and an original short description, not a publisher abstract.

Record author roles once in the internal citation file, never in the author names or the abbreviated selected list. Use the exact displayed names from the citation, separated by semicolons. For example:

```bibtex
  equal_contributors = {Jianing Duan; Junke Jiang},
  corresponding_authors = {Zhaoxin Wu; Jun Xi},
```

The generator adds superscript `#` (equal contribution) and `*` (corresponding author) to both language versions of the homepage, publication lists and detail pages. It matches roles to full names before applying selected-publication abbreviations. Keep those abbreviations in citation order. Check the published author notes or supporting information; for older records, the author's CV and explicit DOI-matched OpenAlex correspondence flags supplement the publisher data. A missing flag is not evidence that no author had that role. Omit unverified roles and never infer them from author order. Articles added only to the reviewed archive metadata do not become selected publications or news entries.

Run `python3 tools/update_academic_site.py` to create missing detail pages using the existing Hugo Blox wrapper, refresh the archive and related papers, and synchronize the publication feed and sitemap. The asset CSV is merged without replacing reviewed values or custom columns. Internal citation files are never linked as public downloads.

`tools/enrich_publication_metadata.py` now fills only missing date/URL fields in the reviewed metadata file. It preserves the cleaned record set, existing dates, custom columns, and abstracts, including intentionally blank abstracts. It does not import removed records from the older review CSV.

Run `python3 -m unittest discover -s tools -p 'test_publication_updates.py'` for the publication-generation regression checks.

The October 2026 additions are documented in `tools/publication_profile_review.csv`, including publisher/DOI verification sources and the distinction between online-first and final issue dates. New papers use the neutral fallback thumbnail until an author-supplied or reuse-permitted figure is provided. The 2026 bromide paper links to the author-confirmed parameter repository at https://github.com/JunkeJiang/perov. The 2025 iodide paper retains its separate releases and Zenodo links; the iodide dataset is not attributed to the bromide paper.

`tools/publication_cover_review.csv` records exact issue-cover sources and blocked or unavailable cases. `python3 tools/download_publication_covers.py` (requires Pillow) downloads only entries explicitly marked `verified_issue_cover`, converts them to compact PNGs, and merges their paths and credits into the asset CSV. Existing publication images, including curated alternative paths, are never overwritten. Regenerate the site afterwards. Issue covers are not presented as article-specific artwork; image credits appear on the detail page. Publisher availability is not a reuse license: check the review notes and obtain permission before publishing any cover whose reuse rights remain unverified.

## License
The theme is available as open source under the terms of the [MIT License](https://github.com/alshedivat/al-folio/blob/main/LICENSE).
