# template-zig

Strict, reproducible, and inheritable Copier template for modern **Zig** projects (`0.16` pinned by default, `0.17` optional; `exe` or `lib`).

`template-zig` overlays [`template-base`](https://github.com/to-be-continuous/template-base) with zero file conflicts and exposes additive extension points for specialized child templates (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`).

## Three-Layer Inheritance Architecture

| Layer | Copier Answers File | Role |
| --- | --- | --- |
| 1. `template-base` | `.copier-answers.yml` | Generic AI harness (`AGENTS.md`, hooks, worktrees, `scripts/verify.sh`) |
| 2. `template-zig` | `.copier-answers.zig.yml` | Pinned Zig/ZLS via `flake-parts`, modular `build.zig`, `ReleaseSafe`, OOM/fuzz, `kcov`, `checksec` |
| 3. `template-<domain>-zig` | `.copier-answers.<domain>-zig.yml` | Domain extensions (`nix/parts/20-*.nix`, `scripts/verify.d/*/*.sh`, `policy/*.rego`, `.agents/stack-*.md`, `.gitignore.d/20-*.ignore`) |

### Extension Points

1. **Auto-discovered Nix `flake-parts` (`nix/parts/*.nix`)**: `flake.nix` imports all `nix/parts/*.nix` modules automatically. `00-harness.nix` defines composable `perSystem.harness.{mkShell,packages,nativeBuildInputs,buildInputs,env,shellHook,hardeningDisable}` options, the 18 base harness tools, base `treefmt`, and base Nix checks. `10-zig.nix` pins `pkgs.zig_0_16` + `pkgs.zls_0_16` (or `zig_0_17` + `zls_0_17`), never floating `pkgs.zig`, and binds `treefmt.programs.zig.package` to the same pinned compiler.
2. **Modular `build.zig` contract**: always exports the core module via `b.addModule("<zig_module_name>", ...)`, exposes `-Dharden=true|false` and `-Dcoverage=true|false`, and provides `zig build check`, `zig build test`, `zig build coverage-bin`, and `zig build`.
3. **Drop-in verification hooks (`scripts/verify.d/{lint,unit,security,deep}/*.sh`)** and **additive policies (`policy/*.rego`, `policy/semgrep-*.yml`)**.
4. **Zero-collision rules and ignore fragments**: `.agents/stack-zig.md` and `.gitignore.d/10-zig.ignore` (synced idempotently into `.git/info/exclude` by `00-harness.nix`).
5. **Optional starter code (`include_starter_code: true | false`)**: set to `false` when a child template supplies its own `src/` layout.

## Usage with `template-base`

```bash
# 1. Apply the base harness
copier copy gh:to-be-continuous/template-base ./my-project \
  -d lint_command="./scripts/verify-zig.sh --lint" \
  -d test_command="./scripts/verify-zig.sh --unit"

# 2. Overlay template-zig (zero file conflicts)
copier copy gh:to-be-continuous/template-zig ./my-project

# 3. Initialize Git, lock Nix inputs, and run verification
cd ./my-project
git init && git add .
nix flake update
nix flake check
nix develop --command ./scripts/verify-zig.sh --lint
nix develop --command ./scripts/verify-zig.sh --unit
nix develop --command ./scripts/verify-zig.sh --security
nix develop --command ./scripts/verify-zig.sh --deep
```

## Independent Updates

```bash
copier update -a .copier-answers.yml
copier update -a .copier-answers.zig.yml
```

## Verification Matrix

Run the template verification suite locally:

```bash
python3 tests/test_template.py
```

The test suite verifies:
- `exe` (`zig_version=0.16`, `ci_provider=both`)
- `lib` (`zig_version=0.16`, `ci_provider=none`)
- `exe` (`zig_version=0.17`, `ci_provider=none`)
- `include_starter_code=false`
- Two-layer zero-conflict overlay (`template-base` + `template-zig`)
- Three-layer child inheritance (`nix/parts/20-http.nix`, `scripts/verify.d/lint/50-http.sh`, `policy/http.rego`, `policy/semgrep-http.yml`, `.agents/stack-http.md`, `.gitignore.d/20-http.ignore`) with full Nix execution (`nix flake check`, `--lint`, `--unit`, `--security`, `--deep`).
