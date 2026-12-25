{ inputs, lib, ... }: {
  options.perSystem = inputs.flake-parts.lib.mkPerSystemOption (
    { pkgs, ... }: {
      options.harness = {
        mkShell = lib.mkOption {
          type = lib.types.functionTo lib.types.package;
          default = pkgs.mkShellNoCC;
          description = "Shell builder function used to construct devShells.default.";
        };

        packages = lib.mkOption {
          type = lib.types.listOf lib.types.package;
          default = [ ];
          description = "Packages added to devShells.default.";
        };

        nativeBuildInputs = lib.mkOption {
          type = lib.types.listOf lib.types.package;
          default = [ ];
          description = "Native build inputs added to devShells.default.";
        };

        buildInputs = lib.mkOption {
          type = lib.types.listOf lib.types.package;
          default = [ ];
          description = "Build inputs added to devShells.default.";
        };

        env = lib.mkOption {
          type = lib.types.attrsOf lib.types.str;
          default = { };
          description = "Environment variables exported in devShells.default.";
        };

        shellHook = lib.mkOption {
          type = lib.types.lines;
          default = "";
          description = "Shell hook fragments executed when entering devShells.default.";
        };

        hardeningDisable = lib.mkOption {
          type = lib.types.listOf lib.types.str;
          default = [ ];
          description = "Hardening flags disabled in devShells.default.";
        };
      };
    }
  );

  config.perSystem =
    { config, pkgs, ... }:
    let
      # Work around nixpkgs-unstable tomli 2.5.0 vs semgrep tomli~=2.4.0 constraint.
      semgrepPkg =
        if pkgs.semgrep ? overridePythonAttrs then
          pkgs.semgrep.overridePythonAttrs (old: {
            pythonRelaxDeps = (old.pythonRelaxDeps or [ ]) ++ [ "tomli" ];
          })
        else
          pkgs.semgrep;
    in
    {
      harness = {
        packages = [
          pkgs.actionlint
          pkgs.betterleaks
          pkgs.check-jsonschema
          pkgs.conftest
          pkgs.deadnix
          pkgs.flake-checker
          pkgs.jq
          pkgs.lefthook
          pkgs.nixf
          pkgs.nixfmt
          semgrepPkg
          pkgs.shellcheck
          pkgs.shfmt
          pkgs.statix
          pkgs.taplo
          pkgs.trivy
          pkgs.yamllint
          pkgs.zizmor
        ];

        shellHook = ''
          if [[ "''${LD_LIBRARY_PATH:-}" == *"/gnu/store/"* ]]; then
            unset LD_LIBRARY_PATH
          fi

          if [ -d .git ] && [ -d .gitignore.d ]; then
            _exclude=".git/info/exclude"
            _start="# >>> template-gitignore.d >>>"
            _end="# <<< template-gitignore.d <<<"
            mkdir -p .git/info
            touch "$_exclude"
            _base="$(mktemp)"
            _next="$(mktemp)"
            ${pkgs.gawk}/bin/awk -v s="$_start" -v e="$_end" '
              $0 == s { skip = 1; next }
              $0 == e { skip = 0; next }
              !skip { print }
            ' "$_exclude" > "$_base"
            {
              cat "$_base"
              printf '%s\n' "$_start"
              for _f in .gitignore.d/*.ignore; do
                [ -f "$_f" ] || continue
                printf '# source: %s\n' "$_f"
                cat "$_f"
                printf '\n'
              done
              printf '%s\n' "$_end"
            } > "$_next"
            if ! ${pkgs.diffutils}/bin/cmp -s "$_next" "$_exclude"; then
              mv "$_next" "$_exclude"
            else
              rm -f "$_next"
            fi
            rm -f "$_base"
            unset _exclude _start _end _base _next _f
          fi

          if [ -d .git ] && [ -f lefthook.yml ]; then
            lefthook install >/dev/null 2>&1 || true
          fi
        '';
      };

      devShells.default = config.harness.mkShell {
        inherit (config.harness)
          packages
          nativeBuildInputs
          buildInputs
          env
          shellHook
          hardeningDisable
          ;
      };

      treefmt = {
        projectRootFile = "flake.nix";

        settings.global.excludes = [
          ".copier-answers*.yml"
          ".zig-cache/**"
          "zig-out/**"
          "kcov-out/**"
          "flake.lock"
          "lefthook.yml"
          "scripts/new-worktree.sh"
          "scripts/verify.sh"
          "*.sarif"
          "*.cdx.json"
        ];

        programs = {
          nixfmt = {
            enable = true;
            strict = true;
          };

          shfmt = {
            enable = true;
            indent_size = 2;
            simplify = true;
          };

          taplo.enable = true;
        };
      };

      checks = {
        statix = pkgs.runCommand "check-statix" { } ''
          ${pkgs.statix}/bin/statix check ${inputs.self}
          touch "$out"
        '';

        deadnix = pkgs.runCommand "check-deadnix" { } ''
          ${pkgs.deadnix}/bin/deadnix --fail ${inputs.self}
          touch "$out"
        '';

        nixf-tidy =
          pkgs.runCommand "check-nixf-tidy"
            {
              nativeBuildInputs = [
                pkgs.jq
                pkgs.nixf
              ];
            }
            ''
              cd ${inputs.self}
              bash ./scripts/check-nixf.sh
              touch "$out"
            '';
      };
    };
}
