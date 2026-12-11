"use client";
// Which family member the My investments screen is showing (null = everyone). Remembered in this browser only.
import { useSyncExternalStore } from "react";

const KEY = "ql-member";
const listeners = new Set<() => void>();
const read = (): number | null => {
  try { const v = localStorage.getItem(KEY); return v && v !== "all" ? Number(v) || null : null; } catch { return null; }
};
export function setMember(m: number | null) {
  try { localStorage.setItem(KEY, m === null ? "all" : String(m)); } catch { /* storage may be blocked: the choice then lasts until reload */ }
  cache = m;
  listeners.forEach((l) => l());
}
let cache: number | null | undefined;
const snap = () => (cache === undefined ? (cache = read()) : cache);
export function useMember(): [number | null, (m: number | null) => void] {
  const m = useSyncExternalStore((l) => { listeners.add(l); return () => { listeners.delete(l); }; }, snap, () => null);
  return [m, setMember];
}
