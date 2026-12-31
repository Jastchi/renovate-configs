#!/usr/bin/env python3
"""List repos on this preset that miss the 7-day rule Renovate cannot enforce.

    GH_TOKEN=$(gh auth token --user Jastchi) python3 scripts/check_release_age.py

Reads every repo of the owners below through `gh`, changes nothing, and
exits 1 if a repo misses something. README, "Release age", has the rules.
"""

import json
import re
import subprocess
import sys
from pathlib import PurePosixPath

OWNERS = ("Jastchi", "JastchiLabs")
CONFIGS = ("renovate.json", ".github/renovate.json", ".renovaterc.json")
MIN_BUNDLER = (4, 0, 13)

# Lock file -> Renovate manager, for the managers base.json covers.
COVERED = {
    "package-lock.json": "npm",
    ".terraform.lock.hcl": "terraform",
    "uv.lock": "pep621",
    "Gemfile.lock": "bundler",
}
# Lock files base.json has no rule for: their refresh stays pending and
# holds back every other manager on the same branch.
UNCOVERED = {
    "pnpm-lock.yaml": "npm",
    "yarn.lock": "npm",
    "pdm.lock": "pep621",
    "poetry.lock": "poetry",
    "Pipfile.lock": "pipenv",
    "pixi.lock": "pixi",
    "Cargo.lock": "cargo",
    "composer.lock": "composer",
    "bun.lock": "bun",
    "deno.lock": "deno",
    "pubspec.lock": "pub",
    "packages.lock.json": "nuget",
    "flake.lock": "nix",
    "mix.lock": "mix",
}


def problems(config, paths, read):
    """Return what a repo misses; *read* returns a file's text by path."""
    managers = config.get("enabledManagers")
    ignored = tuple(
        p.removesuffix("**") for p in config.get("ignorePaths", [])
    )
    found = []
    for path in paths:
        name = PurePosixPath(path).name
        manager = COVERED.get(name) or UNCOVERED.get(name)
        if (
            manager is None
            or "node_modules/" in path
            or (managers is not None and manager not in managers)
            or (ignored and path.startswith(ignored))
        ):
            continue
        folder = PurePosixPath(path).parent
        if name in UNCOVERED:
            found.append(f"{path}: base.json has no release age rule for it")
        elif name == "uv.lock":
            text = read(str(folder / "pyproject.toml"))
            if not re.search(r"^exclude-newer\s*=", text, re.M):
                found.append(f'{path}: no exclude-newer = "7 days"')
        elif name == "Gemfile.lock":
            sources = re.findall(
                r"^source\b.*$", read(str(folder / "Gemfile")), re.M,
            )
            if not sources or any("cooldown:" not in s for s in sources):
                found.append(f"{path}: no cooldown: 7 on the Gemfile source")
            match = re.search(r"BUNDLED WITH\s+([\d.]+)", read(path))
            version = tuple(map(int, match[1].split("."))) if match else ()
            if version < MIN_BUNDLER:
                found.append(f"{path}: BUNDLED WITH is older than 4.0.13")
    return found


def self_test():
    """Fail if the rules above stop catching what they are for."""
    files = {
        "pyproject.toml": '[tool.uv]\nexclude-newer = "7 days"\n',
        "old/pyproject.toml": "[tool.uv]\n",
        "Gemfile": 'source "https://rubygems.org", cooldown: 7\n',
        "Gemfile.lock": "BUNDLED WITH\n  4.0.26\n",
        "old/Gemfile": 'source "https://rubygems.org"\n',
        "old/Gemfile.lock": "BUNDLED WITH\n  4.0.10\n",
    }
    good = ["uv.lock", "Gemfile.lock", "package-lock.json"]
    assert problems({}, good, files.get) == []
    assert len(problems({}, ["old/uv.lock"], files.get)) == 1
    assert len(problems({}, ["old/Gemfile.lock"], files.get)) == 2
    assert len(problems({}, ["Cargo.lock"], files.get)) == 1
    assert problems({"enabledManagers": ["npm"]}, ["uv.lock"], None) == []
    assert problems({"ignorePaths": ["old/**"]}, ["old/uv.lock"], None) == []


def gh(*args):
    """Return the output of a `gh` call."""
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=True,
    ).stdout


def main():
    """Check every repo and print the ones that miss something."""
    self_test()
    if "--self-test" in sys.argv:
        return 0
    checked = failed = 0
    for owner in OWNERS:
        repos = json.loads(gh(
            "repo", "list", owner, "-L", "500", "--no-archived", "--source",
            "--json", "nameWithOwner,isEmpty",
        ))
        for repo in repos:
            if repo["isEmpty"]:
                continue
            name = repo["nameWithOwner"]
            tree = json.loads(
                gh("api", f"repos/{name}/git/trees/HEAD?recursive=1"),
            )
            paths = [entry["path"] for entry in tree["tree"]]

            def read(path, name=name):
                return gh(
                    "api", f"repos/{name}/contents/{path}",
                    "-H", "Accept: application/vnd.github.raw",
                )

            config_path = next((c for c in CONFIGS if c in paths), None)
            if config_path is None:
                continue
            text = read(config_path)
            if "Jastchi/renovate-configs" not in text:
                continue
            checked += 1
            found = problems(json.loads(text), paths, read)
            if tree["truncated"]:
                found.append("file list cut off by GitHub: check by hand")
            failed += bool(found)
            print(f"{'MISSING' if found else 'ok     '} {name}")
            for line in found:
                print(f"          {line}")
    print(f"{checked} repos checked, {failed} miss something")
    return 1 if failed or not checked else 0


if __name__ == "__main__":
    sys.exit(main())
