import { useEffect, useState } from "react";
import { Play, Pause, Square, Download, Plus } from "lucide-react";
import { api, defaults, download, type Run } from "./api";
import { Heat } from "./Plot";
export function Studio({ run, open }: { run: Run | null; open: number }) {
  const [c, set] = useState(defaults),
    [id, select] = useState(open),
    [history, list] = useState<Run[]>([]),
    [record, details] = useState<Run>(),
    [idx, seek] = useState(-1),
    [playing, play] = useState(false),
    [grid, draw] = useState<number[]>([]),
    [surface, toggle] = useState(false),
    [error, warn] = useState(""),
    [compare, other] = useState(0),
    [ref, reference] = useState<number[]>([]);
  const busy = run && ["running", "paused"].includes(run.status),
    current = id || run?.id,
    progress = current === run?.id ? run?.step : 0;
  useEffect(() => {
    api<Run[]>("runs")
      .then(list)
      .catch((e) => warn(e.message));
  }, [run?.status]);
  useEffect(() => {
    if (!current) return;
    let ok = true;
    api<Run>("runs/" + current)
      .then((r) => {
        if (ok) details(r);
      })
      .catch((e) => warn(e.message));
    return () => {
      ok = false;
    };
  }, [current, progress]);
  const steps = record?.steps || [],
    step = steps.at(idx);
  useEffect(() => {
    if (step === undefined || !record) return;
    let ok = true;
    api<{ grid: number[] }>("runs/" + record.id + "/frame?step=" + step)
      .then((r) => {
        if (ok) draw(r.grid);
      })
      .catch((e) => warn(e.message));
    return () => {
      ok = false;
    };
  }, [step, record?.id]);
  useEffect(() => {
    if (compare)
      api<{ grid: number[] }>("runs/" + compare + "/frame")
        .then((r) => reference(r.grid))
        .catch((e) => warn(e.message));
  }, [compare]);
  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => {
      if (idx >= steps.length - 1) play(false);
      else seek(idx + 1);
    }, 180);
    return () => clearTimeout(t);
  }, [playing, idx, steps.length]);
  const ratio =
    (c.k * c.dt) / (c.density * c.capacity * (0.1 / (c.n - 1)) ** 2);
  const invalid =
    ratio > (c.solver === "explicit" ? 0.25 : 2) ||
    ratio <= 0 ||
    !Number.isFinite(ratio);
  async function action(a: string) {
    try {
      warn("");
      const r = await api<Run>(
        a ? "runs/" + run?.id + "/" + a : "runs",
        "POST",
        a ? undefined : c,
      );
      select(r.id);
      seek(-1);
      play(false);
    } catch (e) {
      warn(String(e));
    }
  }
  function field(key: keyof typeof c, label: string) {
    return (
      <label key={key}>
        {label}
        <input
          type="number"
          step="any"
          value={Number(c[key])}
          onChange={(e) => set({ ...c, [key]: +e.target.value })}
        />
      </label>
    );
  }
  return (
    <div className="studio">
      <section>
        <h2>Plate configuration</h2>
        <label>
          Experiment
          <input
            value={c.name}
            onChange={(e) => set({ ...c, name: e.target.value })}
          />
        </label>
        <div className="pair">
          {field("n", "Grid width")}
          {field("steps", "Steps")}
          {field("dt", "Step (s)")}
          {field("k", "k (W/m·K)")}
          {field("density", "ρ (kg/m³)")}
          {field("capacity", "c (J/kg·K)")}
          {field("initial", "Initial (°C)")}
          {field("wall", "Wall (°C)")}
          {field("ramp", "Ramp (°C/s)")}
          {(["boundary", "solver"] as const).map((k) => (
            <label key={k}>
              {k}
              <select
                value={c[k]}
                onChange={(e) => set({ ...c, [k]: e.target.value })}
              >
                {(k === "boundary"
                  ? ["fixed", "insulated"]
                  : ["explicit", "implicit"]
                ).map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <p className={invalid ? "bad" : ""}>
          Diffusion number {ratio.toFixed(4)}{" "}
          {invalid ? "· Reduce time step" : ""}
        </p>
        <h3>Sources · x, y (0–1), °C/s</h3>
        {c.sources.map((s, i) => (
          <div className="row" key={i}>
            {(["x", "y", "rate"] as const).map((k) => (
              <input
                key={k}
                aria-label={k + i}
                type="number"
                step="any"
                value={s[k]}
                onChange={(e) =>
                  set({
                    ...c,
                    sources: c.sources.map((a, j) =>
                      i === j ? { ...a, [k]: +e.target.value } : a,
                    ),
                  })
                }
              />
            ))}
            <button
              aria-label="Remove source"
              onClick={() =>
                set({ ...c, sources: c.sources.filter((_, j) => i !== j) })
              }
            >
              ×
            </button>
          </div>
        ))}
        <button
          disabled={c.sources.length >= 8}
          onClick={() =>
            set({
              ...c,
              sources: [...c.sources, { x: 0.5, y: 0.5, rate: 100 }],
            })
          }
        >
          <Plus />
          Source
        </button>
      </section>
      <div>
        <section>
          <div className="bar">
            <h2>Temperature field</h2>
            <button onClick={() => toggle(!surface)}>
              {surface ? "2D map" : "3D surface"}
            </button>
          </div>
          <div className="row wrap">
            <button
              className="primary"
              disabled={!!busy || invalid}
              onClick={() => action("")}
            >
              <Play />
              Start run
            </button>
            <button
              disabled={!busy}
              onClick={() =>
                action(run?.status === "paused" ? "resume" : "pause")
              }
            >
              <Pause />
              {run?.status === "paused" ? "Resume" : "Pause"}
            </button>
            <button disabled={!busy} onClick={() => action("stop")}>
              <Square />
              Stop
            </button>
          </div>
          {error && <p role="alert">{error}</p>}
          {run && (
            <>
              <progress max={run.config.steps} value={run.step} />
              <small>
                #{run.id} · {run.status} · {run.step} / {run.config.steps} steps
                · peak {run.peak.toFixed(2)} °C
              </small>
            </>
          )}
          {grid.length ? (
            <>
              <Heat grid={grid} surface={surface} />
              <div className="row">
                <button
                  onClick={() => {
                    if (idx < 0 || idx === steps.length - 1) seek(0);
                    play(!playing);
                  }}
                >
                  {playing ? "Hold" : "Replay"}
                </button>
                <input
                  aria-label="Frame"
                  type="range"
                  min="0"
                  max={steps.length - 1}
                  value={idx < 0 ? steps.length - 1 : idx}
                  onChange={(e) => {
                    play(false);
                    seek(+e.target.value);
                  }}
                />
                <small>Step {step}</small>
                <button
                  aria-label="Export frame"
                  onClick={() => download("plate", { record, step, grid })}
                >
                  <Download />
                </button>
              </div>
            </>
          ) : (
            <div className="empty">Start a run or open a saved experiment.</div>
          )}
        </section>
        <section>
          <h2>Run comparison</h2>
          <div className="pair">
            {[false, true].map((b) => (
              <label key={String(b)}>
                {b ? "Compare final field" : "Playback source"}
                <select
                  value={b ? compare : id}
                  onChange={(e) => {
                    const v = +e.target.value;
                    if (b) other(v);
                    else {
                      select(v);
                      seek(-1);
                      play(false);
                    }
                  }}
                >
                  <option value={0}>{b ? "None" : "Latest session"}</option>
                  {history.map((r) => (
                    <option key={r.id} value={r.id}>
                      #{r.id} {r.config.name}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          {compare > 0 && ref.length > 0 && (
            <>
              <p>
                Reference peak {Math.max(...ref).toFixed(2)} °C{" "}
                {grid.length > 0 &&
                  " · Selected frame Δ " +
                    (Math.max(...grid) - Math.max(...ref)).toFixed(2) +
                    " °C"}
              </p>
              <Heat grid={ref} surface={surface} />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
