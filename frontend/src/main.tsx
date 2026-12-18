import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  PanelsTopLeft,
  Box,
  Cpu,
  Radio,
  ScanLine,
  ChartNoAxesCombined,
  Logs as LogIcon,
  Settings,
  ArrowUpRight,
  HeartPulse,
  TriangleAlert,
  Bell,
  Plus,
  ChevronRight,
  Menu,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import {
  api,
  colors,
  clock,
  series,
  type Sample,
  type State,
  type EventRow,
} from "./api";
import {
  useData,
  Devices,
  Monitor,
  Logs,
  Analytics,
  Rules,
  Diagnostics,
} from "./Panels";
import { Studio } from "./Studio";
import { Lines } from "./Plot";
const pages = [
  "Overview",
  "Simulation studio",
  "Devices",
  "Live monitoring",
  "Diagnostics",
  "Historical analytics",
  "System logs",
  "Settings",
];
const icons = [
  PanelsTopLeft,
  Box,
  Cpu,
  Radio,
  ScanLine,
  ChartNoAxesCombined,
  LogIcon,
  Settings,
];
function useStream() {
  const [s, set] = useState<State>(),
    [live, mark] = useState(false),
    [rows, save] = useState<Sample[]>([]);
  useEffect(() => {
    let ws: WebSocket,
      t: number,
      active = true;
    function start() {
      ws = new WebSocket(
        location.origin.replace("http", "ws") + "/api/v1/live",
      );
      api<Sample[]>("samples?limit=1500")
        .then((a) => save(a.reverse()))
        .catch(() => mark(false));
      ws.onmessage = (e) => {
        const state: State = JSON.parse(e.data);
        set(state);
        mark(true);
        save((prev) => {
          const fresh = Object.values(state.latest).filter(
            (a) =>
              !prev
                .slice(-150)
                .some((b) => a.ts === b.ts && a.device === b.device),
          );
          return fresh.length ? [...prev, ...fresh].slice(-3500) : prev;
        });
      };
      ws.onclose = () => {
        mark(false);
        if (active) t = window.setTimeout(start, 1800);
      };
    }
    start();
    return () => {
      active = false;
      clearTimeout(t);
      ws.close();
    };
  }, []);
  return { s, live, rows };
}
function Spark({ rows, color }: { rows: Sample[]; color: string }) {
  const a = rows.slice(-40).map((s) => s.value ?? 0);
  if (a.length < 2) return null;
  const min = Math.min(...a),
    range = Math.max(...a) - min || 1;
  return (
    <svg width="90" height="32" viewBox="0 0 90 32">
      <polyline
        points={a
          .map((v, i) =>
            [(i * 88) / (a.length - 1), 28 - ((v - min) / range) * 24].join(
              ",",
            ),
          )
          .join(" ")}
        fill="none"
        stroke={color}
        strokeWidth="1.6"
      />
    </svg>
  );
}
function Overview({
  s,
  rows,
  go,
}: {
  s: State;
  rows: Sample[];
  go: (i: number) => void;
}) {
  const [chosen, pick] = useState(0),
    [win, span] = useState(60);
  const all = Object.values(s.latest),
    d = s.devices[chosen],
    a = s.latest[d.name];
  const { data } = useData<EventRow[]>("events", []);
  const numbers = [
    s.devices.filter((d) => d.state === "online").length,
    s.run?.status === "running" ? 1 : 0,
    all.length
      ? Math.round(all.reduce((n, x) => n + x.result.health, 0) / all.length) +
        "%"
      : "—",
    all.filter((x) => x.result.severity !== "normal").length,
  ];
  return (
    <>
      <div className="stats">
        {[Cpu, Box, HeartPulse, TriangleAlert].map((Icon, i) => (
          <section key={i}>
            <div className="bar">
              <span>
                {
                  [
                    "Online devices",
                    "Running simulations",
                    "Equipment health",
                    "Active anomalies",
                  ][i]
                }
              </span>
              <Icon style={{ color: colors[i] }} />
            </div>
            <strong>{numbers[i]}</strong>
            <small>
              {[" / " + s.devices.length, " / 1", " mean", " sensors"][i]}
            </small>
          </section>
        ))}
      </div>
      <div className="columns">
        <section>
          <div className="bar">
            <h2>Sensor telemetry</h2>
            <select
              aria-label="Time range"
              value={win}
              onChange={(e) => span(+e.target.value)}
            >
              {[30, 60, 120, 300].map((t) => (
                <option value={t} key={t}>
                  Last {t} s
                </option>
              ))}
            </select>
          </div>
          <div className="row wrap">
            {s.devices.slice(0, 4).map((d, i) => (
              <button
                key={i}
                className={i === chosen ? "selected" : ""}
                onClick={() => pick(i)}
              >
                {d.kind}
              </button>
            ))}
          </div>
          <div className="readout">
            {a?.value?.toFixed(2) ?? "—"}{" "}
            <small>
              {d.unit}　·　{d.name}
            </small>
          </div>
          <Lines
            rows={rows.filter((r) => r.ts > Date.now() / 1000 - win)}
            names={[d.name]}
          />
        </section>
        <section>
          <div className="bar">
            <h2>Virtual devices</h2>
            <button aria-label="Manage devices" onClick={() => go(2)}>
              <ArrowUpRight />
            </button>
          </div>
          {s.devices.slice(0, 6).map((d, i) => (
            <div className="sensor" key={i}>
              <div>
                <small>
                  <i className={d.state} />
                  {d.name}
                </small>
                <b>
                  {s.latest[d.name]?.value?.toFixed(2) ?? "—"} {d.unit}
                </b>
              </div>
              <Spark rows={series(rows, d.name)} color={colors[i % 8]} />
            </div>
          ))}
        </section>
      </div>
      <section>
        <div className="bar">
          <h2>Recent activity</h2>
          <button onClick={() => go(6)}>
            View logs <ChevronRight />
          </button>
        </div>
        {data.slice(0, 5).map((e, i) => (
          <div className="line" key={i}>
            <small>{clock(e.ts)}</small>
            <b>{e.device || "System"}</b>
            {e.message}
          </div>
        ))}
      </section>
    </>
  );
}
function App() {
  const { s, live, rows } = useStream();
  const [page, set] = useState(0),
    [id, open] = useState(0),
    [menu, expand] = useState(false),
    [theme, style] = useState(localStorage.theme || "dark"),
    [notify, bell] = useState(localStorage.alerts !== "off");
  function go(p: number, r = 0) {
    set(p);
    open(r);
    expand(false);
    window.scrollTo(0, 0);
  }
  const hits =
    s &&
    Object.values(s.latest).filter((x) => x.result.severity !== "normal")
      .length;
  return (
    <div className={"app " + theme}>
      <aside className={menu ? "shown" : ""}>
        <div className="logo">
          <Activity />
          SimuLab
        </div>
        {pages.map((p, i) => {
          const Icon = icons[i];
          return (
            <div key={i}>
              {[0, 4, 6].includes(i) && (
                <h4>
                  {i === 0 ? "Workspace" : i === 4 ? "Analysis" : "System"}
                </h4>
              )}
              <button
                className={page === i ? "active" : ""}
                onClick={() => go(i)}
              >
                <Icon />
                {p}
              </button>
            </div>
          );
        })}
        <footer>
          <i className={live ? "online" : ""} />
          {live ? "Stream connected" : "Reconnecting…"}
          <p>Virtual lab · v1.0</p>
        </footer>
      </aside>
      <main>
        <header>
          <div className="row">
            <button
              className="mobile"
              aria-label="Navigation"
              onClick={() => expand(!menu)}
            >
              <Menu />
            </button>
            Workspace <ChevronRight /> <b>{pages[page]}</b>
          </div>
          <div className="row">
            <span className="pill">
              <Radio />
              Synthetic data
            </span>
            <button aria-label="Alerts" onClick={() => go(4)}>
              <Bell />
              {notify && !!hits && hits}
            </button>
          </div>
        </header>
        <article>
          <div className="bar title">
            <h1>{pages[page]}</h1>
            {!page && (
              <button className="primary" onClick={() => go(1)}>
                <Plus />
                New simulation
              </button>
            )}
          </div>
          {(!live || s?.error) && (
            <p role="alert">{s?.error || "Connecting to the virtual lab…"}</p>
          )}
          {s &&
            [
              <Overview s={s} rows={rows} go={go} />,
              <Studio open={id} run={s.run} />,
              <Devices s={s} />,
              <Monitor s={s} rows={rows} />,
              <Diagnostics s={s} rows={rows} />,
              <Analytics open={(r) => go(1, r)} />,
              <Logs />,
              <>
                <section>
                  <h2>Workspace preferences</h2>
                  <label>
                    Theme
                    <select
                      value={theme}
                      onChange={(e) =>
                        style((localStorage.theme = e.target.value))
                      }
                    >
                      <option>dark</option>
                      <option>light</option>
                    </select>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={notify}
                      onChange={() => {
                        localStorage.alerts = notify ? "off" : "on";
                        bell(!notify);
                      }}
                    />{" "}
                    Show anomaly count in header
                  </label>
                  <button onClick={() => go(2)}>
                    Adjust sampling by device
                  </button>
                </section>
                <Rules s={s} />
              </>,
            ][page]}
        </article>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
