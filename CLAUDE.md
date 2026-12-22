# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

`psc-plot` is a CLI tool for visualizing simulation output from PSC (Plasma Simulation Code). It loads field and particle data files from a directory, applies a configurable pipeline of transformations, and renders 1D/2D static or animated plots (matplotlib) optionally saved as images or videos via ffmpeg.

## Running

Install in editable mode (one-time):

```sh
pip install -e .
```

Then invoke as:

```sh
psc-plot <prepath> [variable] [options]
```

Or directly via `py src/main.py <prepath> [variable] [options]` (backward-compatible).

Where `<prepath>` is a **path relative to `PSC_PLOT_DATA_DIR`, ending in the file prefix** — e.g. `pfd` (data root itself) or `run5/pfd` (subdirectory). The prefix part selects the data source: field prefixes (`pfd`, `pfd_moments`, `gauss`, `continuity`) or particle prefixes (`prt` for HDF5, `prt.<species>` for ADIOS2). `Prepath` is just a `str` alias (`src/lib/file_util.py`); `split_prepath()` splits it into `(subdir, prefix)`. Examples live in `plots/check.sh` and `plots/check2.sh` and serve as the de-facto smoke tests / usage reference.

Common flags:
- `-q`, `--quiet`: don't show interactively.
- `-s`, `--save`: save the figure to a give path. Each argument is either a path fragment `[dir/][stem][.ext]` (greedily parsed right-to-left) or one of `dir=`/`name=`/`format=`. With no args, saves to cwd, a stem derived from `name_fragments`, and the default format.
- `-w`, `--with`: switch the active dataset and/or variable mid-pipeline. Positional `psc-plot` args are mapped to `-w` under the hood.
- `-b`, `--bin`: bin lists against given quantities (or downsample fields).
- `-c`, `--compute`: force computation of data that may be lazily loaded. Highly recommended for performance before multi-frame plots.
- `-v`, `--versus`: create a plot from the active data against given axes.
- `--figsize W,H`: the figure's size in inches; either side (or the whole) may be `auto`, the default, computed from the plots.
- `--dpi`: dots per inch, shown and saved. Auto sizes depend on it, since images get at least 2 dots per cell.
- `-h`, `--help`: print a list of all flags and their descriptions, then exit.

Configuration (see `src/lib/config.py`) comes from a YAML **config file** whose keys are the `PSC_PLOT_*` env-var names; a set env var overrides its key. The file is `$PSC_PLOT_CONFIG_PATH` (env-only) if set, else the shipped `src/lib/default_config.yml`, which holds the real defaults (its comments document each key). A user file **replaces** the shipped one, and every key must be defined by the file or the env (missing/unknown keys are `ConfigError`s), so copy the shipped file as a starting point. `$VAR`/`${VAR}` expand in file values (`$$` is a literal `$`; an unset var is an error; keys the env overrides aren't expanded), so a job script's config can say `PSC_PLOT_DASK_NUM_WORKERS: $NSLOTS`. Relative paths resolve against the cwd.

- `PSC_PLOT_DATA_DIR` — the data **root** directory (`config.data_root`; prepaths resolve against it). `set_data_dir.sh <dir>` is a convenience script that exports it
- `PSC_PLOT_FFMPEG_BIN` — a name looked up on `PATH`, a path, or `null` (env: empty) for none; needed for saving animations. Not found → warning and none
- `PSC_PLOT_DASK_SCHEDULER` — `threads`, `processes`, `synchronous`, or `distributed` (a `dask.distributed.LocalCluster` with `n_workers=dask_num_workers, threads_per_worker=1, processes=True`; needs the `hpc` extra, `pip install -e ".[hpc]"`, else a `UsageError`)
- `PSC_PLOT_DASK_NUM_WORKERS` — positive int
- `PSC_PLOT_DASK_CHUNK_SIZE` — rows per dask partition for particle loads; reduce to bound peak memory on large files
- `PSC_PLOT_REGISTRIES_USE_DEFAULTS` — `true`/`false` (or `1`/`0`): load the shipped `src/lib/default_registries/*.yml`
- `PSC_PLOT_REGISTRIES` — registry YAML files or globs (`config.registry_patterns`, resolved by `config.registry_files`), loaded after the defaults; a YAML list in the file, `:`-separated in the env. A `(prefix, key)` defined in two files is an error, so to change a shipped entry, disable the defaults and copy the shipped files

The config file and environment are read **once, explicitly**, via `PscPlotConfig.from_env()` in `cli.main()`; the resulting `PscPlotConfig` is held by the `PlotPipeline`, which seeds the `DataWorld` with it (`DataWorld.config`). There is no module-level `CONFIG` singleton, so nothing depends on import order. `PscPlotConfig` has no field defaults; tests use `PscPlotConfig.create_minimal(data_root=...)` (see `CONFIG_2D` in `tests/conftest.py`), which is never used as a fallback.

Inspect data files directly with `bpls <file.bp>` (ADIOS2) and `h5ls <file.h5>` (HDF5); pass `-l` to `bpls` or `-r` to `h5ls` for more detail.

Package management is via `pyproject.toml` (setuptools backend).

## Testing

Install test dependencies:

```sh
pip install -e ".[test]"
```

Run the figure consistency tests:

```sh
pytest --mpl
```

The figure tests live in `tests/test_plots.py` and use `pytest-mpl` for image comparison against baseline PNGs in `tests/baseline/`. Each test runs the full CLI pipeline (parsing → loading → adaptors → plotting) against small test datasets in `tests/data/` (test-2d: x=1,y=16,z=8; test-3d: x=4,y=4,z=4).

Other suites (plain `pytest`, no `--mpl` needed): `test_save.py` (everything about saving, in three sections: the `--save` argument grammar via `parse_save`, the `name_fragments`-derived filename, and end-to-end pipeline saves), `test_parse_util.py`/`test_parse_errors.py` (parsing helpers and argparse error rendering), `test_idx_efficient.py` (asserts `Idx` prunes dask partitions instead of filtering), `test_particle_bp_vs_h5.py` + `test_h5_species_discovery.py` (loader parity/species discovery), `test_log_loader.py` (the `log` loader's parsing of `log.txt`'s step lines), `test_memory.py`, `test_dask_graph.py`, `test_synthetic_particles.py` (with the `synthetic_particles.py` generator), `test_registry.py` (YAML loading/validation, lookup fallback, `config.registry`), `test_config.py` (config file loading, env overlay, expansion, `from_mapping` validation), `test_parse_steps.py`, `test_diff.py` (`--diff`/`--partial`, and their units), `test_expression.py` (the shared expression grammar and evaluators), `test_latex.py` (`float_to_latex_str`), `test_plot_info.py` (`PlotInfo`'s coord-value labels), `test_log_exp.py` (`--log`/`--exp`), `test_empty_display.py` (an empty display surviving every display modifier but `--display`), `test_fit.py` (`--fit` on fields, lists, parsing, and the curve sharing the data's axis), `test_derive.py` (`--derive`'s expression grammar, e.g. imaginary literals, and its units), `test_reduce.py` (`--reduce`'s label and units, which `-v`'s implicit mean shares), `test_concat.py` (`--concat`), `test_pos.py` (`--pos` masking fields by a variable), `test_interpolate.py` (`--interpolate` lerping a field onto list rows, and the column projection and per-step culling that pass through it), `test_fourier.py` (`--fourier`'s syntax, options, round trips, and units), `test_unit.py` (`lib.unit`'s `Unit`: parsing, algebra, rendering), `test_math_op.py` (`--pow` and the other math ops' units), `test_scale.py` (`lib.scale`: symlog's C¹ transition, its automatic threshold and `Scale.resolve`, symlog bin edges), `test_cell_edges.py` (image cell edges rebuilt from coords and the dim's scale, and unevenly spaced images drawn as meshes), `test_contour.py` (`--contour` lines at cells' middles along the axis), `test_var_info.py` (`VarInfo`, notably its Fourier units and origin), `test_derived_variables.py` (every default derived variable derives, plus `ensure_derived`'s isolation and error behavior), and `test_sampler.py`/`test_profiler.py`/`test_environment.py`/`test_report.py`/`test_profile.py` (the `lib.profiling` package, and `--profile` end to end), `test_worker_count.py`/`test_suggest_candidates.py`/`test_suggest_trial.py`/`test_suggestion.py`/`test_suggest_config.py` (`--suggest-config`; the trial and end-to-end ones spawn processes, so take seconds each), `test_dask_setup.py`, and the layout engine's: `test_layout.py` (plot-area sizes, `--figsize`, stacks, frame stability), `test_layout_geometry.py`, `test_auto_size.py`, `test_ticks.py` (inward ticks and their contrasting colors) with `test_contrasting_color.py`, `test_tick_labels.py` (drawn plots' tick labels staying inside their axes and apart), `test_tick_format.py`, `test_tick_candidates.py`, `test_tick_plan.py` (the pure planner's stages), `test_tick_label_artists.py` (installing a plan), `test_tick_planner_e2e.py`, `test_grid_hook.py` (`--grid` following the planner's ticks), `test_style.py` (text sizes), `test_twin_axes.py`, `test_labeler_frames.py` (label placement decided from every frame), `test_share_y.py`, `test_colorbar_assignment.py` (the pure colorbar plan), `test_shared_colorbars.py`, and `test_corner_labels.py` (corner labels and the corner they're put in). Tests needing a throwaway registry build one with `write_registry` from `tests/conftest.py`.

To regenerate baselines after intentional visual changes:

```sh
pytest --mpl-generate-path=tests/baseline
```

The test helper `make_plot()` in `tests/conftest.py` parses CLI args, runs the pipeline, and returns the initialized matplotlib Figure. Tests can switch data directories via `data_dir="test-3d"`.

New `@pytest.mark.mpl_image_compare` tests must pass `style="default"` — without it, fonts and interpolation render incorrectly. The `MPL_KWARGS` dict in `tests/test_plots.py` already bundles this.

Running `plots/check*.sh` against a real data directory remains useful for manual validation of more complex scenarios.

## Formatting

Code is formatted with [Ruff](https://docs.astral.sh/ruff/) and import-sorted via Ruff's isort rule. CI enforces both via `.github/workflows/format.yml`.

Install dev tooling:

```sh
pip install -e ".[dev]"
```

Run locally:

```sh
ruff format .
ruff check --fix .
```

Conventions:

- `line-length` is set to 320 (Ruff's maximum) — effectively unlimited for this codebase. Ruff respects the "magic trailing comma": a trailing comma in a call/collection forces it to stay multi-line; without one, it collapses onto a single line if it fits. Use a trailing comma to signal "I want this exploded."
- Only the isort rule (`I`) is enabled. No other lint rules.

VS Code: install the official Ruff extension (`charliermarsh.ruff`) and add to your settings to format and organize imports on save:

```json
"[python]": {
  "editor.defaultFormatter": "charliermarsh.ruff",
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.organizeImports": "explicit"
  }
}
```

`.vscode/settings.json` is intentionally not checked in.

## Architecture

The code lives under `src/lib/` and is organized around **loaders** (sources), **adaptors** (transforms), and **plots** (renderers). A flat **`Pipeline`** runs a **`DataWorld`** value through them; argument parsing wires it all together.

**Layering:** `lib.data` must not import `lib.plotting` (the reverse is fine). Anything that needs both — building the plot, the actions, compiling `Args` into a run — lives in `src/lib/run/`, above both.

Deeper detail lives next to the code it describes, and is loaded on demand when a session touches that subtree:

- `src/lib/data/CLAUDE.md` — `PlotTarget`, the `WorldAdaptor`/`Adaptor` hierarchy, `DataWithAttrs`/`Metadata`
- `src/lib/plotting/CLAUDE.md` — `PlotInfo`, `Renderer`, `setup_fig`/`Grid`/`Panel`, the artist setters, labelers, hooks

What stays here is what spans packages: the pipeline overview below, auto-registration, `var_infos`, and the derived-variable registries. **Keep it that way** — a section whose subject lives in one subtree belongs in that subtree's file, so it gets updated by the sessions that change it.

### Data flow

1. `cli.main()` (`src/lib/cli.py`) builds `PscPlotConfig.from_env()`, calls `parse_args()` (`src/lib/parsing/parse.py`) — a flat argparse parser with positional `prepath` + optional `variable` plus all registered adaptor/hook flags, returning an `Args` namespace (`src/lib/parsing/args.py`) — and then configures dask (`configure_dask`, `src/lib/run/dask_setup.py`). `--suggest-config` branches off before that, into `lib.suggest`. Otherwise it calls `compile_run(args, config)` (`src/lib/run/compile.py`) and `.execute()`s the returned `CompiledRun`, catching `UsageError` (`src/lib/run/usage_error.py`) to print `error: …` and exit 1 — code below the CLI raises it rather than calling `sys.exit`. (The `prepath` positional is **not** choices-constrained; an unknown prefix fails later in `get_loader`.)
2. A **`Pipeline`** (`src/lib/data/pipeline.py`) is just a tuple of `WorldAdaptor`s; `run(world)` applies them in turn, one `profile_stage` per adaptor. It is data-only, and is also what a derived variable's registry `pipeline:` parses into (see **Derived variables**). A **`PlotPipeline`** (`src/lib/run/plot_pipeline.py`) adds the config and the hooks: `run_world()` runs the pipeline from an empty world, and `run_plot()` then makes the plot and attaches the hooks. Note the positional args are just an implicit **`--with`** (the first adaptor) — loading is `With`'s job, not a dedicated loader step. `get_save_file_stem()` joins the adaptors' then the hooks' name fragments, and sanitizes the result. If the adaptor list contains no `Versus`, `compile_plot_pipeline` appends a default `Versus(["y","z"], time_dim_rule="guess", color_dim=None)` (`_with_versus`) — this is what selects axes/color/time dims and appends the plot target. `compile_run` returns a `CompiledRun = PlotRun | DaskGraphRun`, each wrapping the `PlotPipeline` with its actions (`src/lib/run/actions.py`). A `PlotRun` holds the `PlotAction`s — `ShowPlot` (`--show`, default on), `SavePlot` (`--save`), `RenderPlot` (`--profile` without `--save`; replaces `ShowPlot`) — and its `execute()` builds the plot once and hands it to each, doing nothing at all when there are none (`-q` without `-s`). A `DaskGraphRun` holds a `DaskGraph` (`--dask-graph`, renders the dask graph as SVG instead of plotting), which takes the world, so no plot is built. `--profile` and `--dask-graph` are an argparse mutually exclusive group.
3. Data flows as a **`DataWorld`** (`src/lib/data/data_world.py`): a frozen dataclass holding `datas: dict[Prepath, DataWithAttrs]`, an `active_prepath: Prepath | None`, `plot_targets: list[PlotTarget]`, and `config`. `active_data` returns `None` when there's no active prepath, `require_active_data()` raises; mutate with `with_active(data=…, prepath=…)` (sets/replaces the active entry) or `with_data(prepath, data)` (inserts without activating — what `Loader.apply_world` does). A `__post_init__` assert enforces that `active_prepath` is a key of `datas`. A world can hold **multiple named datas and multiple plot targets**.
4. `PlotPipeline.run_plot()` calls `get_plot(world)` (`src/lib/plotting/get_plot.py`), which builds one `Renderer` **per `PlotTarget`**: `Field1dRenderer` when the target has no `color_dim`; `PolarFieldRenderer` / `Field2dRenderer` chosen by `SpatialDimsRTheta` / `SpatialDimsXY`; `ScatterRenderer` for `List` data with exactly 2 spatial dims. It wraps the renderer **list** in `StaticPlot` or `AnimatedPlot` based on `n_frames = max(r.get_n_frames())` — **animated iff `n_frames > 1`**, not on `time_dim` presence. Hooks are then attached via `plot.add_hook()`.
5. `ShowPlot`/`SavePlot.run()` call `plot.show()` / `plot.save_to_path()`, which lazily `_initialize()` the figure (see `src/lib/plotting/CLAUDE.md`). `SavePlot` carries a `SaveSpec(dir, name, format)` (`src/lib/parsing/parse_save.py`) — the parsed `--save` arguments, each `None` when the user didn't specify it — and resolves the defaults when it runs: `format` → `plot.default_save_format()`, warning and falling back when the requested format isn't in `plot.allowed_save_formats()`; then `SaveSpec.resolve_path(default_stem, format)` fills in `dir` → cwd and `name` → its `default_stem` (the pipeline's `get_save_file_stem()`, computed by `compile_run`). `DaskGraph` uses the same `resolve_path` with a fixed `daskgraph.svg` extension, and its default stem leaves out the hooks' fragments, since it builds no plot for them to draw on. **Format resolution lives in the action, not on `SaveSpec`**, because picking a default format needs the `Plot`; that's also why an unwritable extension isn't rejected at parse time, and why `--save` accepts any extension. An explicit `name=` is used verbatim — only the derived stem goes through `sanitize_stem`.

### Auto-registration of loaders, adaptors, and hooks

`src/lib/__init__.py` imports `lib.data.loaders`, `lib.data.adaptors`, and `lib.plotting.hooks`, whose `__init__.py` files glob and `importlib.import_module` every sibling `*.py`.

**Loaders** (`src/lib/data/loaders/`) are `Loader` (a `WorldAdaptor` subclass) classes registered via the bare `@loader` decorator from `src/lib/data/loader.py`, which appends to `LOADERS: list[type[Loader]]`. Each loader exposes `discover_prefixes(cls, data_dir: Path) -> list[str]` and `suffix(cls)` classmethods, plus `get_data(config) -> DataWithAttrs`. Instances are constructed from a `Prepath` and store `self.prepath` / `self.subdir` / `self.prefix`; `get_data` must resolve files under `config.data_root / self.subdir`.

`discover_loaders(data_dir)` polls every registered loader's `discover_prefixes()` and returns a `dict[str, type[Loader]]`; `get_loader(data_root, prepath)` splits the prepath, discovers in `data_root / subdir`, and instantiates the loader matching the prefix. `load(config, prepath)` is the one-shot convenience; adaptors that name another prepath (`With`, `Derive`, `Concat`, `Interpolate`) call `get_or_load(world, prepath)`, which reuses the world's data if it holds it. On prefix conflicts, the later-registered loader wins with a `UserWarning`, so user-defined loaders can shadow built-ins. To add a new data source, drop a file into `src/lib/data/loaders/`, decorate the class with `@loader`, and implement `discover_prefixes`/`suffix`/`get_data`.

**Adaptors and hooks** register their argparse flags via the `@arg_parser(...)` / `@const_arg(...)` decorators in `src/lib/parsing/args_registry.py`, which append to the module-level `CUSTOM_ARGS` list. `parse._get_parser()` then iterates `CUSTOM_ARGS` and adds them to the parser. To add a new adaptor or hook, drop a new file into `src/lib/data/adaptors/` (or `src/lib/plotting/hooks/`) and decorate its parse function.

**Consequence:** a loader, adaptor, or hook that fails to register (e.g. import error in that file) will silently disappear from the CLI; suspect the auto-import if a flag or prefix goes missing.

### Profiling

`src/lib/profiling/` holds `--profile`: `ProcessTreeSampler` (psutil; CPU and RSS summed over this process and its descendants), `Profiler` (stage records), `EnvironmentReport`, and `ProfileReport`. Instrumented code calls `profile_stage(name)`, which records on the active profiler (a `ContextVar` set by `Profiler.run()`) and is a no-op otherwise — never thread a profiler through constructors. A stage inside another is swallowed into it, except directly inside an `exclusive` stage (only `finish`), which records them and subtracts them from itself. `cli.main` runs the actions inside `Profiler.run()`; `lib.suggest` (above `lib.run`, like it) reuses the profiler: each trial is a fresh `spawn`ed process (`trial.py`) returning `Profiler.total` and its frame count and per-frame wall, so dask setup and peak RSS are per trial; `WorkerCount` (`profiling/worker_count.py`) derives the worker count from an `EnvironmentReport`.

### Dimensions and var_infos

`src/lib/var_info.py` defines `VarInfo` as a frozen value (`display: Latex`, `unit: Unit`, `geometry`, `key`). Var-infos and derived variables live in YAML (`src/lib/default_registries/` plus any `PSC_PLOT_REGISTRIES` files), loaded once per config into a `Registry` (`src/lib/registry.py`) reached via `config.registry` — there is no module-level registry. `shared.yml` holds prefix-`None` entries (x, y, z, t); each other `<prefix>.yml` holds that prefix's — the directory doesn't matter, and same-stem files merge. An entry has `display` (required), `unit`, `geometry`, and optionally `pipeline`. Write LaTeX in **single quotes**: double-quoted YAML turns `\t` into a tab (the loader rejects control characters). `prt.<species>` prefixes are normalized to `prt` inside `Registry`, and only there.
- `config.registry.lookup(prefix, key)` checks the prefix's entry, then the shared entry, and falls back to a plain `VarInfo(display=key)`. `entry(prefix, key)` is the exact, no-fallback accessor.

**Gotcha:** `lookup` keys on the bare **prefix**, never a `Prepath`. Passing a prepath is silent — it works at the data root (where prepath == prefix) and quietly falls through to the unprefixed/default `VarInfo` for a subdirectory prepath like `run5/pfd`. Call sites holding a prepath must pass `split_prepath(prepath)[1]`.

**Per-instance invariant:** `metadata.var_infos` is the single source of truth for axis labels, coord-value labels, and Fourier/transform geometry checks during the pipeline. Adaptors that rename, add, or remove a dimension key (Fourier, TransformPolar, TransformSpherical, etc.) MUST update `var_infos` accordingly inside `apply_field` / `apply_list`. The `MetadataAdaptor` hooks (`get_modified_display_latex`/`get_modified_unit`) only see post-apply metadata and only target the active variable's `VarInfo`, so dim-key swaps must be handled in `apply` itself, not via the hooks.

**Fourier dims** come from `VarInfo.to_fourier(angle)`, which stores the original var-info and the `rev`/`rad` angle in `fourier_origin`. `is_fourier()` checks that field, not the `k_` display prefix, and `from_fourier()` restores the original exactly; so any code that copies a `VarInfo` must keep `fourier_origin` (`assign` does, via `dataclasses.replace`).

**Units** are `lib.unit.Unit` values (`src/lib/unit.py`): a product of opaque LaTeX atoms with exact exponents, or unknown. They know no relations between atoms (`d_\text{e}` isn't `c/\omega_\text{pe}`). They're written (registry `unit:`, `--unit`) as LaTeX math, juxtaposed atoms multiplying as they would in math mode (see `_UnitParser`), e.g. `'m_\text{e} c^2 / e'`; `km` is `k m`, so a multi-char atom is braced, `{km}` or `\text{km}`; `'1'` is dimensionless, and empty or absent is unknown. Adaptors do algebra on them (`*`, `/`, `**`) in `get_modified_unit`, or in `apply` for `--reduce integrate` and `--bin`. Only the plotting layer renders them, via `Unit.to_latex()`; elsewhere compare `Unit`s, never their rendering. `--derive` computes its unit with `UnitEvaluator` (`src/lib/data/expression.py`). A derived entry's `unit`, if given, ends its pipeline as a `--unit` step (see `Registry.load`), so one that omits it takes its pipeline's. Give one where the pipeline's is unknown, or right only in normalized units (e.g. dividing by `rho` for a density).

### Derived variables

A derived variable is a registry entry with a `pipeline`: a list of CLI steps (`- --recenter y=-`), each parsed by `parse_steps` (`src/lib/parsing/parse.py`) with the ordinary adaptor flags. Only data adaptors are allowed; hooks, save/show flags, positionals and `--versus` are rejected, and a bad step fails when the registry loads, not when the variable is first used. Single-quote any step containing `: ` or ending in `:` (e.g. `- '--idx y=1:'`), since YAML otherwise reads it as a mapping.

`src/lib/data/ensure_derived.py`'s `ensure_derived(data, key, config)` is the single entry point that resolves a key on demand. It runs the entry's `Pipeline` (the same class the CLI runs; `config.registry.pipeline(prefix, key)`) in an **isolated** `DataWorld` seeded with `data` and keeps only the final active variable, stored under `key` with the registry's var-info (new dims, e.g. `k_x`, take the pipeline's var-infos). Temporaries and any other prepaths the pipeline loads are discarded, and `data`'s active key is unchanged. Steps that name missing keys recurse through `With`/`Derive`; a `ContextVar` chain detects cycles. Both `With` and `Derive` call it, so any code path that names a variable gets registry-derived variables for free.

Known limitations:
- A pipeline sees the **current** data, so inputs modified earlier in the user's pipeline (e.g. `--idx` on `hy_fc` before `--with div_h_cc_yz`) are used as modified. This is accepted for now. For particles it's also what makes frame-wide row filters carry through, which a derived column needs to stay row-aligned.
- Particle pipelines must not drop rows.
- Steps can't express "the non-trivial spatial dims", so geometry-dependent variables come as dim-suffixed variants (`hhat2_xyz`/`hhat2_yz`, `hxzhat2_*`, `div_h_cc_*`).
- Every prepath, including those inside pipelines, resolves from the data root.

`--derive` works for both field and particle data. It can reference any variable already present or resolvable from the derived-variable registry, and, for fields, any coord (`Field.coord`; e.g. `y`, `t`, or a `--fit` coefficient). A variable shadows a coord of the same name, and a coord shadows a registry-derived variable. It updates `active_key` to point to the newly created variable.

The grammar and the arithmetic live in `src/lib/data/expression.py`, shared with `--fit`: `ExpressionEvaluator` evaluates arithmetic and the functions `log(…)`/`exp(…)`, and subclasses decide what a name means (`AssignNewVariable` resolves it from the world, `BoundEvaluator` from a mapping).

`Derive` (`src/lib/data/adaptors/derive.py`) is a `WorldAdaptor` (overrides `apply_world`), not a plain `Adaptor`, because expressions may reference variables scoped to **another prepath** via the `::` operator (the same operator `--with` uses), e.g. `--derive electron_power="jy_ec*pfd_moments::jy_e"`. Unscoped names resolve against the active data; `prepath::key` names resolve against `world.datas[prepath]`, via `get_or_load`, exactly as `--with` does. Both paths go through `ensure_derived`. Cross-prefix arrays are combined with xarray's default arithmetic alignment (no regridding). The Lark grammar has separate `variable : CNAME` and `scoped_variable : prepath "::" CNAME` rules; `prepath` currently matches `/[.\w\d]+/`, so **subdirectory prepaths don't work inside derive expressions yet** — `/` collides with division (see the TODO in the grammar). `AssignNewVariable` must stay a plain lark `Transformer`, not `Transformer_InPlace`: registry pipelines parse each `--derive` once and reuse it, and the in-place variant overwrites the parsed tree with the first application's arrays. `Derive.apply_world` also unwraps lark's `VisitError`, so errors from inside the expression (e.g. an unknown variable) surface as themselves.
