# Plan d'implémentation — `template-zig`

> Basé sur l'état de l'art [docs/STATE_OF_THE_ART.md](docs/STATE_OF_THE_ART.md), sur le socle de *harness engineering* (`template-base`) et sur les conventions établies par `template-ansible` et `nix-template`.

## 1. Objectif et contrat d'héritage (3 couches)

`template-zig` est un template Copier strict pour tout projet **Zig moderne (`0.16` épinglé par défaut, `0.17` en option)** (`exe` ou `lib`) :

- **Hérite de `template-base`** par superposition Copier sans submodule et avec **zéro conflit de fichiers**.
- **Est héritable par des templates spécialisés** (`template-http-zig`, `template-embedded-zig`, `template-wasm-zig`) via des points d'extension additifs dédiés.

| Couche | Fichier de réponses Copier | Rôle |
|---|---|---|
| 1. `template-base` | `.copier-answers.yml` | Harness générique (AGENTS, hooks, worktrees, `verify.sh`) |
| 2. `template-zig` | `.copier-answers.zig.yml` | Zig/ZLS épinglés Nix `flake-parts`, `build.zig` modulaire, `ReleaseSafe`, OOM/fuzz, `kcov`, `checksec` |
| 3. `template-<techno>-zig` | `.copier-answers.<techno>-zig.yml` | Extensions domaine (`probe-rs` embarqué, `wasmtime`/`binaryen`, HTTP/DST, politiques dédiées) |

### Mécanismes d'héritabilité garantis
1. **Nix `flake-parts` modulaire (`nix/parts/`)** : `flake.nix` charge automatiquement `nix/parts/*.nix` (`00-harness.nix`, `10-zig.nix`, puis `20-<techno>.nix`). `10-zig.nix` épingle explicitement `pkgs.zig_0_16` + `pkgs.zls_0_16` (ou `zig_0_17` + `zls_0_17` selon `zig_version`) et force `treefmt.programs.zig.package` sur la même version — jamais le pointeur flottant `pkgs.zig`.
2. **Contrat `build.zig` modulaire** :
   - Exporte systématiquement le module métier via `b.addModule("{{ zig_module_name }}", ...)` pour consommation par des projets ou templates enfants.
   - Expose des options standards stables : `-Dharden=true|false` (durcissement ELF/PIE/RELRO/stack-protector activé par défaut hors `.freestanding`) et `-Dcoverage=true|false` (force `.use_llvm = true` pour `kcov`).
   - Expose des étapes immuables : `zig build check` (analyse sémantique rapide partagée avec ZLS *build-on-save* sans émission de binaire), `zig build test`, `zig build`.
3. **Hooks de vérification additifs (`scripts/verify.d/{lint,unit,security,deep}/*.sh`)** et **politiques extensibles (`policy/*.rego`, `policy/semgrep-*.yml`)**.
4. **Règles agent & ignore sans collision** : `.agents/stack-zig.md` (contre le piège LLM n° 1 : hallucination d'anciennes API Zig 0.11–0.14 en imposant `zig version` + vérification `ctx7` / `zig env` `std_dir`) et `.gitignore.d/10-zig.ignore` (synchronisé dans `.git/info/exclude`).
5. **Option `include_starter_code`** (`bool`, défaut `true`) : permet à un template enfant de poser son propre squelette `src/` sans collision.

## 2. Variables Copier (`copier.yml`)

- `_subdirectory: template`
- `_templates_suffix: .jinja`
- `_answers_file: .copier-answers.zig.yml`
- `project_type`: `exe` | `lib` (défaut `exe`)
- `project_name`: `str` validé `^[a-z][a-z0-9_-]*$`
- `zig_module_name`: `str` validé `^[a-z][a-z0-9_]*$` (identifiant Zig `build.zig.zon`)
- `project_description`: `str`
- `author`: `str` (défaut `Pythonpoison48`)
- `license`: `str` (défaut `MIT`)
- `default_branch`: `str` (défaut `main`)
- `zig_version`: `"0.16"` | `"0.17"` (défaut `"0.16"`)
- `include_starter_code`: `bool` (défaut `true`)
- `ci_provider`: `both` | `github` | `gitlab` | `none` (défaut `both`)
- `binary_cache`: `cachix` | `attic` | `harmonia` | `niks3` | `none` (défaut `cachix`)

## 3. Arborescence du dépôt et des fichiers générés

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
    ├── src/                                      (si include_starter_code)
    │   ├── root.zig.jinja                        (module cœur + comptime + OOM + fuzz + refAllDecls)
    │   └── main.zig.jinja                        (si project_type == exe, adapté à zig_version)
    ├── policy/
    │   ├── zig.rego.jinja
    │   └── semgrep-zig.yml
    ├── scripts/
    │   ├── check-nixf.sh
    │   ├── check-zon.py                          (extraction JSON de build.zig.zon pour Conftest)
    │   ├── verify-zig.sh.jinja
    │   └── verify.d/{lint,unit,security,deep}/.gitkeep
    ├── .github/                                  (si ci_provider in [github, both])
    │   ├── zizmor.yml
    │   ├── actions/setup-nix-zig/action.yml.jinja
    │   └── workflows/{ci,lint,unit,security,deep}-zig.yml.jinja
    └── .gitlab-ci.yml + .gitlab/ci/zig-*.yml     (si ci_provider in [gitlab, both])
```

## 4. Couches de *quality gates* (`./scripts/verify-zig.sh`)

Toutes les portes appliquent la règle du **succès silencieux** et `NIX_ABORT_ON_WARN=true`.

1. **`--lint`** :
   - Socle Nix/Shell/YAML/CI (`nix fmt -- --fail-on-change` incluant `zig fmt`, `nixfmt --strict`, `shfmt`, `taplo`; `statix`, `deadnix --fail`, `check-nixf.sh`, `flake-checker`, `shellcheck --severity=style`, `yamllint -s`, `betterleaks dir . --redact`, `gitlab-ci` schema, `actionlint`, `zizmor --persona=pedantic`).
   - Statique Zig : `zig fmt --check .`, `zig ast-check` sur tous les `.zig`, `zig build check -freference-trace=16`, `zlint` (`pkgs.zig-zlint`, si compatible avec la version Zig choisie), `lizard -l zig -C 15` (complexité cyclomatique).
   - Hooks `scripts/verify.d/lint/*.sh`.
2. **`--unit`** :
   - `zig build test --summary none` exécutant : tests unitaires sous `std.testing.allocator` (détection automatique de fuites), tests exhaustifs d'échecs d'allocation `std.testing.checkAllAllocationFailures`, couverture d'analyse paresseuse `std.testing.refAllDecls(@This())`, tests `comptime` et rejeu de régression des cibles `std.testing.fuzz`.
   - Build `ReleaseSafe` durci (`zig build -Doptimize=ReleaseSafe -Dharden=true`) + test fumée de cross-compilation (`-Dtarget=x86_64-linux-musl -Dcpu=baseline`).
   - Hooks `scripts/verify.d/unit/*.sh`.
3. **`--security`** :
   - Audit binaire ELF du livrable `ReleaseSafe` (si `project_type == exe`) via `checksec --format=json` + validation `conftest test --policy policy` (Full RELRO, PIE, NX, Stack Canary).
   - Audit de `build.zig.zon` converti en JSON via `scripts/check-zon.py` puis validé par `conftest test --policy policy` (présence `fingerprint`, `minimum_zig_version`, absence de dépendances non hachées).
   - `semgrep` sur `policy/semgrep-*.yml` (interdiction `@setRuntimeSafety(false)` hors dérogation documentée, `unreachable` dangereux, appels C non sûrs).
   - `trivy fs` (secrets, misconfig, SBOM CycloneDX de base `sbom-zig.cdx.json`).
   - Hooks `scripts/verify.d/security/*.sh`.
4. **`--deep`** (alias `--fuzz` / `--coverage`) :
   - Campagne bornée de fuzzing natif (`zig build test --fuzz=5s` ou mode compatible selon version Zig exacte vérifiée lors de l'implémentation).
   - Couverture `kcov` via build `-Dcoverage=true` (forçant `.use_llvm = true` pour éviter les rapports à 0 % du backend x86_64 self-hosted) lorsque `ptrace` est autorisé dans l'environnement.
   - Hooks `scripts/verify.d/deep/*.sh`.
5. **`--all`** : exécute `--lint`, `--unit`, `--security`, `--deep`.

## 5. Paquets Nix vérifiés (`nixos-unstable`)

- `00-harness.nix` : socle commun (18 outils vérifiés).
- `10-zig.nix` : `zig_0_16` + `zls_0_16` (ou `zig_0_17` + `zls_0_17` selon `zig_version`), `zig-zlint` (attention : jamais `pkgs.zlint` qui est le linter X.509 !), `python3Packages.lizard`, `kcov`, `checksec`, `valgrind`, `zon2nix`, `python3`.
- `treefmt` : `programs.nixfmt` (`strict = true`), `programs.shfmt`, `programs.taplo`, `programs.zig` (avec `package = zigPkg;`).

## 6. Plan de tests et validation (`tests/test_template.py`)

1. Rendu `exe` (`zig_version=0.16`, `ci_provider=both`) et vérification complète (`build.zig`, `build.zig.zon`, `src/root.zig`, `src/main.zig`).
2. Rendu `lib` (`zig_version=0.16`, `ci_provider=none`) et vérification de l'absence de `src/main.zig` et CI.
3. Rendu `exe` (`zig_version=0.17`, `ci_provider=none`) et rendu `include_starter_code=false`.
4. **Test de superposition 2 couches** (`template-base` + `template-zig`, zéro conflit).
5. **Test d'héritage 3 couches** : ajout simulé d'un enfant (`nix/parts/20-http.nix`, `scripts/verify.d/lint/50-http.sh`, `policy/http.rego`, `.agents/stack-http.md`, `.gitignore.d/20-http.ignore`) + exécution réelle `nix flake update`, `nix flake check`, `./scripts/verify-zig.sh --lint`, `--unit`, `--security`.
