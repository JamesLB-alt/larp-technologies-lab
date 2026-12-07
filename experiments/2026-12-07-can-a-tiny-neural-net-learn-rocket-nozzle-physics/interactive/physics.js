// 1D nozzle physics: a line-for-line JavaScript copy of nozzle.py (tested against it to 1e-6).
// Illustrative engine, round numbers, not any real engine.
export const GAMMA = 1.2;
export const PC = 10e6; // chamber pressure, Pa
export const SEA_LEVEL = 101325;
export const SCALE_HEIGHT = 8500;

export const areaRatio = (M, g) =>
  (1 / M) * ((2 / (g + 1)) * (1 + ((g - 1) / 2) * M * M)) ** ((g + 1) / (2 * (g - 1)));

export const pressureRatio = (M, g) => (1 + ((g - 1) / 2) * M * M) ** (-g / (g - 1));

export function machFromAreaRatio(ratio, g, supersonic = true) {
  if (!(ratio >= 1)) throw new RangeError(`area ratio ${ratio} < 1 is impossible`);
  let lo = supersonic ? 1 : 1e-9;
  let hi = supersonic ? 50 : 1;
  for (let i = 0; i < 100; i++) {
    const mid = (lo + hi) / 2;
    const tooWide = areaRatio(mid, g) > ratio;
    if (tooWide === supersonic) hi = mid;
    else lo = mid;
  }
  return (lo + hi) / 2;
}

export const ambientPressure = (hM) => SEA_LEVEL * Math.exp(-hM / SCALE_HEIGHT);

export const exitPressureRatio = (eps, g = GAMMA) => pressureRatio(machFromAreaRatio(eps, g, true), g);

export function thrustCoefficient(eps, hM, g = GAMMA, pc = PC) {
  const pePc = exitPressureRatio(eps, g);
  const paPc = ambientPressure(hM) / pc;
  const momentum = Math.sqrt(
    ((2 * g * g) / (g - 1)) * (2 / (g + 1)) ** ((g + 1) / (g - 1)) * (1 - pePc ** ((g - 1) / g)),
  );
  return momentum + (pePc - paPc) * eps;
}

export function regime(eps, hM, g = GAMMA, pc = PC) {
  const pe = exitPressureRatio(eps, g) * pc;
  const pa = ambientPressure(hM);
  if (pe < 0.4 * pa) return "separated";
  if (Math.abs(pe / pa - 1) <= 0.1) return "ideal";
  return pe > pa ? "under" : "over";
}

// Nozzle shape used everywhere on the page: converging section on x in [0,1], throat at 1, bell to x = 3.
export const profileArea = (x, eps) => (x <= 1 ? 1 + 3 * (1 - x) ** 2 : 1 + (eps - 1) * ((x - 1) / 2) ** 1.5);

export function nozzleProfile(eps, n = 121, g = GAMMA) {
  const x = [], area = [], mach = [], p = [];
  for (let i = 0; i < n; i++) {
    const xi = (3 * i) / (n - 1);
    const a = profileArea(xi, eps);
    const m = machFromAreaRatio(Math.max(a, 1), g, xi > 1);
    x.push(xi); area.push(a); mach.push(m); p.push(pressureRatio(m, g));
  }
  return { x, area, mach, p };
}
