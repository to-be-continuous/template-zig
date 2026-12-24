#!/usr/bin/env python3
"""Render template-zig variants and verify 2-layer overlay, 3-layer inheritance, and Nix gates."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_BASE_ROOT = TEMPLATE_ROOT.parent / "template-base"


def clean_env() -> dict[str, str]:
    """Return environment without Guix LD_LIBRARY_PATH entries that conflict with Nix binaries."""
    env = os.environ.copy()
    ld_path = env.get("LD_LIBRARY_PATH", "")
    if "/gnu/store/" in ld_path:
        env.pop("LD_LIBRARY_PATH", None)
    return env


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a subprocess and raise with stdout/stderr on failure."""
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=clean_env(),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}) in {cwd}: {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def is_clean_git_tree(repo: Path) -> bool:
    """Return True when the Git repository has no uncommitted changes."""
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo,
        env=clean_env(),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0 and proc.stdout.strip() == ""


def copier_copy(src: Path, dest: Path, data: dict[str, str | bool]) -> None:
    """Copy a Copier template into dest with explicit answers."""
    cmd = ["copier", "copy", "--defaults", "--force"]
    if is_clean_git_tree(src):
        cmd.append("--vcs-ref=HEAD")
    for key, val in data.items():
        rendered_val = "true" if val is True else ("false" if val is False else str(val))
        cmd.extend(["-d", f"{key}={rendered_val}"])
    cmd.extend([str(src), str(dest)])
    run(cmd, cwd=src)


def list_rel_files(root: Path) -> set[str]:
    """Return all relative file paths under root (excluding .git)."""
    result: set[str] = set()
    for path in root.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.is_file():
            result.add(path.relative_to(root).as_posix())
    return result


def assert_common_layout(root: Path) -> None:
    """Verify files present in every template-zig render."""
    required = [
        ".agents/stack-zig.md",
        ".copier-answers.zig.yml",
        ".envrc",
        ".gitignore.d/10-zig.ignore",
        ".yamllint.yml",
        "LICENSE",
        "README.md",
        "build.zig",
        "build.zig.zon",
        "flake.nix",
        "nix/parts/00-harness.nix",
        "nix/parts/10-zig.nix",
        "policy/zig.rego",
        "policy/semgrep-zig.yml",
        "scripts/check-nixf.sh",
        "scripts/check-zon.py",
        "scripts/verify-zig.sh",
        "scripts/verify.d/lint/.gitkeep",
        "scripts/verify.d/unit/.gitkeep",
        "scripts/verify.d/security/.gitkeep",
        "scripts/verify.d/deep/.gitkeep",
        "statix.toml",
        "zlint.json",
    ]
    for rel in required:
        assert (root / rel).is_file(), f"Missing common file: {rel}"


def assert_exe_both_layout(root: Path) -> None:
    """Verify Variant 1: exe + 0.16 + ci_provider=both."""
    assert_common_layout(root)
    extra = [
        "src/root.zig",
        "src/main.zig",
        ".github/zizmor.yml",
        ".github/actions/setup-nix-zig/action.yml",
        ".github/workflows/ci-zig.yml",
        ".github/workflows/lint-zig.yml",
        ".github/workflows/unit-zig.yml",
        ".github/workflows/security-zig.yml",
        ".github/workflows/deep-zig.yml",
        ".gitlab-ci.yml",
        ".gitlab/ci/zig-base.yml",
        ".gitlab/ci/zig-lint.yml",
        ".gitlab/ci/zig-unit.yml",
        ".gitlab/ci/zig-security.yml",
        ".gitlab/ci/zig-deep.yml",
    ]
    for rel in extra:
        assert (root / rel).is_file(), f"Missing exe/both file: {rel}"
    nix_zig = (root / "nix/parts/10-zig.nix").read_text(encoding="utf-8")
    assert "pkgs.zig_0_16" in nix_zig and "pkgs.zls_0_16" in nix_zig
    assert "pkgs.zig;" not in nix_zig


def assert_lib_none_layout(root: Path) -> None:
    """Verify Variant 2: lib + 0.16 + ci_provider=none."""
    assert_common_layout(root)
    assert (root / "src/root.zig").is_file(), "Missing src/root.zig in lib mode"
    assert not (root / "src/main.zig").exists(), "src/main.zig must not exist in lib mode"
    assert not (root / ".github").exists(), ".github/ must not exist when ci_provider=none"
    assert not (root / ".gitlab").exists(), ".gitlab/ must not exist when ci_provider=none"
    assert not (root / ".gitlab-ci.yml").exists(), ".gitlab-ci.yml must not exist when ci_provider=none"


def assert_exe_017_layout(root: Path) -> None:
    """Verify Variant 3: exe + 0.17 + ci_provider=none."""
    assert_common_layout(root)
    assert (root / "src/root.zig").is_file()
    assert (root / "src/main.zig").is_file()
    nix_zig = (root / "nix/parts/10-zig.nix").read_text(encoding="utf-8")
    assert "pkgs.zig_0_17" in nix_zig and "pkgs.zls_0_17" in nix_zig
    zon = (root / "build.zig.zon").read_text(encoding="utf-8")
    assert '"0.17.0"' in zon
    build_zig = (root / "build.zig").read_text(encoding="utf-8")
    assert "addPassthruArgs" in build_zig


def assert_no_starter_layout(root: Path) -> None:
    """Verify Variant 4: include_starter_code=false."""
    assert_common_layout(root)
    assert not (root / "src").exists(), "src/ must not exist when include_starter_code=false"


def inject_child_http_layer(root: Path) -> None:
    """Simulate a 3rd-layer child template (template-http-zig) using additive extension points."""
    (root / "nix/parts/20-http.nix").write_text(
        """{
  perSystem = { pkgs, ... }: {
    harness = {
      packages = [ pkgs.curl ];
      env.HTTP_CHILD_ACTIVE = "1";
    };
  };
}
""",
        encoding="utf-8",
    )

    hook_path = root / "scripts/verify.d/lint/50-http.sh"
    hook_path.write_text(
        """#!/usr/bin/env bash
set -euo pipefail

if [[ ${HTTP_CHILD_ACTIVE:-} != "1" ]]; then
  echo "HTTP_CHILD_ACTIVE env var missing from nix/parts/20-http.nix"
  exit 1
fi
command -v curl >/dev/null 2>&1
""",
        encoding="utf-8",
    )
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    (root / "policy/http.rego").write_text(
        """package main

import rego.v1

deny contains msg if {
\tis_object(input)
\tinput.kind == "build_zig_zon"
\tnot is_string(input.version)
\tmsg := "HTTP child policy requires string .version in build.zig.zon."
}
""",
        encoding="utf-8",
    )

    (root / "policy/semgrep-http.yml").write_text(
        """rules:
  - id: http-zig-no-insecure-bind
    languages: [generic]
    severity: ERROR
    message: Do not hardcode plaintext http://example.invalid endpoints in Zig code.
    patterns:
      - pattern-regex: 'http://example\\.invalid'
    paths:
      include:
        - "*.zig"
      exclude:
        - "policy/"
        - ".zig-cache/"
        - "zig-out/"
""",
        encoding="utf-8",
    )

    (root / ".agents/stack-http.md").write_text(
        "# Stack Rules — HTTP Zig Extension\n\n- Keep all handlers non-blocking via `std.Io`.\n",
        encoding="utf-8",
    )

    (root / ".gitignore.d/20-http.ignore").write_text(
        ".http-cache/\n",
        encoding="utf-8",
    )


def init_git_and_lock(target: Path, shared_lock: Path | None) -> Path:
    """Initialize a Git repo, generate or reuse flake.lock, and stage all files."""
    run(["git", "init", "-b", "main"], cwd=target)
    run(["git", "config", "user.name", "CI"], cwd=target)
    run(["git", "config", "user.email", "ci@example.invalid"], cwd=target)
    if shared_lock is not None and shared_lock.is_file():
        shutil.copy2(shared_lock, target / "flake.lock")
        run(["git", "add", "."], cwd=target)
        run(["git", "commit", "-q", "-m", "chore: initial render"], cwd=target)
        return target / "flake.lock"
    run(["git", "add", "."], cwd=target)
    run(["nix", "flake", "update"], cwd=target)
    run(["git", "add", "flake.lock"], cwd=target)
    run(["git", "commit", "-q", "-m", "chore: initial render"], cwd=target)
    return target / "flake.lock"


def verify_nix_gates(
    label: str,
    target: Path,
    shared_lock: Path | None,
    *,
    run_full_zig_gates: bool = True,
    expect_http_child: bool = False,
    expect_base_verify: bool = False,
) -> Path:
    """Run real Nix flake check and verify-zig.sh gates inside target."""
    lock_file = init_git_and_lock(target, shared_lock)

    run(["nix", "flake", "check"], cwd=target)
    print(f"PASS [nix-flake-check:{label}]")

    lint_proc = run(["nix", "develop", "--command", "./scripts/verify-zig.sh", "--lint"], cwd=target)
    if expect_http_child:
        assert "PASS [hook:lint:50-http]" in lint_proc.stdout, (
            f"Child hook did not execute:\n{lint_proc.stdout}"
        )
        exclude_text = (target / ".git/info/exclude").read_text(encoding="utf-8")
        assert ".zig-cache/" in exclude_text, "10-zig.ignore not synced to .git/info/exclude"
        assert ".http-cache/" in exclude_text, "20-http.ignore not synced to .git/info/exclude"
    print(f"PASS [lint:{label}]")

    if run_full_zig_gates:
        run(["nix", "develop", "--command", "./scripts/verify-zig.sh", "--unit"], cwd=target)
        print(f"PASS [unit:{label}]")

        run(["nix", "develop", "--command", "./scripts/verify-zig.sh", "--security"], cwd=target)
        print(f"PASS [security:{label}]")

        run(["nix", "develop", "--command", "./scripts/verify-zig.sh", "--deep"], cwd=target)
        print(f"PASS [deep:{label}]")

        if expect_base_verify:
            run(["nix", "develop", "--command", "./scripts/verify.sh"], cwd=target)
            print(f"PASS [base-verify:{label}]")

    return lock_file


def main() -> int:
    """Render and validate all template-zig variants and inheritance layers."""
    with tempfile.TemporaryDirectory(prefix="template-zig-test-") as tmp:
        tmp_path = Path(tmp)

        # Variant 1: exe + 0.16 + ci_provider=both
        exe16_dir = tmp_path / "demo_exe16"
        copier_copy(
            TEMPLATE_ROOT,
            exe16_dir,
            {
                "project_type": "exe",
                "project_name": "demo-exe16",
                "zig_module_name": "demo_exe16",
                "zig_version": "0.16",
                "ci_provider": "both",
                "binary_cache": "cachix",
            },
        )
        assert_exe_both_layout(exe16_dir)
        print("PASS [render-exe-0.16-both]")

        # Variant 2: lib + 0.16 + ci_provider=none
        lib16_dir = tmp_path / "demo_lib16"
        copier_copy(
            TEMPLATE_ROOT,
            lib16_dir,
            {
                "project_type": "lib",
                "project_name": "demo-lib16",
                "zig_module_name": "demo_lib16",
                "zig_version": "0.16",
                "ci_provider": "none",
            },
        )
        assert_lib_none_layout(lib16_dir)
        print("PASS [render-lib-0.16-none]")

        # Variant 3: exe + 0.17 + ci_provider=none
        exe17_dir = tmp_path / "demo_exe17"
        copier_copy(
            TEMPLATE_ROOT,
            exe17_dir,
            {
                "project_type": "exe",
                "project_name": "demo-exe17",
                "zig_module_name": "demo_exe17",
                "zig_version": "0.17",
                "ci_provider": "none",
            },
        )
        assert_exe_017_layout(exe17_dir)
        print("PASS [render-exe-0.17-none]")

        # Variant 4: include_starter_code=false
        nostarter_dir = tmp_path / "demo_nostarter"
        copier_copy(
            TEMPLATE_ROOT,
            nostarter_dir,
            {
                "project_type": "exe",
                "project_name": "demo-nostarter",
                "zig_module_name": "demo_nostarter",
                "zig_version": "0.16",
                "include_starter_code": False,
                "ci_provider": "none",
            },
        )
        assert_no_starter_layout(nostarter_dir)
        print("PASS [render-no-starter]")

        # Variant 5: 2-layer zero-conflict overlay (template-base + template-zig) + 3-layer child
        layered_dir = tmp_path / "demo_layered"
        has_base = TEMPLATE_BASE_ROOT.is_dir() and (TEMPLATE_BASE_ROOT / "copier.yml").is_file()
        if has_base:
            copier_copy(
                TEMPLATE_BASE_ROOT,
                layered_dir,
                {
                    "project_name": "demo-layered",
                    "project_description": "Layered Zig HTTP service",
                    "lint_command": "./scripts/verify-zig.sh --lint",
                    "test_command": "./scripts/verify-zig.sh --unit",
                },
            )
            base_files = list_rel_files(layered_dir)
            zig_only_dir = tmp_path / "demo_zig_conflict_probe"
            copier_copy(
                TEMPLATE_ROOT,
                zig_only_dir,
                {
                    "project_type": "exe",
                    "project_name": "demo-layered",
                    "zig_module_name": "demo_layered",
                    "project_description": "Layered Zig HTTP service",
                    "zig_version": "0.16",
                    "ci_provider": "both",
                },
            )
            zig_files = list_rel_files(zig_only_dir)
            collisions = sorted(base_files & zig_files)
            assert not collisions, f"File collisions with template-base: {collisions}"
            print("PASS [2-layer-zero-conflict]")

        copier_copy(
            TEMPLATE_ROOT,
            layered_dir,
            {
                "project_type": "exe",
                "project_name": "demo-layered",
                "zig_module_name": "demo_layered",
                "project_description": "Layered Zig HTTP service",
                "zig_version": "0.16",
                "ci_provider": "both",
            },
        )
        assert_exe_both_layout(layered_dir)
        inject_child_http_layer(layered_dir)
        print("PASS [3-layer-child-inject]")

        if shutil.which("nix"):
            shared_lock = verify_nix_gates(
                "3-layer-exe-0.16",
                layered_dir,
                None,
                run_full_zig_gates=True,
                expect_http_child=True,
                expect_base_verify=has_base,
            )
            verify_nix_gates(
                "lib-0.16",
                lib16_dir,
                shared_lock,
                run_full_zig_gates=True,
            )
            verify_nix_gates(
                "exe-0.17",
                exe17_dir,
                shared_lock,
                run_full_zig_gates=True,
            )
            verify_nix_gates(
                "no-starter",
                nostarter_dir,
                shared_lock,
                run_full_zig_gates=False,
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())
