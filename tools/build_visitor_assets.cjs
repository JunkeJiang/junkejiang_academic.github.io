// Optional, offline asset build. Normal site generation uses the checked-in outputs.
const fs = require("node:fs");
const path = require("node:path");
const {bbox} = require("@turf/bbox");
const {booleanPointInPolygon} = require("@turf/boolean-point-in-polygon");
const esbuild = require("esbuild");

// Natural Earth 5.1.2, ne_50m_admin_0_map_units, public domain.
const {features} = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const width = 300;
const step = 360 / width;
const rows = Array.from({length: width / 2}, () => Array(width).fill(" "));
const regions = {};
for (const feature of features.sort((a, b) => a.properties.POP_EST - b.properties.POP_EST)) {
  const {ISO_A2_EH: code, LABEL_X: x, LABEL_Y: y} = feature.properties;
  // Use the label on the largest population unit for split regions.
  if (/^[A-Z]{2}$/.test(code)) regions[code] = [x, y].map(n => Math.round(n * 100) / 100);
  const [west, south, east, north] = bbox(feature);
  for (let j = 0; j < rows.length; j++) {
    const lat = 90 - (j + 0.5) * step;
    if (lat > north || lat < south) continue;
    for (let i = 0; i < width; i++) {
      const lon = (i + 0.5) * step - 180;
      if (lon >= west && lon <= east && booleanPointInPolygon([lon, lat], feature)) rows[j][i] = ".";
    }
  }
}
// Small outlying territories not separately labelled at 1:50m.
Object.assign(regions, {BV: [3.4, -54.4], GI: [-5.35, 36.14], UM: [-177.4, 28.2]});
const root = path.join(__dirname, "..");
const data = {regions, rows: rows.map(row => row.join(""))};
fs.writeFileSync(path.join(root, "media/visitor-atlas.json"), JSON.stringify(data) + "\n");

// Only the projection maths, not a WebGL renderer or a full 3D engine.
const three = path.dirname(require.resolve("three"));
esbuild.buildSync({
  stdin: {contents: 'export {Matrix4} from "../src/math/Matrix4.js"; export {Vector3} from "../src/math/Vector3.js"', resolveDir: three},
  format: "esm", bundle: true, minify: true,
  banner: {js: "/*! Three.js r188, MIT. See /media/three-LICENSE.txt */"},
  outfile: path.join(root, "js/three-math.min.js"),
});
fs.copyFileSync(path.join(three, "../LICENSE"), path.join(root, "media/three-LICENSE.txt"));
