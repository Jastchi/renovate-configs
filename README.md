# renovate-configs

Shared [Renovate](https://docs.renovatebot.com/) configuration presets for all personal repositories.

## Available presets

| Preset | File | Use for |
|---|---|---|
| `base` | `base.json` | All repos — schedule, grouping, vulnerability alerts, no automerge |

## Usage

Add a `renovate.json` to your repo:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["github>Jastchi/renovate-configs//base.json"],
  "enabledManagers": ["pep621", "github-actions"]
}
```

Then add only repo-specific rules: package freezes, version constraints, custom groups.

## Policy

- **No automerge** — all PRs require manual merge, including security fixes
- **Bi-weekly schedule** — PRs open every other Monday
- **7-day minimum release age** before PRs are created (security alerts bypass this)
- **Lock file refreshes keep the 7 days too**, in part through each repo: see [Release age](#release-age-who-enforces-the-7-days)
- **Digest branches are frozen once created** — `:latest`-style refs republish faster than 7 days, so rebasing would reset the release-age clock forever and no PR would ever open
- **Vulnerability alerts** fire immediately, bypass schedule, labelled `security`
- **`requires-python` never updated** — managed manually
- **All update types allowed** — minor, patch, major each get their own grouped PR

## Release age: who enforces the 7 days

A normal update PR has one version with a release date, and Renovate checks it. A lock file refresh (`lockFileMaintenance`) moves hundreds of packages and has no release date, so something else has to enforce the 7 days there. Renovate does it where it can. **Where it cannot, the repo must.**

| Lock file | Enforced by | What the repo must do |
|---|---|---|
| `package-lock.json` | Renovate, passes `--before` to npm | Nothing |
| `.terraform.lock.hcl` | Renovate, checks each provider version | Nothing |
| `uv.lock` | uv | `exclude-newer = "7 days"` under `[tool.uv]` in `pyproject.toml`, then `uv lock` |
| `Gemfile.lock` | Bundler 4.0.13 or newer | `source "https://rubygems.org", cooldown: 7` in the `Gemfile`, and `BUNDLED WITH` 4.0.13 or newer in the lock file |
| `gradle.lockfile` | Nobody | Refreshes are off |
| Any other | Nobody | The refresh PR stays blocked until `base.json` gets a rule |

Checklist for a repo that starts to use this preset, or gets a new kind of lock file:

1. Do what the table says for each lock file.
2. Turn refreshes on in its `renovate.json`: `"lockFileMaintenance": { "enabled": true }`.
3. Run the check. It reads all repos on this preset and lists what is missing:

   ```bash
   GH_TOKEN=$(gh auth token --user Jastchi) python3 scripts/check_release_age.py
   ```

How it works in `base.json`:

- `minimumReleaseAgeBehaviour: timestamp-optional`, for refreshes of the listed managers only. Without it `renovate/stability-days` stays pending forever and no refresh PR opens. Add a manager to that rule only together with its enforcement: one blocked manager holds back all others on the branch, an unenforced one lets in brand-new versions.
- `minimumReleaseAgePackageManagerSync` (experimental in Renovate): opens Terraform refreshes, and makes an npm refresh that cannot meet the 7 days fail visibly instead of running again without the limit.
- Never set `minimumReleaseAge: null` for refreshes. It looks like the same fix, but Renovate then stops passing `--before` to npm.

A security fix waits the 7 days as well where the package manager enforces them (uv, Bundler, npm with `min-release-age` in `.npmrc`). For an urgent one, bypass the age for that one update by hand, for example `bundle update <gem> --conservative --cooldown 0`.

## Changing the policy

Edit `base.json` here. All repos extending the preset pick up the change automatically on Renovate's next run.
