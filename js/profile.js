/* Progressive enhancements. Navigation, language links and the full archive work without JS. */
(() => {
  "use strict";
  const root = document.documentElement;
  const zh = root.lang.startsWith("zh");
  const lang = (en, cn) => zh ? cn : en;
  const one = (selector, node = document) => node.querySelector(selector);
  const all = (selector, node = document) => [...node.querySelectorAll(selector)];
  // Set to the deployed Worker origin. An empty value never sends a request.
  const visitorApi = "https://junkejiang-visitors.junkejiang-academic-github-io.workers.dev";
  const production = ["https://junkejiang.com", "https://www.junkejiang.com"].includes(location.origin);
  const preview = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  function sourceCategory() {
    if (!document.referrer) return "direct";
    const host = new URL(document.referrer).hostname;
    if (/(^|\.)(scholar\.google\.[a-z.]+|researchgate\.net|orcid\.org|semanticscholar\.org|arxiv\.org|ac\.uk|edu|edu\.cn)$/.test(host)) return "academic";
    if (/(^|\.)(google\.[a-z.]+|baidu\.com|bing\.com|duckduckgo\.com|yahoo\.com)$/.test(host)) return "search";
    if (/(^|\.)(linkedin\.com|x\.com|t\.co|facebook\.com|wechat\.com|weixin\.qq\.com|bsky\.app)$/.test(host)) return "social";
    return "other";
  }
  async function recordVisit() {
    if (!production || !visitorApi || navigator.doNotTrack === "1" || navigator.globalPrivacyControl) return;
    const key = "jp-visit";
    try {
      if (sessionStorage.getItem(key)) return;
      sessionStorage.setItem(key, "1");
    } catch { return; }
    try {
      const response = await fetch(visitorApi + "/visit?source=" + sourceCategory(), {
        method: "POST", credentials: "omit", referrerPolicy: "no-referrer", keepalive: true,
        signal: AbortSignal.timeout(6000),
      });
      if (!response.ok) sessionStorage.removeItem(key);
    } catch { /* Do not retry an uncertain write or disrupt the page. */ }
  }
  const recorded = recordVisit();
  const panel = one(".jp-visitor-panel");
  if (panel) {
    const disclosure = panel.closest("details");
    const status = one(".jp-map-status", panel);
    const retry = one(".jp-map-retry", panel);
    let started = false;
    async function showMap() {
      if (started || (disclosure && !disclosure.open)) return;
      started = true;
      retry.hidden = true;
      status.textContent = lang("Loading map…", "正在载入地图…");
      try {
        const module = await import("/js/visitors.js");
        await module.showVisitors(panel, {preview, api: production ? visitorApi : "", recorded, lang});
        // The browser may have scrolled to the shorter, still-loading footer.
        if (disclosure?.open && location.hash === "#visitor-map") {
          const {top, bottom} = disclosure.getBoundingClientRect();
          if (top >= 0 && top < innerHeight && bottom > innerHeight) {
            disclosure.scrollIntoView({block: "start"});
          }
        }
      } catch {
        status.textContent = lang("Visitor statistics are temporarily unavailable.", "访问统计暂时不可用。");
        retry.hidden = false;
      }
    }
    retry.addEventListener("click", () => { started = false; showMap(); });
    if (disclosure) {
      const reveal = () => { if (location.hash === "#visitor-map") disclosure.open = true; };
      disclosure.addEventListener("toggle", showMap);
      window.addEventListener("hashchange", reveal);
      reveal();
    }
    showMap();
  }
  const language = one(".jp-language");
  const targetPath = language.pathname;
  function syncLanguage() {
    language.href = targetPath + location.search + location.hash;
  }
  syncLanguage();
  window.addEventListener("hashchange", syncLanguage);
  const menu = one("#nav-toggle");
  document.addEventListener("click", event => {
    if (!event.target.closest(".jp-menu-toggle, #nav-toggle")) menu.checked = false;
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.checked) {
      menu.checked = false;
      menu.focus();
    }
  });
  window.addEventListener("pageshow", () => { menu.checked = false; });
  const theme = one(".jp-theme");
  function themeLabel() {
    const dark = root.classList.contains("dark");
    theme.title = dark ? lang("Light mode", "浅色模式") : lang("Dark mode", "深色模式");
    theme.setAttribute("aria-label", theme.title);
  }
  theme.hidden = false;
  themeLabel();
  theme.addEventListener("click", () => {
    const dark = root.classList.toggle("dark");
    root.style.colorScheme = dark ? "dark" : "light";
    themeLabel();
    try { localStorage.setItem("wc-color-theme", root.style.colorScheme); } catch { /* Session only. */ }
  });

  // One bilingual index is shared by the search dialog and the publication filters.
  let pending;
  function loadIndex() {
    if (!pending) {
      pending = fetch("/profile-search.json")
        .then(response => {
          if (!response.ok) throw new Error(response.statusText);
          return response.json();
        }).catch(error => {
          pending = null;
          throw error;
        });
    }
    return pending;
  }
  const normalize = value => value.normalize("NFKD").replace(/\p{M}/gu, "")
    .replace(/[‐‑‒–—−]/g, "-").toLowerCase().trim();
  const tokens = value => normalize(value).split(/\s+/).filter(Boolean);
  const matches = (text, words) => words.every(word => text.includes(word));
  const count = n => lang(n === 1 ? "1 result" : n + " results", "找到 " + n + " 条结果");
  const dialog = one(".jp-search");
  const trigger = one(".jp-search-open");
  const query = one("#site-query");
  const status = one(".jp-search-count");
  const results = one(".jp-search-results");
  let pages;
  function renderSearch() {
    if (!pages) return;
    const words = tokens(query.value);
    const found = words.length ? pages.filter(item => matches(item.text, words)) : pages.slice(0, 7);
    status.textContent = words.length ? count(found.length) : lang("Pages", "页面");
    results.replaceChildren(...found.map(({url, title, caption}) => {
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = (zh ? "/zh" : "") + url;
      link.textContent = title;
      if (caption) {
        const description = document.createElement("small");
        description.textContent = caption;
        link.append(description);
      }
      row.append(link);
      return row;
    }));
    results.scrollTop = 0;
  }
  trigger.hidden = false;
  trigger.addEventListener("click", async () => {
    dialog.showModal();
    query.focus();
    query.select();
    status.textContent = lang("Loading…", "载入中…");
    try {
      pages ??= (await loadIndex()).map(row => ({
        url: row[0], title: (zh && row[2]) || row[1],
        caption: zh && row[0].startsWith("/news/") ? row[5] : row[3],
        text: normalize(row.slice(1).join(" ")),
      }));
      renderSearch();
    } catch {
      status.textContent = lang("Search is unavailable. Please try again.", "搜索暂不可用，请稍后重试。");
    }
  });
  query.addEventListener("input", renderSearch);
  query.addEventListener("keydown", event => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      // Some browsers consume Escape to clear a search input before closing its dialog.
      event.preventDefault();
      dialog.close();
    } else if (event.key === "Enter" && query.value.trim()) {
      one("a", results)?.click();
    }
  });
  dialog.addEventListener("click", event => {
    if (event.target === dialog || event.target.closest("a, .jp-search-close")) dialog.close();
  });

  const form = one(".jp-filters");
  if (!form) return;
  const {q, year, topic} = form.elements;
  const sidebar = one(".jp-pub-sidebar");
  const dates = all(".jp-year-section");
  const thesis = one("#thesis");
  const archive = one("#publication-archive");
  // The tag counts describe the archive, not the separately listed thesis.
  const tags = new Map();
  for (const link of all(".jp-tag-cloud a[data-tag]")) {
    tags.set(link.dataset.tag, link.firstChild.textContent.trim());
    link.href = "?tag=" + encodeURIComponent(link.dataset.tag);
  }
  let tag;
  const papers = all("#publication-archive .jp-pub-card, #thesis .jp-pub-card").map(card => {
    const meta = card.dataset.topic.replaceAll("-", " ");
    const doi = one('a[href^="https://doi.org/"]', card)?.href || "";
    const path = one("h3 a", card)?.pathname.replace(/^\/zh\//, "/");
    const labels = archive.contains(card) ? all(".jp-pub-tags [data-tag]", card).map(el => el.dataset.tag) : [];
    return {card, path, labels, text: normalize([card.textContent, meta, doi].join(" "))};
  });
  const announce = one(".jp-results");
  const reset = one('[type="reset"]', form);
  form.hidden = false;

  function filter(updateUrl) {
    const words = tokens(q.value);
    const active = Boolean(words.length || year.value || topic.value || tag);
    let shown = 0;
    for (const {card, text, labels} of papers) {
      const match = (!year.value || card.dataset.year === year.value)
        && (!topic.value || card.dataset.topic === topic.value)
        && (!tag || labels.includes(tag))
        && matches(text, words);
      card.hidden = !match;
      if (match) shown++;
    }
    for (const section of dates) section.hidden = !one(".jp-pub-card:not([hidden])", section);
    if (thesis) thesis.hidden = !one(".jp-pub-card:not([hidden])", thesis);
    archive.hidden = dates.every(node => node.hidden);
    one(".jp-papers").classList.toggle("jp-filtering", active);
    const prefix = tag ? lang("Tag: ", "标签：") + tags.get(tag) + " · " : "";
    announce.textContent = active ? prefix + count(shown) : "";
    reset.disabled = !active;
    if (updateUrl) {
      const url = new URL(location.href);
      url.hash = "";
      if (!tag) url.searchParams.delete("tag");
      for (const field of [q, year, topic]) {
        if (field.value.trim()) url.searchParams.set(field.name, field.value.trim());
        else url.searchParams.delete(field.name);
      }
      history.replaceState(null, "", url);
      markCurrent();
    }
    syncLanguage();
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    tag = tags.has(params.get("tag")) ? params.get("tag") : "";
    for (const field of [q, year, topic]) {
      field.value = params.get(field.name) || "";
      if (field.selectedIndex === -1) field.selectedIndex = 0;
    }
    filter(false);
  }
  restore();
  window.addEventListener("pageshow", restore);
  window.addEventListener("popstate", restore);
  form.addEventListener("submit", event => { event.preventDefault(); q.blur(); });
  form.addEventListener("input", event => { if (!event.isComposing) filter(true); });
  q.addEventListener("compositionend", () => filter(true));
  form.addEventListener("reset", () => requestAnimationFrame(() => {
    tag = "";
    filter(true);
    q.focus();
  }));
  loadIndex().then(rows => {
    const index = new Map(rows.map(row => [row[0], normalize(row.slice(1).join(" "))]));
    for (const paper of papers) paper.text += " " + (index.get(paper.path) || "");
    filter(false);
  }).catch(() => { /* Keep filtering the text already present in the archive. */ });

  sidebar.addEventListener("click", event => {
    if (event.target.closest("a")) {
      all("details[open]", sidebar).forEach(item => { item.open = false; });
    }
  });
  function markCurrent() {
    for (const link of all("a", sidebar)) {
      if (link.hash === location.hash) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  }
  window.addEventListener("hashchange", markCurrent);
  markCurrent();
})();
