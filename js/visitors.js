import { drawAtlas } from "./visitor-atlas.js";

const zh = document.documentElement.lang.startsWith("zh");
const locale = zh ? "zh-CN" : "en-GB";
const names = new Intl.DisplayNames(locale, {type: "region"});
const dateLabel = new Intl.DateTimeFormat(locale, {month: "short", day: "numeric", timeZone: "UTC"});
const number = value => value.toLocaleString(locale);
const visits = n => zh ? number(n) + " 次访问" : number(n) + (n === 1 ? " visit" : " visits");
const sum = values => values.reduce((a, b) => a + b, 0);

// Only loopback previews use sample counts. They never substitute for a failed API.
function sample() {
  const counts = [7, 13, 9, 15, 11, 6, 8, 12, 19, 16, 11, 17, 7, 9, 15, 22, 16, 18, 12, 10, 8, 11, 15, 21, 16, 23, 12, 9, 17, 8];
  const days = counts.map((n, i) => [new Date(Date.now() - (29 - i) * 86400000).toISOString().slice(0, 10), n]);
  return {
    days: Object.fromEntries(days),
    countries: {GB: 182, CN: 139, US: 108, DE: 63, FR: 57, NL: 49, JP: 31, IN: 22, AU: 17, BR: 13, ZA: 10, CA: 9},
    sources: {direct: 307, search: 189, academic: 114, social: 58, other: 32},
    devices: {desktop: 436, mobile: 236, tablet: 28},
  };
}

async function load(url) {
  const response = await fetch(url, {
    credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error("Unavailable");
  return response.json();
}

function chart(figure, days) {
  const track = figure.querySelector(".jp-days");
  const readout = figure.querySelector("output");
  const peak = Math.max(1, ...Object.values(days));
  const labels = Object.keys(days).sort();
  const bars = labels.map((date, index) => {
    const bar = document.createElement("button");
    const text = dateLabel.format(new Date(date)) + " · " + visits(days[date]);
    bar.type = "button";
    bar.setAttribute("aria-label", text);
    bar.style.setProperty("--bar", days[date] / peak * 100 + "%");
    function select() {
      for (const other of track.children) {
        other.tabIndex = other === bar ? 0 : -1;
        other.classList.toggle("current", other === bar);
      }
      readout.textContent = text;
    }
    bar.addEventListener("pointerenter", select);
    bar.addEventListener("click", select);
    bar.addEventListener("focus", select);
    bar.addEventListener("keydown", event => {
      const target = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: labels.length - 1}[event.key];
      if (target !== undefined) {
        event.preventDefault();
        bars[target]?.focus();
      }
    });
    return bar;
  });
  track.replaceChildren(...bars);
  bars.at(-1).click();
  figure.querySelectorAll("time").forEach((el, i) => {
    el.dateTime = labels.at(i ? -1 : 0);
    el.textContent = dateLabel.format(new Date(el.dateTime));
  });
}

function ranking(list, entries, total, label, onSelect) {
  const rows = entries.map(([key, n]) => {
    const row = document.createElement("li");
    const interactive = onSelect && key !== "ZZ";
    const name = document.createElement(interactive ? "button" : "span");
    name.textContent = label(key);
    if (interactive) {
      name.type = "button";
      name.addEventListener("click", () => onSelect(key));
    }
    const count = document.createElement("span");
    count.textContent = number(n);
    const bar = document.createElement("span");
    bar.className = "jp-share";
    bar.style.setProperty("--share", (n / total * 100) + "%");
    row.append(name, bar, count);
    return row;
  });
  list.replaceChildren(...rows);
}

export async function showVisitors(panel, {preview, api, recorded, lang}) {
  const status = panel.querySelector(".jp-map-status");
  const labels = {
    desktop: lang("Desktop", "电脑"), mobile: lang("Mobile", "手机"), tablet: lang("Tablet", "平板"),
    direct: lang("Direct or unknown", "直接访问或未知"), academic: lang("Academic sites", "学术网站"),
    search: lang("Search engines", "搜索引擎"), social: lang("Social media", "社交媒体"), other: lang("Other", "其他"),
  };
  const [atlas, data] = await Promise.all([
    load("/media/visitor-atlas.json"),
    preview ? sample() : api ? recorded.then(() => load(api + "/stats")) : null,
  ]);
  const entries = kind => Object.entries(data[kind]).sort((a, b) => b[1] - a[1]);
  const countries = data ? entries("countries") : [];
  const total = sum(countries.map(([, n]) => n));
  const located = countries.filter(([code]) => Object.hasOwn(atlas.regions, code));
  const countryName = code => Object.hasOwn(atlas.regions, code) ? names.of(code) : lang("Unknown", "未知");
  const points = located.map(([code, count]) => ({
    code, count, coords: atlas.regions[code], text: countryName(code) + " · " + visits(count),
  }));
  const history = panel.querySelector(".jp-visit-history");
  if (data) {
    const daily = Object.values(data.days);
    const counts = {today: data.days[Object.keys(data.days).sort().at(-1)], month: sum(daily), total};
    for (const el of panel.querySelectorAll("[data-count]")) el.textContent = number(counts[el.dataset.count]);
    panel.querySelector(".jp-demo").hidden = !preview;
    panel.querySelector(".jp-visit-data").hidden = false;
    panel.querySelector(".jp-visit-summary").textContent = points.length
      ? lang(points.length + (points.length === 1 ? " country or region" : " countries and regions"),
        "访客来自 " + points.length + " 个国家和地区")
      : lang("Visits", "访问量");
    if (history) chart(history, data.days);
  }
  status.textContent = !data ? lang("Tracking is not enabled.", "尚未启用访问统计。")
    : !total ? lang("No visits recorded yet.", "暂无访问记录。") : "";
  const select = drawAtlas(panel.querySelector(".jp-atlas"), atlas.rows, points, lang);
  if (total && history) {
    const sections = document.querySelector(".jp-breakdowns");
    const regions = sections.querySelector("#visitor-regions");
    ranking(regions, countries, total, countryName, code => {
      select(code);
      panel.querySelector(".jp-atlas").scrollIntoView({block: "nearest"});
    });
    const extra = Array.from(regions.children).slice(6);
    if (extra.length) {
      const toggle = sections.querySelector(".jp-region-toggle");
      function expand(open) {
        for (const row of extra) row.hidden = !open;
        toggle.setAttribute("aria-expanded", open);
        toggle.querySelector("span").textContent = open ? lang("Show less", "收起")
          : lang("Show all regions", "展开全部地区") + " (" + countries.length + ")";
      }
      expand(false);
      toggle.hidden = false;
      toggle.addEventListener("click", () => expand(extra[0].hidden));
    }
    for (const key of ["sources", "devices"]) {
      ranking(sections.querySelector('[data-ranking="' + key + '"]'), entries(key), total, k => labels[k]);
    }
    sections.hidden = false;
  }
}
