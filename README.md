# python-zed-project-repro

Minimal reproduction for a Zed Python toolchain-resolution bug.

When an **independent** Python project (its own `pyproject.toml` + `uv.lock` + `.venv`)
is nested inside **another** independent project that *also* has a `pyproject.toml` +
`uv.lock`, Zed selects the **outer** project's virtual environment for files in the
**inner** project — even though the inner project is not a member of the outer one
(`uv` itself resolves the inner project to its own `.venv`).

Root cause: `PyprojectTomlManifestProvider::search` in `crates/languages/src/python.rs`
walks ancestors and returns the **outermost** directory that has *both* a `pyproject.toml`
and a workspace lockfile (`uv.lock` / `poetry.lock` / `pdm.lock` / `Pipfile.lock`). It keys
off lockfile **presence**, not `[tool.uv.workspace]` **membership**, so a nested project's
own `uv.lock` is ignored in favor of an unrelated outer lockfile.

## Structure

```
python-zed-project-repro/
├── pyproject.toml          # "outer-root": standalone uv project, package=false, NO [tool.uv.workspace]
├── uv.lock                 # outer lockfile (no deps; cowsay NOT installed)
├── .venv/                  # outer env  (created by `uv sync`; gitignored)
└── packages/
    └── inner/
        ├── pyproject.toml  # "inner-pkg": independent uv project, depends on cowsay
        ├── uv.lock         # inner lockfile (cowsay pinned)
        ├── .venv/          # inner env  (created by `uv sync`; gitignored)
        └── main.py         # `import cowsay` — resolves ONLY under the inner .venv
```

`cowsay` is installed **only** in `packages/inner/.venv`. It is the marker: if Zed
selects the correct (inner) environment, Pyright resolves `import cowsay`; if it selects
the wrong (outer) environment, Pyright reports an unresolved import.

## Reproduce

Requires [`uv`](https://docs.astral.sh/uv/). The `.venv` directories are gitignored, so
create them first:

```sh
git clone https://github.com/strangemonad/python-zed-project-repro.git
cd python-zed-project-repro

# create both virtual environments from the committed lockfiles
uv sync                       # outer-root  -> ./.venv            (no cowsay)
uv sync --project packages/inner   # inner-pkg -> packages/inner/.venv (cowsay installed)

# open the repo root as a single Zed workspace root and open the inner file
zed .
# then open packages/inner/main.py
```

### Expected
Zed's toolchain selector auto-selects `packages/inner/.venv` for `packages/inner/main.py`.
Pyright resolves `import cowsay`. No diagnostics.

### Actual
Zed auto-selects the outer `./.venv` (which lacks `cowsay`). Pyright reports
`Import "cowsay" could not be resolved`. The inner `.venv` is never offered until you
manually re-select the interpreter, and the selection does not persist across sessions.

## Why this is arguably wrong (or at least ambiguous)

`uv` treats `packages/inner` as its own project (the outer `pyproject.toml` has no
`[tool.uv.workspace]` table listing it), so `uv run`/`uv sync` inside `packages/inner`
uses `packages/inner/.venv`. Zed disagrees because it infers "workspace root" from
lockfile presence alone.

A nested directory that has **both** a `pyproject.toml` and its **own** lockfile is
genuinely ambiguous: it could be a workspace member with a stray lockfile (outer should
win) **or** an independent project (inner should win). The current heuristic always
chooses "outer wins." It is not obvious that ignoring the nested lockfile is the right
default — it can be argued both ways, and matching `uv`'s own resolution would require
reading `[tool.uv.workspace]` membership.
