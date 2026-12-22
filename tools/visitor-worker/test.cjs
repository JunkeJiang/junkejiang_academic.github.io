// Run with the same Miniflare dependency as Wrangler. All storage is temporary.
const {Miniflare, convertV4MiniflareOptions} = require("miniflare");
const assert = require("node:assert/strict");
const test = require("node:test");
const path = require("node:path");

test("aggregate visits with the Worker and a real local SQLite Durable Object", async t => {
  const mf = new Miniflare(convertV4MiniflareOptions({
    modules: true, scriptPath: path.join(__dirname, "worker.mjs"),
    compatibilityDate: "2026-04-01", cf: false,
    durableObjects: {VISITS: {className: "VisitCounts", useSQLite: true}},
  }));
  t.after(() => mf.dispose());
  const origin = "https://junkejiang.com";
  const send = (route, method, cf = {}, headers = {}, body) => mf.dispatchFetch("https://worker.test/" + route, {
    method, cf, headers: {Origin: origin, "User-Agent": "Mozilla/5.0", ...headers}, body,
  });
  const stats = async () => {
    const response = await send("stats", "GET");
    assert.equal(response.status, 200);
    assert.equal(response.headers.get("Access-Control-Allow-Origin"), origin);
    return response.json();
  };
  const initial = await stats();
  assert.equal(Object.keys(initial.days).length, 30);
  assert.deepEqual(initial.countries, {});
  const www = "https://www.junkejiang.com";
  const mirror = await send("stats", "GET", {}, {Origin: www});
  assert.equal(mirror.headers.get("Access-Control-Allow-Origin"), www);
  assert.equal(mirror.headers.get("Cache-Control"), "no-store");
  assert.deepEqual(await mirror.json(), initial);
  for (const Origin of ["https://example.org", "https://junkejiang.com.example.org", "http://127.0.0.1:8765"]) {
    const blocked = await send("stats", "GET", {}, {Origin});
    assert.equal(blocked.status, 403);
    assert.equal(blocked.headers.get("Access-Control-Allow-Origin"), null);
  }
  assert.equal((await send("visit", "POST", {}, {Origin: "https://example.org"})).status, 403);
  assert.equal((await send("visit", "GET")).status, 400);
  assert.equal((await send("visit", "POST", {}, {}, "unexpected body")).status, 400);
  for (const header of [{DNT:"1"}, {"Sec-GPC":"1"}, {"User-Agent":"ExampleBot/1.0"}]) {
    assert.equal((await send("visit", "POST", {}, header)).status, 204);
  }
  assert.deepEqual(await stats(), initial);
  const requests = Array.from({length: 10}, () => send("visit?source=academic", "POST",
    {country:"GB", city:"York"}, {"CF-IPCountry":"FR", "User-Agent":"iPhone Mobile"}));
  requests.push(send("visit?source=search", "POST", {country:"CN"}, {"User-Agent":"iPad"}));
  requests.push(send("visit?source=private.example&country=US", "POST", {country:"XX"}));
  const responses = await Promise.all(requests);
  assert.ok(responses.every(r => r.status === 204));
  const totals = await stats();
  assert.deepEqual(totals.countries, {GB:10, CN:1, ZZ:1});
  assert.deepEqual(totals.devices, {mobile:10, tablet:1, desktop:1});
  assert.deepEqual(totals.sources, {academic:10, search:1, other:1});
  assert.equal(Object.values(totals.days).reduce((a,b) => a + b), 12);
  assert.deepEqual(Object.keys(totals).sort(), ["countries", "days", "devices", "sources"]);
});
