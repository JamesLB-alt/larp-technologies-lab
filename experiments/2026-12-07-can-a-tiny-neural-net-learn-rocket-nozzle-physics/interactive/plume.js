// Semi-empirical exhaust plume: standard textbook formulas, not a fluid simulation.
//  - Fully expanded jet: the Mach number the gas would reach if it expanded all the way to outside pressure.
//  - Edge angle: Prandtl-Meyer turning between exit Mach and fully expanded Mach
//    (> 0 flares out: under-expanded; < 0 pinches in: over-expanded).
//  - Shock-diamond spacing: vortex-sheet model (Pack), L = (pi / 2.405) * sqrt(Mj^2 - 1) * Dj ~ 1.306 * beta * Dj.
//  - Separation: where wall pressure inside the bell drops below 0.4 x outside (Summerfield rule).
// Lengths are in throat radii.
import { GAMMA, PC, ambientPressure, areaRatio, machFromAreaRatio, pressureRatio, profileArea, regime } from "./physics.js";

const MIN_PA = 1; // Pa: keeps near-vacuum maths finite

export function prandtlMeyer(M, g) {
  if (M <= 1) return 0;
  const k = Math.sqrt((g + 1) / (g - 1));
  const b = Math.sqrt(M * M - 1);
  return k * Math.atan(b / k) - Math.atan(b);
}

export const fullyExpandedMach = (pcOverPa, g) => Math.sqrt((2 / (g - 1)) * (pcOverPa ** ((g - 1) / g) - 1));

const wallPressure = (x, eps, g, pc) => pressureRatio(machFromAreaRatio(Math.max(profileArea(x, eps), 1), g, x > 1), g) * pc;

export function separationPoint(eps, hM, g = GAMMA, pc = PC) {
  const limit = 0.4 * Math.max(ambientPressure(hM), MIN_PA);
  if (wallPressure(3, eps, g, pc) >= limit) return null; // stays attached to the exit
  let lo = 1, hi = 3; // pressure falls monotonically along the bell
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (wallPressure(mid, eps, g, pc) < limit) hi = mid;
    else lo = mid;
  }
  const x = (lo + hi) / 2;
  return { x, area: profileArea(x, eps) };
}

export function plumeState(eps, hM, g = GAMMA, pc = PC) {
  const pa = Math.max(ambientPressure(hM), MIN_PA);
  const sep = separationPoint(eps, hM, g, pc);
  const startArea = sep ? sep.area : eps;
  const Me = machFromAreaRatio(startArea, g, true);
  const Mj = fullyExpandedMach(pc / pa, g);
  const Rj = Math.sqrt(areaRatio(Mj, g));
  const reg = regime(eps, hM, g, pc);
  // How far the gas pressure where it leaves the wall is from the outside air, 0..1.
  // 0 inside the "ideal" band; 1 at 2.5x too high or at the separation limit (0.4x).
  const logRatio = Math.abs(Math.log((pressureRatio(Me, g) * pc) / pa));
  const mismatch = reg === "ideal" ? 0 : Math.min(1, Math.max(0, (logRatio - 0.1) / (Math.log(2.5) - 0.1)));
  return {
    regime: reg,
    mismatch,
    separated: sep !== null,
    startX: sep ? sep.x : 3,
    startArea,
    Me,
    Mj,
    angle: prandtlMeyer(Mj, g) - prandtlMeyer(Me, g),
    Rstart: Math.sqrt(startArea),
    Rj,
    spacing: (Math.PI / 2.405) * Math.sqrt(Math.max(Mj * Mj - 1, 0)) * 2 * Rj,
  };
}

// Readout text for the shock diamonds. Diamonds come from a pressure mismatch, so ideal exhaust gets none promised.
export function diamondsText(st, eps) {
  const apart = st.spacing / Math.sqrt(eps);
  if (apart > 60) return "none: air too thin";
  if (st.mismatch === 0) return "faint: exhaust matches the air";
  return `every ${apart.toFixed(1)} exit radii`;
}
