import { DurableObject } from "cloudflare:workers";

const origins = new Set(["https://junkejiang.com", "https://www.junkejiang.com"]);
const sources = new Set(["direct", "search", "academic", "social", "other"]);
const day = offset => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);

export class VisitCounts extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS totals (
      kind TEXT NOT NULL, bucket TEXT NOT NULL, visits INTEGER NOT NULL,
      PRIMARY KEY (kind, bucket)
    ) WITHOUT ROWID`);
  }

  record(countries, sources, devices) {
    // Independent counters, never a row combining location, date, source and device.
    this.ctx.storage.transactionSync(() => {
      for (const [kind, bucket] of Object.entries({countries, sources, devices, days: day(0)})) {
        this.sql.exec(`INSERT INTO totals VALUES (?, ?, 1)
          ON CONFLICT(kind, bucket) DO UPDATE SET visits = visits + 1`, kind, bucket);
      }
      this.sql.exec("DELETE FROM totals WHERE kind = 'days' AND bucket < ?", day(-29));
    });
  }

  stats() {
    const data = {countries: {}, sources: {}, devices: {}, days: {}};
    for (let n = -29; n <= 0; n++) data.days[day(n)] = 0;
    for (const {kind, bucket, visits} of this.sql.exec("SELECT * FROM totals")) {
      if (kind !== "days" || Object.hasOwn(data.days, bucket)) data[kind][bucket] = visits;
    }
    return data;
  }
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin");
    if (!origins.has(origin)) return new Response(null, {status: 403});
    const url = new URL(request.url);
    const headers = {
      "Access-Control-Allow-Origin": origin,
      "Vary": "Origin",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    };
    if (url.pathname === "/stats" && request.method === "GET") {
      const data = await env.VISITS.getByName("site").stats();
      return Response.json(data, {headers});
    }
    // An empty POST can still have a ReadableStream with Content-Length: 0.
    if (url.pathname !== "/visit" || request.method !== "POST"
        || (request.body && request.headers.get("Content-Length") !== "0")) {
      return new Response(null, {status: 400, headers});
    }
    const ua = request.headers.get("User-Agent") || "";
    if (request.headers.get("DNT") !== "1" && request.headers.get("Sec-GPC") !== "1"
        && ua && !/bot|crawler|spider|preview|headless|lighthouse|slurp/i.test(ua)) {
      const code = request.cf?.country;
      const country = /^[A-Z]{2}$/.test(code) && code !== "XX" ? code : "ZZ";
      const source = url.searchParams.get("source");
      const device = /ipad|tablet|android(?!.*mobile)/i.test(ua) ? "tablet"
        : /mobile|iphone|ipod/i.test(ua) ? "mobile" : "desktop";
      await env.VISITS.getByName("site").record(country, sources.has(source) ? source : "other", device);
    }
    return new Response(null, {status: 204, headers});
  },
};
