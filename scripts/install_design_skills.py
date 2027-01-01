"""Install pinned upstream design skills into this checkout for Codex.

Requires Git and Python 3. Does not run downloaded code or install packages.
Keeps existing skills (and any local edits) intact. Run from any directory.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SPECS = (
    {
        "name": "unslop",
        "url": "https://github.com/heydamir/unslop.git",
        "commit": "86c7e48a902b3ebab404a79489efdf16ae068773",
        "path": "skills/unslop",
        "license": "LICENSE",
    },
    {
        "name": "ui-ux-pro-max",
        "url": "https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.git",
        "commit": "c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6",
        "path": ".claude/skills/ui-ux-pro-max",
        "license": "LICENSE",
    },
    {
        "name": "react-bits",
        "url": "https://github.com/DavidHDev/react-bits.git",
        "commit": "4c1952cc331503abf366deb89df63eaca81f74d3",
        "path": "skills/react-bits",
        "license": "LICENSE.md",
    },
)


def git(cwd: Path, *args: str) -> str:
    command = subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
    )
    return command.stdout.strip()


def matching_pin(target: Path, spec: dict[str, str]) -> bool:
    try:
        return (
            not target.is_symlink()
            and (target / "SKILL.md").is_file()
            and (target / "LICENSE.upstream").is_file()
            and json.loads((target / ".source.json").read_text(encoding="utf-8")) == spec
        )
    except (OSError, ValueError):
        return False


def exists(target: Path) -> bool:
    return target.exists() or target.is_symlink()


def prepare(spec: dict[str, str], staging: Path) -> Path:
    checkout = staging / "checkout"
    checkout.mkdir()
    git(checkout, "init", "--quiet")
    git(checkout, "remote", "add", "origin", spec["url"])
    git(checkout, "config", "remote.origin.promisor", "true")
    git(checkout, "config", "remote.origin.partialclonefilter", "blob:none")
    git(checkout, "fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", spec["commit"])
    git(checkout, "sparse-checkout", "set", "--cone", spec["path"])
    git(checkout, "checkout", "--quiet", "--detach", "FETCH_HEAD")
    if git(checkout, "rev-parse", "HEAD") != spec["commit"]:
        raise RuntimeError("Upstream commit does not match pin: " + spec["name"])

    source = checkout / spec["path"]
    license_file = checkout / spec["license"]
    if not (source / "SKILL.md").is_file() or not license_file.is_file():
        raise RuntimeError("Missing upstream skill or license: " + spec["name"])
    if source.is_symlink() or license_file.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
        raise RuntimeError("Unexpected symlink in upstream skill: " + spec["name"])
    bundle = staging / "bundle"
    shutil.copytree(source, bundle)
    shutil.copy2(license_file, bundle / "LICENSE.upstream")
    (bundle / ".source.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Inspect installed source pins (no network).")
    args = parser.parse_args()
    parent = ROOT / ".agents" / "skills"
    if parent.is_symlink() or parent.parent.is_symlink():
        parser.error("Refusing a symlinked skills directory.")
    if args.check:
        good = True
        for spec in SPECS:
            target = parent / spec["name"]
            match = matching_pin(target, spec)
            print(f"{spec['name']}: {'pinned' if match else 'missing or different'}")
            good = good and match
        return 0 if good else 1

    pending = []
    for spec in SPECS:
        target = parent / spec["name"]
        if exists(target) and not matching_pin(target, spec):
            parser.error(f"{target} already exists with a different source pin. Back it up yourself before reinstalling.")
        if not exists(target):
            pending.append(spec)
        else:
            print(f"{spec['name']}: already pinned; preserved")
    if not pending:
        return 0
    parent.mkdir(parents=True, exist_ok=True)
    # Prepare every download before moving any into the checkout. No upstream
    # skill scripts are executed, and install directories are never overwritten.
    try:
        with tempfile.TemporaryDirectory(prefix=".design-skills-", dir=parent) as temp:
            bundles = []
            for spec in pending:
                stage = Path(temp) / spec["name"]
                stage.mkdir()
                bundles.append((spec, prepare(spec, stage)))
            for spec, bundle in bundles:
                target = parent / spec["name"]
                if exists(target):
                    raise RuntimeError(f"{target} appeared during installation; refusing to overwrite.")
                bundle.rename(target)
                print(f"{spec['name']}: installed at {spec['commit'][:12]}")
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        # Keep credentials out of diagnostics; report only generic Git failure.
        print("Installation stopped. Check Git/network access and existing skill directories.")
        print(type(error).__name__)
        return 1
    print("Restart Codex to discover the project-local skills. Review any upstream scripts before running them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
