# `kb_tools` — knowledge-base scanner & tooling

Packaged tooling for the knowledge base. This replaces the previously-loose
`_meta/scripts/*.py` files (invoked via `bash`+heredoc with hardcoded
`parents[N]` root resolution and no dependency pinning) with an importable
Python package, a `pyproject.toml`, and Typer console-scripts.

## What's here

| Module | Responsibility |
|--------|----------------|
| `kb_tools/roots.py` | `kb_root()` — walk-sentinel root resolution (finds the dir containing **both** `CLAUDE.md` and `_meta/manifest.yml`) |
| `kb_tools/inventory.py` | The JSON output contract (dataclasses + `inv_to_dict`) |
| `kb_tools/fsutil.py` | `read_text`, `git_head`, `walk_files` |
| `kb_tools/scan.py` | Config loading, dispatch, JSON assembly, pretty-print |
| `kb_tools/scanners/regex_scanners.py` | Original hand-written regex detectors (all languages) |
| `kb_tools/scanners/csharp_ast.py` | **tree-sitter AST** detector for C#/.NET |
| `kb_tools/scanners/__init__.py` | `DETECTORS` dispatch table + hybrid C# selection |
| `kb_tools/cli.py` | Typer console-scripts |
| `kb_tools/graph/` | File-based knowledge graph (no SQL/daemon): `model.py` (node/edge contract), `build.py` (project manifest + scan JSON → JSONL), `query.py` (in-memory search/trace/impact/orphans + freshness), `cli.py` (`kb-graph`) |

## Parsing architecture (hybrid: AST where wired, regex elsewhere)

```mermaid
flowchart TD
    A["source files (per service)"] --> B{"language in scan-config.yml"}

    B -->|dotnet| C{"tree-sitter +<br/>tree-sitter-c-sharp<br/>importable?"}
    C -->|yes| D["csharp_ast.scan_dotnet_ast<br/>(tree-sitter grammar → AST)"]
    C -->|no| E["regex_scanners.scan_dotnet<br/>(documented fallback)"]
    D --> F["AST-query detectors:<br/>controllers/endpoints,<br/>gRPC server, workers"]
    D --> G["textual detectors (by contract):<br/>permission string-literals,<br/>gRPC client `new XRequest(`"]

    B -->|typescript-react / python / go / angular / flutter| H["regex_scanners.scan_&lt;lang&gt;<br/>(not yet migrated)"]

    F --> I["ServiceInventory"]
    G --> I
    E --> I
    H --> I
    I --> J["inv_to_dict → JSON inventory<br/>(stable contract)"]
    J --> K["diff-manifest.py / kb-benchmark.py"]
```

The C# detector is **AST-based** for everything structural (class/attribute/method
shapes are robust to whitespace, ordering, multi-line signatures, comments). Two
detectors stay deliberately textual because the output contract is defined by
which **string literals** match — permission constants and the gRPC-client
`new <X>Request(` pattern. Re-implementing them on the AST would change which
strings match and break downstream drift matching, so they are reused verbatim.

If the tree-sitter grammar isn't installed, the registry falls back to the
regex C# detector — output is identical (verified) and nothing regresses.

## Console-scripts

After `pip install -e .`:

| Command | Equivalent legacy invocation |
|---------|------------------------------|
| `kb-scan --json -o snap.json` | `./_meta/scripts/scan-code.py --json -o snap.json` |
| `kb-diff-manifest --json` | `./_meta/scripts/diff-manifest.py --json` |
| `kb-benchmark --json` | `./_meta/scripts/kb-benchmark.py --json` |
| `kb-graph build` / `kb-graph trace <ref>` | (new) build & query the file-based graph under `_meta/graph/` |

The legacy `_meta/scripts/scan-code.py` remains as a thin shim that imports
`kb_tools` (and prepends the KB root to `sys.path` so it works from a bare
checkout with no install step). CI and skills that call
`./_meta/scripts/scan-code.py` keep working unchanged.

## Output contract (do not break)

Per-service inventory keys: `id, language, path, source_commit, endpoints[],
rpc_methods[], workers[], permissions[], web_routes[], state_modules[], notes[]`.
See `kb_tools/inventory.py` for the exact record shapes. `diff-manifest.py` and
`kb-benchmark.py` consume this JSON; changes here must preserve it.

## Dependencies

Pinned in the root `pyproject.toml`. The tree-sitter core and C# grammar are a
**compatible ABI pair** (`tree-sitter-c-sharp==0.21.3` → ABI 14, accepted by
`tree-sitter>=0.21,<0.24`). Bumping the grammar to 0.23.x (ABI 15) requires
moving the core to `>=0.24`.

## Follow-up (not in this lane)

- Migrate `python`, `go`, `typescript-react`, `angular`, `flutter` detectors to
  their tree-sitter grammars (stubs pinned under `[project.optional-dependencies].grammars`).
- Replace the textual permission/gRPC-client detectors with AST queries **and**
  update the contract/consumers in lockstep if the matched set changes.
- Refactor the remaining `_meta/scripts/*.py` (diff-manifest, kb-benchmark, …)
  into `kb_tools` modules and adopt `kb_root()` there too.
