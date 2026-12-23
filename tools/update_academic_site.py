from __future__ import annotations

import csv
import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, quote_plus, urlsplit

if __package__:
    from . import profile_pages
else:
    import profile_pages


ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://junkejiang.com"
TODAY = "2026-05-03"
CURRENT_TITLE = "Research Associate"
CURRENT_EMAIL = "junke.jiang" + "@" + "york.ac.uk"
PUBLIC_EMAIL = CURRENT_EMAIL.replace("@", " [at] ")
OLD_EMAIL = "junke.jiang@" + "insa-rennes.fr"
OLD_TITLE = "Associate " + "Research " + "Fellow"
PUBLICATION_METADATA_CSV = ROOT / "tools" / "publication_metadata_enriched.csv"
PUBLICATION_REVIEW_CSV = ROOT / "tools" / "publication_date_review.csv"
PUBLICATION_ASSETS_REVIEW_CSV = ROOT / "tools" / "publication_assets_review.csv"
PUBLICATION_FALLBACK_THUMB = "/media/publications/fallback/publication-thumbnail.svg"
SITE_ICON = "/media/icon_hu_645fa481986063ef.png"
PROFILE_STYLESHEET = "/css/profile-polish.css?v=profile-2"
NEWS_DATA_JSON = ROOT / "tools" / "news.json"
RETIRED_NEWS_SLUG = "conference-presentations-2024-2025"
DFTB_GITHUB_RELEASES = "https://github.com/dftbparams/perov/releases"
DFTB_ZENODO_RECORD = "https://zenodo.org/records/14778741"
DFTB_BROMIDE_REPOSITORY = "https://github.com/JunkeJiang/perov"
THESIS_SLUGS = {"jiang-2021-stabilizing"}
CURATED_LOCAL_PUBLICATION_SLUGS = {
    "caiazzo-2021-effect",
    "duan-2026-photostability",
    "geng-2025-bidentate",
    "liu-2020-near",
    "tao-2019-absolute",
}
DFTB_RESOURCE_SLUGS = {
    "jiang-2025-flexible",
}
REMOVED_PUBLICATION_SLUGS = {
    "jiang-2024-flexible",
    "jiang-2023-flexible",
    "thebaud-2024-extending",
    "xianping-2016-ab",
    "xianping-2016-electrical",
}


NAV_ITEMS = [
    ("Home", "/"),
    ("Research", "/research/"),
    ("News", "/news/"),
    ("Publications", "/publication/"),
    ("CV", "/experience/"),
    ("Teaching", "/teaching/"),
    ("Contact", "/#contact"),
]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def write(path: str, text: str) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def active_for(path: str, href: str) -> bool:
    if href == "/":
        return path == "index.html"
    if href == "/research/":
        return path.startswith("research/") or path.startswith("projects/")
    if href == "/news/":
        return path.startswith("news/")
    if href == "/publication/":
        return path.startswith("publication/") or path.startswith("publication_types/")
    if href == "/experience/":
        return path.startswith("experience/")
    if href == "/teaching/":
        return path.startswith("teaching/")
    return False


def nav_html(path: str) -> str:
    items = []
    for label, href in NAV_ITEMS:
        klass = "nav-link active" if active_for(path, href) else "nav-link"
        current = 'aria-current="page" ' if active_for(path, href) else ""
        items.append(f'<li class=nav-item><a {current}class="{klass}" href={href}>{label}</a></li>')
    return '<ul id=nav-menu>' + "".join(items) + "</ul>"


def mask_contact_email(s: str) -> str:
    """Point legacy email icons to Contact without changing recipient-free share links."""
    s = s.replace(OLD_EMAIL, CURRENT_EMAIL)
    if CURRENT_EMAIL not in s:
        return s
    s = s.replace(f"mailto:{CURRENT_EMAIL}", "/#contact")
    s = s.replace('aria-label="at-symbol"', 'aria-label="Contact"')
    s = s.replace('aria-label=At-Symbol', 'aria-label=Contact')
    s = s.replace('title="E-mail Me"', 'title="Contact"')
    return s.replace(CURRENT_EMAIL, PUBLIC_EMAIL)


def update_nav_and_shared_head(s: str, path: str) -> str:
    stylesheet = PROFILE_STYLESHEET
    s = re.sub(r"<ul id=nav-menu\b.*?</ul>", nav_html(path), s, count=1, flags=re.S)
    if "/css/profile-polish.css" not in s:
        s = s.replace("</head>", "<link rel=stylesheet href=/css/profile-polish.css></head>", 1)
    s = re.sub(
        r'''href=(?:"/css/profile-polish\.css(?:\?[^"\s>]*)?"|'/css/profile-polish\.css(?:\?[^'\s>]*)?'|/css/profile-polish\.css(?:\?[^\s>]*)?)''',
        f'href="{stylesheet}"', s,
    )
    s = s.replace('@GetResearchDev', '@junke_jiang')
    s = s.replace("© 2025 Junke Jiang", "© 2026 Junke Jiang")
    s = s.replace(OLD_TITLE, CURRENT_TITLE)
    s = mask_contact_email(s)
    s = remove_public_citation_links(s)
    s = normalize_site_icons(s)
    return s


def normalize_site_icons(s: str) -> str:
    """Use the curated personal icon for favicons, previews, feeds, and schema logos."""
    escaped_site_icon = html.escape(SITE_ICON)
    s = re.sub(r'(?<=href=)(["\']?)/media/icon_hu_[^"\'\s>]+\.png(["\']?)', rf'\1{escaped_site_icon}\2', s)
    s = re.sub(r'(?<=content=)(["\']?)(?:https?://[^/"\']+)?/media/icon_hu_[^"\'\s>]+\.png(["\']?)', rf'\1{SITE_URL}{escaped_site_icon}\2', s)
    s = re.sub(r'("url":\s*")https?://[^"]*/media/icon_hu_[^"]+\.png', rf'\1{SITE_URL}{SITE_ICON}', s)
    s = re.sub(r"(?<=<url>)https?://[^<]*/media/icon_hu_[^<]+\.png(?=</url>)", f"{SITE_URL}{SITE_ICON}", s)
    return s


def remove_public_citation_links(s: str) -> str:
    bib_link = re.compile(
        r'<a\b(?=[^>]*href=(?:"[^"]*(?:cite\.bib|junkejiang\.bib)"|[^\s>]*(?:cite\.bib|junkejiang\.bib)))[^>]*>.*?</a>',
        flags=re.S | re.I,
    )
    s = bib_link.sub("", s)
    s = re.sub(r"<div class=mt-3><div>\s*</div></div>", "", s)
    s = re.sub(r'<div class="flex flex-wrap space-x-3">\s*</div>', "", s)
    return s


def remove_removed_publication_references(s: str) -> str:
    """Strip stale public links to publication records removed from the CSV source of truth."""
    for slug in REMOVED_PUBLICATION_SLUGS:
        link_target = rf'(?:https://junkejiang\.com)?/publication/{re.escape(slug)}/?'
        href_pattern = rf'href=(?:"{link_target}"|\'{link_target}\'|{link_target})'
        s = re.sub(
            rf'<li\b[^>]*>\s*<a\b(?=[^>]*{href_pattern})[^>]*>.*?</a>\s*</li>',
            "",
            s,
            flags=re.S,
        )
        s = re.sub(
            rf'<a\b(?=[^>]*{href_pattern})[^>]*>.*?</a>',
            "",
            s,
            flags=re.S,
        )
    return s


def update_meta(s: str, title: str, description: str, url_path: str) -> str:
    url = f"{SITE_URL}{url_path}"
    esc_desc = html.escape(description, quote=True)
    esc_title = html.escape(title, quote=True)
    s = re.sub(r"<title>.*?</title>", f"<title>{esc_title}</title>", s, count=1, flags=re.S)
    s = re.sub(
        r'<meta name=description content(?:="[^"]*")?>',
        f'<meta name=description content="{esc_desc}">',
        s,
        count=1,
    )
    s = re.sub(r'<link rel=alternate hreflang=en-us href=[^>]+>', f'<link rel=alternate hreflang=en-us href={url}>', s, count=1)
    s = re.sub(r'<link rel=canonical href=[^>]+>', f'<link rel=canonical href={url}>', s, count=1)
    s = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc_title}">', s, count=1)
    s = re.sub(r'<meta property="og:description" content(?:="[^"]*")?>', f'<meta property="og:description" content="{esc_desc}">', s, count=1)
    s = re.sub(r'<meta property="og:updated_time" content="[^"]*">', f'<meta property="og:updated_time" content="{TODAY}T00:00:00+00:00">', s, count=1)
    return s


def replace_body(s: str, body: str) -> str:
    pattern = re.compile(r'<div class=(?:"page-body[^"]*"|page-body)[^>]*>.*?(?=<div class=page-footer>)', re.S)
    if not pattern.search(s):
        raise ValueError("Could not find page body")
    return pattern.sub(body, s, count=1)


def publication_html(pub: dict[str, object]) -> str:
    title = html.escape(pub["title"])
    if pub.get("href"):
        title = f'<a href="{html.escape(pub["href"])}">{title}</a>'
    authors = publication_authors_html(pub)
    venue = html.escape(pub["venue"])
    note = html.escape(pub.get("note", ""))
    doi = pub.get("doi", "")
    link = f'<a href="{doi}" target="_blank" rel="noopener">DOI</a>' if doi else ""
    note_html = f"<p>{note}</p>" if note else ""
    return (
        '<article class="jp-publication">'
        f'{publication_thumbnail(pub)}<div>'
        f"<h3>{title}</h3>"
        f"<p>{authors}</p>"
        f"<p><em>{venue}</em>{(' · ' + link) if link else ''}</p>"
        f"{note_html}</div></article>"
    )


SELECTED_PUBLICATIONS = [
    {
        "title": "Constructing density functional tight-binding parameters for electronic structure modeling of lead-bromide perovskites, perovskitoids, and related structures",
        "authors": "Junke Jiang, Tammo van der Heide, Simon Thébaud, Carlos Raúl Lien-Medrano, Arnaud Fihey, Laurent Pedesseau, Claudio Quarti, Marios Zacharias, George Volonakis, Mikael Kepenekian, Bálint Aradi, Michael A. Sentef, Jacky Even, Claudine Katan",
        "venue": "The Journal of Chemical Physics, 2026, 165(2), 024117",
        "doi": "https://doi.org/10.1063/5.0324424",
        "tags": ["DFTB", "Method Development", "Bromide Perovskites", "Electronic Structure", "Low-Dimensional Perovskites"],
        "note": "Develops electronic DFTB parameters for lead-bromide perovskites and examines their transferability to mixed-halide compositions and structurally related low-dimensional materials.",
    },
    {
        "title": "Structure and Device-Operando Photostability of Quasi-2D Ruddlesden–Popper Perovskites: Engineering the Spacer Cation Matters",
        "authors": "Jianing Duan, Junke Jiang, Unsoo Kim, Jong Woo Lee, Yingguo Yang, Mansoo Choi, Zhaoxin Wu, Jun Xi",
        "venue": "ACS Energy Letters, 2026, 11(2), 1714-1723",
        "doi": "https://doi.org/10.1021/acsenergylett.5c03228",
    },
    {
        "title": "Bidentate Pyridine Passivators Attaching Trifluoromethyl Substitute Groups in Varied Positions for Efficient Carbon-Based Perovskite Solar Cells",
        "authors": "Mengqi Geng, Junke Jiang, Xinrui Ma, Jialiang Li, Ke Wang, Le Jiang, Dan Lu, Bin Li, Yu Gu, Tingting Xu",
        "venue": "ACS Applied Materials & Interfaces, 2025, 17(47), 64645-64654",
        "doi": "https://doi.org/10.1021/acsami.5c18690",
    },
    {
        "title": "Flexible and efficient semiempirical DFTB parameters for electronic structure prediction of 3D, 2D iodide perovskites and heterostructures",
        "authors": "J. Jiang, T. van der Heide, S. Thébaud, C. R. Lien-Medrano, A. Fihey, L. Pedesseau, C. Quarti, M. Zacharias, G. Volonakis, M. Kepenekian, B. Aradi, M. A. Sentef, J. Even, C. Katan",
        "venue": "Physical Review Materials, 2025, 9, 023803",
        "doi": "https://doi.org/10.1103/PhysRevMaterials.9.023803",
        "tags": ["DFTB", "Method Development", "2D Perovskites", "Iodide Perovskite", "Interfaces"],
        "note": "Develops efficient DFTB parameters for electronic-structure prediction in 3D and 2D iodide perovskites.",
    },
    {
        "title": "Scale-up solutions of 2D perovskite photovoltaics: insights of multiscale structures",
        "authors": "J. Jiang, J. You, S. (Frank) Liu, J. Xi",
        "venue": "ACS Energy Letters, 2024, 9(1), 17-29",
        "doi": "https://doi.org/10.1021/acsenergylett.3c02009",
    },
    {
        "title": "On the mechanism of solvents catalyzed structural transformation in metal halide perovskites",
        "authors": "J. Xi, J. Jiang, H. Duim, L. Chen, J. You, G. Portale, S. (Frank) Liu, S. Tao, M. A. Loi",
        "venue": "Advanced Materials, 2023, 35, 2302896",
        "doi": "https://doi.org/10.1002/adma.202302896",
    },
    {
        "title": "Electronic coupling between perovskite nanocrystal and fullerene modulates hot carrier capture",
        "authors": "Y. Li, J. Jiang, D. Wang, D. Liu, S. Yajima, H. Li, A. Fuchimoto, H. Li, G. Shi, S. Hayase, S. Tao, J. Shi, Q. Meng, C. Ding, Q. Shen",
        "venue": "Advanced Functional Materials, 2025, 35(8), 2415735",
        "doi": "https://doi.org/10.1002/adfm.202415735",
    },
    {
        "title": "Multifunctional additive CdAc2 for efficient perovskite-based solar cells",
        "authors": "N. Ren, P. Wang, J. Jiang, R. Li, W. Han, J. Liu, Z. Zhu, B. Chen, Q. Xu, T. Li, B. Shi, Q. Huang, D. Zhang, S. Apergi, G. Brocks, C. Zhu, S. Tao, Y. Zhao, X. Zhang",
        "venue": "Advanced Materials, 2023, 35, 2211806",
        "doi": "https://doi.org/10.1002/adma.202211806",
    },
    {
        "title": "Colloidal synthesis of size-confined CsAgCl2 nanocrystals: implications for electroluminescence applications",
        "authors": "S. Ji, X. Meng, X. Wang, T. Bai, R. Zhang, B. Yang, K. Han, J. Jiang, F. Liu",
        "venue": "Materials Chemistry Frontiers, 2022, 6, 3669-3677",
        "doi": "https://doi.org/10.1039/D2QM00997H",
    },
    {
        "title": "The role of solvents in the formation of methylammonium lead triiodide perovskite",
        "authors": "J. Jiang, J. M. Vicent-Luna, S. Tao",
        "venue": "Journal of Energy Chemistry, 2022, 68, 393-400",
        "doi": "https://doi.org/10.1016/j.jechem.2021.12.030",
    },
    {
        "title": "Atomistic and electronic origin of phase instability of metal halide perovskites",
        "authors": "J. Jiang, F. Liu, I. Tranca, Q. Shen, S. Tao",
        "venue": "ACS Applied Energy Materials, 2020, 3, 11548-11558",
        "doi": "https://doi.org/10.1021/acsaem.0c00791",
    },
]


def home_publications() -> str:
    # The homepage follows the research themes, not the order of the full selected list.
    slugs = (
        "jiang-2026-constructing", "jiang-2025-flexible", "xi-2023-mechanism",
        "duan-2026-photostability", "ji-2022-colloidal",
    )
    papers = {record["slug"]: record for record in selected_publication_records()}
    return "".join(publication_html(papers[slug]) for slug in slugs)


TOPIC_ORDER = [
    "Metal-Halide Perovskites",
    "2D and Layered Perovskites",
    "Grain Boundaries and Defects",
    "Interfaces and Heterostructures",
    "Electronic Structure",
    "DFTB and Method Development",
    "Molecular Dynamics",
    "Machine-Learning Potentials",
    "Photovoltaics and Optoelectronics",
    "Oxides and Catalysis",
    "Low-Dimensional Materials",
]

TOPIC_PRIORITY = [
    "DFTB and Method Development",
    "Machine-Learning Potentials",
    "2D and Layered Perovskites",
    "Grain Boundaries and Defects",
    "Interfaces and Heterostructures",
    "Molecular Dynamics",
    "Oxides and Catalysis",
    "Photovoltaics and Optoelectronics",
    "Metal-Halide Perovskites",
    "Electronic Structure",
    "Low-Dimensional Materials",
]

TAG_PRIORITY = [
    "DFTB",
    "Method Development",
    "Machine-Learning Potentials",
    "2D Perovskites",
    "Perovskites",
    "Defects",
    "Interfaces",
    "Heterostructures",
    "Molecular Dynamics",
    "Electronic Structure",
    "Energy-Level Alignment",
    "Photovoltaics",
    "Optoelectronics",
    "Oxides",
    "Catalysis",
    "Low-Dimensional Materials",
    "Computational Materials",
]

TAG_TO_TOPIC = {
    "Perovskites": "Metal-Halide Perovskites",
    "Iodide Perovskite": "Metal-Halide Perovskites",
    "Bromide Perovskites": "Metal-Halide Perovskites",
    "Low-Dimensional Perovskites": "2D and Layered Perovskites",
    "2D Perovskites": "2D and Layered Perovskites",
    "Defects": "Grain Boundaries and Defects",
    "Interfaces": "Interfaces and Heterostructures",
    "Heterostructures": "Interfaces and Heterostructures",
    "Electronic Structure": "Electronic Structure",
    "Energy-Level Alignment": "Electronic Structure",
    "DFTB": "DFTB and Method Development",
    "Method Development": "DFTB and Method Development",
    "Molecular Dynamics": "Molecular Dynamics",
    "Machine-Learning Potentials": "Machine-Learning Potentials",
    "Photovoltaics": "Photovoltaics and Optoelectronics",
    "Optoelectronics": "Photovoltaics and Optoelectronics",
    "Oxides": "Oxides and Catalysis",
    "Catalysis": "Oxides and Catalysis",
    "Low-Dimensional Materials": "Low-Dimensional Materials",
}

TOPIC_CODES = {
    "Metal-Halide Perovskites": "PVK",
    "2D and Layered Perovskites": "2D",
    "Grain Boundaries and Defects": "DEF",
    "Interfaces and Heterostructures": "INT",
    "Electronic Structure": "ES",
    "DFTB and Method Development": "DFTB",
    "Molecular Dynamics": "MD",
    "Machine-Learning Potentials": "ML",
    "Photovoltaics and Optoelectronics": "OPTO",
    "Oxides and Catalysis": "CAT",
    "Low-Dimensional Materials": "LOW-D",
}

TOPIC_CLASS = {
    "Metal-Halide Perovskites": "perovskite",
    "2D and Layered Perovskites": "layered",
    "Grain Boundaries and Defects": "defects",
    "Interfaces and Heterostructures": "interfaces",
    "Electronic Structure": "electronic",
    "DFTB and Method Development": "dftb",
    "Molecular Dynamics": "dynamics",
    "Machine-Learning Potentials": "ml",
    "Photovoltaics and Optoelectronics": "opto",
    "Oxides and Catalysis": "catalysis",
    "Low-Dimensional Materials": "lowd",
}


def normalize_title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", title.lower())


def anchor_id(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "item"


def format_authors(author_field: str) -> str:
    value = author_field.replace("{", "").replace("}", "")
    parts = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"\s+and\s+", value) if part.strip()]
    rendered = []
    for part in parts:
        if "," in part:
            last, first, *rest = [piece.strip() for piece in part.split(",")]
            suffix = f", {', '.join(rest)}" if rest else ""
            rendered.append(f"{first} {last}{suffix}".strip())
        else:
            rendered.append(part)
    return ", ".join(rendered)


def publication_doi_from_page(slug: str) -> str:
    page = ROOT / "publication" / slug / "index.html"
    if not page.exists():
        return ""
    text = page.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r'href=(?:"|\')?(https://doi\.org/[^"\'\s>]+)', text)
    return html.unescape(match.group(1)) if match else ""


def publication_pdf_links(slug: str) -> list[tuple[str, str]]:
    folder = ROOT / "publication" / slug
    if not folder.exists():
        return []
    links = []
    for path in folder.glob("*.pdf"):
        links.append(("PDF", f"/publication/{slug}/{path.name}"))
    return links


def normalize_resource_url(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    if value.lower().startswith(("http://", "https://")):
        return value
    if value.lower().startswith("doi:"):
        value = value[4:]
    return "https://doi.org/" + value


def is_doi_url(value: str) -> bool:
    return normalize_resource_url(value).lower().startswith("https://doi.org/")


def same_resource_url(a: str, b: str) -> bool:
    a_norm = normalize_resource_url(a).rstrip("/")
    b_norm = normalize_resource_url(b).rstrip("/")
    if is_doi_url(a_norm) and is_doi_url(b_norm):
        return a_norm.lower() == b_norm.lower()
    return a_norm == b_norm


def publication_metadata_rows() -> list[dict[str, str]]:
    path = PUBLICATION_METADATA_CSV if PUBLICATION_METADATA_CSV.exists() else PUBLICATION_REVIEW_CSV
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def publication_metadata_by_slug() -> dict[str, dict[str, str]]:
    rows = publication_metadata_rows()
    return {row.get("slug", ""): row for row in rows if row.get("slug")}


def publication_metadata_by_doi() -> dict[str, dict[str, str]]:
    rows = publication_metadata_rows()
    data: dict[str, dict[str, str]] = {}
    for row in rows:
        doi = normalize_resource_url(row.get("doi_found_in_page", ""))
        if is_doi_url(doi):
            data[doi.lower()] = row
    return data


def publication_assets_by_slug() -> dict[str, dict[str, str]]:
    """Read manually reviewed publication thumbnail paths.

    This preserves manual edits in tools/publication_assets_review.csv when
    update_academic_site.py is rerun.
    """
    if not PUBLICATION_ASSETS_REVIEW_CSV.exists():
        return {}
    with PUBLICATION_ASSETS_REVIEW_CSV.open(encoding="utf-8-sig", newline="") as handle:
        return {
            row.get("slug", ""): row
            for row in csv.DictReader(handle)
            if row.get("slug")
        }


def apply_manual_thumbnail(record: dict[str, object], assets_by_slug: dict[str, dict[str, str]]) -> None:
    """Attach a manually assigned thumbnail to a publication record if available."""
    slug = str(record.get("slug") or anchor_id(str(record.get("title", ""))))
    asset = assets_by_slug.get(slug, {})
    thumbnail_path = (asset.get("thumbnail_path") or "").strip()
    status = (asset.get("thumbnail_status") or "").strip().lower()
    image_type = (asset.get("image_type") or "").strip()
    for field in ("image_credit", "image_source_url"):
        if asset.get(field):
            record[field] = asset[field]
    if image_type:
        record["image_type"] = image_type
    if status:
        record["thumbnail_status"] = status
    slug_candidate = ROOT / "media" / "publications" / slug / "publication-thumbnail.png"
    if thumbnail_path and thumbnail_path != PUBLICATION_FALLBACK_THUMB:
        candidate = ROOT / thumbnail_path.lstrip("/")
        if candidate.exists():
            record["thumbnail"] = thumbnail_path
            record["thumbnail_status"] = "real"
        elif slug_candidate.exists():
            record["thumbnail"] = "/" + slug_candidate.relative_to(ROOT).as_posix()
            record["thumbnail_status"] = "real"
        else:
            record["thumbnail_status"] = "fallback"
            record["image_type"] = "fallback"
    elif slug_candidate.exists():
        record["thumbnail"] = "/" + slug_candidate.relative_to(ROOT).as_posix()
        record["thumbnail_status"] = "real"
        if not record.get("image_type") or record.get("image_type") == "fallback":
            record["image_type"] = "journal_cover"


def allowed_publication_slugs() -> set[str]:
    rows = publication_metadata_rows()
    slugs = {row.get("slug", "") for row in rows if row.get("slug")}
    return slugs


def month_name(month: int) -> str:
    return ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[month - 1]


def publication_date_iso(pub: dict[str, object]) -> str:
    value = str(pub.get("publication_date") or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", value):
        first, second, year = value.split("/")
        day = int(first)
        month = int(second)
        return f"{year}-{month:02d}-{day:02d}"
    return ""


def publication_date_display(pub: dict[str, object]) -> str:
    value = str(pub.get("publication_date") or pub.get("year") or "")
    precision = str(pub.get("date_precision") or "year")
    iso = publication_date_iso(pub)
    if precision == "day" and iso:
        year, month, day = iso.split("-")
        return f"{month_name(int(month))} {int(day)}, {year}"
    if precision == "month" and re.fullmatch(r"\d{4}-\d{2}", value):
        year, month = value.split("-")
        return f"{month_name(int(month))} {year}"
    return str(pub.get("year") or value)


def publication_sort_key(pub: dict[str, object]) -> tuple[int, int, int, str, str]:
    """Sort by the recorded date; zero parts mean unknown, not January 1."""
    value = str(pub.get("publication_date") or "").strip()
    year_text = str(pub.get("year") or (value if re.fullmatch(r"\d{4}", value) else ""))
    year = int(year_text) if re.fullmatch(r"\d{4}", year_text) else 0
    month = day = 0
    precision = str(pub.get("date_precision") or "year")
    if precision == "day":
        iso = publication_date_iso(pub)
        if iso:
            try:
                date = datetime.fromisoformat(iso)
            except ValueError:
                pass
            else:
                year, month, day = date.year, date.month, date.day
    elif precision == "month" and re.fullmatch(r"\d{4}-\d{2}", value):
        date_year, date_month = map(int, value.split("-"))
        if date_year > 0 and 1 <= date_month <= 12:
            year, month = date_year, date_month
    return year, month, day, str(pub.get("title") or "").casefold(), str(pub.get("slug") or "")


def dftb_resource_links(pub: dict[str, object]) -> list[tuple[str, str]]:
    slug = str(pub.get("slug") or "")
    if slug == "jiang-2026-constructing":
        return [("DFTB Parameters", DFTB_BROMIDE_REPOSITORY)]
    # The verified releases and Zenodo record describe the iodide parameter paper.
    if slug not in DFTB_RESOURCE_SLUGS:
        return []
    return [
        ("DFTB Parameters", DFTB_GITHUB_RELEASES),
        ("Zenodo Record", DFTB_ZENODO_RECORD),
    ]


def publication_primary_links(pub: dict[str, object]) -> list[tuple[str, str]]:
    """Use the DOI as the sole publisher link, retaining URLs as source metadata."""
    doi = str(pub.get("doi") or "").strip()
    if doi:
        return [("DOI", doi)]
    official_url = str(pub.get("official_url") or "").strip()
    if not official_url:
        return []
    label = "Publication"
    if is_thesis_record(pub):
        label = "Thesis PDF" if urlsplit(official_url).path.lower().endswith(".pdf") else "Thesis"
    return [(label, official_url)]


def remove_article_page_buttons(s: str) -> str:
    def clean_anchor(match: re.Match[str]) -> str:
        label = html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))
        label = re.sub(r"\s+", " ", label).strip().casefold()
        return "" if label == "article page" else match.group(0)

    return re.sub(r"<a\b[^>]*>(.*?)</a>", clean_anchor, s, flags=re.I | re.S)


def infer_tags(title: str, venue: str = "") -> list[str]:
    hay = f"{title} {venue}".lower()
    tags: list[str] = []

    def add(tag: str) -> None:
        if tag not in tags:
            tags.append(tag)

    if any(k in hay for k in ("perovsk", "halide", "cspb", "fapbi", "mapbi", "lead iodide", "tin-lead", "ruddlesden")):
        add("Perovskites")
    if any(k in hay for k in ("2d", "two-dimensional", "layered", "ruddlesden", "quasi-2d", "mixed-dimensional", "multilayered")):
        add("2D Perovskites")
    if any(k in hay for k in ("defect", "vacancy", "passivat", "dopant", "doping", "additive", "stabiliz", "instability")):
        add("Defects")
    if any(k in hay for k in ("interface", "heterostructure", "heterobilayer", "bilayer", "fullerene", "coupling", "substrate")):
        add("Interfaces")
        add("Heterostructures")
    if any(k in hay for k in ("electronic", "band", "work function", "energy level", "transport", "charge", "optical", "optoelectronic")):
        add("Electronic Structure")
    if any(k in hay for k in ("energy level", "work function", "band alignment", "level alignment")):
        add("Energy-Level Alignment")
    if any(k in hay for k in ("dftb", "tight-binding", "semi-empirical", "semiempirical", "parameter")):
        add("DFTB")
        add("Method Development")
    if any(k in hay for k in ("molecular dynamics", "diffusion", "solvent", "crystallization", "formation", "phase transition")):
        add("Molecular Dynamics")
    if any(k in hay for k in ("machine-learning", "machine learning", "machine-learned", "force field", "force-field", "neural potential", "neuroevolution")):
        add("Machine-Learning Potentials")
    if any(k in hay for k in ("photovoltaic", "solar cell", "led", "light-emitting", "luminescen", "emission", "exciton", "hot carrier", "x-ray imaging", "photostability")):
        add("Photovoltaics")
        add("Optoelectronics")
    if any(k in hay for k in ("oxide", "catalyst", "catalytic", "photocatal", "water splitting", "oxygen reduction", "orr")):
        add("Oxides")
        add("Catalysis")
    if any(k in hay for k in ("graphene", "graphane", "stanene", "germanene", "silicene", "phosphorene", "antimonene", "monolayer", "nanosheet", "nanocrystal", "quantum dot", "nanocomposite")):
        add("Low-Dimensional Materials")

    if not tags:
        add("Computational Materials")
    ordered = [tag for tag in TAG_PRIORITY if tag in tags]
    return ordered[:5]


def primary_topic(tags: list[str]) -> str:
    topics = [TAG_TO_TOPIC[tag] for tag in tags if tag in TAG_TO_TOPIC]
    for topic in TOPIC_PRIORITY:
        if topic in topics:
            return topic
    return "Low-Dimensional Materials" if "Computational Materials" in tags else "Electronic Structure"


def conservative_summary(title: str, tags: list[str]) -> str:
    title_l = title.lower()
    if "DFTB" in tags or "Method Development" in tags:
        return "Develops or applies efficient semiempirical electronic-structure methods for perovskite and heterostructure simulations."
    if "Molecular Dynamics" in tags and "Perovskites" in tags:
        return "Uses atomistic simulation to examine formation, phase behavior, or solvent effects in metal-halide perovskites."
    if "2D Perovskites" in tags:
        return "Studies layered or mixed-dimensional perovskites relevant to stability and optoelectronic performance."
    if "Perovskites" in tags and ("Photovoltaics" in tags or "Optoelectronics" in tags):
        return "Investigates metal-halide perovskite materials for photovoltaic, light-emitting, or related optoelectronic applications."
    if "Perovskites" in tags:
        return "Examines structure-property relationships in metal-halide perovskite materials."
    if "Interfaces" in tags or "Heterostructures" in tags:
        return "Explores how interfaces or heterostructures affect electronic, optical, or energy-conversion behavior."
    if "Catalysis" in tags:
        return "Computationally studies catalyst or photocatalyst design for energy-related reactions."
    if any(k in title_l for k in ("adsorption", "sensor", "sensing", "gas")):
        return "Uses atomistic modelling to examine adsorption or sensing behavior in low-dimensional materials."
    if "polyaniline" in title_l:
        return "Models structure-property relationships in polyaniline and related sensing materials."
    if "Electronic Structure" in tags:
        return "Analyzes electronic, optical, or band-structure properties using computational materials methods."
    return ""


def abstract_excerpt(abstract: str, max_chars: int = 260) -> str:
    text = re.sub(r"\s+", " ", html.unescape(abstract or "")).strip()
    text = re.sub(r"^Abstract\s+", "", text, flags=re.I)
    if not text:
        return ""
    sentence = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
    if len(sentence) <= max_chars:
        return sentence
    return sentence[: max_chars - 1].rsplit(" ", 1)[0] + "..."


AUTHOR_ROLES = (
    ("equal_contributors", "#", "Equal contribution"),
    ("corresponding_authors", "*", "Corresponding author"),
)


def publication_author_fields(text: str) -> dict[str, object]:
    authors = format_authors(bib_field(text, "author"))
    byline = authors.split(", ")
    fields: dict[str, object] = {"authors": authors}
    for key, _, _ in AUTHOR_ROLES:
        names = [name.strip() for name in bib_field(text, key).split(";") if name.strip()]
        for name in names:
            if name.casefold() == "others" or byline.count(name) != 1:
                raise ValueError(f"{key}: expected one occurrence of {name!r} in {authors}")
        fields[key] = names
    return fields


def selected_publication_records() -> list[dict[str, object]]:
    records = []
    metadata_by_doi = publication_metadata_by_doi()
    assets_by_slug = publication_assets_by_slug()
    for pub in SELECTED_PUBLICATIONS:
        venue = pub["venue"]
        year_match = re.search(r"\b((?:19|20)\d{2})\b", venue)
        tags = list(pub.get("tags") or infer_tags(pub["title"], venue))
        doi = normalize_resource_url(pub.get("doi", ""))
        metadata = metadata_by_doi.get(doi.lower(), {})
        slug = metadata.get("slug", "")
        href = f"/publication/{slug}/" if slug else ""
        byline = (publication_author_fields(read(f"publication/{slug}/cite.bib"))
                  if slug else {"authors": pub["authors"]})
        # Keep the curated abbreviations, but assign roles using the full names in citation order.
        names = str(byline["authors"]).split(", ")
        labels = pub["authors"].split(", ")
        if len(names) != len(labels) or any(
            full[0] != short[0] or full.split()[-1] != short.split()[-1]
            for full, short in zip(names, labels)
        ):
            raise ValueError(f"Selected author list does not match the citation for {slug}")
        record = (
            {
                "slug": slug,
                "href": href,
                "title": pub["title"],
                **byline,
                "author_labels": labels,
                "venue": venue,
                "year": metadata.get("displayed_publication_year") or (year_match.group(1) if year_match else ""),
                "doi": doi,
                "official_url": metadata.get("official_url", ""),
                "publication_date": metadata.get("publication_date", ""),
                "date_precision": metadata.get("date_precision", "year"),
                "date_source": metadata.get("date_source", ""),
                "abstract": metadata.get("abstract", ""),
                "note": pub.get("note", ""),
                "summary": pub.get("note") or conservative_summary(pub["title"], tags),
                "tags": tags,
                "topic": primary_topic(tags),
                "publication_type": "Journal article",
                "links": [("DOI", doi)] if doi else [],
                "selected": True,
            }
        )
        record["links"].extend(dftb_resource_links(record))
        apply_manual_thumbnail(record, assets_by_slug)
        records.append(record)
    return records


def author_marker(symbol: str, meaning: str) -> str:
    return f'<sup class="jp-author-role" title="{meaning}" aria-label="{meaning}">{symbol}</sup>'


def author_legend() -> str:
    return " ".join(f"{author_marker(symbol, meaning)} {meaning}." for _, symbol, meaning in AUTHOR_ROLES)


def publication_authors_html(pub: dict[str, object], *, detail: bool = False) -> str:
    names = [name.strip() for name in str(pub.get("authors") or "").split(",") if name.strip()]
    labels = pub.get("author_labels") or names
    rendered = []
    for name, label in zip(names, labels):
        markers = "".join(
            author_marker(symbol, meaning) for key, symbol, meaning in AUTHOR_ROLES
            if name in (pub.get(key) or [])
        )
        author = html.escape(label) + markers
        if detail:
            author = (
                '<div class="group inline-flex items-center text-current gap-x-1.5 mx-1">'
                f"<div>{author}</div></div>"
            )
        rendered.append(author)
    separator = "<span class=mr-1>,</span>" if detail else ", "
    return separator.join(rendered)


def publication_detail_top_links(pub: dict[str, object]) -> str:
    candidates = publication_primary_links(pub)
    if not candidates:
        return ""
    links = "".join(
        f'<a class="hb-attachment-link hb-attachment-large" href={html.escape(url)} '
        f'target=_blank rel=noopener>{html.escape(label)}</a>'
        for label, url in candidates
    )
    return f'<div class=mt-3><div>{links}</div></div>'


def publication_detail_type_html(pub: dict[str, object]) -> str:
    pub_type = str(pub.get("publication_type") or "Journal article")
    if is_thesis_record(pub):
        return "PhD thesis"
    if pub_type.lower() == "journal article":
        return '<a href=/publication_types/article-journal/>Journal article</a>'
    return html.escape(pub_type)


def publication_detail_share_link(label: str, url: str, svg_path: str) -> str:
    return (
        '<a target=_blank rel=noopener class="m-1 rounded-md bg-neutral-300 p-1.5 text-neutral-700 '
        'hover:bg-primary-500 hover:text-neutral-300 dark:bg-neutral-700 dark:text-neutral-300 '
        f'dark:hover:bg-primary-400 dark:hover:text-neutral-800" href="{html.escape(url, quote=True)}" '
        f'title={html.escape(label)} aria-label={html.escape(label)} id=share-link-{anchor_id(label)}>'
        f'<svg style="height:1em" viewBox="0 0 24 24"><path fill="currentcolor" d="{svg_path}"/></svg></a>'
    )


def publication_detail_prev_next(pub: dict[str, object]) -> str:
    slug = str(pub.get("slug") or "")
    records = [record for record in publication_records(include_selected=True) if record.get("href")]
    index = next((i for i, record in enumerate(records) if record.get("slug") == slug), -1)
    if index < 0:
        return ""

    def nav_item(record: dict[str, object], direction: str) -> str:
        title = html.escape(str(record.get("title") or "Publication"))
        year = html.escape(str(record.get("year") or ""))
        href = html.escape(str(record.get("href") or "#"))
        if direction == "previous":
            return (
                f'<div><a class="group flex no-underline" href={href}>'
                '<span class="mt-[-0.3rem] me-2 text-neutral-700 transition-transform group-hover:-translate-x-[2px] '
                'group-hover:text-primary-600 dark:text-neutral dark:group-hover:text-primary-400">'
                '<span class="ltr:inline rtl:hidden">&larr;</span></span>'
                f'<span class="flex flex-col"><span class="mt-[0.1rem] leading-6 group-hover:underline '
                f'group-hover:decoration-primary-500">{title}</span><span class="mt-[0.1rem] text-xs '
                f'text-neutral-500 dark:text-neutral-400">{year}</span></span></a></div>'
            )
        return (
            f'<div><a class="group flex text-right no-underline" href={href}>'
            f'<span class="flex flex-col"><span class="mt-[0.1rem] leading-6 group-hover:underline '
            f'group-hover:decoration-primary-500">{title}</span><span class="mt-[0.1rem] text-xs '
            f'text-neutral-500 dark:text-neutral-400">{year}</span></span>'
            '<span class="mt-[-0.3rem] ms-2 text-neutral-700 transition-transform group-hover:-translate-x-[2px] '
            'group-hover:text-primary-600 dark:text-neutral dark:group-hover:text-primary-400">'
            '<span class=ltr:inline>&rarr;</span></span></a></div>'
        )

    previous_html = nav_item(records[index + 1], "previous") if index + 1 < len(records) else "<div></div>"
    next_html = nav_item(records[index - 1], "next") if index > 0 else "<div></div>"
    return (
        '<div class="pt-1 no-prose w-full"><hr class="border-dotted border-neutral-300 dark:border-neutral-600">'
        f'<div class="flex flex-col md:flex-row flex-nowrap justify-between gap-5 pt-2">{previous_html}{next_html}</div></div>'
    )


def publication_detail_share_html(pub: dict[str, object]) -> str:
    title = str(pub.get("title") or "Publication")
    href = str(pub.get("href") or f"/publication/{pub.get('slug')}/")
    url = f"{SITE_URL}{href}"
    encoded_url = quote(url, safe="")
    plus_title = quote_plus(title)
    quoted_title = quote(title, safe="")
    icon_x = "M18.2 3h2.4l-5.3 6.1L21.5 21h-5l-3.8-7.2L6.5 21H4.1l5.7-6.6L2.5 3h5.1l3.4 6.3L18.2 3z"
    icon_fb = "M22 12c0-5.5-4.5-10-10-10S2 6.5 2 12c0 4.8 3.4 8.9 8 9.8V15H8v-3h2V9.5C10 7.6 11.6 6 13.5 6H16v3h-2c-.6 0-1 .4-1 1v2h3v3h-3v7c5-.5 9-4.8 9-10z"
    icon_mail = "M3 5h18v14H3V5zm2 2v.4l7 4.4 7-4.4V7H5zm14 10V9.8l-7 4.4-7-4.4V17h14z"
    icon_in = "M4 4h16v16H4V4zm4.1 13.2V9.7H5.8v7.5h2.3zM7 8.7a1.3 1.3 0 1 0 0-2.6 1.3 1.3 0 0 0 0 2.6zm10.4 8.5v-4c0-2.1-1.1-3.7-3.2-3.7-1.1 0-1.8.6-2.1 1.1h-.1v-.9H9.9v7.5h2.3v-3.7c0-1 .2-1.9 1.4-1.9s1.2 1.1 1.2 2v3.6h2.6z"
    icon_wa = "M12 2a9.9 9.9 0 0 0-8.5 15L2 22l5.2-1.4A10 10 0 1 0 12 2zm0 18a8 8 0 0 1-4.1-1.1l-.3-.2-3 .8.8-2.9-.2-.3A8 8 0 1 1 12 20zm4.4-5.9c-.2-.1-1.4-.7-1.6-.8s-.4-.1-.5.1-.6.8-.7 1c-.1.1-.3.2-.5.1a6.5 6.5 0 0 1-3.2-2.8c-.1-.2 0-.4.1-.5l.4-.5c.1-.2.2-.3.3-.5.1-.2 0-.4 0-.5l-.8-1.8c-.2-.5-.4-.4-.5-.4h-.5c-.2 0-.5.1-.7.3-.2.3-.9.9-.9 2.2s.9 2.5 1.1 2.7c.1.2 1.8 2.8 4.4 3.9.6.3 1.1.4 1.5.5.6.2 1.2.2 1.6.1.5-.1 1.4-.6 1.6-1.1.2-.6.2-1 .1-1.1l-.4-.2z"
    links = [
        publication_detail_share_link("X", f"https://twitter.com/intent/tweet?url={encoded_url}&text={plus_title}", icon_x),
        publication_detail_share_link("Facebook", f"https://www.facebook.com/sharer.php?u={encoded_url}&t={plus_title}", icon_fb),
        publication_detail_share_link("Email", f"mailto:?subject={quoted_title}&body={encoded_url}", icon_mail),
        publication_detail_share_link("LinkedIn", f"https://www.linkedin.com/shareArticle?url={encoded_url}&title={plus_title}", icon_in),
        publication_detail_share_link("WhatsApp", f"whatsapp://send?text={plus_title}%20{encoded_url}", icon_wa),
    ]
    return (
        '<div class="container mx-auto prose prose-slate lg:prose-xl dark:prose-invert mt-5">'
        '<div class="max-w-prose print:hidden"><section class="flex flex-row flex-wrap justify-center pt-4 text-xl">'
        + "".join(links)
        + "</section>"
        + publication_detail_prev_next(pub)
        + "</div></div>"
    )


def publication_structured_metadata(pub: dict[str, object]) -> str:
    title = str(pub.get("title") or "Publication")
    href = str(pub.get("href") or f"/publication/{pub.get('slug')}/")
    iso = publication_date_iso(pub)
    date_value = f"{iso}T00:00:00Z" if iso else str(pub.get("year") or "")
    first_author = str(pub.get("authors") or "").split(",", 1)[0].strip() or "Junke Jiang"
    data = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle" if not is_thesis_record(pub) else "Thesis",
        "mainEntityOfPage": {"@type": "WebPage", "@id": f"{SITE_URL}{href}"},
        "headline": title,
        "datePublished": date_value,
        "dateModified": date_value,
        "author": {"@type": "Person", "name": first_author},
        "publisher": {
            "@type": "Organization",
            "name": "Junke Jiang",
            "logo": {"@type": "ImageObject", "url": f"{SITE_URL}{SITE_ICON}"},
        },
        "description": abstract_excerpt(str(pub.get("abstract") or pub.get("summary") or "")),
    }
    return '<script type=application/ld+json>' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "</script>"


def update_publication_structured_metadata(s: str, pub: dict[str, object]) -> str:
    structured = publication_structured_metadata(pub)
    if re.search(r"<script type=application/ld\+json>.*?</script>", s, flags=re.S):
        return re.sub(r"<script type=application/ld\+json>.*?</script>", structured, s, count=1, flags=re.S)
    return s.replace("<title>", structured + "<title>", 1)


def publication_detail_body(pub: dict[str, object]) -> str:
    """Build a Hugo/Blox-compatible detail page for metadata-only publication records."""
    title = str(pub.get("title") or "Publication")
    venue = str(pub.get("venue") or "").strip()
    display_date = publication_date_display(pub) or str(pub.get("year") or "")
    iso = publication_date_iso(pub)
    datetime_attr = f' datetime={iso}T00:00:00.000Z' if iso else ""
    year_or_date = display_date or str(pub.get("year") or "")
    venue_value = venue or "Publication venue TBC"
    authors_html = publication_authors_html(pub, detail=True)
    authors_block = f'<span class=mx-1>·</span>{authors_html}' if authors_html else ""
    return (
        '<div class="page-body my-10"><div class="mx-auto flex max-w-screen-xl">'
        '<aside class="hb-sidebar-container max-lg:[transform:translate3d(0,-100%,0)] lg:hidden xl:block" aria-hidden="true">'
        '<div class="px-4 pt-4 lg:hidden"></div><div class="hb-scrollbar lg:h-[calc(100vh-var(--navbar-height))]"></div></aside>'
        + '<nav class="hb-toc order-last hidden w-64 shrink-0 xl:block print:hidden px-4" aria-label="table of contents">'
        '<div class="hb-scrollbar text-sm [hyphens:auto] sticky top-16 overflow-y-auto pr-4 pt-6 '
        'max-h-[calc(100vh-var(--navbar-height)-env(safe-area-inset-bottom))] -mr-4 rtl:-ml-4"></div></nav>'
        '<article class="w-full break-words flex min-h-[calc(100vh-var(--navbar-height))] min-w-0 '
        'justify-center pb-8 pr-[calc(env(safe-area-inset-right)-1.5rem)]">'
        '<main class="w-full min-w-0 max-w-6xl px-6 pt-4 md:px-12">'
        f'<h1 class="mt-2 text-4xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{html.escape(title)}</h1>'
        '<div class="mt-4 mb-16"><div class="text-gray-500 dark:text-gray-300 text-sm flex items-center flex-wrap gap-y-2">'
        f'<span class=mr-1>{html.escape(year_or_date)}</span>{authors_block}'
        '<span class=mx-1>·</span> <span class=mx-1>0 min read</span></div>'
        f'{publication_detail_top_links(pub)}</div>'
        '<div class="max-w-prose grid grid-cols-1 md:grid-cols-[200px_auto] gap-4 my-6">'
        f'<div class="font-bold text-2xl">Type</div><div>{publication_detail_type_html(pub)}</div>'
        f'<div class="font-bold text-2xl">Publication</div><div><em>{html.escape(venue_value)}</em></div></div>'
        '<div class="prose prose-slate lg:prose-xl dark:prose-invert"></div>'
        '<time class="mt-12 mb-8 block text-xs text-gray-500 ltr:text-right rtl:text-left dark:text-gray-400"'
        f'{datetime_attr}><span>Publication date</span>\n{html.escape(display_date)}</time>'
        + publication_detail_share_html(pub)
        + "</main></article></div></div>"
    )


def ensure_publication_detail_pages() -> None:
    """Create missing local pages for CSV-approved records using the normal wrapper."""
    for pub in publication_records(include_selected=True):
        slug = str(pub.get("slug") or "")
        if not slug:
            continue
        folder = ROOT / "publication" / slug
        if (folder / "index.html").exists():
            continue
        make_page_from_template(
            "publication/xi-2023-mechanism/index.html",
            f"publication/{slug}/index.html",
            f"{pub['title']} | Junke Jiang",
            f"Publication record for {pub['title']}.",
            f"/publication/{slug}/",
            publication_detail_body(pub),
        )
        output_path = f"publication/{slug}/index.html"
        write(output_path, update_publication_structured_metadata(read(output_path), pub))


def normalize_curated_local_publication_detail_pages() -> None:
    """Rebuild manually restored local publications from the normal detail-page wrapper."""
    records = {str(record.get("slug") or ""): record for record in publication_records(include_selected=True)}
    for slug in sorted(CURATED_LOCAL_PUBLICATION_SLUGS):
        pub = records.get(slug)
        if not pub:
            continue
        make_page_from_template(
            "publication/xi-2023-mechanism/index.html",
            f"publication/{slug}/index.html",
            f"{pub['title']} | Junke Jiang",
            f"Publication record for {pub['title']}.",
            f"/publication/{slug}/",
            publication_detail_body(pub),
        )
        output_path = f"publication/{slug}/index.html"
        write(output_path, update_publication_structured_metadata(read(output_path), pub))


def archive_items() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    excluded_slugs = {"conference-paper", "journal-article", "preprint", "jiangsupplementary", "wangsupporting"}
    metadata_by_slug = publication_metadata_by_slug()
    assets_by_slug = publication_assets_by_slug()
    # Only open citations for reviewed records, even if a stale folder remains on disk.
    for slug, metadata in sorted(metadata_by_slug.items()):
        if slug in excluded_slugs:
            continue
        bib_path = ROOT / "publication" / slug / "cite.bib"
        text = bib_path.read_text(encoding="utf-8", errors="ignore")
        title = metadata.get("title") or bib_field(text, "title")
        year = metadata.get("displayed_publication_year") or bib_field(text, "year")
        if not title or title.lower().startswith("an example"):
            continue
        venue = publication_venue_from_bib(text, metadata)
        metadata_url = normalize_resource_url(metadata.get("doi_found_in_page", ""))
        bib_doi = normalize_resource_url(bib_field(text, "doi"))
        page_doi = normalize_resource_url(publication_doi_from_page(slug))
        doi = next((url for url in (metadata_url, bib_doi, page_doi) if is_doi_url(url)), "")
        official_url = metadata.get("official_url") or (metadata_url if metadata_url and not is_doi_url(metadata_url) else "")
        abstract = metadata.get("abstract") or bib_field(text, "abstract")
        tags = [tag.strip() for tag in bib_field(text, "keywords").split(";") if tag.strip()] or infer_tags(title, venue)
        curated_summary = bib_field(text, "summary")
        is_thesis = slug in THESIS_SLUGS or "thesis" in (metadata.get("status") or "").lower()
        links = publication_primary_links({"slug": slug, "doi": doi, "official_url": official_url})
        links.extend(publication_pdf_links(slug))
        record = (
            {
                "slug": slug,
                "href": f"/publication/{slug}/",
                "title": title,
                **publication_author_fields(text),
                "venue": venue,
                "year": year or "",
                "doi": doi,
                "official_url": official_url,
                "publication_date": metadata.get("publication_date", year or ""),
                "date_precision": metadata.get("date_precision", "year"),
                "date_source": metadata.get("date_source", ""),
                "abstract": abstract,
                "summary": curated_summary or conservative_summary(title, tags) or abstract_excerpt(abstract),
                "curated_summary": curated_summary,
                "tags": tags,
                "topic": primary_topic(tags),
                "publication_type": "PhD thesis" if is_thesis else "Journal article",
                "links": links,
                "selected": False,
            }
        )
        record["links"].extend(dftb_resource_links(record))
        apply_manual_thumbnail(record, assets_by_slug)
        records.append(record)
    return sorted(records, key=publication_sort_key, reverse=True)


def is_thesis_record(pub: dict[str, object]) -> bool:
    return str(pub.get("slug") or "") in THESIS_SLUGS or str(pub.get("publication_type") or "").lower() in {"phd thesis", "thesis"}


def publication_records(include_selected: bool = False) -> list[dict[str, object]]:
    records = archive_items()
    if not include_selected:
        return records
    seen = {normalize_title_key(str(record["title"])) for record in records}
    for record in selected_publication_records():
        key = normalize_title_key(str(record["title"]))
        if key not in seen:
            records.append(record)
            seen.add(key)
    return sorted(records, key=publication_sort_key, reverse=True)


def publication_thumbnail(pub: dict[str, object]) -> str:
    topic = str(pub["topic"])
    klass = TOPIC_CLASS.get(topic, "electronic")
    code = TOPIC_CODES.get(topic, "MAT")
    label = html.escape(topic)
    image_path = str(pub.get("thumbnail") or PUBLICATION_FALLBACK_THUMB)
    status = str(pub.get("thumbnail_status") or ("real" if pub.get("thumbnail") else "fallback"))
    image_type = str(pub.get("image_type") or ("fallback" if status != "real" else "toc"))
    alt = f'Publication thumbnail for {html.escape(str(pub.get("title") or ""))}' if status == "real" else ""
    code_html = f'<span>{html.escape(code)}</span>' if status != "real" else ""
    return (
        f'<div class="jp-pub-thumb jp-pub-thumb--{klass}" data-image-status="{html.escape(status)}" '
        f'data-image-type="{html.escape(image_type)}" aria-label="{label} visual marker">'
        f'<img src="{html.escape(image_path)}" alt="{alt}" loading="lazy">'
        f'{code_html}</div>'
    )


def publication_links_html(pub: dict[str, object]) -> str:
    links = [(label, url) for label, url in pub.get("links", []) if str(label).strip().casefold() != "article page"]
    if pub.get("href"):
        links.insert(0, ("Details", str(pub["href"])))
    if not links:
        return ""
    rendered = []
    for label, url in links:
        target = ' target="_blank" rel="noopener"' if str(url).startswith("http") else ""
        rendered.append(f'<a href="{html.escape(str(url))}"{target}>{html.escape(label)}</a>')
    return '<div class="jp-pub-links">' + "".join(rendered) + "</div>"


def publication_tags_html(tags: list[str]) -> str:
    return '<div class="jp-tag-row jp-pub-tags">' + "".join(
        f'<span class="jp-tag" data-tag="{anchor_id(tag)}">{html.escape(tag)}</span>' for tag in tags
    ) + "</div>"


def publication_card(pub: dict[str, object], featured: bool = False, *, related: bool = False) -> str:
    tags = list(pub.get("tags", []))
    title = html.escape(str(pub["title"]))
    title_url = str(pub.get("href") or pub.get("doi") or "#")
    title_target = ' target="_blank" rel="noopener"' if title_url.startswith("http") else ""
    title_link = f'<a href="{html.escape(title_url)}"{title_target}>{title}</a>' if title_url != "#" else title
    venue = str(pub.get("venue") or "").strip()
    year = str(pub.get("year") or "").strip()
    venue_line = venue or year
    summary = str(pub.get("summary") or "")
    summary_html = f'<p class="jp-pub-summary">{html.escape(summary)}</p>' if summary else ""
    selected_badge = '<span class="jp-pub-badge">Selected</span>' if featured else ""
    type_badge = '<span class="jp-pub-badge jp-pub-badge--thesis">Thesis</span>' if is_thesis_record(pub) else ""
    display_date = publication_date_display(pub) or "Year TBC"
    slug = html.escape(str(pub.get("slug") or anchor_id(str(pub["title"]))))
    prefix = "selected-" if featured else "related-" if related else ""
    return (
        f'<article class="jp-pub-card{" jp-pub-card--featured" if featured else ""}" id="{prefix}pub-{slug}" '
        f'data-topic="{anchor_id(str(pub.get("topic", "")))}" data-year="{publication_sort_key(pub)[0]}">'
        f'{publication_thumbnail(pub)}'
        '<div class="jp-pub-content">'
        f'<div class="jp-pub-meta"><span>{html.escape(display_date)}</span>{selected_badge}{type_badge}</div>'
        f'<h3>{title_link}</h3>'
        f'<p class="jp-pub-authors">{publication_authors_html(pub)}</p>'
        f'<p class="jp-pub-venue">{html.escape(venue_line)}</p>'
        f'{summary_html}'
        f'{publication_tags_html(tags)}'
        f'{publication_links_html(pub)}'
        "</div></article>"
    )


def year_bucket(year: str) -> str:
    if year.isdigit() and int(year) >= 2022:
        return year
    return "2021 and before"


def grouped_by_year(records: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    groups: dict[str, list[dict[str, object]]] = {}
    for record in sorted(records, key=publication_sort_key, reverse=True):
        year = publication_sort_key(record)[0]
        groups.setdefault(year_bucket(str(year)), []).append(record)
    return groups


def topic_counts(records: list[dict[str, object]]) -> dict[str, int]:
    counts = {topic: 0 for topic in TOPIC_ORDER}
    for record in records:
        topic = str(record.get("topic") or "")
        if topic in counts:
            counts[topic] += 1
    return {topic: count for topic, count in counts.items() if count}


def tag_counts(records: list[dict[str, object]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        for tag in record.get("tags", []):
            counts[str(tag)] = counts.get(str(tag), 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def publications_sidebar(records: list[dict[str, object]], has_theses: bool = False) -> str:
    years = grouped_by_year(records)
    topics = topic_counts(records)
    year_links = "".join(
        f'<a href="#year-{anchor_id(year)}">{html.escape(year)}</a>' for year in years
    )
    topic_links = "".join(
        f'<a href="#topic-{anchor_id(topic)}">{html.escape(topic)}</a>' for topic in topics
    )
    thesis_link = '<a href="#thesis">Thesis</a>' if has_theses else ""
    section_links = (
        '<a href="#overview">Overview</a>'
        '<a href="#selected-publications">Selected Publications</a>'
        f'{thesis_link}'
        '<a href="#publication-archive">Publication Archive</a>'
        '<a href="#data-parameters">Data / Parameters</a>'
        '<a href="#related-publications">You May Also Be Interested In</a>'
        '<a href="#by-tag">By Tag</a>'
    )
    groups = (("By Year", year_links), ("By Topic", topic_links))
    desktop_groups = "".join(
        f'<div class="jp-pub-nav-group"><span>{label}</span>{links}</div>'
        for label, links in groups
    )
    mobile_groups = "".join(
        f'<details name="pub-nav"><summary>{label}</summary><div>{links}</div></details>'
        for label, links in (("Page Sections", section_links), *groups)
    )
    return (
        '<aside class="jp-pub-sidebar" aria-label="Publication navigation">'
        f'<nav class="jp-pub-nav-desktop">{section_links}{desktop_groups}</nav>'
        f'<nav class="jp-pub-nav-mobile">{mobile_groups}</nav></aside>'
    )


def topic_overview_html(records: list[dict[str, object]]) -> str:
    by_topic: dict[str, list[dict[str, object]]] = {topic: [] for topic in TOPIC_ORDER}
    for record in records:
        topic = str(record.get("topic") or "")
        if topic in by_topic:
            by_topic[topic].append(record)
    cards = []
    for topic, items in by_topic.items():
        if not items:
            continue
        samples = "".join(
            f'<li><a href="{html.escape(str(item.get("href") or item.get("doi") or "#"))}">{html.escape(str(item["title"]))}</a></li>'
            for item in items[:3]
        )
        cards.append(
            f'<article class="jp-topic-card" id="topic-{anchor_id(topic)}">'
            f'<h3>{html.escape(topic)}</h3>'
            f'<p>{len(items)} publication{"s" if len(items) != 1 else ""}</p>'
            f'<ul>{samples}</ul></article>'
        )
    return '<div class="jp-topic-grid">' + "".join(cards) + "</div>"


def tag_cloud_html(records: list[dict[str, object]]) -> str:
    chips = []
    for tag, count in tag_counts(records).items():
        topic = TAG_TO_TOPIC.get(tag)
        href = f"#topic-{anchor_id(topic)}" if topic else "#publication-archive"
        chips.append(f'<a class="jp-tag" data-tag="{anchor_id(tag)}" href="{href}">{html.escape(tag)} <span>{count}</span></a>')
    return '<div class="jp-tag-cloud">' + "".join(chips) + "</div>"


def archive_sections_html(records: list[dict[str, object]]) -> str:
    groups = grouped_by_year(records)
    sections = []
    for year, items in groups.items():
        sections.append(
            f'<section class="jp-year-section" id="year-{anchor_id(year)}">'
            f'<h3>{html.escape(year)}</h3>'
            '<div class="jp-pub-card-list">'
            + "".join(publication_card(item) for item in items)
            + "</div></section>"
        )
    return "".join(sections)


def related_publications_for(pub: dict[str, object], records: list[dict[str, object]], limit: int = 4) -> list[dict[str, object]]:
    tags = set(pub.get("tags", []))
    year = str(pub.get("year") or "")
    scored = []
    for other in records:
        if other is pub or other.get("slug") == pub.get("slug") or not other.get("href"):
            continue
        other_tags = set(other.get("tags", []))
        shared = len(tags & other_tags)
        if not shared and other.get("topic") != pub.get("topic"):
            continue
        score = shared * 3
        if other.get("topic") == pub.get("topic"):
            score += 2
        if year and other.get("year") == year:
            score += 1
        scored.append((score, str(other.get("year") or ""), str(other["title"]), other))
    scored.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return [item[-1] for item in scored[:limit]]


def method_development_publications(records: list[dict[str, object]], limit: int = 4) -> list[dict[str, object]]:
    """Require explicit method tags, not just general perovskite overlap."""
    relevant = [
        record for record in records
        if not is_thesis_record(record)
        and {"DFTB", "Method Development"}.intersection(record.get("tags", []))
    ]
    return sorted(relevant, key=publication_sort_key, reverse=True)[:limit]


def related_block(pub: dict[str, object], records: list[dict[str, object]]) -> str:
    related = related_publications_for(pub, records)
    if not related:
        return ""
    shared_tags = ", ".join(str(tag) for tag in pub.get("tags", [])[:3])
    items = "".join(
        f'<a class="jp-related-item" href="{html.escape(str(item["href"]))}"><span>{html.escape(str(item.get("year") or ""))}</span><strong>{html.escape(str(item["title"]))}</strong></a>'
        for item in related
    )
    tags = publication_tags_html(list(pub.get("tags", [])))
    return (
        '<section class="jp-related-pubs" aria-labelledby="related-publications-heading">'
        '<h2 id="related-publications-heading">You May Also Be Interested In</h2>'
        f'<p>Suggested from shared publication tags{": " + html.escape(shared_tags) if shared_tags else ""}.</p>'
        f'{tags}<div class="jp-related-grid">{items}</div></section>'
    )


def abstract_block(pub: dict[str, object]) -> str:
    abstract = html.unescape(str(pub.get("abstract") or "")).strip()
    abstract = re.sub(r"^Abstract\s*:?\s*", "", abstract, flags=re.I)
    heading = "Abstract"
    if not abstract:
        abstract = str(pub.get("curated_summary") or "").strip()
        if not abstract:
            return ""
        heading = "Summary"
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", abstract) if part.strip()]
    if not paragraphs:
        paragraphs = [re.sub(r"\s+", " ", abstract)]
    original = ' lang="en" translate="no"' if heading == "Abstract" else ""
    rendered = "".join(f"<p{original}>{html.escape(paragraph)}</p>" for paragraph in paragraphs)
    return (
        '<section class="jp-publication-abstract" aria-labelledby="publication-abstract-heading">'
        f'<h2 id="publication-abstract-heading">{heading}</h2>'
        f'{rendered}</section>'
    )


def publication_detail_enrichment_block(pub: dict[str, object]) -> str:
    image = publication_thumbnail(pub)
    links = publication_links_html({**pub, "href": ""})
    date = publication_date_display(pub)
    date_note = ""
    if date and pub.get("date_source"):
        date_note = f'<p class="jp-detail-date-note">Date source: {html.escape(str(pub["date_source"]))}.</p>'
    abstract_html = abstract_block(pub)
    author_notes = []
    for key, symbol, meaning in AUTHOR_ROLES:
        names = pub.get(key)
        if names:
            label = "Corresponding authors" if symbol == "*" and len(names) > 1 else meaning
            author_notes.append(
                f'<p class="jp-note">{author_marker(symbol, meaning)} {label}: {html.escape(", ".join(names))}.</p>'
            )
    author_note_html = "".join(author_notes)
    image_credit = ""
    if pub.get("thumbnail_status") == "real" and pub.get("image_credit"):
        image_credit = f'<p class="jp-note">{html.escape(str(pub["image_credit"]))}'
        source = str(pub.get("image_source_url") or "")
        if source.startswith("https://"):
            image_credit += f' <a href="{html.escape(source, quote=True)}" target="_blank" rel="noopener">Image source</a>.'
        image_credit += "</p>"
    return (
        '<section class="jp-publication-detail-card" aria-label="Publication resources">'
        f'{image}<div><h2>Publication Resources</h2>'
        f'{date_note}{author_note_html}{links}{image_credit}</div></section>'
        f'{abstract_html}'
    )


def apply_publication_detail_authors(s: str, pub: dict[str, object]) -> str:
    # Existing Hugo pages keep their original body. Only replace the byline between its two separators.
    if not any(pub.get(key) for key, _, _ in AUTHOR_ROLES) and 'class="jp-author-role"' not in s:
        return s
    byline = re.compile(
        r'(<span class=mx-1>·</span>)<div class="group inline-flex [^"]+">.*?(?=<span class=mx-1>·</span>)',
        re.S,
    )
    authors = publication_authors_html(pub, detail=True)
    if not authors:
        return s
    result, count = byline.subn(lambda match: match[1] + authors, s, count=1)
    if not count:
        raise ValueError(f"Cannot locate publication byline for {pub['slug']}")
    return result


def apply_publication_detail_date(s: str, pub: dict[str, object]) -> str:
    if pub.get("date_precision") != "day":
        return s
    iso = publication_date_iso(pub)
    if not iso:
        return s
    display = publication_date_display(pub)
    year = iso[:4]
    time_html = (
        '<time class="mt-12 mb-8 block text-xs text-gray-500 ltr:text-right rtl:text-left dark:text-gray-400" '
        f'datetime={iso}T00:00:00.000Z><span>Publication date</span>\n{html.escape(display)}</time>'
    )
    s = re.sub(
        r'<meta property="article:published_time" content="[^"]*">',
        f'<meta property="article:published_time" content="{iso}T00:00:00+00:00">',
        s,
        count=1,
    )
    s = re.sub(
        r'<meta property="article:modified_time" content="[^"]*">',
        f'<meta property="article:modified_time" content="{iso}T00:00:00+00:00">',
        s,
        count=1,
    )
    s = re.sub(r'"datePublished":"[^"]+"', f'"datePublished":"{iso}T00:00:00Z"', s, count=1)
    s = re.sub(r'"dateModified":"[^"]+"', f'"dateModified":"{iso}T00:00:00Z"', s, count=1)
    time_pattern = re.compile(
        r'<time class="mt-12 mb-8 block text-xs text-gray-500 ltr:text-right rtl:text-left dark:text-gray-400"[^>]*>'
        r'<span>(?:Last updated on|Publication year|Publication date)</span>\s*[^<]+</time>',
        flags=re.S,
    )
    if time_pattern.search(s):
        s = time_pattern.sub(time_html, s, count=1)
    else:
        s = s.replace("</main>", time_html + "</main>", 1)
    s = re.sub(rf"Jan 1, {year}", display, s)
    return s


def apply_publication_detail_type(s: str, pub: dict[str, object]) -> str:
    if not is_thesis_record(pub):
        return s
    return re.sub(
        r'(<div class="font-bold text-2xl">Type</div>)<div>.*?</div>',
        r'\1<div>PhD thesis</div>',
        s,
        count=1,
        flags=re.S,
    )


def write_publication_assets_review(records: list[dict[str, object]]) -> None:
    """Merge new records without replacing reviewed values, columns, or row order."""
    existing_rows = publication_assets_by_slug()
    fields = ["slug", "title", "thumbnail_path", "thumbnail_status", "topic", "image_type", "manual_action"]
    existing_fields = []
    if PUBLICATION_ASSETS_REVIEW_CSV.exists():
        with PUBLICATION_ASSETS_REVIEW_CSV.open(encoding="utf-8-sig", newline="") as handle:
            existing_fields = list(csv.DictReader(handle).fieldnames or [])
        fields = existing_fields + [field for field in fields if field not in existing_fields]
    merged = {}
    for record in records:
        slug = str(record.get("slug") or anchor_id(str(record.get("title", ""))))
        status = str(record.get("thumbnail_status") or ("real" if record.get("thumbnail") else "fallback"))
        merged[slug] = {
            "slug": slug,
            "title": str(record.get("title", "")),
            "thumbnail_path": str(record.get("thumbnail") or PUBLICATION_FALLBACK_THUMB),
            "thumbnail_status": status,
            "topic": str(record.get("topic", "")),
            "image_type": str(record.get("image_type") or ("toc" if status == "real" else "fallback")),
            "manual_action": "" if status == "real" else "Replace with a verified TOC/graphical abstract if available.",
        }
        merged[slug].update(existing_rows.get(slug, {}))
    ordered_slugs = [slug for slug in existing_rows if slug in merged]
    ordered_slugs.extend(slug for slug in merged if slug not in existing_rows)
    if fields == existing_fields and [merged[slug] for slug in ordered_slugs] == list(existing_rows.values()):
        return
    with PUBLICATION_ASSETS_REVIEW_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(merged[slug] for slug in ordered_slugs)


def social_links_html() -> str:
    links = [
        (
            "ORCID",
            "https://orcid.org/0000-0003-2962-766X",
            '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11"></circle><g fill="var(--paper)"><circle cx="7.5" cy="7" r="1.15"></circle><path d="M6.6 9h1.8v9H6.6zm4-3h3a6 6 0 0 1 0 12h-3zm1.8 1.8v8.4h1.2a4.2 4.2 0 1 0 0-8.4z" fill-rule="evenodd"></path></g></svg>',
        ),
        (
            "Google Scholar",
            "https://scholar.google.com/citations?user=PoVXBKUAAAAJ&amp;hl=en",
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 1.8 8.8 12 14.6 22.2 8.8 12 3Zm-6.2 9.7V17l6.2 3.5 6.2-3.5v-4.3L12 16.2 5.8 12.7Z"></path></svg>',
        ),
        (
            "GitHub",
            "https://github.com/JunkeJiang",
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5c-5.25 0-9.5 4.36-9.5 9.72 0 4.29 2.72 7.93 6.49 9.21.48.09.65-.21.65-.47 0-.23-.01-1-.01-1.82-2.64.59-3.2-1.15-3.2-1.15-.43-1.12-1.06-1.42-1.06-1.42-.87-.61.07-.6.07-.6.96.07 1.47 1.01 1.47 1.01.86 1.5 2.25 1.07 2.8.82.09-.64.34-1.07.61-1.32-2.11-.25-4.33-1.08-4.33-4.8 0-1.06.37-1.93.98-2.61-.1-.25-.43-1.24.09-2.58 0 0 .8-.26 2.61 1a8.82 8.82 0 0 1 4.76 0c1.81-1.26 2.61-1 2.61-1 .52 1.34.19 2.33.09 2.58.61.68.98 1.55.98 2.61 0 3.73-2.22 4.55-4.34 4.8.35.31.66.92.66 1.85 0 1.33-.01 2.4-.01 2.73 0 .26.17.57.66.47a9.73 9.73 0 0 0 6.48-9.21c0-5.36-4.25-9.72-9.5-9.72Z"></path></svg>',
        ),
        (
            "LinkedIn",
            "https://www.linkedin.com/in/junke-jiang-051289197/",
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.45 3H3.55A1.55 1.55 0 0 0 2 4.55v14.9A1.55 1.55 0 0 0 3.55 21h16.9A1.55 1.55 0 0 0 22 19.45V4.55A1.55 1.55 0 0 0 20.45 3ZM8.15 18.2H5.5V9.75h2.65v8.45ZM6.82 8.58a1.54 1.54 0 1 1 0-3.08 1.54 1.54 0 0 1 0 3.08Zm11.88 9.62h-2.65v-4.11c0-.98-.02-2.24-1.37-2.24-1.37 0-1.58 1.07-1.58 2.17v4.18h-2.64V9.75h2.53v1.15h.04c.35-.66 1.21-1.36 2.5-1.36 2.67 0 3.17 1.76 3.17 4.05v4.61Z"></path></svg>',
        ),
    ]
    return '<div class="jp-social-links" role="group" aria-label="Academic profiles">' + "".join(
        f'<a class="jp-social-link" href="{url}" target="_blank" rel="noopener" title="{label} profile">{icon}<span>{label}</span></a>'
        for label, url, icon in links
    ) + "</div>"


# Keep the original fragment IDs stable for bookmarks in both languages.
RESEARCH_DIRECTIONS = [
    {
        "id": "efficient-electronic-structure-methods",
        "image": "/media/research/electronic-structure.png",
        "alt": "Band structures calculated with DFTB and ss-GW, with the band gaps marked.",
        "title": "Efficient Electronic-Structure Methods",
        "overview": "I use first-principles calculations and experimental data to develop and test efficient models of electronic structure.",
        "description": "I develop density functional tight-binding (DFTB) parameters using first-principles calculations and experimental data. In lead iodide and bromide perovskites, I test how well these models predict band gaps and effective masses as composition, dimensionality and local coordination change.",
        "tags": ["DFTB", "Parameterisation", "Transferability"],
        "links": [("Iodide parameters", "/publication/jiang-2025-flexible/"),
                  ("Bromide parameters", "/publication/jiang-2026-constructing/")],
    },
    {
        "id": "grain-boundary-defects-and-machine-learning-force-fields",
        "image": "/media/research/materials-design.png?v=grain-boundary-2",
        "alt": "Schematic of a halide vacancy at a perovskite grain boundary and the workflow from DFT to large-scale dynamics.",
        "title": "Machine-Learning Interatomic Potentials and Large-Scale Atomistic Simulations",
        "short_title": "Machine-Learning Interatomic Potentials",
        "overview": "I develop machine-learning potentials to follow how defects move at grain boundaries in large atomistic simulations.",
        "description": "At York, I develop machine-learning interatomic potentials (MLIPs) to study how defects move along grain boundaries in hybrid semiconductors. I use first-principles energies and forces to test how accurately these potentials describe the different atomic environments at a boundary.",
        "tags": ["MLIPs", "Molecular dynamics", "Grain boundaries"],
        "links": [("MCC conference presentation", "/news/mcc-summer-conference-2026/")],
    },
    {
        "id": "perovskite-stability-phase-transitions-and-formation",
        "image": "/media/research/energy-materials.png?v=phase-legend-2",
        "alt": "Perovskite crystal phases, their relative stability and the formation of a crystal from solution.",
        "title": "Phase Stability, Phase Transitions and Crystallization Dynamics",
        "short_title": "Phase Stability and Crystallization",
        "overview": "I study why one crystal structure is favoured over another and how solvents influence the pathways between them.",
        "description": "I use density functional theory and ab initio molecular dynamics to study what stabilises a crystal phase and how one phase transforms into another. In metal-halide perovskites, I investigate how composition and interactions with solvents influence crystallization and structural rearrangements.",
        "tags": ["DFT", "AIMD", "Crystallization"],
        "links": [("Phase instability", "/publication/jiang-2020-atomistic/"),
                  ("Solvent effects", "/publication/xi-2023-mechanism/")],
    },
    {
        "id": "optoelectronic-and-dielectric-properties",
        "image": "/media/research/semiconductor-devices.png",
        "alt": "Layered semiconductors, quantum dots and interfaces in photovoltaic and light-emitting devices.",
        "title": "Defects, Interfaces and Structure–Property Relationships in Optoelectronic Materials",
        "short_title": "Defects, Interfaces and Optoelectronic Properties",
        "overview": "I investigate how defects and interfaces change the way semiconductors absorb light and transfer charge.",
        "description": "I study how defects, interfaces and dimensionality affect electronic states, dielectric screening and charge transfer. In layered semiconductors and nanocrystals, I relate these processes to light absorption, emission and the stability of photovoltaic devices.",
        "tags": ["Defects", "Interfaces", "Optoelectronics"],
        "links": [("Carrier capture", "/publication/li-2024-electronic/"),
                  ("Photostability", "/publication/duan-2026-photostability/")],
    },
]


def research_direction_cards(*, overview: bool = False) -> str:
    cards = []
    heading = "h3" if overview else "h2"
    for direction in RESEARCH_DIRECTIONS:
        tag_html = "".join(f'<span class="jp-tag">{html.escape(tag)}</span>' for tag in direction["tags"])
        key = direction["id"]
        title = html.escape(direction["title"])
        links = ""
        if overview:
            title = html.escape(direction.get("short_title", direction["title"]))
            title = f'<a href="/research/#{key}">{title}</a>'
        else:
            items = "".join(f'<a class="jp-more" href="{href}">{html.escape(label)} {profile_pages.icon("arrow-right")}</a>'
                            for label, href in direction["links"])
            links = f'<div class="jp-link-list">{items}</div>'
        description = direction["overview" if overview else "description"]
        cards.append(
            f'<article class="jp-card jp-research-card" id="{key}">'
            f'<img src="{html.escape(direction["image"])}" alt="{html.escape(direction["alt"])}" width="1000" height="500" loading="lazy" decoding="async">'
            f'<{heading}>{title}</{heading}>'
            f'<p>{html.escape(description)}</p>'
            f'<div class="jp-tag-row">{tag_html}</div>{links}'
            "</article>"
        )
    return "".join(cards)


def news_records() -> list[dict[str, str]]:
    """Keep the reviewed order and derive one monthly label for all news views."""
    records = json.loads(NEWS_DATA_JSON.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("News metadata must be a list")
    slugs = set()
    for record in records:
        if not isinstance(record, dict) or any(
            not isinstance(record.get(field), str) or not record[field].strip()
            for field in ("slug", "title", "date", "body_html")
        ):
            raise ValueError("Every news item needs a slug, title, date, and body")
        slug = record["slug"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in slugs:
            raise ValueError(f"Invalid or duplicate news slug: {slug}")
        slugs.add(slug)
        value = record["date"]
        if not re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value):
            raise ValueError(f"Invalid news date: {slug}")
        date = datetime.strptime(value, "%Y-%m-%d" if len(value) == 10 else "%Y-%m")
        record["date_label"] = date.strftime("%B %Y")
    return records


def news_plain_text(body_html: str) -> str:
    """Keep figure captions out of archive excerpts and page descriptions."""
    class TextParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.parts = []
            self.figure_depth = 0

        def handle_starttag(self, tag, attrs):
            if tag == "figure":
                self.figure_depth += 1

        def handle_data(self, data):
            if not self.figure_depth:
                self.parts.append(data)

        def handle_endtag(self, tag):
            if tag == "figure" and self.figure_depth:
                self.figure_depth -= 1
            if not self.figure_depth and tag in {"p", "li", "figure", "h2", "h3"}:
                self.parts.append(" ")

    parser = TextParser()
    parser.feed(body_html)
    return " ".join("".join(parser.parts).split())


def news_date_html(record: dict[str, str]) -> str:
    return f'<time datetime="{record["date"][:7]}">{record["date_label"]}</time>'


def news_body() -> str:
    items = []
    for record in news_records():
        slug = record["slug"]
        title = html.escape(record["title"])
        summary = html.escape(news_plain_text(record["body_html"]))
        items.append(
            '<article class="jp-news-row">'
            f'<a class="jp-news-row-link" href="/news/{slug}/">'
            f'<div class="jp-news-date">{news_date_html(record)}</div>'
            f'<div class="jp-news-row-content"><h2 id="news-title-{slug}">{title}</h2>'
            f'<p>{summary}</p><span class="jp-news-read">Read news <span aria-hidden="true">&rarr;</span></span>'
            '</div></a></article>'
        )
    return (
        '<div class="page-body jp-page jp-news-page"><main>'
        '<header class="jp-news-header"><div class="jp-container">'
        '<h1 class="jp-news-title">News</h1>'
        '<p class="jp-lead">Publications, conferences, and academic activities.</p>'
        '</div></header><section class="jp-section jp-news-archive" aria-label="News archive">'
        '<div class="jp-container jp-news-list">' + "".join(items) + '</div></section>'
        '</main></div>'
    )


def news_detail_body(record: dict[str, str], records: list[dict[str, str]]) -> str:
    index = next(i for i, item in enumerate(records) if item["slug"] == record["slug"])
    navigation = []
    for position, label, klass in ((index + 1, "Older news", "older"), (index - 1, "Newer news", "newer")):
        if 0 <= position < len(records):
            other = records[position]
            navigation.append(
                f'<a class="jp-news-{klass}" href="/news/{other["slug"]}/">'
                f'<span>{label}</span><strong>{html.escape(other["title"])}</strong></a>'
            )
    pagination = '<nav class="jp-news-pagination" aria-label="More news">' + "".join(navigation) + '</nav>' if navigation else ""
    return (
        '<div class="page-body jp-page jp-news-page"><main class="jp-news-detail">'
        '<article class="jp-narrow"><header class="jp-news-article-header">'
        '<a class="jp-news-back" href="/news/">&larr; News</a>'
        f'<p class="jp-news-date">{news_date_html(record)}</p>'
        f'<h1 class="jp-news-article-title">{html.escape(record["title"])}</h1></header>'
        f'<div class="jp-news-content">{record["body_html"]}</div>{pagination}'
        '</article></main></div>'
    )


def news_page_metadata(s: str, record: dict[str, str] | None = None) -> str:
    """Replace inherited CV/article metadata without inventing news publication days."""
    url = f'{SITE_URL}/news/' + (f'{record["slug"]}/' if record else "")
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting" if record else "CollectionPage",
        "url": url,
        "name": record["title"] if record else "News",
    }
    if record:
        data.update(
            headline=record["title"],
            description=news_plain_text(record["body_html"]),
            author={"@type": "Person", "name": "Junke Jiang"},
            isPartOf={"@type": "CollectionPage", "url": f"{SITE_URL}/news/"},
        )
        if len(record.get("date", "")) == 10:
            data["datePublished"] = record["date"]
    s = re.sub(r'<meta property="(?:article:(?:published|modified)_time|og:updated_time)"[^>]*>', "", s)
    s = re.sub(r'<meta property="og:type"[^>]*>', "", s)
    s = re.sub(r'<script type=(?:"application/ld\+json"|application/ld\+json)>.*?</script>', "", s, flags=re.S)
    structured = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    og_type = "article" if record else "website"
    return s.replace('</head>', f'<meta property="og:type" content="{og_type}"><script type="application/ld+json">{structured}</script></head>', 1)


def generate_news_pages() -> None:
    records = news_records()
    make_page_from_template(
        "experience/index.html", "news/index.html", "News | Junke Jiang",
        "Publications, conferences, and academic activities from Junke Jiang.", "/news/", news_body(),
    )
    write("news/index.html", news_page_metadata(read("news/index.html")))
    for record in records:
        output = f'news/{record["slug"]}/index.html'
        make_page_from_template(
            "experience/index.html", output, f'{record["title"]} | Junke Jiang',
            news_plain_text(record["body_html"]), f'/news/{record["slug"]}/', news_detail_body(record, records),
        )
        write(output, news_page_metadata(read(output), record))

    # The former round-up now spans three reports. Open the archive at the newest one.
    for prefix, lang, label in (("", "en-us", "News"), ("zh/", "zh-Hans", "动态")):
        archive = f"/{prefix}news/"
        target = archive + "#news-title-emrs-spring-meeting-strasbourg-2025"
        write(
            f"{prefix}news/{RETIRED_NEWS_SLUG}/index.html",
            f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<title>{label} | Junke Jiang</title><link rel="canonical" href="{SITE_URL}{archive}">'
            f'<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url={target}">'
            f'</head><body><a href="{target}">{label}</a></body></html>\n',
        )


def sync_news_sitemap_entries() -> None:
    path = ROOT / "sitemap.xml"
    if not path.exists():
        return
    original = path.read_text(encoding="utf-8")
    s = original.replace(f"<url><loc>{SITE_URL}/news/{RETIRED_NEWS_SLUG}/</loc></url>", "")
    root = ET.fromstring(s)
    namespace = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
    existing = {item.text for item in root.findall(f"{namespace}url/{namespace}loc")}
    urls = [f"{SITE_URL}/news/"] + [f'{SITE_URL}/news/{record["slug"]}/' for record in news_records()]
    entries = "".join(f"<url><loc>{html.escape(url)}</loc></url>" for url in urls if url not in existing)
    if entries or s != original:
        path.write_text(s.replace("</urlset>", entries + "</urlset>", 1), encoding="utf-8")


def visitor_panel(*, full: bool) -> str:
    icon = profile_pages.icon
    controls = f'''<div class="jp-map-controls" hidden>
        <div role="group" aria-label="Map view">
          <button type="button" data-view="globe" aria-pressed="true" title="Globe" aria-label="Globe">{icon("earth")}</button>
          <button type="button" data-view="flat" aria-pressed="false" title="World map" aria-label="World map">{icon("map")}</button>
        </div>
        <button type="button" data-rotate title="Pause rotation" aria-label="Pause rotation">{icon("pause")}{icon("play")}</button>
      </div>'''
    chart = '''
      <figure class="jp-visit-history">
        <figcaption><h2>Daily visits</h2><output></output></figcaption>
        <div class="jp-days" role="group" aria-label="Daily visits over the last 30 days"></div>
        <div class="jp-axis"><time></time><span>UTC</span><time></time></div>
      </figure>''' if full else ""
    return f'''<div class="jp-visitor-panel">
    <figure class="jp-atlas">
      <canvas class="jp-world" role="img" aria-label="Visits by country or region" width="460" height="420"></canvas>
      {controls}
      <figcaption class="jp-map-label" aria-live="polite" hidden></figcaption>
    </figure>
    <div class="jp-visit-overview">
      <p class="jp-demo" hidden>Preview only · Sample data</p>
      <p class="jp-map-status" role="status"></p>
      <noscript>JavaScript is required to display the visitor map.</noscript>
      <button type="button" class="jp-more jp-map-retry" hidden>{icon("refresh-cw")}Try again</button>
      <div class="jp-visit-data" hidden>
        <p class="jp-visit-summary"></p>
        <dl class="jp-visit-counts">
          <div><dt>Today</dt><dd data-count="today"></dd></div>
          <div><dt>Last 30 days</dt><dd data-count="month"></dd></div>
          <div><dt>All time</dt><dd data-count="total"></dd></div>
        </dl>{chart}
      </div>
    </div>
  </div>'''


def visitors_body() -> str:
    return f'''<div class="page-body jp-page jp-visitors">
<main class="jp-container">
  <a class="jp-back" href="/#visitor-map">{profile_pages.icon("arrow-left")}Back to home</a>
  <h1 class="jp-title">Visitor Map</h1>
  {visitor_panel(full=True)}
  <div class="jp-breakdowns" hidden>
    <section>
      <h2>Countries and regions</h2>
      <ol data-ranking="countries" id="visitor-regions"></ol>
      <button type="button" class="jp-more jp-region-toggle" aria-expanded="false" aria-controls="visitor-regions" hidden>
        <span>Show all regions</span>{profile_pages.icon("chevron-down")}
      </button>
    </section>
    <section><h2>Traffic sources</h2><ol data-ranking="sources"></ol></section>
    <section><h2>Devices</h2><ol data-ranking="devices"></ol></section>
  </div>
  <p class="jp-note">Visits are counted once per browser tab, not per person. Locations are approximate. Only aggregate counts are saved, without IP addresses or precise locations.</p>
</main>
</div>'''


def home_body() -> str:
    return f'''<div class="page-body jp-page jp-home">
<main>
<section class="jp-hero jp-profile">
  <div class="jp-container jp-hero-grid">
    <div class="jp-intro">
      <p class="jp-kicker">Computational Materials Physics<span class="jp-divider"> · </span><span>Electronic Structure &amp; Atomistic Dynamics</span></p>
      <h1 class="jp-title">Junke Jiang</h1>
      <div class="jp-affiliation">
        <p><strong>{CURRENT_TITLE}</strong><span class="jp-divider"> · </span><span>University of York, United Kingdom</span></p>
        <a href="https://www.york.ac.uk/physics-engineering-technology/" target="_blank" rel="noopener">School of Physics, Engineering and Technology</a>
      </div>
      <p class="jp-subtitle">I develop efficient electronic-structure methods and machine-learning interatomic potentials to investigate how atomic structure, defects and dynamics govern the properties of complex materials. My research bridges quantum-mechanical calculations, data-driven modelling and large-scale atomistic simulations, with applications in semiconductors and energy materials.</p>
      <div class="jp-intro-links">
        {social_links_html()}
        <div class="jp-profile-links">
          <a class="jp-more" href="/experience/">{profile_pages.icon("file-text")}CV</a>
          <span class="jp-contact-link">{profile_pages.icon("mail")}<a href="#contact">Contact</a></span>
        </div>
      </div>
    </div>
    <img class="jp-portrait" src="/author/junke-jiang/avatar.jpg" alt="Junke Jiang" width="684" height="685" fetchpriority="high">
  </div>
</section>
<section class="jp-section" id="directions">
  <div class="jp-container">
    <div class="jp-heading-row">
      <h2 class="jp-heading">Research Directions</h2>
      <a class="jp-more" href="/research/">Explore research {profile_pages.icon("arrow-right")}</a>
    </div>
    <p class="jp-lead">How does atomic motion change the electronic properties of materials at length and time scales beyond the reach of routine first-principles calculations?</p>
    <div class="jp-grid jp-overview-grid">
      {research_direction_cards(overview=True)}
    </div>
    <details class="jp-vision" open>
      <summary>Research Vision</summary>
      <div class="jp-grid jp-grid--two">
        <div>
          <h3>From atomic motion to electronic response</h3>
          <p>My goal is to follow how electronic states evolve as atoms move. Machine-learning potentials can generate atomic trajectories, while efficient electronic-structure models can reveal how the band edges and the localisation of charge carriers change along those trajectories.</p>
        </div>
        <div>
          <h3>Current Direction</h3>
          <p>At York, I study defect dynamics at grain boundaries in hybrid semiconductors. A central question is whether a model that works in the crystal interior can also describe the distorted atomic environments at a grain boundary.</p>
        </div>
      </div>
    </details>
  </div>
</section>
<section class="jp-section jp-section--soft" id="papers">
  <div class="jp-container">
    <div class="jp-heading-row">
      <h2 class="jp-heading">Selected Publications</h2>
      <a class="jp-more" href="/publication/">All publications {profile_pages.icon("arrow-right")}</a>
    </div>
    <p class="jp-lead">These studies span electronic-structure model development, solvent-driven phase transformations, photostability and light emission from nanocrystals.</p>
    <p class="jp-note">{author_legend()}</p>
    {home_publications()}
    <div class="jp-link-list">
      <a class="jp-more" href="https://scholar.google.com/citations?user=PoVXBKUAAAAJ&amp;hl=en" target="_blank" rel="noopener">Google Scholar {profile_pages.icon("arrow-up-right")}</a>
    </div>
  </div>
</section>
<section class="jp-section" id="contact">
  <div class="jp-container jp-grid jp-grid--two">
    <div>
      <h2 class="jp-heading">Contact</h2>
      <p class="jp-lead">For research collaborations and academic enquiries in computational materials science, efficient electronic-structure methods, energy materials, machine-learning interatomic potentials, or related topics, please contact me using the work email below. I also welcome collaborations with experimental researchers.</p>
    </div>
    <div class="jp-card">
      <h3>Junke Jiang</h3>
      <p>School of Physics, Engineering and Technology<br>University of York, Heslington, York YO10 5DD, United Kingdom</p>
      <p>Work email: <span>{PUBLIC_EMAIL}</span></p>
      {social_links_html()}
    </div>
  </div>
</section>
<div class="jp-container jp-visitor-link" id="visitor-map">
  <details>
    <summary>{profile_pages.icon("earth")}Visitor Map{profile_pages.icon("chevron-down")}</summary>
    {visitor_panel(full=False)}
  </details>
  <a class="jp-more" href="/visitors/">View statistics {profile_pages.icon("arrow-right")}</a>
</div>
</main>
</div>'''


def research_body() -> str:
    return f'''<div class="page-body jp-page">
<section class="jp-hero">
  <div class="jp-container">
    <p class="jp-kicker">Research</p>
    <h1 class="jp-title">Computational Methods for Complex Materials</h1>
    <p class="jp-subtitle">How do defects, interfaces and thermal motion change the electronic properties of a material? I develop models of electronic structure and atomic motion to study these effects in semiconductors and energy materials.</p>
  </div>
</section>
<section class="jp-section">
  <div class="jp-container jp-grid jp-grid--two">
    {research_direction_cards()}
  </div>
</section>
<section class="jp-section jp-section--soft">
  <div class="jp-container">
    <h2 class="jp-heading">Model Development and Validation</h2>
    <ul class="jp-list">
      <li><h3>What makes a useful electronic-structure model?</h3><p>Two models can predict the same band gap but different band curvatures. I compare calculated band structures and effective masses with theoretical and experimental reference data to assess what a model captures beyond the gap.</p></li>
      <li><h3>When does a model need new parameters?</h3><p>Metal-halide perovskites provide a test case: changing the halide, the dimensionality or the way neighbouring octahedra connect changes the local environment. I investigate which predictions remain reliable and where the model needs to be recalibrated.</p></li>
    </ul>
  </div>
</section>
<section class="jp-section">
  <div class="jp-container">
    <h2 class="jp-heading">Electronic Properties Across Materials</h2>
    <p class="jp-lead">My work on other semiconductors explores how dimensionality shapes light absorption and how lattice vibrations affect charge transport.</p>
    <div class="jp-link-list">
      <a class="jp-more" href="/publication/jiang-2017-exploration/">Light absorption in Nb₃X₈ monolayers {profile_pages.icon("arrow-right")}</a>
      <a class="jp-more" href="/publication/xu-2026-influence/">Electron–phonon interactions in CuI {profile_pages.icon("arrow-right")}</a>
    </div>
  </div>
</section>
</div>'''


def cv_body() -> str:
    interests = "".join(
        f'<li><a href="/research/#{item["id"]}">{html.escape(item["title"])}</a></li>'
        for item in RESEARCH_DIRECTIONS
    )
    return f'''<div class="page-body jp-page">
<section class="jp-hero">
  <div class="jp-container">
    <p class="jp-kicker">Academic CV</p>
    <h1 class="jp-title">Junke Jiang</h1>
    <p class="jp-subtitle">{CURRENT_TITLE} · University of York</p>
    <div class="jp-actions">
      {profile_pages.cv_downloads(False)}
      <a class="jp-button jp-button--ghost" href="/#contact">Contact</a>
    </div>
    {social_links_html()}
    <p class="jp-hero-contact">Email: <span>{PUBLIC_EMAIL}</span></p>
  </div>
</section>
<section class="jp-section" id="research-profile">
  <div class="jp-container jp-grid jp-grid--two">
    <div>
      <h2 class="jp-heading">Research Profile</h2>
      <p class="jp-lead">I develop efficient electronic-structure methods and machine-learning interatomic potentials for semiconductors and energy materials. To build and validate semiempirical density functional tight-binding (DFTB) models, I combine first-principles calculations and experimental data. My research focuses on how atomic motion, defects and interfaces affect electronic properties.</p>
    </div>
    <div>
      <h2 class="jp-heading">Research Interests</h2>
      <ol class="jp-cv-interests">{interests}</ol>
    </div>
  </div>
</section>
<section class="jp-section">
  <div class="jp-container">
    <h2 class="jp-heading">Appointments</h2>
    <div class="jp-timeline">
      <div class="jp-timeline-item"><div class="jp-date">Mar 2026–present</div><div><h3>Research Associate · University of York</h3><p>I develop machine-learning interatomic potentials for large-scale simulations of defect dynamics at grain boundaries in hybrid semiconductors. School of Physics, Engineering and Technology, York, United Kingdom. Mentor: Prof. Keith McKenna.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Nov 2022–Oct 2026</div><div><h3>Guest Researcher · University of Rennes</h3><p>Collaborated on semiempirical methods for modelling optoelectronic materials and on simulations of layered perovskites and devices.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Nov 2022–Aug 2025</div><div><h3>Postdoctoral Researcher · Institut FOTON, INSA Rennes</h3><p>Developed semiempirical methods for large-scale electronic-structure simulations. Studied the optical, electronic and dielectric properties of layered perovskites to guide materials and device design. Mentors: Prof. Jacky Even and Dr. Claudine Katan.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Apr–May 2023</div><div><h3>Visiting Researcher · University of Bremen</h3><p>Developed and tested DFTB parameters for large-scale electronic-structure calculations, using metal-halide perovskites to assess accuracy and transferability. Bremen Center for Computational Materials Science, Germany. Mentors: Dr. Bálint Aradi and Prof. Thomas Frauenheim.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Nov 2021–Nov 2022</div><div><h3>Postdoctoral Researcher · Institut des Sciences Chimiques de Rennes</h3><p>Modelled the electronic properties of layered perovskites to guide the design of photovoltaic devices and light-emitting diodes. Mentors: Dr. Claudine Katan and Prof. Jacky Even.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Oct–Nov 2021</div><div><h3>Visiting Scholar · Institut des Sciences Chimiques de Rennes</h3><p>Used simulations to guide the design and optimisation of perovskite materials and devices.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Sep 2017–Aug 2021</div><div><h3><span style="font-weight: 400">Junior Researcher</span> · Netherlands Organisation for Scientific Research (NWO)</h3><p>Conducted research at Eindhoven University of Technology through the Computational Sciences for Energy Research (CSER) programme, funded by NWO and Shell.</p></div></div>
      <div class="jp-timeline-item"><div class="jp-date">Sep 2017–Oct 2021</div><div><h3>Doctoral Researcher · Eindhoven University of Technology</h3><p>Used DFT and ab initio molecular dynamics to understand phase stability in lead-halide and lead-free perovskites.</p></div></div>
    </div>
  </div>
</section>
<section class="jp-section jp-section--soft">
  <div class="jp-container jp-grid jp-grid--two">
    <div>
      <h2 class="jp-heading">Education</h2>
      <div class="jp-timeline">
        <div class="jp-timeline-item"><div class="jp-date">2017-2021</div><div><h3>PhD in Applied Physics · Eindhoven University of Technology</h3><p>Supervisors: Prof. Shuxia Tao and Prof. Peter A. Bobbert.</p></div></div>
        <div class="jp-timeline-item"><div class="jp-date">2014-2017</div><div><h3>MSc in Mechatronic Engineering · Guilin University of Electronic Technology</h3><p>First Class Honours</p></div></div>
        <div class="jp-timeline-item"><div class="jp-date">2010-2014</div><div><h3>BEng in Microelectronics Manufacturing Engineering · Guilin University of Electronic Technology</h3></div></div>
      </div>
    </div>
    <div>
      <h2 class="jp-heading">Skills</h2>
      <div class="jp-card">
        <h3>Theory and Simulation</h3>
        <p>DFT, DFTB, molecular dynamics, machine-learning interatomic potentials (MLIPs), DFT-1/2, solid-state physics, semiconductor physics.</p>
        <h3>Programming and Software</h3>
        <p>Python, Bash; DFTB+, SIESTA, VASP, CP2K, PyTorch, GPUMD, AMS, Materials Studio, Hefei-NAMD, Gaussian, QuantumATK, gnuplot, ChemDraw, ChemOffice, VMD.</p>
      </div>
    </div>
  </div>
</section>
<section class="jp-section">
  <div class="jp-container jp-grid jp-grid--two">
    <div>
      <h2 class="jp-heading">Awards</h2>
      <ul class="jp-list">
        <li><h3>2019</h3><p>Science China Materials Annual Excellent Paper Award. One of ten papers selected from those published in 2016–2017.</p></li>
        <li><h3>2017</h3><p>Outstanding Master's Thesis (top 1–2%), Guilin University of Electronic Technology.</p></li>
        <li><h3>2017</h3><p>Outstanding Master's Graduate (top 1%), Guangxi Zhuang Autonomous Region.</p></li>
        <li><h3>2016</h3><p>National Scholarship, Ministry of Education of China.</p></li>
        <li><h3>2014-2017</h3><p>First-Class Graduate Scholarship, Guilin University of Electronic Technology.</p></li>
        <li><h3>2015</h3><p>Third Prize, National Multimedia Courseware Design Competition.</p></li>
      </ul>
    </div>
    <div>
      <h2 class="jp-heading">Projects and Service</h2>
      <ul class="jp-list">
        <li style="text-wrap: balance"><h3>Collaborative projects</h3>
          <p>Contributed to the EPSRC-funded project Tailoring structure–property relationships in metal halide perovskites at an atomistic level.</p>
          <p>Contributed to PHANTASTIC (M-ERA.NET).</p>
          <p>Contributed to PeroCUBE (Horizon 2020).</p>
          <p>Contributed to POLLOC (Horizon 2020).</p>
          <p>Contributed to the NWO CSER programme.</p>
          <p>Led a Guangxi graduate innovation project.</p>
        </li>
        <li id="editorial-and-reviewing"><h3>Academic Service</h3>
          <p><a href="/news/nanomaterials-editorial-board-2025/"><em>Nanomaterials</em> · Early Career Editorial Board Member</a><br>
            <a href="https://www.mdpi.com/news/13173" target="_blank" rel="noopener">2025–2026 editorial board announcement</a></p>
          <p><a href="/news/nanomaterials-special-issue-2024/"><em>Nanomaterials</em> · Guest Editor</a><br>
            <a href="https://www.mdpi.com/journal/nanomaterials/special_issues/15IH9N0SF9" target="_blank" rel="noopener">Special issue: Low-Dimensional Perovskite Materials and Devices</a></p>
          <p><a href="/news/micromachines-special-issue-2023/"><em>Micromachines</em> · Guest Editor</a><br>
            <a href="https://www.mdpi.com/journal/micromachines/special_issues/01NCLZ4C0A" target="_blank" rel="noopener">Special issue: Perovskite and Perovskite-Like Materials and Devices</a></p>
          <p>Reviewer for more than 50 journals, including <em>Advanced Materials</em>, <em>Physical Review Letters</em>, and <em>Nano Letters</em>.</p>
        </li>
      </ul>
    </div>
  </div>
</section>
</div>'''


def teaching_body() -> str:
    return '''<div class="page-body jp-page">
<section class="jp-hero">
  <div class="jp-container">
    <p class="jp-kicker">Teaching and Mentoring</p>
    <h1 class="jp-title">Computational materials teaching and research training</h1>
    <p class="jp-subtitle">Teaching experience from the latest CV, together with supervision interests for future students and collaborators.</p>
  </div>
</section>
<section class="jp-section">
  <div class="jp-container jp-grid jp-grid--two">
    <article class="jp-card">
      <h2>Computational Materials Science</h2>
      <p>Teaching Assistant, Autumn 2018.</p>
      <p>Supported instruction in computational approaches for materials modelling and simulation.</p>
    </article>
    <article class="jp-card">
      <h2>Finite Element Modeling</h2>
      <p>Lecturer, Spring 2019.</p>
      <p>Delivered teaching related to finite-element methods and simulation workflows.</p>
    </article>
  </div>
</section>
<section class="jp-section jp-section--soft">
  <div class="jp-container">
    <h2 class="jp-heading">Future Supervision Interests</h2>
    <p class="jp-lead">I am interested in mentoring students and collaborators working at the intersection of computational materials science, semiconductor physics, perovskite materials, and data-driven atomistic simulation.</p>
    <div class="jp-tag-row"><span class="jp-tag">DFT and DFTB</span><span class="jp-tag">Perovskite stability</span><span class="jp-tag">Machine-learning potentials</span><span class="jp-tag">Hybrid semiconductors</span><span class="jp-tag">PV and LED materials</span></div>
  </div>
</section>
</div>'''


def bib_field(text: str, name: str) -> str:
    match = re.search(rf"\b{name}\s*=\s*(?:\{{(.*?)\}}|\"(.*?)\"|([^,\n]+))", text, flags=re.S | re.I)
    if not match:
        return ""
    value = next(group for group in match.groups() if group is not None)
    value = value.replace("\n", " ")
    value = value.replace("--", "-")
    value = re.sub(r"\s+", " ", value).strip()
    return value.strip("{} ")


def clean_bib_value(value: str) -> str:
    value = value.replace("{", "").replace("}", "")
    value = value.replace("\\&", "&")
    value = value.replace("--", "-")
    value = re.sub(r"\s+", " ", value).strip()
    return value


def publication_venue_from_bib(text: str, metadata: dict[str, str]) -> str:
    """Return the richest reliable venue/citation string available locally."""
    venue = clean_bib_value(bib_field(text, "journal") or bib_field(text, "booktitle") or bib_field(text, "publisher"))
    if not venue:
        return ""
    # The archive follows the online date; the citation follows the journal volume.
    year = clean_bib_value(bib_field(text, "year") or metadata.get("displayed_publication_year"))
    volume = clean_bib_value(bib_field(text, "volume"))
    number = clean_bib_value(bib_field(text, "number"))
    pages = clean_bib_value(
        bib_field(text, "pages")
        or bib_field(text, "article-number")
        or bib_field(text, "articleno")
        or bib_field(text, "eid")
        or bib_field(text, "eprint")
    )
    parts = [venue]
    if year and year not in venue:
        parts.append(year)
    if volume:
        parts.append(f"{volume}({number})" if number else volume)
    if pages and pages not in parts:
        parts.append(pages)
    return ", ".join(parts)


def apply_publication_detail_venue(s: str, pub: dict[str, object]) -> str:
    venue = str(pub.get("venue") or "").strip()
    if not venue:
        return s
    pattern = re.compile(
        r'(<div class="font-bold text-2xl">Publication</div>)<div><em>.*?</em></div>',
        flags=re.S,
    )
    return pattern.sub(
        lambda match: match.group(1) + f"<div><em>{html.escape(venue)}</em></div>",
        s,
        count=1,
    )


def publication_body() -> str:
    all_records = publication_records(include_selected=True)
    theses = [record for record in all_records if is_thesis_record(record)]
    archive = [record for record in all_records if not is_thesis_record(record)]
    selected_records = selected_publication_records()
    selected_html = "".join(publication_card(record, featured=True) for record in selected_records)
    archive_html = archive_sections_html(archive)
    thesis_html = "".join(publication_card(record) for record in theses)
    sidebar = publications_sidebar(archive, has_theses=bool(theses))
    topic_html = topic_overview_html(archive)
    tag_html = tag_cloud_html(archive)
    related_html = "".join(publication_card(record, related=True) for record in method_development_publications(archive))
    years = sorted({publication_sort_key(item)[0] for item in all_records} - {0}, reverse=True)
    year_options = "".join(f'<option value="{year}">{year}</option>' for year in years)
    topic_options = "".join(
        f'<option value="{anchor_id(topic)}">{html.escape(topic)}</option>'
        for topic in topic_counts(all_records)
    )
    return f'''<div class="page-body jp-page jp-papers">
<main>
<section class="jp-hero" aria-label="Publications">
  <div class="jp-container">
    <div class="jp-heading-row">
      <h1 class="jp-title">Publications</h1>
      <a class="jp-more" href="https://scholar.google.com/citations?user=PoVXBKUAAAAJ&amp;hl=en" target="_blank" rel="noopener">Google Scholar {profile_pages.icon("arrow-up-right")}</a>
    </div>
    <p class="jp-subtitle">A browsable research portfolio organized by selected papers, publication year, and research theme, with DOI and local resource links where available.</p>
    <form class="jp-filters" role="search" aria-label="Search publications" hidden>
      <label>{profile_pages.icon("search")}<input type="search" name="q" aria-label="Search publications" placeholder="Title, author, journal, DOI or keyword"></label>
      <select name="year" aria-label="By Year"><option value="">All years</option>{year_options}</select>
      <select name="topic" aria-label="By Topic"><option value="">All topics</option>{topic_options}</select>
      <button type="reset" disabled>Reset</button>
    </form>
    <p class="jp-results" role="status"></p>
  </div>
</section>
<div class="jp-section" id="overview">
  <div class="jp-container jp-publications-layout">
    {sidebar}
    <div class="jp-publications-main">
      <section class="jp-pub-overview" aria-label="Overview">
        <h2 class="jp-sr-only">Selected and complete publication record</h2>
        <p class="jp-lead">This portfolio spans metal-halide perovskites, electronic-structure methods, interfaces, defects, low-dimensional materials, and optoelectronic applications.</p>
        <div class="jp-pub-stat-grid">
          <div><strong>{len(all_records)}</strong><span>publication records</span></div>
          <div><strong>{len(topic_counts(archive))}</strong><span>active topics</span></div>
          <div><strong>{sum(1 for record in all_records if record.get("doi"))}</strong><span>DOI links</span></div>
          <div><strong>{sum(1 for record in all_records if record.get("date_precision") == "day")}</strong><span>exact dates</span></div>
        </div>
      </section>
      <section id="selected-publications" class="jp-pub-section">
        <h2 class="jp-heading">Selected Publications</h2>
        <p class="jp-note">{author_legend()}</p>
        <div class="jp-pub-card-list jp-pub-card-list--selected">{selected_html}</div>
        <p class="jp-note">For current citation metrics, please consult Google Scholar.</p>
      </section>
      <section id="thesis" class="jp-pub-section">
        <h2 class="jp-heading">Thesis</h2>
        <p class="jp-lead">Doctoral thesis listed separately from peer-reviewed journal articles.</p>
        <div class="jp-pub-card-list">{thesis_html}</div>
      </section>
      <section id="data-parameters" class="jp-pub-section jp-resource-panel">
        <h2 class="jp-heading">Data / Parameters</h2>
        <p class="jp-lead">Verified resource links are shown on DFTB method papers and collected here for convenience.</p>
        <div class="jp-resource-list">
          <article><h3>Lead-iodide perovskite DFTB parameters</h3><p>Resources associated with the 2025 Physical Review Materials parameter paper.</p><div class="jp-pub-links"><a href="{DFTB_GITHUB_RELEASES}" target="_blank" rel="noopener">GitHub Releases</a><a href="{DFTB_ZENODO_RECORD}" target="_blank" rel="noopener">Zenodo Record</a><a href="/publication/jiang-2025-flexible/">Publication</a></div></article>
          <article><h3>Lead-bromide perovskite DFTB parameters</h3><p>Parameter repository associated with the 2026 Journal of Chemical Physics paper.</p><div class="jp-pub-links"><a href="{DFTB_BROMIDE_REPOSITORY}" target="_blank" rel="noopener">DFTB Parameters</a><a href="/publication/jiang-2026-constructing/">Publication</a></div></article>
        </div>
      </section>
      <section id="by-tag" class="jp-pub-section">
        <h2 class="jp-heading">By Tag</h2>
        {tag_html}
      </section>
      <section id="by-topic" class="jp-pub-section">
        <h2 class="jp-heading">By Topic</h2>
        {topic_html}
      </section>
      <section id="related-publications" class="jp-pub-section">
        <h2 class="jp-heading">You May Also Be Interested In</h2>
        <p class="jp-lead">A small set of papers connected to the DFTB/perovskite method-development thread.</p>
        <div class="jp-pub-card-list">{related_html}</div>
      </section>
      <section id="publication-archive" class="jp-pub-section">
        <h2 class="jp-heading">Publication Archive</h2>
        <p class="jp-lead">Publications are listed newest first by their recorded publication date, with venue citations, research tags, and available resources.</p>
        <p class="jp-note">{author_legend()}</p>
        {archive_html}
      </section>
    </div>
  </div>
</div>
</main>
</div>'''


def update_page(path: str, title: str, description: str, url_path: str, body: str) -> None:
    s = read(path)
    s = update_nav_and_shared_head(s, path)
    s = update_meta(s, title, description, url_path)
    s = replace_body(s, body)
    write(path, s)


def make_page_from_template(template_path: str, output_path: str, title: str, description: str, url_path: str, body: str) -> None:
    s = read(template_path)
    s = update_nav_and_shared_head(s, output_path)
    s = update_meta(s, title, description, url_path)
    s = replace_body(s, body)
    write(output_path, s)


def update_sitemap() -> None:
    path = ROOT / "sitemap.xml"
    if not path.exists():
        return
    s = path.read_text(encoding="utf-8")
    if "<loc>https://junkejiang.github.io/research/</loc>" in s or "<loc>https://junkejiang.com/research/</loc>" in s:
        return
    entry = (
        "<url><loc>https://junkejiang.com/research/</loc>"
        f"<lastmod>{TODAY}T00:00:00+00:00</lastmod></url>"
    )
    s = s.replace("</urlset>", entry + "</urlset>")
    s = s.replace("https://junkejiang.github.io/", "https://junkejiang.com/")
    path.write_text(s, encoding="utf-8")


def cleanup_generated_outputs() -> None:
    text_suffixes = {".html", ".xml"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in text_suffixes:
            continue
        if path.relative_to(ROOT).parts[0] == "zh":
            continue
        s = path.read_text(encoding="utf-8", errors="ignore")
        s = remove_public_citation_links(s)
        s = remove_removed_publication_references(s)
        s = normalize_site_icons(s)
        s = re.sub(r'<script src="/livereload\.js\?[^"]*"[^>]*></script>\s*', "", s)
        s = s.replace('href="/uploads/resume.pdf"', 'href="/uploads/resume.pdf"')
        s = s.replace(OLD_TITLE, CURRENT_TITLE)
        s = mask_contact_email(s)
        s = s.replace("https://junkejiang.github.io/", "https://junkejiang.com/")
        s = re.sub(
            r'(<div class="text-sm font-bold text-neutral-700 dark:text-neutral-300">)Postdoctoral Researcher(</div>)',
            rf"\1{CURRENT_TITLE}\2",
            s,
        )
        s = s.replace("Bib" + "TeX", "citation metadata")
        s = s.replace("bib" + "tex", "citation metadata")
        s = s.replace("&lt;em>" + "Cite" + "&lt;/em>", "citation metadata")
        s = s.replace("<em>" + "Cite" + "</em>", "citation metadata")
        s = s.replace(">" + "Cite" + "</a>", "></a>")
        if path.suffix.lower() == ".html" and "/publication/" in s:
            if path.parent.name in {"jiangsupplementary", "wangsupporting"}:
                s = remove_publication_last_updated_block(s)
            s = normalize_publication_date_placeholders(s)
        if path.suffix.lower() == ".html" and path.relative_to(ROOT).as_posix().startswith("publication_types/"):
            s = remove_placeholder_publication_type_metadata(s)
        if path.suffix.lower() == ".xml" and "/publication/" in s:
            s = normalize_publication_feed_date_placeholders(s)
            if path.relative_to(ROOT).as_posix() == "publication/index.xml":
                s = filter_publication_feed(s)
        if path.name == "sitemap.xml":
            s = normalize_publication_sitemap_date_placeholders(s)
            s = filter_publication_sitemap(s)
        path.write_text(s, encoding="utf-8")


def normalize_publication_date_placeholders(s: str) -> str:
    """Remove misleading Jan. 1 placeholder dates from public publication pages."""
    modified = re.search(r'article:modified_time" content="(\d{4}-\d{2}-\d{2})T00:00:00\+00:00"', s)
    month_names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    if modified:
        iso = modified.group(1)
        year, month, day = iso.split("-")
        exact_display = f"{month_names[int(month) - 1]} {int(day)}, {year}"
        s = re.sub(
            r'article:published_time" content="[^"]+"',
            f'article:published_time" content="{iso}T00:00:00+00:00"',
            s,
        )
        s = re.sub(
            r'article:modified_time" content="[^"]+"',
            f'article:modified_time" content="{iso}T00:00:00+00:00"',
            s,
        )
        s = re.sub(r'"datePublished":"[^"]+"', f'"datePublished":"{iso}T00:00:00Z"', s)
        s = re.sub(r'"dateModified":"[^"]+"', f'"dateModified":"{iso}T00:00:00Z"', s)
        if not iso.endswith("-01-01"):
            s = re.sub(rf"Jan 1, {year}", exact_display, s)
            s = re.sub(rf"(<span class=mr-1>){year}(</span>)", rf"\1{exact_display}\2", s)
            s = re.sub(
                rf"datetime={year}-01-01T00:00:00\.000Z",
                f"datetime={iso}T00:00:00.000Z",
                s,
            )
            s = re.sub(
                r'(<time[^>]*><span>)(Last updated on|Publication year)(</span>)',
                r"\1Publication date\3",
                s,
            )
            s = re.sub(rf"(Publication date</span>\s*){year}", rf"\1{exact_display}", s)
            return s
        s = remove_placeholder_publication_metadata(s, year)
    s = re.sub(
        r'(<time[^>]*datetime=\d{4}-01-01T00:00:00\.000Z><span>)Last updated on(</span>)',
        r"\1Publication year\2",
        s,
    )
    s = re.sub(r"Jan 1, ((?:19|20)\d{2})", r"\1", s)
    return s


def remove_placeholder_publication_metadata(s: str, year: str) -> str:
    s = re.sub(
        rf'<meta property="article:(?:published|modified)_time" content="{year}-01-01T00:00:00\+00:00">',
        "",
        s,
    )
    s = re.sub(rf'"datePublished":"{year}-01-01T00:00:00Z"', f'"datePublished":"{year}"', s)
    s = re.sub(rf'"dateModified":"{year}-01-01T00:00:00Z"', f'"dateModified":"{year}"', s)
    s = re.sub(rf'datetime="?{year}-01-01T00:00:00\.000Z"?', f'datetime="{year}"', s)
    return s


def normalize_publication_feed_date_placeholders(s: str) -> str:
    def clean_item(match: re.Match[str]) -> str:
        item = match.group(0)
        if "/publication/" not in item:
            return item
        return re.sub(
            r"<pubDate>\w{3}, 01 Jan (?:19|20)\d{2} 00:00:00 \+0000</pubDate>",
            "",
            item,
        )

    return re.sub(r"<item>.*?</item>", clean_item, s)


def filter_publication_feed(s: str) -> str:
    allowed = allowed_publication_slugs()

    def keep_or_drop(match: re.Match[str]) -> str:
        item = match.group(0)
        slug_match = re.search(r"https://junkejiang\.com/publication/([^/]+)/", item)
        if not slug_match:
            return item
        return item if slug_match.group(1) in allowed else ""

    return re.sub(r"<item>.*?</item>", keep_or_drop, s, flags=re.S)


def publication_feed_item(pub: dict[str, object]) -> str:
    url = f"{SITE_URL}{pub['href']}"
    description = str(pub.get("summary") or abstract_excerpt(str(pub.get("abstract") or "")) or "")
    iso = publication_date_iso(pub) if pub.get("date_precision") == "day" else ""
    date_html = f"<pubDate>{format_datetime(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc))}</pubDate>" if iso else ""
    return (
        "<item>"
        f"<title>{html.escape(str(pub['title']))}</title>"
        f"<link>{html.escape(url)}</link>"
        f"<guid>{html.escape(url)}</guid>"
        f"{date_html}"
        f"<description>{html.escape(description)}</description>"
        "</item>"
    )


def publication_page_exists(pub: dict[str, object]) -> bool:
    href = str(pub.get("href") or "")
    if not href:
        return False
    page_path = ROOT / href.lstrip("/") / "index.html"
    return page_path.exists()


def sync_publication_feed_entries() -> None:
    path = ROOT / "publication" / "index.xml"
    if not path.exists():
        return
    s = filter_publication_feed(path.read_text(encoding="utf-8"))
    existing = set(re.findall(r"<link>(https://junkejiang\.com/publication/[^<]+)</link>", s))
    missing = []
    for pub in publication_records(include_selected=True):
        if not publication_page_exists(pub):
            continue
        url = f"{SITE_URL}{pub['href']}"
        if url not in existing:
            missing.append(pub)
            existing.add(url)
    if missing:
        insertion = "".join(publication_feed_item(pub) for pub in missing)
        if "</image>" in s:
            s = s.replace("</image>", "</image>" + insertion, 1)
        else:
            s = s.replace("</channel>", insertion + "</channel>", 1)
    path.write_text(s, encoding="utf-8")


def normalize_publication_sitemap_date_placeholders(s: str) -> str:
    def clean_url(match: re.Match[str]) -> str:
        url = match.group(0)
        if "/publication/" not in url and "/publication_types/" not in url:
            return url
        return re.sub(
            r"<lastmod>(?:19|20)\d{2}-01-01T00:00:00\+00:00</lastmod>",
            "",
            url,
        )

    return re.sub(r"<url>.*?</url>", clean_url, s)


def filter_publication_sitemap(s: str) -> str:
    allowed = allowed_publication_slugs()

    def keep_or_drop(match: re.Match[str]) -> str:
        url = match.group(0)
        slug_match = re.search(r"https://junkejiang\.com/publication/([^/<]+)/", url)
        if not slug_match:
            return url
        return url if slug_match.group(1) in allowed else ""

    return re.sub(r"<url>.*?</url>", keep_or_drop, s, flags=re.S)


def sync_publication_sitemap_entries() -> None:
    path = ROOT / "sitemap.xml"
    if not path.exists():
        return
    s = filter_publication_sitemap(path.read_text(encoding="utf-8"))
    existing = set(re.findall(r"<loc>(https://junkejiang\.com/publication/[^<]*)</loc>", s))
    entries = []
    if f"{SITE_URL}/publication/" not in existing:
        entries.append(f"<url><loc>{SITE_URL}/publication/</loc></url>")
    for pub in publication_records(include_selected=True):
        if not publication_page_exists(pub):
            continue
        url = f"{SITE_URL}{pub['href']}"
        if url in existing:
            continue
        existing.add(url)
        entries.append(
            f"<url><loc>{html.escape(url)}</loc><changefreq>weekly</changefreq></url>"
        )
    if entries:
        s = s.replace("</urlset>", "".join(entries) + "</urlset>", 1)
    path.write_text(s, encoding="utf-8")


def sync_publication_xml_outputs() -> None:
    sync_publication_feed_entries()
    sync_publication_sitemap_entries()


def remove_placeholder_publication_type_metadata(s: str) -> str:
    return re.sub(
        r'<meta property="og:updated_time" content="(?:19|20)\d{2}-01-01T00:00:00\+00:00">',
        "",
        s,
    )


def remove_publication_last_updated_block(s: str) -> str:
    return re.sub(
        r'\s*<time class="mt-12 mb-8 block text-xs text-gray-500 ltr:text-right rtl:text-left dark:text-gray-400" datetime="[^"]+">\s*'
        r"<span>Last updated on</span>\s*[^<]+</time>",
        "",
        s,
    )


def enrich_publication_detail_pages() -> None:
    records = publication_records(include_selected=True)
    by_slug = {str(record["slug"]): record for record in records if record.get("slug")}
    for slug, record in by_slug.items():
        path = ROOT / "publication" / slug / "index.html"
        if not path.exists():
            continue
        s = path.read_text(encoding="utf-8", errors="ignore")
        s = re.sub(r'\s*<section class="jp-related-pubs".*?</section>', "", s, flags=re.S)
        s = re.sub(r'\s*<section class="jp-publication-detail-card".*?</section>', "", s, flags=re.S)
        s = re.sub(r'\s*<section class="jp-publication-abstract".*?</section>', "", s, flags=re.S)
        s = remove_article_page_buttons(s)
        s = apply_publication_detail_authors(s, record)
        s = apply_publication_detail_date(s, record)
        s = apply_publication_detail_type(s, record)
        s = apply_publication_detail_venue(s, record)
        detail_block = publication_detail_enrichment_block(record)
        block = related_block(record, records)
        combined = detail_block + block
        if "</time>" in s:
            s = s.replace("</time>", "</time>" + combined, 1)
        else:
            s = s.replace("</main>", combined + "</main>", 1)
        path.write_text(s, encoding="utf-8")


def main() -> None:
    update_page(
        "index.html",
        "Junke Jiang | Computational Materials Physics",
        "Junke Jiang develops efficient electronic-structure methods and machine-learning interatomic potentials for semiconductors and energy materials at the University of York.",
        "/",
        home_body(),
    )
    research_description = "Electronic-structure methods, machine-learning interatomic potentials, phase transitions and the effects of defects and interfaces on optoelectronic properties."
    make_page_from_template(
        "projects/index.html",
        "research/index.html",
        "Research | Junke Jiang",
        research_description,
        "/research/",
        research_body(),
    )
    update_page(
        "projects/index.html",
        "Research | Junke Jiang",
        research_description,
        "/research/",
        research_body(),
    )
    update_page(
        "experience/index.html",
        "CV | Junke Jiang",
        "Junke Jiang’s research in computational materials physics, academic appointments, education, skills, awards, projects and service.",
        "/experience/",
        cv_body(),
    )
    update_page(
        "teaching/index.html",
        "Teaching | Junke Jiang",
        "Teaching and mentoring experience in computational materials science and finite element modeling.",
        "/teaching/",
        teaching_body(),
    )
    generate_news_pages()
    make_page_from_template(
        "experience/index.html", "visitors/index.html", "Visitor Map | Junke Jiang",
        "Visits to Junke Jiang’s academic website by country or region.", "/visitors/", visitors_body(),
    )
    write("visitors/index.html", re.sub(r'<meta property="article:[^>]+>', "", read("visitors/index.html")))
    ensure_publication_detail_pages()
    normalize_curated_local_publication_detail_pages()
    update_page(
        "publication/index.html",
        "Publications | Junke Jiang",
        "Selected and complete publication record for Junke Jiang, including representative perovskite and computational materials papers.",
        "/publication/",
        publication_body(),
    )
    write_publication_assets_review(publication_records(include_selected=True))
    enrich_publication_detail_pages()
    cleanup_generated_outputs()
    update_sitemap()
    sync_publication_xml_outputs()
    sync_news_sitemap_entries()
    profile_pages.generate(
        ROOT, SITE_URL, PROFILE_STYLESHEET, nav_html, news_records(), news_plain_text,
        publication_records(include_selected=True),
    )


if __name__ == "__main__":
    main()
