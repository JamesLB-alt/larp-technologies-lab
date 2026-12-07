import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const REF = process.env.REF_PATH ? JSON.parse(readFileSync(process.env.REF_PATH, "utf8")) : null;
export const SURROGATE = JSON.parse(readFileSync(fileURLToPath(new URL("../interactive/surrogate.json", import.meta.url)), "utf8"));
export const close = (a, b, rel = 1e-6, abs = 1e-12) => Math.abs(a - b) <= Math.max(abs, rel * Math.abs(b));
