// LARP Technologies Lab: generative wireframe sphere. Plain canvas, no libraries.
(() => {
  const canvas = document.getElementById("sphere");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Deterministic randomness so the sphere looks the same on every visit.
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;

  // Points spread evenly over a sphere (Fibonacci lattice), nudged so it looks hand-made.
  const N = 120;
  const pts = [];
  for (let i = 0; i < N; i++) {
    const y = 1 - (2 * (i + 0.5)) / N;
    const r = Math.sqrt(1 - y * y);
    const a = i * Math.PI * (3 - Math.sqrt(5)) + (rand() - 0.5) * 0.35;
    const k = 0.92 + rand() * 0.08;
    pts.push([Math.cos(a) * r * k, y * k, Math.sin(a) * r * k]);
  }

  // Edges: near neighbours are strong, longer chords are faint, which gives the dense core.
  const edges = [];
  for (let i = 0; i < N; i++) {
    for (let j = i + 1; j < N; j++) {
      const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1], pts[i][2] - pts[j][2]);
      if (d < 0.42) edges.push([i, j, 0.55]);
      else if (d < 1.3 && rand() < 0.3) edges.push([i, j, 0.16 * (1.3 - d) + 0.03]);
    }
  }
  // A few hub points fan out to everything nearby: the dense, woven look.
  for (let h = 0; h < 22; h++) {
    const i = Math.floor(rand() * N);
    for (let j = 0; j < N; j++) {
      if (j === i) continue;
      const d = Math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1], pts[i][2] - pts[j][2]);
      if (d < 1.6) edges.push([i, j, 0.22]);
    }
  }

  let w = 0, h = 0, dpr = 1;
  const resize = () => {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };

  let spin = 0, tiltX = 0.35, tiltY = 0, targetX = 0.35, targetY = 0;
  window.addEventListener("pointermove", (e) => {
    targetX = 0.35 + (e.clientY / window.innerHeight - 0.5) * 0.5;
    targetY = (e.clientX / window.innerWidth - 0.5) * 0.6;
  }, { passive: true });

  const proj = new Array(N);
  const BINS = 8;
  const draw = () => {
    ctx.clearRect(0, 0, w, h);
    const R = Math.min(w, h * 0.85) * 0.27, cx = w / 2, cy = h * 0.43;
    const ay = spin + tiltY, cosY = Math.cos(ay), sinY = Math.sin(ay);
    const cosX = Math.cos(tiltX), sinX = Math.sin(tiltX);
    for (let i = 0; i < N; i++) {
      const [x, y, z] = pts[i];
      const x1 = x * cosY + z * sinY, z1 = -x * sinY + z * cosY;
      const y2 = y * cosX - z1 * sinX, z2 = y * sinX + z1 * cosX;
      const f = 3.2 / (3.2 - z2);
      proj[i] = [cx + x1 * R * f, cy + y2 * R * f, (z2 + 1) / 2];
    }
    // Group lines by brightness so the canvas changes stroke style only a few times per frame.
    const bins = Array.from({ length: BINS }, () => []);
    for (const [i, j, base] of edges) {
      const depth = 0.15 + 0.85 * (proj[i][2] + proj[j][2]) / 2;
      bins[Math.min(BINS - 1, Math.floor(base * depth * BINS * 1.6))].push(i, j);
    }
    ctx.lineWidth = 0.6;
    bins.forEach((list, b) => {
      if (!list.length) return;
      ctx.strokeStyle = `rgba(255,255,255,${((b + 0.5) / BINS / 1.6).toFixed(3)})`;
      ctx.beginPath();
      for (let k = 0; k < list.length; k += 2) {
        ctx.moveTo(proj[list[k]][0], proj[list[k]][1]);
        ctx.lineTo(proj[list[k + 1]][0], proj[list[k + 1]][1]);
      }
      ctx.stroke();
    });
    ctx.fillStyle = "#fff";
    for (const [x, y, d] of proj) {
      if (d > 0.55) { ctx.globalAlpha = d; ctx.fillRect(x - 0.9, y - 0.9, 1.8, 1.8); }
    }
    ctx.globalAlpha = 1;
  };

  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
  const tick = () => {
    if (visible) {
      spin += 0.0016;
      tiltX += (targetX - tiltX) * 0.04;
      tiltY += (targetY - tiltY) * 0.04;
      draw();
    }
    requestAnimationFrame(tick);
  };
  resize();
  window.addEventListener("resize", () => { resize(); draw(); });
  if (still) draw(); else tick();
})();
