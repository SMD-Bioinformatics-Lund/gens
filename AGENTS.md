# Dev defined guidelines

- Keep changes to the point. Avoid excessive defensive coding. If finding things that would benefit from improvement outside the target task, raise it in the code response.

# Repository Guidelines

## Project Structure & Module Organization
- `gens/` holds the Python backend (Flask/FastAPI entrypoints in `app.py`/`wsgi.py`, blueprints, CLI, and DB logic); keep new services under `gens/{blueprints,crud,models}`.
- `frontend/` contains TypeScript/JS and SCSS; built assets land in `build/` and then into `gens/blueprints/*/static/`.
- `tests/` has pytest suites (CLI, parsing, util scripts) and fixtures under `tests/data/`.
- `docs/`, `images/`, and `utils/` store guides, static assets, and helper scripts; `volumes/` and `dump/` are runtime data mounts.

## Build, Test, and Development Commands
- Install deps: `pip install -r requirements-dev.txt && pip install -e .` and `npm install`.
- Backend lifecycle: `make build` to build Docker images, `make init` to seed demo data, `make up`/`make down` to start/stop the stack, `make logs SERVICE='gens'` to tail a service.
- Frontend: `npm run build` (gulp bundle) or `npm run watch` during iterative work; `npm run sync` copies compiled assets into the Flask blueprints.
- Tests and quality: `pytest -q` (use `--cov=gens` for coverage), `npm test`, `npm run lint`, `npm run prettier`, and `npm run typecheck` keep TS types aligned.

## Coding Style & Naming Conventions
- Python: 4-space indent, type hints encouraged; format with `black`, import order via `isort`, and lint with `pylint`/`mypy` (config in `pyproject.toml`).
- Add a concise docstring to each new Python function or method. Explain its purpose and any non-obvious inputs, return values, or side effects.
- TypeScript/JS: follow ESLint + Prettier defaults; keep modules small and prefer functional utilities in `frontend/js/util/`. Use PascalCase for components, camelCase for functions/variables, and SCSS partials under `frontend/css/`.
- Keep frontend component initialization and rendering separate. Avoid calling `this.render()` inside `initialize()`. The caller controls the first render. If a component needs to be usable while other data loads, render it before awaiting that data, as `frontend/js/gens.ts` does for the search controls.
- Naming: tests as `test_*.py`; prefer descriptive file names that mirror feature areas (e.g., `frontend/js/components/SampleTable.ts`).

## Constants

- Define shared frontend constants in `frontend/js/constants.ts` and shared Python constants in `gens/constants.py`. Use these files for fixed values with domain or UI meaning even if used only once. Reuse existing named constants in code and tests.
- Keep component-specific frontend styles under `STYLE` in `frontend/js/constants.ts`. Name values for their purpose and include units where useful, such as `expectedRegionChars` for the expected length of a coordinate string or `SEARCH_TOOLTIP_DURATION_MS` for tooltip timing.
- Use established domain modules for constants they own, such as MongoDB collection names in `gens/db/collections.py`. Keep configurable defaults in `gens/config.py` or `gens/config.toml`.

## Testing Guidelines
- Primary backend tests: pytest in `tests/`; align fixtures with `tests/data/` and prefer parametrized cases for new inputs.
- Frontend tests: Jest with jsdom; mock DOM/HTTP in `frontend/__mocks__/`.
- Add coverage when touching logic-heavy modules; aim to keep or improve existing coverage thresholds (`pyproject.toml` configures coverage paths).

## Changelog
- Edits to the testing checklist (`docs/update_checklist.md`) do not need a changelog entry.
- For all other repository changes, add or update an entry in `CHANGELOG.md` without waiting for a separate request. Use the appropriate `Added`, `Changed`, or `Fixed` section under the upcoming release.
- Use the format `- Text [#PR](https://github.com/SMD-Bioinformatics-Lund/gens/pull/PR)`. Replace `Text` with a concise summary and both instances of `PR` with the pull request number when known.

## Commit & Pull Request Guidelines
- Commits use short, present-tense summaries (recent history favors concise descriptions over Conventional Commits).
- PRs should include: problem/solution highlights, linked issues, commands run (tests/linters), and screenshots or GIFs for UI-visible changes.
- Keep diffs scoped; note any migrations, data downloads (`volumes/gens/data`), or config touches in the PR description.
