<img src="assets/logo.svg" width="52" alt="SimuLab pulse logo">

# SimuLab

**Run a heat diffusion experiment, inject a virtual equipment failure, and trace the resulting alert back to its measurement.** SimuLab combines a C++ thermal solver and a synthetic instrument bench in one local workspace.

[![Checks](https://github.com/tbhatt8/SimuLab/actions/workflows/checks.yml/badge.svg)](https://github.com/tbhatt8/SimuLab/actions/workflows/checks.yml)
![Python](https://img.shields.io/badge/Python-3.12-3572A5)
![C++](https://img.shields.io/badge/C%2B%2B-17-5e56b0)
![.NET](https://img.shields.io/badge/.NET-10-633cc1)
[![License](https://img.shields.io/badge/license-MIT-219d91)](LICENSE)

[Demo recording](assets/demo.webm) · [Engineering guide](docs/ENGINEERING.md) · [Measurements](docs/VERIFICATION.md)

![SimuLab temperature, voltage, current and pressure monitoring with synthetic measurements](assets/overview.png)

All devices and readings are simulated. No real hardware, cloud service or paid AI key is needed. This is a local, single-user educational system. The initial implementation, tests and documentation were generated with Codex from the repository owner's project brief.

## Try it

With Docker and the Compose plugin installed, run

```sh
git clone https://github.com/tbhatt8/SimuLab.git
cd SimuLab
docker compose up --build
```

Open [the lab](http://localhost:8000) and [interactive API docs](http://localhost:8000/docs). Initial startup downloads packages, compiles the solver and migrates PostgreSQL. Check readiness with `docker compose ps`. Stop with `docker compose down`. The database volume persists. Compose binds the app to loopback. Keep it private. There is no authentication. See [verification status](docs/VERIFICATION.md) for which paths have been executed.

### A two-minute walkthrough

1. **Overview** shows eight virtual instrument types with live synthetic data. Switch to voltage, then select two instruments under Live monitoring to compare relative changes.
2. **Simulation studio** starts with a 65 × 65 aluminum plate and two heat sources. Choose Start run, pause and resume, then switch to 3D. Replay or download a frame. Change conductivity, rename the run, repeat and compare the saved fields.
3. **Devices** lets you select Cooling 01 and apply the cooling fault. Watch Temperature 01 rise. Open Diagnostics and inspect the votes and standardized trend. Restore normal operation using the same form. The virtual bench and plate simulation are separate experiments.
4. **Historical analytics** opens a stored run, shows channel summaries and exports samples. Use System logs to trace state changes. Settings controls theme, alert count and detector policy.

| Thermal studio | WebGL surface |
|---|---|
| ![Two heat sources](assets/studio.png) | ![Temperature surface](assets/surface.png) |

<details><summary>Inspect a communication failure</summary>

![Alert investigation](assets/diagnostics.png)

</details>

## How it works

```mermaid
flowchart LR
 UI[React and Plotly] <-->|REST and WebSocket| API[FastAPI]
 Native[Avalonia MVVM] <-->|REST| API
 Host[MCP host] --> Tools[Seven read-only tools] --> API
 API --> Jobs[Lab service]
 Jobs -->|pybind11| Plate[C++17 finite differences]
 Jobs --> Devices[Async virtual devices]
 Devices --> ML[Window statistics and Isolation Forest]
 ML --> Store[SQLAlchemy]
 Jobs --> Store
 Store --> DB[(PostgreSQL)]
```

| Location | Responsibility |
|---|---|
| simulation-engine/ | CMake, C++17, pybind11 and GoogleTest. Explicit and backward Euler with insulated or fixed edges |
| backend/ | Python, FastAPI, Pydantic, REST, WebSockets, device lifecycle, background jobs and SQLAlchemy Core |
| database/ | PostgreSQL, Alembic, SQLite fallback, retention, indexed time series, sample SQL and deterministic seed |
| ml/ | NumPy, SciPy, pandas and scikit-learn. Independent training and evaluation, rolling evidence and alert policies |
| frontend/ | React, TypeScript, JavaScript build tooling, HTML, responsive CSS, Vite and Plotly with WebGL |
| desktop/ | C#, .NET 10, Avalonia XAML, MVVM Toolkit, HttpClient and custom native rendering |
| mcp-server/ | Python MCP SDK with constrained GET operations over a local stdio adapter |
| examples/, tests/, benchmarks/, scripts/ | Scenarios, integration tests, timing harness and demo capture |
| .github/workflows/ | Build, lint, test and Compose checks on pushes and pull requests |

The [engineering notes](docs/ENGINEERING.md) derive the stencil, explain stability limits, map the database, document every endpoint and tool, and record architectural decisions.

## Local setup without Docker

Use Python 3.12 with development headers, CMake 3.20+, a C++17 compiler, Ninja and Node.js 24 with npm. On Windows use the x64 Native Tools prompt for VS 2022 with Desktop development with C++ installed. Use a fresh clone and run all commands from its root. Create a virtual environment using `python -m venv .venv` and activate it with `source .venv/bin/activate` on Unix or `.venv\Scripts\activate.bat` in Windows cmd.

```sh
python -m pip install -r requirements-dev.txt ninja
cmake -S simulation-engine -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TRY_COMPILE_CONFIGURATION=Release
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
cmake --install build --prefix .
npm --prefix frontend ci
npm --prefix frontend run build
python -m alembic upgrade head
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Default storage is a local lab.db. For PostgreSQL, export DATABASE_URL using the form `postgresql+psycopg://USER:PASSWORD@HOST:5432/DB` before migration and startup. Use a dedicated database. Never commit the value. Non-container processes read exported environment variables. See [.env.example](.env.example). To populate history, run `python -m database.seed` **after migrating and before starting** a disposable instance. For hot reload run `npm --prefix frontend run dev` in a second terminal and open [Vite](http://localhost:5173). Use one API worker.

**Desktop.** Install the .NET 10 SDK on Windows, macOS or a Linux graphical desktop with X11 and font libraries. With the API running, execute `dotnet run --project desktop/SimuLab`. Change the base address if needed. Select an instrument, adjust the visible sample count, start a run, refresh history and load a frame. Export writes JSON to Documents. Build and test were exercised on Windows. Other native platforms need verification.

**MCP.** Install the development requirements. Configure a local MCP host to run `python mcp-server/server.py` with absolute paths. LAB_URL defaults to http://127.0.0.1:8000. The [tool reference](docs/ENGINEERING.md#mcp) describes inputs and structured responses.

## Repeatable scenarios

With the Python requirements installed and the API running, use `python examples/scenarios.py NAME`. The script temporarily replaces one device configuration and restores it on normal exit or interruption. Use an isolated lab.

| NAME | Expected observation |
|---|---|
| normal | Seeded noise near nominal, occasional statistical flags possible |
| cooling | Reduced flow and rising virtual temperature, then gradual recovery |
| drift | Growing deviation from nominal |
| timeout | Two failed reads, increasing retry intervals and automatic reconnection |
| failure or missing | Persistent or intermittent nulls with critical evidence |
| surge or overheat | Alternating voltage excursions or elevated temperature |
| materials | Separate aluminum and steel runs. Compare final peaks in the archive |

Run `python -m ml.evaluate` for a separate deterministic model comparison. Training uses 600 nominal windows. Evaluation uses six new 100-point traces including abrupt faults, drift and dropped measurements. F1 was **0.895 for Z-score**, 0.846 for consensus, 0.722 for Isolation Forest and 0.490 for IQR. These values include shared missing-reading handling and apply only to this synthetic experiment.

## Local measurements

| Suite | Passed |
|---|---:|
| GoogleTest | 4 |
| pytest | 17 |
| Vitest | 5 |
| xUnit | 4 |

The browser workflow and live MCP checks also passed locally. For 100 explicit steps on a 65 × 65 plate, median time was **1.215 ms through C++/pybind11** and **2.249 ms through NumPy**. The median local state request took 1.543 ms. See [test commands, coverage, full results and limitations](docs/VERIFICATION.md). Run `python -m benchmarks.run` with a running API and matching database.

## Troubleshooting and roadmap

- **Missing thermal module** — use the same activated interpreter for pip, CMake and Uvicorn. Reconfigure in a fresh build directory and install to the repository root.
- **Missing tables** — check DATABASE_URL and run the Alembic upgrade from the root. For Compose, inspect `docker compose logs app db`.
- **Rejected run** — reduce the time step. With the default material at 129 nodes use 0.001 s. The implicit solver also caps total cell steps.
- **No charts** — rebuild frontend assets, check readiness and use the exact configured origin. A WebGL-capable browser is required for surfaces.
- **Current limits** — one active job, snapshot streaming, synthetic adapters, a simplified square plate, no user accounts, no external LLM, no hosted backend. The forest uses several features from one sensor at a time. The desktop has fewer controls than the web client.
- **Next** — add device-synchronized models, physical power sources, cursor pagination, compressed snapshots and native UI automation.

## License

[MIT](LICENSE) for original code. Dependencies retain their own licenses. See [dependency notes](docs/DEPENDENCIES.md) and [contributing](CONTRIBUTING.md).
