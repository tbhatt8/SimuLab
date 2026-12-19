# Engineering guide

## Processes and trust boundary

```mermaid
flowchart LR
  Browser[React and Plotly] <-->|REST and WebSocket| API[FastAPI]
  Desktop[Avalonia view] <--> VM[ConsoleViewModel]
  VM <--> Client[Typed HttpClient]
  Client <-->|JSON| API
  Agent[MCP host] <-->|stdio| MCP[Read-only tool server]
  MCP -->|GET| API
  API --> Lab[Lab service]
  Lab --> Store[SQLAlchemy Store]
  Store --> DB[(PostgreSQL or SQLite)]
  Lab --> Adapters[Virtual instruments]
  Lab --> Native[thermal extension]
  Lab --> Detector[Per-instrument features]
```

The API owns the live process. Each client reads the same session. No accounts or tenant isolation are implemented. Bind to loopback and run one worker. CORS and origin checks limit browser access only. Any local process can still call the API. Use a disposable machine for untrusted users. An internet-facing deployment needs authentication, authorization, rate limits, TLS and explicit session isolation.

## Numerical method and native boundary

```mermaid
sequenceDiagram
 participant User
 participant API
 participant Job as Lab.solve
 participant C as pybind11 and Plate
 participant DB
 User->>API: POST runs
 API->>API: Validate grid, diffusion number and workload
 API->>Job: Create task and assign run id
 API-->>User: 202 and configuration
 Job->>C: Construct grid and apply walls
 loop At most 60 chunks after initial frame
   Job->>C: Worker thread advances with GIL released
   C-->>Job: Row-major doubles
   Job->>DB: Store frame and update run in one transaction
   User->>API: Fetch frame for a saved step
 end
```

A homogeneous 0.1 m square has n points per side spaced h = 0.1/(n−1) metres. Let α = k/(ρc) in m²/s, using conductivity in W/(m·K), density in kg/m³, specific heat in J/(kg·K). For ∂T/∂t = α∇²T + S, centered differences approximate each second derivative. The two-dimensional forward Euler update is

```text
r = α Δt / h²
new[i,j] = (1−4r) old[i,j] + r (north + south + east + west) + S[i,j] Δt
```

With nonnegative r ≤ 1/4 the diffusion weights form a convex combination. Larger ratios can amplify short wavelengths. At the default 65 nodes and 4 ms step, r ≈ 0.1382. Doubling the intervals quadruples r, so use 1 ms for 129 nodes. Initial and fixed-wall temperatures are independent. The fixed wall overrides sources placed on that wall. A ramp in °C/s is evaluated at each chunk's ending time and held throughout that chunk. Insulation mirrors the current cell into each missing neighbor, giving zero flux across the outer faces. This preserves the unweighted grid sum apart from sources and iterative tolerance.

Backward Euler places the Laplacian at the new time. The inner Jacobi iteration uses the previous iterate's neighbor sum, adds r times that sum to the known source-adjusted old value, then divides by 1+4r. A maximum change below 1e−11 ends iteration. Nonconvergence throws after 301 attempts. A service cap of r ≤ 2 limits iteration cost. It is a workload decision. Implicit jobs also have a five-million cell-step cap.

Point inputs use normalized coordinates rounded to a grid index and rates in °C/s. Co-located rates add. A rate per cell does not preserve physical power across grid refinements. The model omits thickness, fluid flow, radiation and phase transitions. Negative rates and large ramps can reach nonphysical temperatures. Treat this as a numerical experiment. The analytical test uses a unit square, homogeneous walls and sin(πx)sin(πy) exp(−2π²t), with α=1 and t=1/64. Halving h and quartering Δt should reduce center error approximately fourfold. The test requires a ratio above 3.8 and fine error below .001.

Plate owns contiguous vectors for the field, next iterate and source-adjusted base. Separate buffers prevent update-order bias. STL containers manage lifetime. The binding copies lists across the language boundary. Each job owns a single plate, and only that job mutates it. No caller should share an instance during advance because its GIL is released.

## Acquisition, transformation and diagnostics

```mermaid
flowchart TD
  Clock[Monotonic scheduler] --> Due[Due and connected instruments]
  Due --> Gather[Concurrent reads with 180 ms deadline]
  Gather --> Check{Finite reading?}
  Check -->|no| Missing[Null and critical evidence]
  Check -->|yes| Z[Standardize by instrument center and sigma]
  Z --> Features[Last value, rolling mean, deviation and slope]
  Features --> Forest[Scaled Isolation Forest]
  Z --> Rules[Z threshold and past IQR fences]
  Forest --> Decision[Selected rule or two votes]
  Rules --> Decision
  Decision --> Batch[Samples and alerts transaction]
  Missing --> Batch
  Batch --> Cache[Latest samples]
  Cache --> WS[WebSocket snapshots every 250 ms]
  Cache --> Poll[Desktop polls every second]
```

The Adapter protocol documents the asynchronous read signature. Instrument also supplies lifecycle state and scheduling. A future physical adapter would implement read, provide metadata and be wrapped by the polling policy. Change Lab.install to use a factory and add a new registration kind and unit specification. Verify clock, unit conversion, calibration, isolation and safe shutdown before considering any physical connection. There are no hardware drivers in this version.

A connection flag disables scheduling. Each configuration replaces the instance and resets seeded noise, retry count and detector window. A timeout or link failure increases the retry exponent up to four, capped at ten seconds. A periodic timeout stalls two of each ten attempts. A persistent failure continues retrying until reconfiguration. Missing measurements retain their timestamp as null with no imputation. Unexpected acquisition exceptions set readiness to 503 and retry. Cooling failure on a Cooling instrument reduces its reading and adds thermal load to the virtual temperature channels. This coupling is synthetic and independent of the C++ experiment. The camera reports an 8 × 8 synthetic intensity thumbnail with scalar mean. Generator, heater and cooler channels report nominal output telemetry. They are simplified instruments without a waveform generator or closed-loop controller.

Z uses the configured nominal center and noise scale. IQR uses earlier values only, a minimum spread of 0.5 standardized units and a threshold multiplier of half the displayed setting. Before eight readings, it uses nominal Gaussian quartiles. Forest features include the current standardized value, mean, population standard deviation and least-squares slope over up to 20 valid samples. This is multivariate feature analysis per instrument. No cross-device model is fitted. Negative decision margin is evidence of an outlier. Missing samples bypass voting. A hit above six absolute standard deviations is critical. The health heuristic subtracts nine points per rounded magnitude contribution on hits, floors at zero and scores missing as zero. The overview averages latest scored instruments. It is a display heuristic with no probability interpretation.

Model version nominal-v1 identifies code and seed. The model is retrained deterministically at startup. The database retains the current policy and version, individual votes and severity. Older threshold settings are not snapshotted. No model pickle, external LLM or paid credential is required.

## Persistence

```mermaid
erDiagram
 DEVICES ||--o{ SAMPLES : emits
 DEVICES o|--o{ EVENTS : changes
 MODELS ||--o{ SAMPLES : scores
 SAMPLES ||--o| ALERTS : triggers
 RUNS ||--o{ FRAMES : saves
```

Device name and model version are unique natural references alongside integer keys. Each sample contains scalar value, Unix seconds, model version and JSON evidence. The (device, ts) index supports time ranges, and global timestamp indexes support cleanup. The current history query orders by id, so inspect plans before assuming the timestamp index eliminates sorting. A unique (run, step) constraint prevents double writes. Alert acknowledgement is separate from detection. Hourly cleanup deletes samples and events older than seven days and cascades linked alerts. Simulation frames currently persist indefinitely. Monitor disk usage. See [the SQL example](../database/analysis.sql) for one-minute aggregation.

Migration 001 uses a frozen metadata snapshot. For future versions keep this snapshot stable and add a new revision, then update runtime imports. The service does not run migrations itself. The Compose entrypoint does so before startup. Each frame transaction also updates the indexed run state. After a process restart previous running or paused runs become interrupted. Replay survives, in-memory iteration state does not.

## API and integration reference

With the server running, visit [Swagger](http://localhost:8000/docs) or [OpenAPI JSON](http://localhost:8000/openapi.json). All paths below are relative to /api/v1.

| Method and resource | Behavior |
|---|---|
| GET health, ready | Process and DB/acquisition readiness |
| GET state, WS live | Device inventory, latest samples, policy, current job, acquisition error |
| POST devices | Unique name and kind. Up to 24 instruments |
| PUT devices/{name} | Replace full configuration. Omitted fields take defaults |
| POST runs | Validated Experiment, returns accepted job with id |
| POST runs/{id}/{pause,resume,stop} | Legal transitions only. A stop takes effect at a solver boundary |
| GET runs | Newest first, limit up to 200 and offset |
| GET runs/{id}, runs/{id}/frame | Metadata with saved steps, or flat grid. Optional step, defaults to latest |
| GET samples | Device, since in Unix seconds, ascending, offset, limit up to 10,000 and format json or csv |
| GET summary | Total, valid count, average and maximum per device |
| GET alerts, PUT alerts/{id} | Recent detections with optional open_only, acknowledge a detection |
| PUT settings | Set method and statistical threshold |
| GET events | Up to 200 messages, search and level filters |

Example with a Python HTTP client:

```python
import httpx
with httpx.Client(base_url="http://localhost:8000/api/v1/") as lab:
    r = lab.post("runs", json={"name": "Insulated", "boundary": "insulated",
        "sources": [{"x": 0.3, "y": 0.7, "rate": 180}]})
    r.raise_for_status()
    print(lab.get(f"runs/{r.json()['id']}").json())
```

Validation errors return 422 with field detail. Unknown resources return 404. Busy jobs, duplicate names and invalid transitions return 409. Refresh state before retrying. The service limits declared write body length and checks browser origin. No global rate limiter is present.

React uses a bounded 3,500-row live buffer, initially loading 1,500 historical samples. Snapshots can skip fast samples. Retrieve history for complete analysis. Live chart windows are bounded by available rows. Multi-series comparisons are relative to each channel's first nonzero value. Pearson correlations use one available reading per integer second on the selected page and drop missing pairs. Constant signals have undefined correlation. Page-based offsets shift during writes. Export JSON to freeze a filtered page. CSV exports the full page. Plotly provides WebGL surfaces and interactive axes, so a second renderer was unnecessary.

The desktop client injects HttpClient into Api and Api into ConsoleViewModel. A DispatcherTimer executes an asynchronous refresh every second. A timestamp guards against duplicate points. Trace renders the most recent selected values or a color-normalized frame. The slider changes the number of visible readings. Refresh history, select a run and load its latest frame. Data export creates a uniquely named JSON file in Documents. API failures appear in status. The next successful poll may clear them.

### MCP
Run `python mcp-server/server.py` from an environment with requirements-dev installed. A host should launch the absolute path to that interpreter with the absolute server script as its argument and LAB_URL set to the API origin. Transport is stdio. Tool schemas are discoverable with list_tools. The wrapper accepts no arbitrary route, SQL or write method.

| Tool | Inputs | Structured output |
|---|---|---|
| connected_devices | none | enabled device descriptors and states |
| device_health | name, 1–40 characters | state and latest sample or null |
| recent_samples | name, limit default 20 | samples newest first |
| simulation_results | limit default 10 | run metadata |
| compare_runs | positive left and right ids | both records and left minus right peak |
| anomaly_summary | limit default 50 | counts by device and severity, latest three |
| system_diagnostics | none | readiness and aggregate quality |

Limits are 1–200. Missing runs, network errors and unknown health targets become tool errors. A difference between runs does not establish causality. Compare material, time, input and grid settings before attributing a change.

## Decisions and next steps

1. **One lab process.** This gives jobs and virtual instruments one owner. Some short DB operations and feature inference are synchronous. Separate acquisition and persistence with bounded queues before increasing device count. Move run ownership to a job table with leases before adding workers.
2. **Fixed stencil over a generic linear algebra package.** The nearest-neighbor operator fits a short loop without Eigen or a sparse matrix. Profile conversion cost before adding zero-copy buffers. For large implicit jobs compare a sparse preconditioned solver.
3. **PostgreSQL with SQLite fallback.** The same SQLAlchemy Core schema supports both. PostgreSQL is the Compose target. SQLite keeps local experiments simple. For longer retention consider time partitioning, compressed arrays and cursor pagination.
4. **Shared API, two renderers.** Native controls and a lightweight custom trace avoid a bundled browser. React offers richer charts for exploration. Type generation from OpenAPI would reduce drift between DTOs.
5. **Read-only AI interface.** An MCP host can retrieve measured evidence without gaining mutation tools. The application never sends samples to a model provider on its own. Review an external host's data handling before connecting it.
