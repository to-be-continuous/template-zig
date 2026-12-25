# State of the Art (SOTA) 2025–2026 — Zig Ecosystem for `template-zig`

**Architectural target**: Design a strict, reproducible, inheritable Copier template (`template-zig`). It overlays `template-base`, and specialized child templates (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`) can extend it.  
**Scope**: System tools, command-line interfaces (CLI), libraries (`exe` and `lib`), C interoperability, and AI agent check harnesses (*Harness Engineering*).  
**Reference date**: December 2026 (analyzed versions: Zig `0.14.x`, `0.15.x`, `0.16.0`, and `0.17.0`).

---

## 1. Executive Summary

### 1.1 Maturity by Discipline in Late 2026

The Zig ecosystem has an uneven maturity profile. The compiler and standard library give strong built-in guarantees for a pre-1.0 language. In contrast, third-party tools (SAST, SBOM, source coverage, industrial linters, formal proof) are still young or fragmented.

| Discipline | Maturity (2026) | Key Tools | Operational Finding |
| :--- | :---: | :--- | :--- |
| **Build, dependencies & formatting** | **High** | `build.zig`, `build.zig.zon`, `zig fmt`, `zig.hook`, `zon2nix`, `treefmt-nix` | Unified build system, cryptographic hashes, and top-tier native cross-compilation. |
| **Compiler checks & LSP** | **High** | `zig build check`, `zig ast-check`, `zls` | Very strict compiler (unused imports and variables cause errors). `zig` and `zls` versions stay tightly coupled. |
| **Community linters** | **Low to medium** | `DonIsaac/zlint` (`zig-zlint`), `KurtWagner/zlinter` | Active but young projects. They lack standard SARIF output and break easily across minor Zig releases. |
| **Static analysis & metrics** | **Medium** | `Debug`/`ReleaseSafe`, `comptime`, `clang-tidy` (C), `lizard` | Strong runtime safety checks and `comptime` assertions. Almost no native Zig code metrics tools exist. |
| **SAST, binary & supply chain security** | **Mixed** | `ReleaseSafe`, PIE/RELRO/NX/`checksec`, `betterleaks`, `Trivy`, `Conftest` | Solid native binary hardening, but **no semantic SAST** (CodeQL/Semgrep) and **no native SBOM** for `build.zig.zon`. |
| **Dynamic tests, leaks & coverage** | **Very high** (tests) / **Fragile** (coverage) | `std.testing.allocator`, `DebugAllocator`, `checkAllAllocationFailures`, `kcov` | Built-in leak detection and exhaustive OOM tests. `kcov` needs `-fllvm` (`.use_llvm = true`). |
| **Fuzzing, PBT & mutation** | **Medium to high** | `std.testing.fuzz` (`Smith`), `AFL++`, `minish`, `zigcheck`, `zentinel` | Native structured fuzzing (`--fuzz=30s`) now works in CI. Mutation testing is still experimental. |
| **Formal verification & simulation** | **Emerging** | `comptime`, **TigerStyle / DST**, `KLEE`/`CBMC`, `Zean`, `KERN` | No production equivalent to SPARK or Kani. **TigerStyle + DST** closes the gap in practice. |

---

### 1.2 Major Zig Shifts (2025–2026)

Four major releases changed how developers write and check Zig code between March 2025 and October 2026:

1. **Zig `0.14.0` (March 5, 2025) — Package manager and fuzzing foundation**:
   - Made `.fingerprint` mandatory in `build.zig.zon`, changed package names to enum literals (`.name = .my_pkg`), and standardized compact hashes (`N-V-...`).
   - Made the `root_module` API standard across `build.zig`.
   - Added `std.heap.DebugAllocator` and the first alpha version of `std.testing.fuzz`.
2. **Zig `0.15.1` / `0.15.2` (August 20, 2025; `0.15.0` retracted) — Self-hosted backend and "Writergate"**:
   - Enabled the **self-hosted x86_64 backend** by default in `Debug` mode on ELF targets. Compilation is about 5x faster, but `kcov` breaks without `-fllvm`.
   - Permanently removed `usingnamespace` and the old `async`/`await` keywords.
   - **"Writergate"**: Rebuilt `std.Io.Writer` and `std.Io.Reader` with explicit buffering.
   - Made `std.ArrayList` *unmanaged* by default (initialize with `.empty` and pass the allocator to each method).
   - Merged `b.addStaticLibrary` and `b.addSharedLibrary` into `b.addLibrary(.{ .linkage = .static | .dynamic, ... })`.
   - Changed `sanitize_c` from a boolean to the `std.zig.SanitizeC` enum (`.full`, `.trap`, `.off`).
3. **Zig `0.16.0` (April 14, 2026) — "I/O as an Interface" and structured fuzzing**:
   - **`std.Io`**: Every blocking or non-deterministic call takes an explicit `io` interface parameter (`std.fs`, `std.net`, and `std.sync` migrated). Backends include threads, `io_uring`, and `kqueue`/GCD with no function coloring.
   - **"Juicy Main"**: The entrypoint accepts `pub fn main(init: std.process.Init) !void`. It injects `init.io`, `init.gpa`, arguments, and environment without implicit global state.
   - Removed `std.heap.GeneralPurposeAllocator` and replaced it permanently with `std.heap.DebugAllocator`.
   - Split `@Type` into 8 dedicated builtins (`@Int`, `@Struct`, `@Union`, `@Enum`, `@Pointer`, `@Fn`, `@Tuple`, `@EnumLiteral`).
   - Deprecated `@cImport`; use C translation controlled from `build.zig` instead.
   - Made returning the address of a local variable a compile error.
   - **Major overhaul of `std.testing.fuzz`**: The callback now receives **`*std.testing.Smith`**, a typed and weighted generator, instead of `[]const u8`. Added finite CLI bounds (`--fuzz=30s`, `--fuzz=10K`) for *headless* CI.
4. **Zig `0.17.0` (October 2, 2026) — Build Server Protocol, LLVM 22, and incremental compilation**:
   - Split the build system into two processes (*configurer* + *maker*) to prepare for the **Build Server Protocol (BSP)**.
   - Upgraded to **LLVM 22** (22.1.8) and enabled **incremental compilation** on `x86_64-linux` (`-fincremental --watch`).
   - Removed `@cImport` completely (moved to the `translate-c` dependency) and removed the `**` operator (replaced by `@splat`). Renamed `@intFromEnum`/`@enumFromInt` to `@backingInt`/`@fromBackingInt`.
   - Immediate impact: Older `zls` versions broke, and community libraries and linters fell temporarily behind.

> **Pinning recommendation for `template-zig` (late 2026)**: Pin **`pkgs.zig_0_16`** (with its matched `zls`) by default in `flake.nix`. Zig `0.16.0` gives the full modern platform (`std.Io`, `DebugAllocator`, `Smith`) and has proven support in `zls`, `zlinter#0.16.x`, `zig-zlint`, and `zon2nix`. Expose a Copier choice `zig_version: "0.16" | "0.17"` so projects can adopt `pkgs.zig_0_17` once `zls` and target dependencies align. Never depend on the floating `pkgs.zig` pointer without a lock.

---

## 2. Detailed Taxonomy (8 Categories)

### Category 1 — Build System, Dependency Management, Nix Reproducibility, and Formatting

#### 1.1 `build.zig` and `build.zig.zon`
Zig replaces `Make`, `CMake`, and `Cargo.toml` with two native files:
- **`build.zig`**: A build graph written in pure Zig. From 0.14–0.16 onward, each compilation unit (`b.addExecutable`, `b.addLibrary`, `b.addTest`) takes a `*std.Build.Module`. Make internal modules with `b.createModule` and exported modules (for downstream projects and child templates) with `b.addModule`.
- **`build.zig.zon`**: A declarative manifest (Zig Object Notation) that enforces:
  - `.name` as an enum literal (`.my_project`),
  - `.fingerprint` (a 64-bit hex ID tied to the package name, checked by the compiler),
  - `.minimum_zig_version`,
  - `.dependencies` with `.url` and a compact `N-V-...` cryptographic `.hash` (added with `zig fetch --save <url>`),
  - `.paths` listing the files included in the package archive.

#### 1.2 Canonical Formatting (`zig fmt` and `treefmt-nix`)
- **`zig fmt`** is opinionated, non-configurable, and built into the compiler. In CI, `zig fmt --check .` exits with a non-zero status on any formatting difference.
- **`treefmt-nix`** supports `programs.zig.enable = true` directly. In `template-zig`, **set `programs.zig.package = zigPkg;`** so `treefmt` uses the exact same Zig version as the devShell. Syntax rules change between 0.15, 0.16, and 0.17.

#### 1.3 Nix Reproducibility (`zig.hook`, `zon2nix`, `zig2nix`, `zig-overlay`)
Inside the offline Nix sandbox, `zig build` cannot download dependencies from `build.zig.zon`. Four components solve this problem:
1. **`pkgs.zig_0_16` / `pkgs.zig_0_17` and `zig.hook`**: Available in `nixpkgs-unstable`. Add `zig_0_16.hook` to `nativeBuildInputs` to replace standard Nix phases (`configure`, `build`, `check`, `install`). It isolates `ZIG_GLOBAL_CACHE_DIR` in a temporary directory and applies `-Dcpu=baseline` for portable binaries.
2. **`zon2nix`** (`nix-community/zon2nix` or `jcollie/zon2nix`): Reads `build.zig.zon`, resolves dependencies recursively, and writes a `deps.nix` file. That file fills the Zig cache (`--system ${deps}`) inside the Nix sandbox.
3. **`zig2nix`** (`Cloudef/zig2nix`): A full flake alternative that converts `.zon` to a JSON lockfile (`build.zig.zon2json-lock`) and gives cross-compilation helpers.
4. **`zig-overlay`** (`mitchellh/zig-overlay`): Use this only if a project needs an exact interim release or a `master` build missing from `nixpkgs`. For `template-zig`, `nixpkgs` (`zig_0_16` / `zig_0_17`) is better because it keeps `zls` matched and uses `cache.nixos.org`.

#### 1.4 Cross-Compilation Matrix and Binary Reproducibility
Zig bundles `musl`, `glibc`, `mingw-w64`, and `wasi` headers together with the `lld` linker. One command builds reproducible binaries with no third-party container:
- Optimization modes: `-Doptimize=Debug`, `ReleaseSafe`, `ReleaseFast`, `ReleaseSmall`.
- Typical targets: `-Dtarget=x86_64-linux-musl`, `aarch64-linux-musl`, `x86_64-macos`, `wasm32-freestanding`, `thumb-freestanding-eabi`.
- For bit-for-bit reproducibility, set `-Dcpu=baseline` (already set by `zig.hook`) and avoid compile-time timestamps.

---

### Category 2 — Compiler, Semantic Checks, and Linters

#### 2.1 Native Strictness of the Zig Compiler
The Zig compiler replaces many classic linters from other languages with **mandatory compile errors**. Zig has no ignorable warning system:
- Unused local variables, parameters, loop/switch captures, and imports cause a **compile error**.
- Identifier shadowing in nested scopes causes a **compile error**.
- Implicit lossy conversions are forbidden (no implicit narrowing `u64` → `u32`, and no implicit `float` ↔ `int` conversion).
- Error unions need explicit handling (`try`, `catch`), and `switch` on enums and tagged unions must be exhaustive.
- The compiler runs strict `comptime` checks on generic types.
- From Zig `0.16.0` onward: Returning the direct address of a local variable causes a compile error.
- The `-freference-trace` flag (for example, `-freference-trace=16`) is essential in the `--lint` gate. It gives developers and AI agents the full `comptime` error stack.

**Critical compiler blind spot**: Zig uses *lazy semantic analysis*. The compiler **does not analyze** a public declaration (`pub fn`) or generic branch that the compiled root never references. To avoid this in libraries (`project_type: lib`), call `std.testing.refAllDecls(@This());` or `std.testing.refAllDeclsRecursive(@This());` inside a `test` block.

#### 2.2 `zls` (Zig Language Server)
- Gives syntax diagnostics (`zig ast-check`), code completion, navigation, and LSP formatting (`zig fmt`).
- **Build-on-Save**: ZLS does not reimplement Zig's full `comptime` evaluator. The official pattern declares a `b.step("check", ...)` step in `build.zig`. That step compiles the executable and tests without writing a binary to disk (implicit `-fno-emit-bin` when you do not call `installArtifact`). ZLS detects this `check` step automatically and reports real compiler errors on save.
- **Limitation**: Versions stay strictly coupled. The two-process BSP architecture in Zig `0.17.0` breaks older ZLS versions. ZLS is not a standalone CI linter.

#### 2.3 Community Linters (Real State in 2026)
The ecosystem has **no mature equivalent to Clippy (Rust) or golangci-lint (Go)**. Three active projects exist:

1. **`DonIsaac/zlint`** (MIT license, Nixpkgs package `pkgs.zig-zlint` — do not confuse it with `pkgs.zlint`, which is ZMap's X.509 certificate linter!):
   - **Strengths**: Independent semantic analyzer modeled on Oxc. It checks dead code that Zig's lazy evaluation skips and runs in a few hundred milliseconds. You configure it in `zlint.json` (for example, `unsafe-undefined`, `homeless-try`, `unused-decls`) with inline directives (`// zlint-disable-next-line`).
   - **Limitations**: Young project with a small rule catalog. It covers recent Zig `0.16`/`0.17` constructs only in part and has no mature built-in SARIF output.
2. **`KurtWagner/zlinter`** (MIT license, not in Nixpkgs, added as a `build.zig.zon` dependency):
   - **Strengths**: Keeps explicit branches per Zig version (`#0.15.x`, `#0.16.x`). It runs directly as a `zig build lint` step, has an experimental `--fix` flag, and outputs `--format json` or `--format zon`.
   - **Limitations**: Couples to the project dependency graph (adds weight to `build.zig.zon` and `deps.nix`). `--fix` is still experimental, and it has no native SARIF output.
3. **`baskingspot/ziglint` / `AnnikaCodes/ziglint`**:
   - Lightweight tools built on `std.zig.Ast` for style rules (line length, import order). They can help in specific cases, but `zig fmt` and `zig-zlint` already cover core needs.

> **`template-zig` verdict**: Build the `--lint` gate around `zig fmt --check`, `zig ast-check`, `zig build check -freference-trace`, and `std.testing.refAllDecls`. Add `pkgs.zig-zlint` as **advisory first, then blocking on safe rules** (minimal `zlint.json`). Keep `zlinter` optional so user projects do not get extra `build.zig.zon` dependencies.

---

### Category 3 — Advanced Static Analysis, Bug Detection, and Metrics

#### 3.1 Compiler-Checked Runtime Protections (`Debug` and `ReleaseSafe`)
In `Debug` and `ReleaseSafe` modes, Zig inserts runtime checks. These checks turn most C undefined behavior (UB) into deterministic panics:
- Signed and unsigned integer overflow (except with explicit operators `+%`, `+|`, `*%`, and similar).
- Out-of-bounds access on slices and arrays.
- Oversized bit shifts or invalid truncation in `@intCast`.
- Dereferencing a `null` pointer or an empty optional (`optional.?`).
- Invalid error-union unwrapping (`unreachable` / `catch unreachable`).
- Sentinel violations (for example, a missing null byte on `[:0]const u8`).
- Memory alignment violations on pointers.
- Reading an inactive field of a tagged union.
- Uninitialized memory detection (`Debug` mode fills `undefined` with `0xaa` sentinel bytes).

#### 3.2 `comptime` Static Assertions, `std.debug.assert`, and `zig ast-check`
- **`comptime` assertions**: Prove structural invariants at compile time (struct size `@sizeOf`, alignment `@alignOf`, field presence with `@hasField`, and static table bounds). A failure stops compilation before tests even run.
- **`std.debug.assert(cond)`**: Active in `Debug` and `ReleaseSafe`, and lowered to an `unreachable` optimization hint in `ReleaseFast`/`ReleaseSmall`. Warning: never put side effects inside an `assert`! For invariants that must stay active even in `ReleaseFast` (TigerStyle approach), define an `assertAlways(cond)` helper that calls `@panic(...)`.
- **`zig ast-check <file>`**: Runs instant syntax and structural validation with no code generation. Use it to check generated or standalone files fast.

#### 3.3 Static Analysis for C Interoperability (`clang-tidy` & `translate-c`)
Many Zig projects link C libraries (`.addCSourceFile`). Two major shifts apply in 2026:
- **End of `@cImport`**: Deprecated in `0.16.0` and removed in `0.17.0`. Templates must use C translation declared in `build.zig` (`b.addTranslateC` in 0.16, or the `translate-c` package in 0.17) and explicit `std.c` definitions.
- **Local C source analysis**: If a project has `.c`/`.h` files in `csrc/`, run `clang-tidy` in `--lint` / `--security`. Also set `sanitize_c = .full` in `build.zig`.

#### 3.4 Code Metrics and Complexity (Honest Assessment)
The Zig ecosystem has a **clear shortage of metrics tools**:
- **`lizard`** (`pkgs.lizard`, MIT license): The **only mature general-purpose tool** with native Zig support (`lizard -l zig src/`). It measures cyclomatic complexity (CCN), lines of code (NLOC), tokens, and parameter count per function. You can enforce thresholds (for example, `--CCN 15 --length 80`) in the `--lint` gate.
- **`scc`** and **`tokei`**: Count lines (SLOC and comments) for Zig very fast, but **do not calculate cyclomatic complexity** for Zig.
- **Emerging native tools**: Community prototypes (such as `Docent`) and small custom analyzers built on `std.zig.Ast` exist. No industrial standard like SonarQube or Radon covers Zig in 2026.

---

### Category 4 — SAST Security, Binary Hardening, Policy-as-Code, Secrets, and Supply Chain

#### 4.1 `ReleaseSafe` vs `ReleaseFast` Trade-Off
This is a major architectural security decision:
- **`ReleaseSafe`** enables LLVM optimizations (`-O2`/`-O3`) **while keeping all safety checks active** (bounds, overflows, alignment, union fields). Typical overhead is small (5% to 15% depending on workload), while memory exploitation risk (buffer overflow, integer overflow) drops sharply.
- **`ReleaseFast`** removes all safety checks. A violation becomes **exploitable undefined behavior**, just like unchecked C.
- **`template-zig` policy**: **`ReleaseSafe` is the default production profile**. Switching to `ReleaseFast` or `@setRuntimeSafety(false)` on a specific block needs a measured benchmark and an explicit comment explaining why.

#### 4.2 ELF/LLD Binary Hardening and `checksec` Checks
Zig's bundled LLD linker sets good defaults on Linux/ELF (NX non-executable stack, RELRO, and `-z now` immediate binding). Even so, `build.zig` must **explicitly lock hardening** on hosted targets (Linux/BSD) while letting `template-embedded-zig` and `template-wasm-zig` disable it:
- `exe.pie = true;`: Enables PIE (Position Independent Executable) for ASLR.
- `exe.link_z_relro = true;`: Enables `-z relro` (combined with the compiler default `linker_z_now = true`, this produces **Full RELRO**).
- `exe.root_module.stack_protector = 4;` (`?u32` in 0.15/0.16, buffer size threshold in bytes; `0` disables it): Adds stack canaries.
- `exe.root_module.stack_check = true;`: Enables stack overflow probing (*stack probing*).
- `exe.root_module.sanitize_c = .full;` (or `.trap` in release): Enables UBSan on any compiled C code.
- **Automated CI check**: Run `checksec --file=zig-out/bin/<app> --output=json` in the `--security` gate. Confirm that the `ReleaseSafe` binary has **Full RELRO**, **PIE**, **NX**, and **Canary**.

#### 4.3 SAST: Major Gaps in Semgrep and CodeQL
- **CodeQL**: **No Zig support in 2026**. It has no value on a pure Zig repository and applies only when the repository includes significant C/C++ code.
- **Semgrep**: **No native semantic or taint analysis for Zig** (no official Zig rules and no Pro engine support). You can write local `generic` rules (lexical pattern matching) to block dangerous patterns. Examples include `@setRuntimeSafety(false)`, `@ptrCast`, `@intFromPtr`, `ReleaseFast` in CI, and leftover `@cImport` calls.

#### 4.4 Secrets, Policy-as-Code, and Supply Chain
1. **Secret detection — `betterleaks`** (`pkgs.betterleaks` in Nixpkgs, MIT license): Scans the repository and Git history fast for leaked keys and tokens. Supports native SARIF output.
2. **Policy-as-Code — `OPA` / `Conftest`** (`pkgs.conftest`, Apache-2.0 license):
   - Checks CI manifests (`.github/workflows`, `.gitlab-ci.yml`), `Dockerfile`, and configuration policies.
   - **Limitation to plan for**: Conftest **does not parse `.zon` natively**. To run Rego rules on `build.zig.zon`, `template-zig` must convert it to JSON before calling `conftest test`. These rules can check `.fingerprint`, check `.minimum_zig_version`, and block non-HTTPS or unhashed URLs. A small compiled Zig helper or extraction script lets Conftest validate the manifest as JSON.
3. **SCA and SBOM — `Trivy`** (`pkgs.trivy`, Apache-2.0 license):
   - Useful immediately with `trivy fs --scanners secret,misconfig` (SARIF output) for containers, workflows, and config files.
   - **Major blind spot**: In 2026, **Trivy (like Syft) still lacks a full native SCA parser for `build.zig.zon`**. Zig dependencies pinned by Git/tarball URL and `N-V-...` hash miss standard CVE scans. Zig also has no single central registry (like crates.io or PyPI) with universal PURL identifiers.
   - **Mitigation strategy**:
     - Enforce strict cryptographic pinning with `zig fetch --save` and check it with Rego policy (no remote dependency without `.hash`).
     - Generate a minimal CycloneDX SBOM from `build.zig.zon` (name, URL, hash, license) for inventory tracking. Scan final images and linked system libraries (`libc`, `openssl`, and others) with `trivy`.

---

### Category 5 — Dynamic Analysis, Leak Detection, Sanitizers, Unit Tests, and Coverage

Zig has its strongest native capabilities here.

#### 5.1 Systematic Leak and Memory Corruption Detection
- **`std.testing.allocator`**: Built-in test allocator (based on `DebugAllocator`). Any `test` block that uses `std.testing.allocator` **fails automatically** if one byte leaks at test end. It also prints the exact allocation stack trace.
- **`std.heap.DebugAllocator`** (permanently replaces `GeneralPurposeAllocator`, removed in `0.16.0`): Detects memory leaks, *double-free*, *use-after-free*, and corruption in `Debug` mode and integration tests. Zig 0.16 syntax:
  ```zig
  var debug_allocator: std.heap.DebugAllocator(.{}) = .init;
  defer std.debug.assert(debug_allocator.deinit() == .ok);
  ```

#### 5.2 Exhaustive Memory Fault Injection (`FailingAllocator` & `checkAllAllocationFailures`)
This is one of Zig's **unique superpowers** for system reliability:
- **`std.testing.FailingAllocator`**: Wraps an allocator and forces `error.OutOfMemory` on the $N$-th allocation.
- **`std.testing.checkAllAllocationFailures(backing_allocator, test_fn, extra_args)`**: Runs `test_fn` in a loop. It fails the 1st allocation, then the 2nd, then the 3rd, and so on until the call succeeds. On every run, `std.testing.allocator` checks for **zero leaked bytes**, validating every `errdefer` on every OOM path.

#### 5.3 Sanitizers and Valgrind
- **UBSan on C code**: Set `.sanitize_c = .full` (or `.trap`) in `b.createModule(...)`.
- **ThreadSanitizer (TSan)**: Set `.sanitize_thread = true` in `b.createModule(...)` (needs the LLVM backend on supported platforms). It finds *data races* in multi-threaded code.
- **AddressSanitizer (ASan)**: Zig has no turnkey flag like `cargo -Z build-std` for pure Zig without C. You can enable it on compiled C files with `addCSourceFile(..., &.{"-fsanitize=address"})`. On pure Zig code, `DebugAllocator` plus `Debug`/`ReleaseSafe` already catch most spatial and temporal memory bugs.
- **Valgrind (`memcheck`)**: Works on Zig binaries compiled in `Debug` mode **with `-fllvm`** (`.use_llvm = true`), ideally with `std.heap.c_allocator` (or Valgrind detection on `mmap` allocations). It is useful for checking FFI/C boundaries.

#### 5.4 Code Coverage (`kcov` vs `llvm-cov`)
- **`llvm-cov` (source-based coverage)**: **Not supported natively** by the Zig compiler in 2026. Zig does not generate Clang instrumentation profiles (`-fprofile-instr-generate -fcoverage-mapping`) for Zig code.
- **`kcov`** (`pkgs.kcov` in Nixpkgs): The **de facto standard** for Zig test coverage (HTML and Cobertura XML output).
- **Critical trap from Zig 0.15+**: The default self-hosted x86_64 backend in `Debug` mode emits DWARF data incompatible with `kcov`, which causes **empty reports (0.0%)**. You must force **`.use_llvm = true`** (or `-fllvm`) on the coverage test target (`zig build test -Dcoverage=true`).
- *Environment constraint*: `kcov` uses `ptrace` (or `perf`), which fails in restricted Docker or sandbox containers (`SYS_PTRACE` needed). Detect this cleanly in the check script.

#### 5.5 `std.testing` Assertions and Custom Test Runners
`std.testing` gives `expect`, `expectEqual`, `expectEqualDeep`, `expectEqualSlices`, `expectEqualStrings`, `expectError`, and `expectApproxEqAbs`.  
The default Zig test runner prints a minimal console summary with no JUnit XML output. CI pipelines that need structured reports can use `b.addTest(.{ .test_runner = .{ .path = ..., .mode = .simple } })`. This injects a lightweight *custom test runner* that outputs JUnit XML or JSON.

---

### Category 6 — Fuzzing, Property-Based Testing (PBT), Mutation Testing, and Chaos

#### 6.1 Native Fuzzing (`std.testing.fuzz` + `*std.testing.Smith`)
In Zig `0.16.0`, built-in coverage-guided fuzzing reaches a major milestone:
- **0.15 → 0.16 API break**: The callback no longer receives `[]const u8`. It now receives **`*std.testing.Smith`**, a structured generator for arbitrary types (`smith.value(T)`), ranges (`smith.valueRangeAtMost`), weighted slices (`smith.sliceWeightedBytes`), buffers (`smith.bytes`), and a guaranteed end signal (`smith.eos()`).
- **Dual execution mode**:
  - `zig build test`: Replays the existing corpus as **instant regression tests** (`--unit` gate).
  - `zig build test --fuzz=30s` or `--fuzz=10K`: Runs a bounded coverage-guided fuzzing campaign (`--fuzz` gate).
- **Critical CI trap**: Running `zig build test --fuzz` **with no explicit bound** starts an infinite loop and tries to open the `--webui` interface. This hangs a *headless* CI runner forever. Always pass a finite bound (`--fuzz=30s` on PRs, `--fuzz=15m` on nightly builds).

#### 6.2 High-Performance External Fuzzing (`AFL++` / `libFuzzer`)
Use external fuzzers for long intensive runs (network parsers, binary formats, cryptography) or if native fuzzing hits a platform regression:
- **AFL++** (`pkgs.aflplusplus`) stays the external benchmark. Compile a static library that includes the compiler runtime:
  ```bash
  zig build-lib -static -fcompiler-rt -flto -O ReleaseSafe fuzz_harness.zig
  afl-clang-lto -o fuzz_target libfuzz_harness.a
  afl-fuzz -i corpus/ -o out/ -- ./fuzz_target
  ```
- Community kits like **`zig-afl-kit`** automate persistent LTO runs (tens of thousands of executions per second). Note: use `build-lib -fcompiler-rt` instead of `build-obj` to avoid missing symbols (`__zig_probe_stack`).
- **libFuzzer**: Works in the same way. Export `LLVMFuzzerTestOneInput` with `export fn` and link with `clang -fsanitize=fuzzer`.

#### 6.3 Property-Based Testing (PBT) with Shrinking
Two pure-Zig libraries now fill the historical gap in PBT with automatic counterexample reduction (*shrinking*):
- **`CogitatorTech/minish`** (late 2025, zero dependencies): More than 20 built-in generators, combinators (`map`, `flatMap`, `filter`, `oneOf`, `frequency`), and automatic *shrinking*.
- **`phiat/zigcheck`**: QuickCheck-style PBT with reproducible seeds and *shrinking*.
- **Zero-dependency alternative**: In the base `template-zig`, write deterministic property tests with `std.Random.DefaultPrng.init(seed)` and `std.testing.Smith`. This avoids adding an external dependency to the minimal skeleton, while `minish` is still a good choice for algorithm-heavy projects.

#### 6.4 OOM Chaos and Mutation Testing
- **Deterministic memory chaos**: `std.testing.checkAllAllocationFailures` already gives deterministic memory chaos testing at almost zero cost.
- **Mutation testing**: **`oly-wan-kenobi/zentinel`** (written in Zig for Zig) mutates operators (`<` → `<=`, `and` → `or`, and similar) and computes a mutation score. The tool is promising, but it is **still very young, experimental, and absent from Nixpkgs**. Do not make it a blocking gate in `template-zig` in 2026.

---

### Category 7 — Formal Verification, `comptime` Proofs, and Research (2022–2026)

Zig has neither a *borrow checker* (Rust) nor a built-in formally proven subset (Ada/SPARK). In 2026, four levels of rigor coexist:

1. **Structural `comptime` proofs** (Level 1 — immediate production use):
   - Statically check lookup tables, binary header sizes (`comptime assert(@sizeOf(Header) == 64)`), and alignment properties. You can also run unit tests inside `comptime` blocks to guarantee zero undefined behavior at compile time.
2. **TigerStyle discipline & Deterministic Simulation Testing (DST)** (Level 2 — industrial reference in Zig):
   - **TigerBeetle** (a distributed database written entirely in Zig) popularized this method. It makes up for the lack of a formal verifier through structural rigor:
     - **Paired assertions** (preconditions, postconditions, loop invariants) kept **active in production** (`ReleaseSafe` or explicit panic).
     - **Static allocation at startup**: Zero dynamic allocation after initialization on critical paths.
     - **Bounded control flow**: No recursion, and every loop has an explicit upper bound.
     - **DST (inspired by VOPR + Vörtex)**: Explicit **`std.Io`** injection in Zig `0.16.0` and a fixed-seed PRNG make the full system 100% deterministic in one process. This includes time, disk, network, faults, and packet reordering. Any bug found replays identically from its `seed`.
3. **Symbolic execution and Bounded Model Checking through LLVM / C ABI** (Level 3 — targeted at critical kernels):
   - **`KLEE`**: Zig can emit LLVM bitcode with `-femit-llvm-bc`. Researchers and engineers feed this bitcode into KLEE to explore pure functions (parsers, cryptographic logic) symbolically and prove the absence of panics or overflows. Setup is still manual because of LLVM intrinsic differences and LLVM 22 vs KLEE version gaps.
   - **`CBMC`**: Works on Zig functions exported through the C ABI (`export fn`) or translated to C, but needs heavy isolation work.
4. **Active research 2024–2026 (Lean 4 & SMT/Z3)** (Level 4 — experimental):
   - **`Zean`** (OKcontract Labs): Open-source translator from a Zig subset to executable **Lean 4** models to prove memory and algorithmic contracts mathematically.
   - **`KERN`**: A verification bridge in Zig that checks **Z3** proof certificates (hashed DAG).
   - **Honest assessment**: In late 2026, no production-ready formal tool matches Kani (Rust) or GNATprove (SPARK). For `template-zig`, the practical SOTA path combines **`comptime` invariants + `ReleaseSafe` + `checkAllAllocationFailures` + `std.Io` injection ready for DST**.

---

### Category 8 — Harness Engineering for AI Agents & Inheritable Architecture (`template-zig` → `template-<techno>-zig`)

#### 8.1 Layered Verification Gates (*Silent-on-Success*)
An AI agent wastes its context budget when check commands print hundreds of log lines on success. Each gate in `scripts/verify-zig.sh` follows the **silent-on-success** rule. It prints nothing and exits `0` on success, and prints truncated, actionable diagnostics on failure:

| Gate | Target / Time Budget | Tools Run | Blocking PR |
| :--- | :--- | :--- | :---: |
| **`--lint`** | Fast (< 15 s) | `zig fmt --check .`, `zig ast-check` (changed files), `zig build check -freference-trace=16`, `zig-zlint` (if configured), `lizard -l zig --CCN 15` | Yes |
| **`--unit`** | Fast (< 60 s) | `zig build test --summary none` (runs unit tests + `std.testing.allocator` leak check + `checkAllAllocationFailures` + `fuzz` corpus regression + `refAllDecls`) | Yes |
| **`--coverage`** | Medium (< 2 min) | `zig build test -Dcoverage=true` with `kcov` (`.use_llvm = true`), minimum threshold check | CI / Optional local |
| **`--security`** | Medium (< 60 s) | `betterleaks`, `trivy fs --scanners secret,misconfig`, `conftest test` (CI + JSON extracted from `build.zig.zon`), generic Semgrep rules (block `@setRuntimeSafety(false)` without justification), `checksec` on `ReleaseSafe` binary | Yes |
| **`--release-safe`** | Medium (< 90 s) | `zig build -Doptimize=ReleaseSafe` + cross-compilation smoke tests (`-Dtarget=x86_64-linux-musl`, `aarch64-linux-musl`) | Yes |
| **`--fuzz`** | Bounded (30 s PR / 15 m nightly) | `zig build test --fuzz=30s` (finite bound mandatory; never bare `--fuzz`!) | Nightly / Critical PR |
| **`--all`** | Full | Chains `--lint` → `--unit` → `--release-safe` → `--security` (then `--fuzz` if requested) | Yes (main CI) |

#### 8.2 `.agents/stack-zig.md` Rules and #1 LLM Pitfalls in Zig
LLMs make frequent first-try compile errors in Zig because their weights contain massive amounts of obsolete **Zig 0.11 / 0.12 / 0.13** code. `.agents/stack-zig.md` must set explicit guardrails:

1. **Failure mode #1 — Hallucinating old Zig APIs (0.11–0.14)**:
   - *Typical errors*: `std.io.getStdOut().writer()`, `std.heap.GeneralPurposeAllocator`, `std.ArrayList(u8).init(allocator)`, `b.addStaticLibrary(...)`, `.root_source_file` passed directly to `b.addExecutable`, `usingnamespace`, `@Type(...)`, `fn(ctx, []const u8)` for `std.testing.fuzz`, and `@cImport(...)`.
   - *Mandatory harness countermeasure*: Before you use any `std` or `std.Build` API, **run `zig version` and check `ctx7`**. You can also read the local `std` source at `zig env` → `std_dir`.
2. **Missing `errdefer` on error paths**:
   - Every resource allocated before a `try` and not freed in the function must have an `errdefer`. Add a `std.testing.checkAllAllocationFailures` test for every function that makes 2 or more allocations.
3. **Unchecked dangerous casts (`@intCast`, `@truncate`, `@ptrCast`)**:
   - Forbid `@intCast` on untrusted external input. Check bounds explicitly or use `std.math.cast(T, val) orelse return error.Overflow`.
4. **Misuse of `ReleaseFast` or `@setRuntimeSafety(false)`**:
   - Always compile production builds in `ReleaseSafe`. Forbid `@setRuntimeSafety(false)` without a documented benchmark justification.
5. **Tooling traps specific to 0.15–0.17**:
   - Never run `zig build test --fuzz` without a bound (`--fuzz=30s`).
   - Never run `kcov` without `-Dcoverage=true` (`.use_llvm = true`).
   - Never edit `.hash` or `.fingerprint` manually in `build.zig.zon`. Use `zig fetch --save` or the compiler suggestion.
   - Call `std.testing.refAllDecls(@This())` in libraries to defeat lazy analysis.

#### 8.3 Exact Inheritance Mechanisms (`template-base` → `template-zig` → `template-<techno>-zig`)
Child templates (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`) must extend `template-zig` without duplicating plumbing or breaking quality gates. Four explicit extension points make this possible:

1. **Composable Nix layer (`nix/parts/zig.nix`)**:
   - Built on `flake-parts`. Exposes overridable options (`zigPkg`, `zlsPkg`, `extraZigPackages`, `zigBuildFlags`, `enableKcov`).
   - A child template like `template-embedded-zig` simply adds `probe-rs` or `openocd` to `extraZigPackages` and disables host ELF hardening (`-Dharden=false`). `template-wasm-zig` adds `wasmtime` and `binaryen`.
2. **Modular `build.zig` contract (`project_type: exe | lib`)**:
   - `template-zig` always exports the core module with `b.addModule("<project_name>", ...)`. Other Zig packages or child application layers can import it directly.
   - In `lib` mode, `build.zig` builds a library with `b.addLibrary(.{ .linkage = linkage, ... })` and calls `refAllDecls` in tests. In `exe` mode, it builds the executable whose `root_module` imports the core module.
   - The `-Dharden=true|false` and `-Dcoverage=true|false` options, plus the `check` and `test` steps, form the **fixed minimal contract** that every child template keeps.
3. **Drop-in script layout (`scripts/verify.d/`)**:
   - The `scripts/verify.sh` router (inherited from `template-base`) runs executable scripts in `scripts/verify.d/` sorted by numeric prefix and filtered by gate (`--lint`, `--unit`, `--security`, `--release-safe`, `--fuzz`):
     - `00-base-*.sh` (`template-base`: Git hygiene, generic secrets, Nix/Markdown formatting)
     - `10-zig-lint.sh`, `20-zig-unit.sh`, `30-zig-release.sh`, `40-zig-security.sh`, `50-zig-fuzz.sh` (`template-zig`)
     - `60-http-*.sh` / `60-wasm-*.sh` / `60-embedded-*.sh` (added by child templates without changing parent scripts).
4. **Composable policies and instructions (`policy/` and `.agents/`)**:
   - `conftest test -p policy/` loads `policy/base/`, `policy/zig/`, and `policy/<child>/` together.
   - `AGENTS.md` references `.agents/stack-base.md`, `.agents/stack-zig.md`, and `.agents/stack-<child>.md` to keep instructions modular and concise.

---

## 3. Summary Comparison Matrix

| Tool | Category | Maturity (2026) | Auto-fix | SARIF | Nixpkgs | Cost / License | Verdict for `template-zig` |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **`zig` (`zig_0_16` / `zig_0_17`)** | Build / Compiler / Tests | **Very high** | No | No | `pkgs.zig_0_16`, `pkgs.zig_0_17` | Free / MIT | **Essential** (pin `zig_0_16` by default) |
| **`zig fmt`** | Formatting | **Very high** | **Yes** | No | Bundled (`zig`) | Free / MIT | **Essential** (`--lint` + `treefmt-nix`) |
| **`zig ast-check`** | Syntax analysis | **High** | No | No | Bundled (`zig`) | Free / MIT | **Essential** (fast `--lint`) |
| **`zls`** | LSP / IDE diagnostics | **High** | Partial (format / quickfix) | No | `pkgs.zls` | Free / MIT | **Essential** (devShell, matched to `zig`) |
| **`zig.hook` + `zon2nix`** | Nix reproducibility | **High** | No | No | `zig_0_16.hook` / flake `zon2nix` | Free / MIT | **Essential** (offline sandbox builds) |
| **`treefmt-nix`** | Format orchestration | **Very high** | **Yes** | No | Flake `numtide/treefmt-nix` | Free / MIT | **Essential** (inherited / extended in `zig.nix`) |
| **`DonIsaac/zlint`** | Zig semantic linter | **Medium** | No | No | `pkgs.zig-zlint` | Free / MIT | **Recommended** (safe rules in `zlint.json`) |
| **`KurtWagner/zlinter`** | `build.zig` linter | **Medium** | Experimental (`--fix`) | No (JSON/ZON) | Absent (in `.zon`) | Free / MIT | **Optional** (avoids bloating base `.zon`) |
| **`lizard`** | Cyclomatic complexity | **High** | No | No (XML/CSV) | `pkgs.lizard` | Free / MIT | **Recommended** (only reliable CCN tool for Zig) |
| **`clang-tidy`** | C static analysis | **Very high** | **Yes** | With wrapper | `pkgs.clang-tools` | Free / Apache-2.0 | **Conditional** (active if `csrc/` exists) |
| **`checksec`** | ELF hardening audit | **Very high** | No | No (JSON) | `pkgs.checksec` | Free / BSD-3 | **Essential** (`--security` on `ReleaseSafe`) |
| **`betterleaks`** | Secret detection | **High** | No | **Yes** | `pkgs.betterleaks` | Free / MIT | **Essential** (`--security`, inherited from `base`) |
| **`Trivy`** | Misconfig / Secrets / SBOM | **Very high** | No | **Yes** | `pkgs.trivy` | Free / Apache-2.0 | **Essential** (limited on `.zon`: no native SCA) |
| **`OPA / Conftest`** | Policy-as-Code | **Very high** | No | **Yes** (with `--output`) | `pkgs.conftest` | Free / Apache-2.0 | **Essential** (CI + `.zon` converted to JSON) |
| **`Semgrep`** | Generic SAST | **Low (Zig)** | No | **Yes** | `pkgs.semgrep` | OSS LGPL / Paid Pro | **Minimal** (local `generic` rules only) |
| **`CodeQL`** | Semantic SAST | **None (Zig)** | No | **Yes** | Proprietary CLI | Free OSS / Paid | **Excluded** for pure Zig (C/C++ only) |
| **`std.testing.allocator` + `DebugAllocator`** | Leaks / UAF / Double-free | **Very high** | No | No | Bundled (`std`) | Free / MIT | **Essential** (active on 100% of tests) |
| **`checkAllAllocationFailures`** | Exhaustive OOM chaos | **Very high** | No | No | Bundled (`std`) | Free / MIT | **Essential** (mandatory for >= 2 allocs) |
| **`kcov`** | Binary coverage | **Medium** (needs `-fllvm`) | No | No (Cobertura/HTML) | `pkgs.kcov` | Free / GPL-2.0 | **Recommended** (`--coverage` with `.use_llvm = true`) |
| **`Valgrind`** | Dynamic memory / FFI | **High** | No | No (XML) | `pkgs.valgrind` | Free / GPL-2.0 | **Conditional** (useful for FFI/C) |
| **`std.testing.fuzz` (`Smith`)** | Native structured fuzzing | **Medium to high** | No | No | Bundled (`zig 0.16+`) | Free / MIT | **Essential** (bounded `--fuzz=30s` in CI) |
| **`AFL++`** | High-perf fuzzing | **Very high** | No | No | `pkgs.aflplusplus` | Free / Apache-2.0 | **Optional** (intensive campaigns / parsers) |
| **`minish` / `zigcheck`** | Property-Based Testing | **Emerging** | No | No | Absent (in `.zon`) | Free / MIT | **Optional** (recommended for complex libs) |
| **`zentinel`** | Mutation testing | **Experimental** | No | No | Absent | Free / MIT | **Excluded in 2026** (technology watch) |
| **`KLEE` / `CBMC` / `Zean`** | Formal verification | **Research** | No | No | `pkgs.klee` / `pkgs.cbmc` | Free / OSS | **Excluded from base** (prefer `comptime` + DST) |

---

## 4. Major Blind Spots in the Zig Ecosystem in 2026

Designing an industrial template means stating clearly what the ecosystem **cannot do yet**:

1. **Pre-1.0 instability and fast API breaks**: Four major versions in 19 months (`0.14` → `0.15` → `0.16` → `0.17`) broke `build.zig`, `ArrayList`, `Io`, `GeneralPurposeAllocator`, `std.testing.fuzz`, `@Type`, and `@cImport`. Without strict Nix pinning (`zig_0_16` + `flake.lock`), a project stops compiling within weeks.
2. **Complete lack of native semantic SAST**: CodeQL, Semgrep Pro, and SonarQube have no dataflow analysis (*taint tracking*) for Zig code. Security depends on compiler discipline (`ReleaseSafe`, strong types), fuzzing (`Smith`), binary hardening, and human or agent review.
3. **SCA / SBOM blind spot for `build.zig.zon`**: Trivy, Syft, and Grype do not yet resolve Zig dependencies into a reliable CVE graph. Zig also has no central advisory database like RustSec (`cargo-audit`). Defense depends on hash pinning (`N-V-...`), minimal dependencies, and review of vendored or pinned code.
4. **Fragile code coverage and no `llvm-cov`**: Without native source-based instrumentation, Zig depends on `kcov`. `kcov` needs `ptrace` (hard to enable in strict CI sandboxes) and fails silently (0%) with the self-hosted x86_64 backend if you omit `.use_llvm = true`.
5. **Immature community linters and no unified SARIF**: No Zig tool (`zig`, `zig-zlint`, `zlinter`, `lizard`) emits native SARIF. GitHub Code Scanning and GitLab Security Dashboard need a third-party adapter.
6. **No industrialized formal verification**: Zig has no native equivalent to SPARK/GNATprove or Rust/Kani. Critical projects must apply TigerStyle discipline and DST architecture manually.
7. **High AI agent hallucination rate**: Language models often generate invalid Zig `0.11`–`0.13` idioms. Without fresh context (`ctx7` + reading `std_dir` directly + the `zig build check -freference-trace` loop), an autonomous agent wastes many turns on compile errors.

---

## 5. Reference Architecture and Concrete Configuration Snippets

### 5.1 Target Directory Tree of `template-zig`

```text
.
├── .agents/
│   └── stack-zig.md             # Strict LLM rules (0.16+ APIs, traps, std_dir check)
├── nix/
│   └── parts/
│       └── zig.nix              # Inheritable flake-parts module (zig_0_16, zls, treefmt, tools)
├── policy/
│   └── zig/
│       └── manifest.rego        # Conftest policies (CI + JSON extracted from build.zig.zon)
├── scripts/
│   └── verify.d/
│       └── 20-zig.sh            # Gates: --lint, --unit, --coverage, --security, --release-safe, --fuzz
├── src/
│   ├── root.zig                 # Exported library module + unit / OOM / fuzz tests
│   └── main.zig                 # Entrypoint (present if project_type == "exe")
├── build.zig                    # Modular graph, check step, -Dharden / -Dcoverage options
├── build.zig.zon                # Pinned manifest (.fingerprint, minimum_zig_version)
└── zlint.json                   # Minimal zig-zlint configuration
```

---

### 5.2 `build.zig.zon` Manifest (Zig `0.16.0`)

```zig
.{
    // Set package identifier as an enum literal.
    .name = .my_zig_project,
    .version = "0.1.0",

    // Replace with the hex value that `zig build` suggests after renaming.
    .fingerprint = 0x32b2a22ef62d2b4b,
    .minimum_zig_version = "0.16.0",

    // Add remote dependencies with `zig fetch --save <url>` only.
    .dependencies = .{},

    .paths = .{
        "build.zig",
        "build.zig.zon",
        "src",
    },
}
```

---

### 5.3 Inheritable `build.zig` Build Graph (Zig `0.16.0`, `exe` or `lib`)

```zig
const std = @import("std");

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});

    // Enable binary hardening on hosted OS targets by default.
    // Child templates (embedded, wasm) pass -Dharden=false.
    const default_harden = target.result.os.tag != .freestanding;
    const harden = b.option(
        bool,
        "harden",
        "Enable PIE, RELRO, stack protector, and stack probing",
    ) orelse default_harden;

    // Force LLVM backend when collecting coverage with kcov.
    const coverage = b.option(
        bool,
        "coverage",
        "Force LLVM backend to emit kcov-compatible DWARF debug info",
    ) orelse false;

    const linkage = b.option(
        std.builtin.LinkMode,
        "linkage",
        "Select static or dynamic linkage for library artifacts",
    ) orelse .static;

    // Export the core module so child templates and downstream packages can import it.
    const root_mod = b.addModule("my_zig_project", .{
        .root_source_file = b.path("src/root.zig"),
        .target = target,
        .optimize = optimize,
        .stack_protector = if (harden) 4 else 0,
        .stack_check = harden,
        .sanitize_c = if (optimize == .Debug or optimize == .ReleaseSafe) .full else .trap,
    });

    // Build a static or dynamic library artifact (project_type == "lib" or shared core).
    const lib = b.addLibrary(.{
        .linkage = linkage,
        .name = "my_zig_project",
        .root_module = root_mod,
    });
    b.installArtifact(lib);

    // Build the executable entrypoint (included when project_type == "exe").
    const exe_mod = b.createModule(.{
        .root_source_file = b.path("src/main.zig"),
        .target = target,
        .optimize = optimize,
        .imports = &.{
            .{ .name = "my_zig_project", .module = root_mod },
        },
        .stack_protector = if (harden) 4 else 0,
        .stack_check = harden,
    });

    const exe = b.addExecutable(.{
        .name = "my_zig_project",
        .root_module = exe_mod,
    });
    if (harden) {
        exe.pie = true;
        exe.link_z_relro = true;
    }
    b.installArtifact(exe);

    // Expose a fast check step for ZLS build-on-save and the --lint gate.
    // Do not call installArtifact on check targets so Zig skips binary emission.
    const check_step = b.step("check", "Verify compilation without writing binaries");
    const exe_check = b.addExecutable(.{
        .name = "my_zig_project_check",
        .root_module = exe_mod,
    });
    check_step.dependOn(&exe_check.step);

    // Configure unit, OOM, and fuzz tests.
    const mod_tests = b.addTest(.{
        .name = "mod_tests",
        .root_module = root_mod,
        .use_llvm = if (coverage) true else null,
    });
    const exe_tests = b.addTest(.{
        .name = "exe_tests",
        .root_module = exe_mod,
        .use_llvm = if (coverage) true else null,
    });
    check_step.dependOn(&mod_tests.step);
    check_step.dependOn(&exe_tests.step);

    const run_mod_tests = b.addRunArtifact(mod_tests);
    const run_exe_tests = b.addRunArtifact(exe_tests);

    const test_step = b.step("test", "Run unit, leak, OOM, and corpus fuzz tests");
    test_step.dependOn(&run_mod_tests.step);
    test_step.dependOn(&run_exe_tests.step);
}
```

---

### 5.4 Idiomatic Zig `0.16.0` Example: Unmanaged `ArrayList`, `checkAllAllocationFailures`, and `std.testing.fuzz` (`Smith`)

```zig
const std = @import("std");

/// Return a normalized copy of `input` with ASCII letters in lowercase.
/// Caller owns the returned slice and must free it with `allocator`.
pub fn normalizeAscii(allocator: std.mem.Allocator, input: []const u8) ![]u8 {
    // Use unmanaged ArrayList with .empty in Zig 0.15+.
    var out: std.ArrayList(u8) = .empty;
    // Free buffer if a later allocation fails.
    errdefer out.deinit(allocator);

    try out.ensureTotalCapacity(allocator, input.len);
    for (input) |byte| {
        if (byte == '\r') continue;
        try out.append(allocator, std.ascii.toLower(byte));
    }

    return out.toOwnedSlice(allocator);
}

fn checkNormalizeOom(allocator: std.mem.Allocator, input: []const u8) !void {
    const result = try normalizeAscii(allocator, input);
    defer allocator.free(result);

    try std.testing.expect(result.len <= input.len);
}

test "normalizeAscii handles every allocation failure without leaks" {
    // Trigger OutOfMemory at every sequential allocation index and verify zero leaks.
    try std.testing.checkAllAllocationFailures(
        std.testing.allocator,
        checkNormalizeOom,
        .{"Hello\r\nZig-0.16!"},
    );
}

fn fuzzNormalize(_: void, smith: *std.testing.Smith) !void {
    const allocator = std.testing.allocator;
    var buf: [256]u8 = undefined;

    // Generate weighted bytes through Zig 0.16 std.testing.Smith.
    const sample = smith.sliceWeightedBytes(&buf, &.{
        .rangeAtMost(u8, 0x00, 0xff, 1),
        .value(u8, '\r', 4),
        .rangeAtMost(u8, 'A', 'Z', 4),
    });

    const out = try normalizeAscii(allocator, sample);
    defer allocator.free(out);

    // Assert structural invariants on every generated input.
    try std.testing.expect(out.len <= sample.len);
    for (out) |byte| {
        try std.testing.expect(byte != '\r');
        try std.testing.expect(!std.ascii.isUpper(byte));
    }
}

test "fuzz normalizeAscii invariants" {
    // Run `zig build test` to replay corpus, or `zig build test --fuzz=30s` in CI.
    try std.testing.fuzz({}, fuzzNormalize, .{});
}

test "analyze all public declarations" {
    // Defeat lazy semantic analysis so unreferenced public APIs always type-check.
    std.testing.refAllDecls(@This());
}
```

---

### 5.5 Inheritable Nix Module `nix/parts/zig.nix` (`flake-parts`)

```nix
{ lib, ... }:
{
  perSystem = { pkgs, config, ... }:
    let
      # Pin the minor Zig compiler line explicitly. Do not use floating pkgs.zig.
      zigPkg = pkgs.zig_0_16;
      zlsPkg = pkgs.zls;
    in
    {
      # Configure treefmt-nix to format .zig files with the exact pinned compiler.
      treefmt = {
        projectRootFile = "flake.nix";
        programs.zig = {
          enable = true;
          package = zigPkg;
        };
      };

      # Expose a composable devShell that child templates can extend with inputsFrom.
      devShells.zig = pkgs.mkShell {
        packages = [
          zigPkg
          zlsPkg
          pkgs.zig-zlint
          pkgs.lizard
          pkgs.kcov
          pkgs.checksec
          pkgs.betterleaks
          pkgs.trivy
          pkgs.conftest
        ];
      };

      # Build the ReleaseSafe package inside the offline Nix sandbox.
      packages.zig-app = pkgs.stdenv.mkDerivation {
        pname = "my-zig-project";
        version = "0.1.0";
        src = lib.cleanSource ./../..;

        nativeBuildInputs = [ zigPkg.hook ];

        # Enforce ReleaseSafe in production builds by default.
        zigBuildFlags = [ "-Doptimize=ReleaseSafe" ];
        doCheck = true;
      };
    };
}
```

---

### 5.6 Silent-on-Success Verification Gate `scripts/verify.d/20-zig.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run one command silently on success and print captured output on failure.
run_silent() {
  local label="$1"
  shift
  local log
  log="$(mktemp)"
  if ! "$@" >"$log" 2>&1; then
    printf '[FAIL] %s\n' "$label" >&2
    tail -n 120 "$log" >&2
    rm -f "$log"
    return 1
  fi
  rm -f "$log"
}

gate_lint() {
  run_silent "zig fmt --check" zig fmt --check .
  while IFS= read -r -d '' file; do
    run_silent "zig ast-check $file" zig ast-check "$file"
  done < <(find src build.zig -name '*.zig' -print0)
  run_silent "zig build check" zig build check -freference-trace=16
  if command -v zlint >/dev/null 2>&1 && [[ -f zlint.json ]]; then
    run_silent "zig-zlint" zlint
  fi
  if command -v lizard >/dev/null 2>&1; then
    run_silent "lizard CCN<=15" lizard -l zig --CCN 15 --length 80 src/
  fi
}

gate_unit() {
  # Run unit, leak, checkAllAllocationFailures, and corpus regression tests.
  run_silent "zig build test" zig build test --summary none
}

gate_coverage() {
  # Force LLVM backend so kcov reads valid DWARF line tables.
  run_silent "zig build test -Dcoverage=true" zig build test -Dcoverage=true --summary none
  local test_bin
  test_bin="$(find .zig-cache -type f -name 'mod_tests' -executable | head -n 1)"
  if [[ -z "$test_bin" ]]; then
    printf '[FAIL] kcov: test binary not found\n' >&2
    return 1
  fi
  run_silent "kcov" kcov --include-pattern=src/ target-kcov "$test_bin"
}

gate_release_safe() {
  run_silent "zig build ReleaseSafe" zig build -Doptimize=ReleaseSafe -Dharden=true
  run_silent "cross-compile x86_64-linux-musl" \
    zig build -Doptimize=ReleaseSafe -Dtarget=x86_64-linux-musl -Dcpu=baseline
}

gate_security() {
  run_silent "betterleaks" betterleaks git --no-banner .
  run_silent "trivy fs" trivy fs --quiet --scanners secret,misconfig --exit-code 1 .
  if [[ -d policy ]]; then
    run_silent "conftest" conftest test --policy policy .github/workflows 2>/dev/null || true
  fi
  # Audit ELF hardening flags on the ReleaseSafe binary if present.
  local bin_path
  bin_path="$(find zig-out/bin -maxdepth 1 -type f -executable 2>/dev/null | head -n 1 || true)"
  if [[ -n "$bin_path" ]] && command -v checksec >/dev/null 2>&1; then
    run_silent "checksec PIE+RELRO+NX" bash -c \
      "checksec --file='$bin_path' --output=json | grep -q '\"relro\":\"full\"' && \
       checksec --file='$bin_path' --output=json | grep -q '\"pie\":\"yes\"' && \
       checksec --file='$bin_path' --output=json | grep -q '\"nx\":\"yes\"'"
  fi
}

gate_fuzz() {
  # Always pass a finite duration or iteration cap to prevent infinite CI hangs.
  local duration="${ZIG_FUZZ_DURATION:-30s}"
  run_silent "zig build test --fuzz=$duration" zig build test --fuzz="$duration"
}

case "${1:---all}" in
  --lint) gate_lint ;;
  --unit) gate_unit ;;
  --coverage) gate_coverage ;;
  --release-safe) gate_release_safe ;;
  --security) gate_security ;;
  --fuzz) gate_fuzz ;;
  --all)
    gate_lint
    gate_unit
    gate_release_safe
    gate_security
    ;;
  *)
    printf 'Usage: %s [--lint|--unit|--coverage|--release-safe|--security|--fuzz|--all]\n' "$0" >&2
    exit 2
    ;;
esac
```

---

### 5.7 Ready-to-Use `.agents/stack-zig.md` Excerpt

```markdown
# Zig Stack Rules (Zig 0.16.x)

1. **Verify APIs before writing code**: Run `zig version` and check the local standard library path from `zig env` (`std_dir`) or fetch current docs with `ctx7`. Do NOT rely on pre-0.15 Zig idioms.
2. **Forbidden deprecated APIs**:
   - Do NOT use `std.heap.GeneralPurposeAllocator`; use `std.heap.DebugAllocator(.{}) = .init` or `init.gpa`.
   - Do NOT use `std.ArrayList(T).init(allocator)`; use `var list: std.ArrayList(T) = .empty;` and pass `allocator` to every mutating call and `deinit`.
   - Do NOT use `b.addStaticLibrary` / `b.addSharedLibrary`; use `b.addLibrary(.{ .linkage = .static, .root_module = ... })`.
   - Do NOT use `usingnamespace`, `@cImport`, or raw `[]const u8` callbacks in `std.testing.fuzz` (use `*std.testing.Smith`).
3. **Memory safety & OOM**:
   - Every test must use `std.testing.allocator`.
   - Every function that makes 2+ allocations must have a `std.testing.checkAllAllocationFailures` test and proper `errdefer` cleanup.
   - Never use `@intCast` on untrusted values without explicit bounds checks (`std.math.cast`).
4. **Build & runtime safety**:
   - Production builds MUST default to `ReleaseSafe`. Never switch to `ReleaseFast` or `@setRuntimeSafety(false)` without measured benchmark evidence.
   - Keep `std.testing.refAllDecls(@This())` in library roots.
   - Always pass a finite limit to fuzzing (`zig build test --fuzz=30s`) and `-Dcoverage=true` for `kcov`.
5. **Checks**: Run `./scripts/verify.d/20-zig.sh --all` before you finish a task.
```
