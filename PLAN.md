# Implementation Plan — `template-zig`

> This plan uses [docs/STATE_OF_THE_ART.md](docs/STATE_OF_THE_ART.md), the harness engineering base (`template-base`), and the conventions from `template-ansible` and `nix-template`.

## 1. Goal and Inheritance Contract (3 Layers)

`template-zig` is a strict Copier template for modern **Zig projects (`0.16` pinned by default, `0.17` optional)** (`exe` or `lib`):

- **Inherits from `template-base`**: Copier overlays `template-zig` on `template-base` with no submodules and **zero file conflicts**.
- **Supports child templates**: Specialized templates (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`) extend `template-zig` through additive extension points.

| Layer | Copier Answers File | Role |
|---|---|---|
| 1. `template-base` | `.copier-answers.yml` | Generic harness (AGENTS, hooks, worktrees, `verify.sh`) |
| 2. `template-zig` | `.copier-answers.zig.yml` | Pinned Nix `flake-parts` Zig/ZLS, modular `build.zig`, `ReleaseSafe`, OOM/fuzz, `kcov`, `checksec` |
| 3. `template-<techno>-zig` | `.copier-answers.<techno>-zig.yml` | Domain extensions (embedded `probe-rs`, `wasmtime`/`binaryen`, HTTP/DST, custom policies) |

### Guaranteed Inheritance Mechanisms
1. **Modular Nix `flake-parts` (`nix/parts/`)**: `flake.nix` automatically loads `nix/parts/*.nix` (`00-harness.nix`, `10-zig.nix`, then `20-<techno>.nix`). `10-zig.nix` explicitly pins `pkgs.zig_0_16` + `pkgs.zls_0_16` (or `zig_0_17` + `zls_0_17` based on `zig_version`). It also sets `treefmt.programs.zig.package` to that exact version and never uses the floating `pkgs.zig` pointer.
2. **Modular `build.zig` contract**:
   - Always exports the core module with `b.addModule("{{ zig_module_name }}", ...)` so child templates and projects can import it.
   - Exposes two stable options. `-Dharden=true|false` enables ELF/PIE/RELRO/stack-protector hardening by default outside `.freestanding`. `-Dcoverage=true|false` forces `.use_llvm = true` for `kcov`.
   - Exposes fixed build steps: `zig build check` (fast semantic check for ZLS *build-on-save* with no binary output), `zig build test`, and `zig build`.
3. **Additive check hooks (`scripts/verify.d/{lint,unit,security,deep}/*.sh`)** and **extensible policies (`policy/*.rego`, `policy/semgrep-*.yml`)**.
4. **Collision-free agent rules and ignore files**: `.agents/stack-zig.md` stops the #1 LLM error (hallucinating old Zig 0.11–0.14 APIs). It tells the agent to run `zig version` and check `ctx7` or `zig env` `std_dir`. `.gitignore.d/10-zig.ignore` syncs into `.git/info/exclude`.
5. **The `include_starter_code` option** (`bool`, default `true`): Lets a child template add its own `src/` layout with no file collision.

## 2. Copier Variables (`copier.yml`)

- `_subdirectory: template`
- `_templates_suffix: .jinja`
- `_answers_file: .copier-answers.zig.yml`
- `project_type`: `exe` | `lib` (default `exe`)
- `project_name`: `str`, validated against `^[a-z][a-z0-9_-]*$`
- `zig_module_name`: `str`, validated against `^[a-z][a-z0-9_]*$` (Zig `build.zig.zon` identifier)
- `project_description`: `str`
- `author`: `str` (default `Pythonpoison48`)
- `license`: `str` (default `MIT`)
- `default_branch`: `str` (default `main`)
- `zig_version`: `"0.16"` | `"0.17"` (default `"0.16"`)
- `include_starter_code`: `bool` (default `true`)
- `ci_provider`: `both` | `github` | `gitlab` | `none` (default `both`)
- `binary_cache`: `cachix` | `attic` | `harmonia` | `niks3` | `none` (default `cachix`)

## 3. Repository and Generated File Tree

```text
template-zig/
├── copier.yml
├── LICENSE
├── PLAN.md
├── README.md
├── docs/STATE_OF_THE_ART.md
├── .gitignore
├── .github/
│   ├── workflows/test-template.yml
│   └── zizmor.yml
├── tests/test_template.py
└── template/
    ├── {{ _copier_conf.answers_file }}.jinja
    ├── .agents/stack-zig.md.jinja
    ├── .envrc
    ├── .gitignore.d/10-zig.ignore
    ├── .yamllint.yml
    ├── LICENSE.jinja
    ├── README.md.jinja
    ├── build.zig.jinja
    ├── build.zig.zon.jinja
    ├── zlint.json
    ├── statix.toml
    ├── flake.nix.jinja
    ├── nix/parts/
    │   ├── 00-harness.nix
    │   └── 10-zig.nix.jinja
    ├── src/                                      (if include_starter_code)
    │   ├── root.zig.jinja                        (core module + comptime + OOM + fuzz + refAllDecls)
    │   └── main.zig.jinja                        (if project_type == exe, matched to zig_version)
    ├── policy/
    │   ├── zig.rego.jinja
    │   └── semgrep-zig.yml
    ├── scripts/
    │   ├── check-nixf.sh
    │   ├── check-zon.py                          (extracts JSON from build.zig.zon for Conftest)
    │   ├── verify-zig.sh.jinja
    │   └── verify.d/{lint,unit,security,deep}/.gitkeep
    ├── .github/                                  (if ci_provider in [github, both])
    │   ├── zizmor.yml
    │   ├── actions/setup-nix-zig/action.yml.jinja
    │   └── workflows/{ci,lint,unit,security,deep}-zig.yml.jinja
    └── .gitlab-ci.yml + .gitlab/ci/zig-*.yml     (if ci_provider in [gitlab, both])
```

## 4. Quality Gate Layers (`./scripts/verify-zig.sh`)

Every gate follows the **silent-on-success** rule and sets `NIX_ABORT_ON_WARN=true`.

1. **`--lint`**:
   - Nix/Shell/YAML/CI base: `nix fmt -- --fail-on-change` (includes `zig fmt`, `nixfmt --strict`, `shfmt`, `taplo`), `statix`, `deadnix --fail`, `check-nixf.sh`, `flake-checker`, `shellcheck --severity=style`, `yamllint -s`, `betterleaks dir . --redact`, `gitlab-ci` schema, `actionlint`, and `zizmor --persona=pedantic`.
   - Zig static checks: `zig fmt --check .`, `zig ast-check` on all `.zig` files, `zig build check -freference-trace=16`, `zlint` (`pkgs.zig-zlint`, if compatible with the selected Zig version), and `lizard -l zig -C 15` (cyclomatic complexity).
   - Hooks in `scripts/verify.d/lint/*.sh`.
2. **`--unit`**:
   - `zig build test --summary none` runs unit tests with `std.testing.allocator` for automatic leak checks. It also runs `std.testing.checkAllAllocationFailures`, `std.testing.refAllDecls(@This())`, `comptime` tests, and `std.testing.fuzz` corpus regression tests.
   - Hardened `ReleaseSafe` build (`zig build -Doptimize=ReleaseSafe -Dharden=true`) and cross-compilation smoke test (`-Dtarget=x86_64-linux-musl -Dcpu=baseline`).
   - Hooks in `scripts/verify.d/unit/*.sh`.
3. **`--security`**:
   - ELF binary audit on the `ReleaseSafe` binary (if `project_type == exe`). Runs `checksec --format=json` and `conftest test --policy policy` to check Full RELRO, PIE, NX, and Stack Canary.
   - Audit of `build.zig.zon`: `scripts/check-zon.py` converts it to JSON. Then `conftest test --policy policy` checks `fingerprint`, `minimum_zig_version`, and hashed dependencies.
   - `semgrep` with `policy/semgrep-*.yml` (blocks `@setRuntimeSafety(false)` without documented approval, unsafe `unreachable`, and unsafe C calls).
   - `trivy fs` (secrets, misconfigurations, and base CycloneDX SBOM `sbom-zig.cdx.json`).
   - Hooks in `scripts/verify.d/security/*.sh`.
4. **`--deep`** (alias `--fuzz` / `--coverage`):
   - Bounded native fuzzing (`zig build test --fuzz=5s`, or the matching mode for the checked Zig version).
   - `kcov` coverage with `-Dcoverage=true` when the environment permits `ptrace`. This flag forces `.use_llvm = true` to avoid 0% reports from the self-hosted x86_64 backend.
   - Hooks in `scripts/verify.d/deep/*.sh`.
5. **`--all`**: Runs `--lint`, `--unit`, `--security`, and `--deep`.

## 5. Checked Nix Packages (`nixos-unstable`)

- `00-harness.nix`: Common base (18 checked tools).
- `10-zig.nix`: `zig_0_16` + `zls_0_16` (or `zig_0_17` + `zls_0_17` based on `zig_version`), `zig-zlint` (warning: never use `pkgs.zlint`, which is the X.509 linter), `python3Packages.lizard`, `kcov`, `checksec`, `valgrind`, `zon2nix`, and `python3`.
- `treefmt`: `programs.nixfmt` (`strict = true`), `programs.shfmt`, `programs.taplo`, and `programs.zig` (with `package = zigPkg;`).

## 6. Test and Validation Plan (`tests/test_template.py`)

1. Render an `exe` project (`zig_version=0.16`, `ci_provider=both`) and check all outputs (`build.zig`, `build.zig.zon`, `src/root.zig`, `src/main.zig`).
2. Render a `lib` project (`zig_version=0.16`, `ci_provider=none`) and make sure `src/main.zig` and CI files are absent.
3. Render an `exe` project (`zig_version=0.17`, `ci_provider=none`) and a project with `include_starter_code=false`.
4. **Two-layer overlay test**: Overlay `template-zig` on `template-base` and check for zero conflicts.
5. **Three-layer inheritance test**: Add a simulated child template (`nix/parts/20-http.nix`, `scripts/verify.d/lint/50-http.sh`, `policy/http.rego`, `.agents/stack-http.md`, `.gitignore.d/20-http.ignore`). Then run `nix flake update`, `nix flake check`, and `./scripts/verify-zig.sh` with `--lint`, `--unit`, and `--security`.
