import { afterEach, expect, it, vi } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { Studio } from "./Studio";
import { api, series, type Sample, defaults } from "./api";
import { Rules } from "./Panels";
import type { State } from "./api";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("orders arrivals and isolates channels", () => {
  const s = [
    { device: "A", ts: 3 },
    { device: "B", ts: 1 },
    { device: "A", ts: 2 },
  ] as Sample[];
  expect(series(s, "A").map((x) => x.ts)).toEqual([2, 3]);
});
it("surfaces a validation error", async () => {
  vi.stubGlobal("fetch", async () => ({
    ok: false,
    json: async () => ({ detail: [{ loc: ["body", "n"], msg: "invalid" }] }),
  }));
  await expect(api("runs", "POST", {})).rejects.toThrow("n invalid");
});
it("blocks unstable configurations", async () => {
  vi.stubGlobal("fetch", async () => ({ ok: true, json: async () => [] }));
  render(<Studio open={0} run={null} />);
  fireEvent.change(screen.getByLabelText("Step (s)"), { target: { value: 1 } });
  expect(screen.getByText("Start run").closest("button")?.disabled).toBe(true);
  await screen.findByText(/Reduce time step/);
});
it("rejects duplicate starts and offers resume", async () => {
  const fetcher = vi.fn(async () => ({ ok: true, json: async () => [] }));
  vi.stubGlobal("fetch", fetcher);
  render(
    <Studio
      open={0}
      run={{
        id: 1,
        status: "paused",
        peak: 22,
        step: 1,
        config: defaults,
        ts: 0,
      }}
    />,
  );
  expect(screen.getByText("Start run").closest("button")?.disabled).toBe(true);
  fireEvent.click(screen.getByText("Resume"));
  expect(fetcher).toHaveBeenCalledWith(
    "/api/v1/runs/1/resume",
    expect.objectContaining({ method: "POST" }),
  );
});
it("reports policy errors", async () => {
  vi.stubGlobal("fetch", async () => ({
    ok: false,
    json: async () => ({ detail: "Invalid threshold" }),
  }));
  render(<Rules s={{ settings: { method: "Z", threshold: 3 } } as State} />);
  fireEvent.click(screen.getByText("Save policy"));
  expect(await screen.findByText("Invalid threshold")).toBeTruthy();
});
