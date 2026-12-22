import { Matrix4, Vector3 } from "./three-math.min.js";

const rad = Math.PI / 180;
const clamp = (x, min, max) => Math.min(max, Math.max(min, x));

function point(lon, lat) {
  const cos = Math.cos(lat * rad);
  return {
    lon, lat,
    vector: new Vector3(cos * Math.sin(lon * rad), Math.sin(lat * rad), cos * Math.cos(lon * rad)),
  };
}

function graticule() {
  const lines = [];
  for (let lon = -180; lon < 180; lon += 30) {
    lines.push(Array.from({length: 91}, (_, i) => point(lon, i * 2 - 90)));
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    lines.push(Array.from({length: 181}, (_, i) => point(i * 2 - 180, lat)));
  }
  return lines;
}

export function drawAtlas(figure, rows, points, lang) {
  const canvas = figure.querySelector("canvas");
  const ctx = canvas.getContext("2d");
  const controls = figure.querySelector(".jp-map-controls");
  const rotate = controls.querySelector("[data-rotate]");
  const label = figure.querySelector("figcaption");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const view = new Matrix4(), tilt = new Matrix4(), pos = new Vector3();
  const lines = graticule();
  const land = [];
  const step = 180 / rows.length;
  rows.forEach((row, j) => {
    const lat = 90 - step * (j + 0.5);
    // Thin the polar rows on the globe, but retain them for the flat projection.
    const stride = Math.max(1, Math.round(1 / Math.cos(lat * rad)));
    for (let i = 0; i < row.length; i++) {
      if (row[i] === ".") {
        land.push({...point(step * (i + 0.5) - 180, lat), skip: (i + j) % stride !== 0});
      }
    }
  });
  const pins = points.map(item => ({...item, ...point(...item.coords)}));
  let flat = false, spinning = !reduced.matches, intersecting = false;
  const first = pins[0];
  // Keep the most visited region in view on a first visit, even with no motion.
  let lat = first ? first.lat * .6 : 24, lon = first ? first.lon + 30 : 43;
  let radius, cx, cy, drag, selected;
  let frame = 0, last = 0;
  const visible = [];

  function project(p) {
    if (flat) {
      pos.set(cx + (p.lon / 180) * radius, cy - (p.lat / 180) * radius, 1);
    } else {
      pos.copy(p.vector).applyMatrix4(view);
      pos.x = cx + radius * pos.x;
      pos.y = cy - radius * pos.y;
    }
    return pos;
  }

  function render() {
    if (!radius) return;
    view.makeRotationX(lat * rad).multiply(tilt.makeRotationY(-lon * rad));
    const dark = document.documentElement.classList.contains("dark");
    ctx.clearRect(0, 0, cx * 2, cy * 2);
    ctx.save();
    ctx.beginPath();
    if (flat) ctx.rect(cx - radius, cy - radius / 2, radius * 2, radius);
    else ctx.arc(cx, cy, radius, 0, Math.PI * 2);
    const water = ctx.createLinearGradient(0, 0, 0, cy * 2);
    water.addColorStop(0, dark ? "#173937" : "#f1f8f8");
    water.addColorStop(1, dark ? "#112629" : "#dcefed");
    ctx.fillStyle = water;
    ctx.fill();
    ctx.strokeStyle = dark ? "#375957" : "#c0dbd9";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.clip();
    ctx.beginPath();
    for (const line of lines) {
      let penDown = false;
      for (const p of line) {
        const {x, y, z} = project(p);
        if (z >= 0) {
          if (penDown) ctx.lineTo(x, y);
          else ctx.moveTo(x, y);
        }
        penDown = z >= 0;
      }
    }
    ctx.strokeStyle = dark ? "#2a4b4b" : "#c9e0df";
    ctx.lineWidth = 0.65;
    ctx.stroke();
    if (flat) {
      // Join contiguous cells at pixel boundaries; sub-pixel dots alias on phones.
      ctx.fillStyle = dark ? "#56988e" : "#559a94";
      const cell = radius / rows.length;
      const left = i => Math.round(cx - radius + i * cell);
      const top = j => Math.round(cy - radius / 2 + j * cell);
      rows.forEach((row, j) => {
        for (const match of row.matchAll(/\.+/g)) {
          const x = left(match.index), y = top(j);
          ctx.fillRect(x, y, left(match.index + match[0].length) - x, top(j + 1) - y);
        }
      });
    } else {
      ctx.fillStyle = dark ? "#69b5a9" : "#398982";
      ctx.beginPath();
      for (const p of land) {
        if (p.skip) continue;
        const {x, y, z} = project(p);
        if (z <= 0) continue;
        const r = radius * .0065 * (.44 + .56 * z);
        ctx.moveTo(x + r, y);
        ctx.arc(x, y, r, 0, Math.PI * 2);
      }
      ctx.fill();
    }
    ctx.restore();

    visible.length = 0;
    for (const pin of pins) {
      const {x, y, z} = project(pin);
      if (z < .04) continue;
      const scale = clamp(cx / 230, .7, 1) * (flat ? .7 : 1);
      const size = scale * (3.3 + 4.5 * Math.sqrt(pin.count / first.count));
      visible.push({pin, x, y, size});
    }
    for (const dot of visible) {
      if (dot.pin === selected) continue;
      for (const near of visible) {
        if (dot !== near && Math.abs(dot.x - near.x) < 18 && Math.abs(dot.y - near.y) < 18) {
          dot.size = Math.min(dot.size, Math.max(2.2, Math.hypot(dot.x - near.x, dot.y - near.y) * .46));
        }
      }
    }
    if (selected) visible.sort((a, b) => Number(a.pin === selected) - Number(b.pin === selected));
    for (const {pin, x, y, size} of visible) {
      ctx.beginPath();
      ctx.arc(x, y, size, 0, Math.PI * 2);
      ctx.fillStyle = dark ? "#ffac68" : "#cb4f20";
      ctx.fill();
      ctx.lineWidth = size < 4 ? .8 : 1.5;
      ctx.strokeStyle = dark ? "#122a29" : "#fff";
      ctx.stroke();
      if (selected === pin) {
        ctx.beginPath();
        ctx.arc(x, y, size + 3, 0, Math.PI * 2);
        ctx.strokeStyle = ctx.fillStyle;
        ctx.stroke();
      }
    }
  }

  function resize() {
    const {width, height} = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const scale = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    cx = width / 2;
    cy = height / 2;
    radius = (flat ? Math.min(cx, cy * 2) : Math.min(cx, cy)) - 10;
    render();
  }

  function tick(now) {
    if (now - last >= 40) {
      lon += Math.min(80, now - last) * .003;
      last = now;
      render();
    }
    frame = requestAnimationFrame(tick);
  }

  function animate() {
    cancelAnimationFrame(frame);
    if (spinning && intersecting && !document.hidden && !flat && !drag && !selected) {
      frame = requestAnimationFrame(tick);
    }
    rotate.disabled = flat;
    rotate.title = spinning ? lang("Pause rotation", "暂停旋转") : lang("Start rotation", "开始旋转");
    rotate.setAttribute("aria-label", rotate.title);
    rotate.classList.toggle("paused", !spinning);
  }

  function highlight(pin) {
    selected = pin;
    label.hidden = !pin;
    label.textContent = pin?.text || "";
    animate();
    render();
  }

  function hit(event) {
    const rect = canvas.getBoundingClientRect();
    let best = event.pointerType === "touch" ? 16 : 10, result;
    for (const {pin, x, y} of visible) {
      const distance = Math.hypot(event.clientX - rect.left - x, event.clientY - rect.top - y);
      if (distance < best) { best = distance; result = pin; }
    }
    return result;
  }

  canvas.addEventListener("pointerdown", event => {
    if (event.button !== 0 || !event.isPrimary) return;
    drag = {x: event.clientX, y: event.clientY, lon, lat};
    canvas.setPointerCapture(event.pointerId);
    animate();
  });
  canvas.addEventListener("pointermove", event => {
    if (drag && event.isPrimary && !flat) {
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (Math.hypot(dx, dy) < 4) return;
      drag.moved = true;
      spinning = false;
      lon = drag.lon - dx * 65 / radius;
      lat = clamp(drag.lat + dy * 65 / radius, -90, 90);
      highlight(null);
    } else if (!drag && event.pointerType === "mouse") {
      const pin = hit(event);
      canvas.style.cursor = pin ? "pointer" : "";
      if (selected !== pin) highlight(pin);
    }
  });
  canvas.addEventListener("pointerup", event => {
    if (!drag || !event.isPrimary) return;
    const pin = drag.moved ? null : hit(event);
    drag = null;
    if (pin) spinning = false;
    highlight(pin);
  });
  canvas.addEventListener("pointercancel", () => { drag = null; animate(); });
  canvas.addEventListener("pointerleave", event => {
    if (!drag && spinning && selected && event.pointerType === "mouse") highlight(null);
  });
  rotate.addEventListener("click", () => { spinning = !spinning; highlight(null); });
  for (const button of controls.querySelectorAll("[data-view]")) {
    button.addEventListener("click", () => {
      flat = button.dataset.view === "flat";
      figure.classList.toggle("flat", flat);
      for (const b of controls.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed", b === button);
      highlight(null);
      resize();
    });
  }
  controls.hidden = false;
  new ResizeObserver(resize).observe(canvas);
  new MutationObserver(render).observe(document.documentElement, {attributes: true, attributeFilter: ["class"]});
  new IntersectionObserver(([entry]) => { intersecting = entry.isIntersecting; animate(); }).observe(canvas);
  document.addEventListener("visibilitychange", animate);
  reduced.addEventListener("change", () => { spinning = !reduced.matches; animate(); });
  animate();
  resize();
  return code => {
    const pin = pins.find(p => p.code === code);
    if (!pin) return;
    spinning = false;
    lon = pin.lon;
    lat = pin.lat;
    highlight(pin);
  };
}
