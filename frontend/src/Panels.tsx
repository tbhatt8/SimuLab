import { useState, useEffect } from "react";
import {
  api,
  clock,
  colors,
  download,
  series,
  type Device,
  type State,
  type Sample,
  type EventRow,
  type Alert,
  type Run,
} from "./api";
import { Lines, Plot } from "./Plot";
export function useData<T>(path: string, initial: T, ms = 3000) {
  const [data, set] = useState(initial),
    [error, warn] = useState("");
  useEffect(() => {
    let alive = true;
    function refresh() {
      api<T>(path)
        .then((x) => {
          if (alive) {
            set(x);
            warn("");
          }
        })
        .catch((e) => {
          if (alive) warn(e.message);
        });
    }
    refresh();
    const t = setInterval(refresh, ms);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, [path, ms]);
  return { data, error };
}
export function Logs({ device }: { device?: string }) {
  const [q, filter] = useState(""),
    [level, pick] = useState("");
  const { data, error } = useData<EventRow[]>(
    "events?search=" + encodeURIComponent(q) + "&level=" + level,
    [],
  );
  const rows = data.filter((e) => !device || e.device === device);
  return (
    <section>
      <div className="bar">
        <h2>Event history</h2>
        <select
          aria-label="Level"
          value={level}
          onChange={(e) => pick(e.target.value)}
        >
          <option value="">All levels</option>
          <option>info</option>
          <option>warning</option>
          <option>error</option>
        </select>
      </div>
      <input
        placeholder="Search event messages"
        value={q}
        onChange={(e) => filter(e.target.value)}
      />
      {rows.map((e, i) => (
        <div key={i} className="line">
          <small>{new Date(e.ts * 1000).toLocaleString()}</small>
          <b>{e.device || "System"}</b>
          <span className={e.level}>{e.message}</span>
        </div>
      ))}
      {error || (!rows.length && <p>No matching events.</p>)}
    </section>
  );
}
export function Devices({ s }: { s: State }) {
  const [index, pick] = useState(0),
    [name, type] = useState(""),
    [kind, choose] = useState("Temperature"),
    [msg, notify] = useState("");
  const d = s.devices[index];
  return (
    <div className="studio">
      <section>
        <h2>Virtual instruments</h2>
        {s.devices.map((a, i) => (
          <button
            key={i}
            className={"inventory " + (index === i ? "selected" : "")}
            onClick={() => pick(i)}
          >
            {a.name} <small>{a.state}</small>
          </button>
        ))}
        <h3>Register device</h3>
        <input
          placeholder="Device name"
          value={name}
          onChange={(e) => type(e.target.value)}
        />
        <select
          aria-label="Device class"
          value={kind}
          onChange={(e) => choose(e.target.value)}
        >
          {[...new Set(s.devices.map((d) => d.kind))].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <button
          onClick={() =>
            api("devices", "POST", { name, kind })
              .then(() => {
                type("");
                notify("Registered");
              })
              .catch((e) => notify(e.message))
          }
        >
          Register
        </button>
        <p>{msg}</p>
      </section>
      <div>
        <Editor key={d.name} d={d} sample={s.latest[d.name]} />
        <Logs device={d.name} />
      </div>
    </div>
  );
}
function Editor({ d, sample }: { d: Device; sample?: Sample }) {
  const [c, set] = useState(d.config),
    [msg, tell] = useState("");
  return (
    <section>
      <div className="bar">
        <h2>{d.name}</h2>
        <span className="pill">
          {d.state} · {d.retries} retries
        </span>
      </div>
      <strong>
        {sample?.value ?? "—"} {d.unit}
      </strong>
      {d.image && (
        <Plot
          height={200}
          data={[
            {
              type: "heatmap",
              z: Array.from({ length: 8 }, (_, i) =>
                d.image!.slice(i * 8, i * 8 + 8),
              ),
            },
          ]}
        />
      )}
      <div className="pair">
        {(["hz", "offset", "noise", "delay"] as const).map((k, i) => (
          <label key={k}>
            {
              [
                "Sample rate (Hz)",
                "Calibration offset",
                "Noise multiplier",
                "Delay (ms)",
              ][i]
            }
            <input
              type="number"
              step="any"
              value={c[k]}
              onChange={(e) => set({ ...c, [k]: +e.target.value })}
            />
          </label>
        ))}
      </div>
      <label>
        Fault injection
        <select
          value={c.fault}
          onChange={(e) => set({ ...c, fault: e.target.value })}
        >
          {[
            "normal",
            "cooling",
            "drift",
            "overheat",
            "failure",
            "timeout",
            "missing",
            "surge",
          ].map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
      </label>
      <label>
        <input
          type="checkbox"
          checked={c.connected}
          onChange={() => set({ ...c, connected: !c.connected })}
        />{" "}
        Connected
      </label>
      <button
        className="primary"
        onClick={() =>
          api("devices/" + encodeURIComponent(d.name), "PUT", c)
            .then(() => tell("Configuration applied"))
            .catch((e) => tell(e.message))
        }
      >
        Apply configuration
      </button>{" "}
      {msg}
    </section>
  );
}
export function Rules({ s }: { s: State }) {
  const [v, set] = useState(s.settings),
    [msg, tell] = useState("");
  return (
    <section>
      <h2>Detection policy</h2>
      <div className="row wrap">
        <label>
          Method
          <select
            value={v.method}
            onChange={(e) => set({ ...v, method: e.target.value })}
          >
            {["Consensus", "Z", "IQR", "Forest"].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
        <label>
          Statistical threshold
          <input
            type="number"
            step=".1"
            value={v.threshold}
            onChange={(e) => set({ ...v, threshold: +e.target.value })}
          />
        </label>
        <button
          onClick={() =>
            api("settings", "PUT", v)
              .then(() => tell("Policy saved"))
              .catch((e) => tell(e.message))
          }
        >
          Save policy
        </button>
        {msg}
      </div>
      <small>
        Consensus requires two votes. Threshold adjusts Z and IQR. Forest uses a
        fixed training cutoff.
      </small>
    </section>
  );
}
export function Diagnostics({ s, rows }: { s: State; rows: Sample[] }) {
  const { data, error } = useData<Alert[]>("alerts", [], 1000);
  const [msg, tell] = useState("");
  return (
    <>
      <Rules s={s} />
      <section>
        <h2>Health history · %</h2>
        <Lines rows={rows} names={s.devices.map((d) => d.name)} health />
      </section>
      <section>
        <h2>Alert timeline</h2>
        {error || msg || (!data.length && <p>No anomalies detected.</p>)}
        {data.map((a) => (
          <div key={a.id} className="line">
            <span className={a.result.severity}>{a.result.severity}</span>
            <b>{a.device}</b>
            <div>
              {a.result.reason}
              <br />
              <small>
                {clock(a.ts)} · Forest margin {a.result.forest ?? "—"} · rolling
                μ {a.result.mean ?? "—"} σ {a.result.std ?? "—"}
              </small>
            </div>
            {a.ack ? (
              "Reviewed"
            ) : (
              <button
                onClick={() =>
                  api("alerts/" + a.id, "PUT").catch((e) => tell(e.message))
                }
              >
                Acknowledge
              </button>
            )}
          </div>
        ))}
      </section>
    </>
  );
}
export function Monitor({ s, rows }: { s: State; rows: Sample[] }) {
  const [names, set] = useState([s.devices[0].name]),
    [window, span] = useState(60),
    [snapshot, freeze] = useState<Sample[] | null>(null),
    [error, warn] = useState("");
  const data = snapshot ?? rows;
  const end = Math.max(...data.map((a) => a.ts));
  return (
    <section>
      <div className="bar">
        <h2>{snapshot ? "Historical snapshot" : "Live acquisition"}</h2>
        <button
          onClick={() =>
            snapshot
              ? freeze(null)
              : api<Sample[]>("samples?limit=10000")
                  .then(freeze)
                  .catch((e) => warn(e.message))
          }
        >
          {snapshot ? "Return to live" : "Load history"}
        </button>
      </div>
      <div className="row wrap">
        {s.devices.map((d) => (
          <button
            key={d.name}
            className={names.includes(d.name) ? "selected" : ""}
            onClick={() =>
              set(
                names.includes(d.name)
                  ? names.filter((n) => n !== d.name)
                  : [...names, d.name],
              )
            }
          >
            {d.name}
          </button>
        ))}
      </div>
      <label>
        Window
        <select value={window} onChange={(e) => span(+e.target.value)}>
          {[15, 30, 60, 120, 600].map((t) => (
            <option key={t} value={t}>
              {t} seconds
            </option>
          ))}
        </select>
      </label>
      <p>
        {error ||
          (names.length > 1
            ? "Change from first nonzero reading (%)"
            : s.devices.find((d) => d.name === names[0])?.unit)}
      </p>
      {names.map((n, i) => (
        <span style={{ color: colors[i % 8] }} key={n}>
          ● {n}　
        </span>
      ))}
      {names.length ? (
        <Lines
          rows={data.filter((a) => a.ts >= end - window)}
          names={names}
          normalize={names.length > 1}
        />
      ) : (
        <p>Select a sensor.</p>
      )}
    </section>
  );
}
export function Analytics({ open }: { open: (id: number) => void }) {
  const [q, set] = useState(""),
    [device, pick] = useState(""),
    [page, go] = useState(0);
  const runs = useData<Run[]>("runs?limit=200", []),
    summary = useData<
      {
        device: string;
        total: number;
        valid: number;
        mean: number;
        peak: number;
      }[]
    >("summary", []);
  const path = "samples?limit=1000&offset=" + page * 1000;
  const { data, error } = useData<Sample[]>(path, [], 15000);
  const filtered = data.filter((x) => !device || device === x.device);
  const keys = summary.data.map((x) => x.device);
  const columns = keys.map(
    (k) =>
      new Map(
        series(data, k)
          .filter((x) => x.value !== null)
          .map((x) => [Math.floor(x.ts), x.value!]),
      ),
  );
  function corr(a: Map<number, number>, b: Map<number, number>) {
    const pairs = [...a]
      .filter(([t]) => b.has(t))
      .map(([t, v]) => [v, b.get(t)!]);
    const mean = (i: number) =>
      pairs.reduce((s, r) => s + r[i], 0) / pairs.length;
    const x = mean(0),
      y = mean(1);
    const dx = pairs.map((r) => r[0] - x),
      dy = pairs.map((r) => r[1] - y);
    const dot = (v: number[], w: number[]) =>
      v.reduce((s, a, i) => s + a * w[i], 0);
    return pairs.length >= 3
      ? dot(dx, dy) / Math.sqrt(dot(dx, dx) * dot(dy, dy))
      : null;
  }
  return (
    <>
      <section>
        <h2>Experiment archive</h2>
        <input
          placeholder="Search by name or status"
          value={q}
          onChange={(e) => set(e.target.value)}
        />
        {runs.error || (!runs.data.length && <p>No saved experiments.</p>)}
        {runs.data
          .filter((r) =>
            (r.config.name + r.status).toLowerCase().includes(q.toLowerCase()),
          )
          .map((r) => (
            <div key={r.id} className="line">
              <b>
                #{r.id} {r.config.name}
              </b>
              {new Date(r.ts * 1000).toLocaleString()} · {r.status} ·{" "}
              {r.peak.toFixed(2)} °C
              <button onClick={() => open(r.id)}>Inspect</button>
            </div>
          ))}
      </section>
      <section>
        <h2>Seven-day retention · sensor summary</h2>
        {summary.error}
        {summary.data.map((r) => (
          <div className="line" key={r.device}>
            <b>{r.device}</b>
            {r.valid}/{r.total} valid{" "}
            <span>
              Mean {r.mean?.toFixed(2)} · Max {r.peak}
            </span>
          </div>
        ))}
      </section>
      <section>
        <div className="bar">
          <h2>Sample explorer · page {page + 1}</h2>
          <div className="row">
            <button disabled={!page} onClick={() => go(page - 1)}>
              Newer
            </button>
            <button disabled={data.length < 1000} onClick={() => go(page + 1)}>
              Older
            </button>
          </div>
        </div>
        <div className="row wrap">
          <select
            aria-label="Filter samples"
            value={device}
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">All sensors</option>
            {keys.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <a href={"/api/v1/" + path + "&format=csv"}>Page CSV</a>
          <button onClick={() => download("samples", filtered)}>
            Filtered JSON
          </button>
        </div>
        {error}
        <div className="pair">
          <div>
            <h3>Distribution · {device || keys[0]}</h3>
            <Plot
              data={[
                {
                  x: series(data, device || keys[0]).map((r) => r.value),
                  type: "histogram",
                  marker: { color: colors[0] },
                },
              ]}
            />
          </div>
          <div>
            <h3>Pearson r · one-second bins</h3>
            <Plot
              data={[
                {
                  type: "heatmap",
                  x: keys,
                  y: keys,
                  z: columns.map((a) => columns.map((b) => corr(a, b))),
                  zmin: -1,
                  zmax: 1,
                  colorscale: "RdBu",
                },
              ]}
            />
          </div>
        </div>
        <div className="scroll">
          {filtered.map((r, i) => (
            <div className="line" key={i}>
              <small>{clock(r.ts)}</small>
              {r.device}
              <b>{r.value ?? "Missing"}</b>
              {r.result.severity}
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
