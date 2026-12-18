import { useRef, useEffect } from "react";
import { series, colors, type Sample } from "./api";
type Plotly = {
  react: (
    node: HTMLElement,
    data: unknown[],
    layout: object,
    options: object,
  ) => Promise<void>;
  purge: (node: HTMLElement) => void;
  Plots: { resize: (node: HTMLElement) => void };
};
let loading: Promise<Plotly> | undefined;
function load() {
  return (loading ??= new Promise<Plotly>((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "/plotly.min.js";
    s.onload = () => resolve((window as Window & { Plotly?: Plotly }).Plotly!);
    s.onerror = reject;
    document.head.append(s);
  }));
}
export function Plot({
  data,
  height = 300,
  layout = {},
}: {
  data: unknown[];
  height?: number;
  layout?: object;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current!;
    let alive = true;
    const observer = new ResizeObserver(() => {
      if (el.clientWidth)
        load().then((p) => {
          if (alive && el.children.length) p.Plots.resize(el);
        });
    });
    observer.observe(el);
    return () => {
      alive = false;
      observer.disconnect();
      loading?.then((p) => p.purge(el));
    };
  }, []);
  useEffect(() => {
    let active = true;
    const el = ref.current!;
    const axis = {
      gridcolor: "rgba(128,150,184,.15)",
      zeroline: false,
      automargin: true,
    };
    load()
      .then((p) => {
        if (active)
          return p.react(
            el,
            data,
            {
              height,
              autosize: true,
              margin: { l: 44, r: 18, t: 16, b: 36 },
              paper_bgcolor: "transparent",
              plot_bgcolor: "transparent",
              font: {
                family: "Inter Variable",
                size: 11,
                color: getComputedStyle(el).color,
              },
              xaxis: axis,
              yaxis: axis,
              showlegend: false,
              hovermode: "x unified",
              uirevision: "keep",
              ...layout,
            },
            { displaylogo: false, displayModeBar: "hover", responsive: true },
          );
      })
      .catch(() => {
        if (active) el.innerText = "Chart unavailable";
      });
    return () => {
      active = false;
    };
  }, [data, height, layout]);
  return <div className="plot" style={{ height }} ref={ref} />;
}
export function Lines({
  rows,
  names,
  normalize = false,
  health = false,
}: {
  rows: Sample[];
  names: string[];
  normalize?: boolean;
  health?: boolean;
}) {
  if (!rows.length) return <p>Waiting for measurements…</p>;
  return (
    <Plot
      data={names.map((name, i) => {
        const a = series(rows, name);
        const first = a.find((s) => s.value)?.value || 1;
        return {
          x: a.map((s) => new Date(s.ts * 1000)),
          y: a.map((s) =>
            health
              ? s.result.health
              : s.value === null
                ? null
                : normalize
                  ? (100 * (s.value - first)) / first
                  : s.value,
          ),
          name,
          type: "scatter",
          mode: "lines",
          line: {
            color: colors[i % 8],
            width: 2,
            shape: "spline",
            smoothing: 0.5,
          },
          fill: undefined,
          fillcolor: "rgba(39,218,201,.08)",
        };
      })}
      layout={{
        yaxis: {
          gridcolor: "rgba(128,150,184,.16)",
          zeroline: false,
          autorange: true,
        },
        hovermode: "x unified",
      }}
    />
  );
}
export function Heat({
  grid,
  surface = false,
}: {
  grid: number[];
  surface?: boolean;
}) {
  const n = Math.sqrt(grid.length);
  return (
    <Plot
      height={410}
      data={[
        {
          type: surface ? "surface" : "heatmap",
          z: Array.from({ length: n }, (_, i) =>
            grid.slice(i * n, (i + 1) * n),
          ),
          colorscale: [
            [0, "#192243"],
            [0.06, "#30338c"],
            [0.18, "#8639b9"],
            [0.4, "#e04e78"],
            [0.7, "#ff9945"],
            [1, "#fffab9"],
          ],
          colorbar: { thickness: 10, ticksuffix: "°" },
          hovertemplate: "x %{x} · y %{y}<br>%{z:.2f} °C<extra></extra>",
        },
      ]}
      layout={{
        hovermode: "closest",
        xaxis: { constrain: "domain", title: { text: "Column" } },
        yaxis: { scaleanchor: "x", constrain: "domain" },
        scene: { aspectmode: "cube", zaxis: { title: { text: "°C" } } },
      }}
    />
  );
}
