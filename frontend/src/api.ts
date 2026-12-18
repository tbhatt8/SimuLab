export type Config = {
  connected: boolean;
  fault: string;
  delay: number;
  offset: number;
  noise: number;
  hz: number;
};
export type Device = {
  name: string;
  kind: string;
  state: string;
  config: Config;
  unit: string;
  image: number[] | null;
  retries: number;
};
export type Sample = {
  ts: number;
  value: number | null;
  device: string;
  result: {
    reason: string;
    severity: string;
    health: number;
    forest?: number;
    mean?: number;
    std?: number;
    votes: string[];
  };
};
export type Alert = Sample & { id: number; ack: boolean };
export type EventRow = {
  device: string;
  message: string;
  level: string;
  ts: number;
};
export const defaults = {
  name: "Aluminum plate",
  k: 205,
  density: 2700,
  capacity: 900,
  n: 65,
  initial: 22,
  wall: 22,
  ramp: 0,
  dt: 0.004,
  steps: 600,
  boundary: "fixed",
  solver: "explicit",
  sources: [
    { x: 0.36, y: 0.42, rate: 350 },
    { x: 0.64, y: 0.6, rate: 220 },
  ],
};
export type Run = {
  id: number;
  config: typeof defaults;
  peak: number;
  ts: number;
  step: number;
  status: string;
  steps?: number[];
};
export type State = {
  devices: Device[];
  latest: Record<string, Sample>;
  run: Run | null;
  settings: { method: string; threshold: number };
  error: string | null;
};
export async function api<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const r = await fetch("/api/v1/" + path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw Error(
      Array.isArray(d)
        ? d.map((x) => x.loc.slice(1).join(".") + " " + x.msg).join(", ")
        : d || r.statusText,
    );
  }
  return r.json();
}
export const clock = (ts: number) =>
  new Date(ts * 1000).toLocaleTimeString("en-GB");
export const colors = [
  "#27dac9",
  "#a38aff",
  "#63aaff",
  "#ffb761",
  "#f67c92",
  "#bbd36a",
  "#6fc3ff",
  "#d291ff",
];
export function series(samples: Sample[], device: string) {
  return samples.filter((s) => s.device === device).sort((a, b) => a.ts - b.ts);
}
export function download(name: string, data: unknown) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data)], { type: "application/json" }),
  );
  a.download = name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
