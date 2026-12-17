![Essex & Suffolk Water logo: a water drop shading from blue to green, beside the words Essex & Suffolk Water.](custom_components/essex_suffolk_water/brand/logo.png)

# Essex & Suffolk Water for Home Assistant

[![Marketplace][marketplace-badge]][marketplace]
[![validate][validate-badge]][validate-workflow]

[![Open your Home Assistant instance and open this repository in the Marketplace.][my-badge]][my-link]

A Home Assistant custom integration that ingests **smart water meter** usage
from [Essex & Suffolk Water][esw] (part of Northumbrian Water Group) and feeds
it into the **Energy dashboard**'s water section as long-term statistics —
plus glanceable per-meter sensors.

It is built on the [`eswater`][eswater] async client, which reverse-engineers the
ESW online-account portal API.

> ⚠️ **Alpha.** The ESW/NWG API is private and undocumented; it may change or
> break at any time. Not affiliated with or endorsed by Essex & Suffolk Water.
> For personal use with your own account.

## Fork additions (0.1.12)

- The daily sensors show the latest available hourly-derived day rather than becoming unavailable after four empty days. The usage data date, age in calendar days, and number of reported hours identify stale or partial days. On reload the integration looks back up to 14 extra days when recent data is empty.
- Latest-day actual and estimated consumption are separate sensors, with a quality label (actual, estimated, mixed or unknown). The portal marks type 0 as estimated, type 1 as normal. Existing combined historical statistics are not rewritten.
- Payment schedule, bill history and payment history sensors use the supplier's read-only endpoints. Their states are entry counts and the entries attribute contains the dates and amounts. Transaction history is limited to the last three years; cancelled transactions and adjustments retain their supplier codes. Payment history uses the display sign convention from the supplier portal.
- Supplier leak and high consumption alert binary sensors are refreshed every six hours alongside the financial history. Unknown or failed responses are unavailable, not false. These are supplier alerts, not live leak monitoring.
- History backfill reuses recent usage results and fetches days in bounded concurrent batches. If the normal update finds new data after a longer gap, it attempts to retrieve the missing days before appending. Existing statistic IDs are unchanged. Estimates already stored by earlier versions are not automatically corrected.

## Fork additions (0.1.11)

This development version adds a separate account device with read-only balance, last bill amount and billing period, next bill due date, outstanding instalment amount, and next instalment amount and date. Meter devices also expose the supplier's meter read date, last actual register reading, smart meter status and status date. Fields not supplied by the portal remain unavailable. No payments or account changes are made.

The existing usage and cost statistics retain their identifiers. A pinned archive of the companion `irshadj/python-eswater` fork supplies the additional fields. The Marketplace badge below refers to the original integration, not this development branch.

## Features

- 📊 **Long-term statistics** — hourly water usage (litres) and cost (GBP)
  backfilled into HA statistics, ready for the **Energy → Water** dashboard.
- 🚰 **Per-meter device** with sensors: latest daily consumption, latest daily
  cost, last reading time, and the meter register reading.
- 🔁 **Automatic backfill** of history on first setup (paced so it stays polite
  to the portal), then incremental hourly updates.
- 🔐 **Config flow** with a **re-authentication** prompt when your password
  changes or the session is rejected.

## Requirements

- Home Assistant 2025.11 or newer (the recorder statistics metadata API is required).
- An Essex & Suffolk Water online account (email + password) with a **smart
  meter**. Usage data lags roughly 1–2 days behind real time.

## Installation

### Marketplace

From Home Assistant 2026.11, HACS is built into Home Assistant as the
[Marketplace][marketplace], under **Settings → Marketplace**.

[![Open your Home Assistant instance and open this repository in the Marketplace.][my-badge]][my-link]

Select the badge above, then **Install**, and select **Install** again to
confirm. The setup page opens when Home Assistant can load the integration
straight away; otherwise a repair under **Settings → System → Repairs** asks for
a restart.

Without the badge, search for **Essex & Suffolk Water** in the Marketplace.

### HACS on Home Assistant 2026.10 or older

The badge above also opens the repository in HACS: select **Download**, then
restart Home Assistant. Without the badge, search for **Essex & Suffolk Water**
in HACS.

### Manual

Copy `custom_components/essex_suffolk_water` into your Home Assistant
`config/custom_components/` directory and restart.

## Configuration

1. **Settings → Devices & Services → Add Integration**.
2. Search for **Essex & Suffolk Water**.
3. Enter the **email** and **password** for your online account.

The integration discovers your meters automatically and creates one device per
meter. History backfill runs in the background; large histories take a while on
first run because the portal serves history one day at a time.

## Energy dashboard

1. **Settings → Dashboards → Energy**.
2. Under **Water consumption**, add the statistic named
   `ESW <serial> water usage` (statistic id
   `essex_suffolk_water:<account>_<serial>_usage`).
3. Optionally attach the matching `ESW <serial> water cost` statistic for cost
   tracking.

Statistics also appear under **Developer Tools → Statistics** (filter for
`essex_suffolk_water`).

## Troubleshooting

- **Re-authentication requested** — your password likely changed; enter the new
  one when prompted.
- **No history / gaps** — the portal only reliably serves recent history; the
  integration backfills as far back as the API returns data and tolerates empty
  days. The most recent day or two may be provisional and can lag.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
ruff check . && mypy custom_components && pytest -v
```

Use Python 3.13 for the HA 2026.2 baseline or Python 3.14.2 or newer for current HA. To develop both projects
side-by-side, also run `pip install -e ../python-eswater --no-deps` in this
environment. Each config entry owns a separate cookie session; credential checks
use a short-lived session that is detached on success or failure. HA retains
ownership of its connector; do not call `close()` on HA-created sessions.

## Releasing

Open **Actions → Release → Run workflow** on **main**. Choose a `patch`, `minor`
or `major` bump. Optionally set **eswater_version** to a stable version already
published on PyPI; leave it blank to keep the current library pin. Leave
**dry_run** checked to validate the token, proposed changes, tests, hassfest and
HACS without changing GitHub or publishing. Uncheck it for a real release.

For coordinated releases, publish the Python library first, then run this
workflow with its new version. Both `manifest.json` and `requirements_test.txt`
are re-pinned; minimum-HA CI reads the manifest pin automatically.

The manual workflow validates the proposed files, commits the version bump,
waits for **CI and Validate** on that exact commit, then pushes its version tag.
The tag-triggered run of the same workflow checks that CI and Validate passed on
the tagged commit and publishes the GitHub release that the Marketplace and HACS
serve. A version commit made by hand works too: push its matching `vX.Y.Z` tag
once CI and Validate have passed on that commit, or re-run the release job after
they pass.

### Release token

Create a **fine-grained personal access token** owned by `mikezs`, restricted to
`ha-essex-suffolk-water` and `python-eswater`, with **Contents: read and write**
and the automatically included Metadata read permission. Add it as repository
Actions secret **`RELEASE_TOKEN`** in both repositories (Settings → Secrets and
variables → Actions). Renew the secret before token expiry; never put its value
in workflow inputs or source code. Workflows write permission is not required:
version/library-pin changes do not modify workflow files.

The owner's existing admin-role bypass in the `main-ci` ruleset permits the
version commit to be pushed before its remote checks exist. Local runner tests
pass before that push; remote CI/Validate must pass before tagging. A failed or
timed-out check leaves a version commit on main but no tag/release. Inspect/fix
it before preparing another release, or tag that exact commit manually once
its checks pass.

The publish job's checkout and git pushes use `RELEASE_TOKEN` so their events
trigger CI and the tag publisher. The built-in `GITHUB_TOKEN` is used for
read-only CI monitoring/HACS validation and, in the tag publisher only, creating
the GitHub release. The dry run verifies token authentication and
`git push --dry-run`; actual protected-branch writes also require the owner's
ruleset bypass.

## License

MIT — see [LICENSE](LICENSE).

[esw]: https://www.eswater.co.uk
[eswater]: https://github.com/mikezs/python-eswater
[marketplace]: https://www.home-assistant.io/integrations/marketplace/
[marketplace-badge]: https://img.shields.io/badge/Marketplace-Default-41BDF5.svg
[validate-badge]: https://github.com/mikezs/ha-essex-suffolk-water/actions/workflows/validate.yml/badge.svg
[validate-workflow]: https://github.com/mikezs/ha-essex-suffolk-water/actions/workflows/validate.yml
[my-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[my-link]: https://my.home-assistant.io/redirect/hacs_repository/?owner=mikezs&repository=ha-essex-suffolk-water&category=integration
