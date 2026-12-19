# Dependency inventory

The Python runtime pins direct dependencies in requirements.txt. Development and MCP dependencies are in requirements-dev.txt. The frontend lockfile records direct and transitive packages. Desktop project files pin NuGet dependencies. CMake fetches GoogleTest 1.15.2 for test builds. Docker uses Node 24, Python 3.12 and PostgreSQL 17 images.

| Group | Main packages and purpose |
|---|---|
| Numerical | pybind11 binds native code, NumPy supplies arrays, SciPy fits slopes, pandas groups evaluation results, scikit-learn fits and scores the forest |
| API | FastAPI, Pydantic, Uvicorn and websockets serve the API. SQLAlchemy, Alembic and psycopg manage persistence. HTTPX connects tools and test clients |
| UI | React, Plotly.js, Lucide and Inter Variable provide rendering, icons and type. Vite, TypeScript, ESLint and Prettier support builds and checks |
| Desktop | Avalonia Desktop and Fluent themes render the native console. CommunityToolkit.Mvvm generates observable properties and commands |
| Verification | pytest, pytest-cov, GoogleTest, xUnit, Vitest, Testing Library, Playwright, Ruff and the MCP Python SDK |

See each package's distributed license and notices before redistributing compiled artifacts. For an inventory run pip list, npm --prefix frontend ls --all and dotnet list desktop/SimuLab package --include-transitive. Frontend font and icon packages have their own attribution terms. Generated assets, native binaries, model files and dependency directories are excluded from source control except for the application's screenshots, recording and logo.
