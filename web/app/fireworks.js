import { reduceMotion } from "./dom.js";

  // ---------- fireworks ----------
  // One canvas over the whole page, made on the first burst and drawn only
  // while something is in the air. A spark's position is a closed form of its
  // age (launch, drag, gravity), so a frame is a loop over an array and a
  // dropped frame costs nothing but a frame. Nothing at all under
  // prefers-reduced-motion.
  const FW_GRAVITY = 90, FW_DRAG = 1.6;
  let fw = null;
  function fireworks(shells) {
    if (reduceMotion() || !document.body || typeof requestAnimationFrame !== "function") return;
    if (!fw) {
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext && canvas.getContext("2d");
      if (!ctx) return;
      canvas.className = "fw-canvas";
      canvas.setAttribute("aria-hidden", "true");
      document.body.appendChild(canvas);
      fw = { canvas, ctx, parts: [], running: false };
    }
    const css = getComputedStyle(document.documentElement);
    const colors = ["--burst-1", "--burst-2", "--burst-3"].map((v) => css.getPropertyValue(v).trim())
      .filter(Boolean).concat(["#f5b82e", "#ff7a59"]);
    const t0 = performance.now();
    shells.forEach((sh, n) => {
      const color = colors[n % colors.length], alt = colors[(n + 2) % colors.length];
      const born = t0 + (sh.delay || 0) * 1000;
      if (sh.rocket) {
        fw.parts.push({ rocket: true, x: sh.x, y0: window.innerHeight, y: sh.y, born: born - 550, life: 550, color });
      }
      const sparks = sh.sparks || 40, speed = sh.speed || 220;
      for (let i = 0; i < sparks; i++) {
        const a = (i / sparks) * Math.PI * 2 + Math.random() * 0.2;
        const v = speed * (0.55 + Math.random() * 0.45);
        fw.parts.push({ x: sh.x, y: sh.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, born,
                        life: 900 + Math.random() * 700, color: i % 4 ? color : alt, size: 1.8 + Math.random() * 1.6 });
      }
    });
    if (!fw.running) { fw.running = true; requestAnimationFrame(fwFrame); }
  }
  function fwAt(p, s) {
    const k = (1 - Math.exp(-FW_DRAG * s)) / FW_DRAG;
    return [p.x + p.vx * k, p.y + p.vy * k + 0.5 * FW_GRAVITY * s * s];
  }
  function fwFrame(t) {
    const { canvas, ctx } = fw;
    const dpr = window.devicePixelRatio || 1, w = window.innerWidth, h = window.innerHeight;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    fw.parts = fw.parts.filter((p) => t < p.born + p.life);
    fw.parts.forEach((p) => {
      if (t < p.born) return;
      const f = (t - p.born) / p.life;
      ctx.globalAlpha = p.rocket ? 1 : Math.min(1, 2.2 * (1 - f));
      ctx.fillStyle = ctx.strokeStyle = p.color;
      if (p.rocket) {
        const e = 1 - (1 - f) * (1 - f), y = p.y0 + (p.y - p.y0) * e;
        ctx.beginPath(); ctx.arc(p.x, y, 2.2, 0, Math.PI * 2); ctx.fill();
        ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(p.x, y); ctx.lineTo(p.x, y + 26); ctx.stroke();
        return;
      }
      const s = (t - p.born) / 1000;
      const [x, y] = fwAt(p, s), [px, py] = fwAt(p, Math.max(0, s - 0.08));
      ctx.lineWidth = p.size; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(x, y); ctx.stroke();
      ctx.beginPath(); ctx.arc(x, y, p.size, 0, Math.PI * 2); ctx.fill();
    });
    ctx.globalAlpha = 1;
    if (fw.parts.length) requestAnimationFrame(fwFrame);
    else { ctx.clearRect(0, 0, w, h); fw.running = false; }
  }
  // `shells` small bursts centred on an element, staggered by a beat.
  export function fireworksAt(el, shells, sparks) {
    if (!el || !el.getBoundingClientRect || reduceMotion()) return;
    const r = el.getBoundingClientRect();
    fireworks(Array.from({ length: shells }, (_, i) => ({
      x: r.left + r.width * (shells > 1 ? (i + 0.5) / shells : 0.5), y: r.top + r.height / 2,
      sparks, speed: shells > 1 ? 280 : 200, delay: i * 0.18,
    })));
  }
  // The finish: rockets up the screen and bursts across it. A grid finished
  // without a single hint gets twice the show.
  export function finishFireworks(clean) {
    const shells = clean ? 16 : 8, w = window.innerWidth || 0, h = window.innerHeight || 0;
    fireworks(Array.from({ length: shells }, (_, i) => ({
      x: w * (0.12 + 0.76 * ((i * 0.618) % 1)), y: h * (0.15 + 0.3 * ((i * 0.382) % 1)),
      sparks: clean ? 70 : 50, speed: clean ? 300 : 250, delay: i * (clean ? 0.28 : 0.35), rocket: true,
    })));
  }
