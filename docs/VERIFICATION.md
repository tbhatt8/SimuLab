# Verification and reproducibility

## Measured locally
Windows x64, Python 3.12.15, MSVC 19.39 Release, Node 24, .NET SDK 10.0.405. PostgreSQL 19 from the embedded Windows package was used for integration. SQLite was used for isolated tests. The Compose definition targets PostgreSQL 17. The machine had no Docker CLI. See the hosted Checks run for the separate Linux and Compose result.

| Check | Observed outcome |
|---|---|
| CMake + Ninja + CTest | 4/4 GoogleTest cases, including both integrators |
| pytest | 17/17, 89% statement coverage across backend, database, ml, mcp-server |
| Vitest | 5/5, 24.42% lines on imported files (64/262), excludes main.tsx and browser flow |
| .NET | 4/4 xUnit including HTTP against a running service |
| Playwright Python | One complete workflow passed with the dev server + PostgreSQL and separately with built assets + SQLite |
| MCP SDK | All seven tools returned structured content over stdio with the live server and two saved runs |
| Static checks | Ruff, ESLint, TypeScript and Vite production build passed |

Run from the project root after local setup. Set LAB_URL for the desktop test to actually contact the API. Without this variable its live check returns early. The browser script changes Temperature 01, leaves it in normal mode and creates a run. Use a disposable instance. To test MCP comparison, create at least two runs.

```sh
ctest --test-dir build -C Release --output-on-failure
ruff check backend ml database tests mcp-server benchmarks examples scripts
ruff format --check backend ml database tests mcp-server benchmarks examples scripts
python -m pytest --cov=backend --cov=database --cov=ml --cov=mcp-server
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
dotnet test desktop/Tests
python -m playwright install chromium
python tests/browser.py --capture
python tests/mcp_smoke.py
python -m playwright install ffmpeg
python scripts/record.py
```

Chrome can be used by setting CHROME_CHANNEL=chrome. Browser checks cover connection, start, pause, resume, completion, switching surfaces, frame download, failure, alert evidence, recovery, run history and 390 px viewport width. They do not exercise every chart gesture. The compiled Avalonia window has no automated pixel-level or native click test.

## Benchmark protocol
Use a running lab and point DATABASE_URL at the same migrated database. Run `python -m benchmarks.run`. Results are medians after one warmup, measured on a single machine. The native path includes two Python list conversions. The reference uses NumPy slices, the same 100 steps with a central 100-degree impulse, r = 0.2 and zero walls. Each pair is numerically compared before timing. No network transfer or frame persistence is included in those solver timings.

| Grid | C++ through pybind11, ms | NumPy, ms |
|---|---:|---:|
| 33 × 33 | 0.3045 | 1.3260 |
| 65 × 65 | 1.2147 | 2.2487 |
| 129 × 129 | 4.8630 | 5.3345 |

Ten trials per grid. The gap narrows at larger sizes. Array conversion is a candidate for profiling. These timings were collected with the optimized MSVC extension before rebuilding through CMake. Live playback deliberately sleeps 120 ms between chunks.

| Local observation | Value | Interpretation |
|---|---:|---|
| GET /state | 1.543 ms | 30 loopback requests with a reused client |
| Latest 100 temperature samples | 1.6285 ms | 30 SQLAlchemy calls, database held 2,442 samples |
| Diagnostic evaluation | 3.2099 ms | 100 serial evaluations including feature calculation |
| Inverse evaluation time | 312 samples/s | Approximate single-thread inference capacity, excludes I/O |
| WebSocket interval | 250.89 ms | Mean across 20 snapshot gaps with one consumer |

The WebSocket figure measures cadence. Measuring end-to-end latency would require separate acquisition and receipt timestamps. The inverse median does not establish sustained pipeline throughput. Timing depends on load, compiler, CPU and library versions.

## Statistical experiment
Run `python -m ml.evaluate`. Training draws 600 independent standard-normal windows of lengths 1–20 from seed 71. The scaler and 48-tree forest are fitted once. Evaluation uses seed 2027, six independent chronological sequences of 100 points, a sine perturbation and a 25-point labeled interval at indices 50–74. Each sequence gets fresh history. Missing values directly trigger all policies and bypass fitting and scoring. The intermittent missing scenario labels the entire fault interval, including good readings. Model results therefore include this shared rule.

| Policy | Precision | Recall | F1 | FPR | TN / FP / FN / TP |
|---|---:|---:|---:|---:|---|
| Z | .976 | .827 | .895 | .007 | 447 / 3 / 26 / 124 |
| Consensus | .890 | .807 | .846 | .033 | 435 / 15 / 29 / 121 |
| Forest | .654 | .807 | .722 | .142 | 386 / 64 / 29 / 121 |
| IQR | .632 | .400 | .490 | .078 | 415 / 35 / 90 / 60 |

All four detected at least one point in each interval. Median time to first hit was zero samples because most disturbances are abrupt. This conceals slower drift detection. The fixed nominal baseline gives Z an advantage for these large level shifts. The forest can continue to flag unusual windows after recovery. The rolling quartiles can absorb a sustained change. The six short synthetic traces do not establish accuracy on physical equipment. A stronger follow-up would vary seeds, hold out whole fault families and report event-specific detection delays with uncertainty.

The live acquisition process uses the same detector with its own device streams. The evaluation generator deliberately isolates changes in standardized units for fair comparisons. Seeding replays those traces as one temperature instrument. It appends 600 rows with recent timestamps and resets detector history between scenarios. Run it once per disposable dataset, while the API is stopped to avoid marking a running experiment interrupted.
