# Strava Visualizer Setup Guide

A step-by-step guide to setting up Strava sync and running Strava Activities Visualizer with [`uv`](https://docs.astral.sh/uv/).

## Prerequisites

- **[`uv`](https://docs.astral.sh/uv/getting-started/installation/)** installed (`uv --version`)
- A **Strava account** (or an existing `strava-offline` SQLite database)

> `uv` automatically manages the Python interpreter (3.9+, defaulting to `.python-version`) and virtual environment.

## Installation

### Option 1: Run from the Repository
```bash
git clone <repository-url>
cd strava-activity-viz
uv sync
uv run strava-visualizer --help
```

### Option 2: Install Globally with `uv tool install`
```bash
git clone <repository-url>
cd strava-activity-viz
uv tool install .
strava-visualizer --help
```

## First-Time Setup — Option A: Free Strava Archive (`--import-export`)

Works on **all Strava accounts** (including free accounts) with no API keys or subscription required:

1. Sign in to Strava and go to **Settings → My Account → Download or Delete Your Account → Get Started → Request Your Archive**.
2. Wait for Strava's download email and save the `.zip` archive.
3. Import it directly:
```bash
uv run strava-visualizer --import-export ~/Downloads/export_123456.zip
```
This automatically creates `~/.local/share/strava-visualizer/strava.db`, imports your activities and gear names from `activities.csv`, and saves the database path to `config.ini`.

You can also pass an extracted `activities.csv`, or chain visualization flags:
```bash
uv run strava-visualizer --import-export ~/Downloads/export_123456.zip --all
```

## First-Time Setup — Option B: Live Strava API Sync (`--sync`)

> **Strava Subscription Requirement:** Strava requires the account that owns a personal API application to hold an active paid Strava subscription. If your account is on the free tier, Strava marks the API app `Inactive` (`403 Forbidden`) — use Option A (`--import-export`) above instead.

### Step 1: Create a Personal Strava API App
1. Sign in to Strava and visit [https://www.strava.com/settings/api](https://www.strava.com/settings/api).
2. Create an application (name/website can be anything personal, e.g., `Local Visualizer` / `http://localhost`).
3. Set **Authorization Callback Domain** to `localhost`.
4. Copy your **Client ID** and **Client Secret**.

### Step 2: Run `--sync`
```bash
uv run strava-visualizer --sync
```
What happens automatically:
1. You'll be prompted for your **Client ID** and **Client Secret** (hidden input). You can also supply them via `STRAVA_CLIENT_ID` and `STRAVA_CLIENT_SECRET` environment variables.
2. Your browser opens Strava's consent page requesting `read,activity:read_all,profile:read_all` (needed for private activities and bike/shoe names).
3. A temporary `localhost` callback server captures the authorization code automatically. On headless/SSH machines where no browser opens, press `Ctrl+C` (or wait for the fallback prompt) and paste the redirected URL or `code` value manually.
4. OAuth tokens are saved to `~/.config/strava-visualizer/credentials.json` (`0600` permissions) and refreshed automatically on future syncs.
5. A SQLite database is created at `~/.local/share/strava-visualizer/strava.db` (respecting `$XDG_DATA_HOME`) and registered as your default database in `config.ini`.

### Step 3: Visualize Your Activities
```bash
# Default view (summary + recent activities)
uv run strava-visualizer

# Sync latest activities and display all charts in one command
uv run strava-visualizer --sync --all

# Re-sync all history (to reflect renamed activities or changed gear)
uv run strava-visualizer --full-sync
```

## Rate Limits & Interrupted Syncs

Strava enforces API limits (100 requests per 15 minutes, 1,000 per day). `--sync` commits activities to SQLite in batches of 50. If you hit a rate limit (HTTP 429) or lose connectivity mid-sync, all fetched batches are saved safely — just wait ~15 minutes and re-run `uv run strava-visualizer --sync` to continue.

## Using an Existing `strava-offline` Database

The SQLite schema is 100% compatible with [`strava-offline`](https://github.com/liskin/strava-offline). If you already maintain a `strava-offline` database:

```bash
uv run strava-visualizer --set-db ~/.local/share/strava_offline/strava.sqlite
uv run strava-visualizer --all
```

## Configuration

- **Config file**: `$XDG_CONFIG_HOME/strava-visualizer/config.ini` (default `~/.config/strava-visualizer/config.ini`; falls back to `~/.strava_visualizer/config.ini` if present).
- **Credentials file**: `credentials.json` in the same directory as `config.ini` (`0600` permissions). To re-authenticate or switch Strava accounts, delete `credentials.json` and run `--sync`.
- **Custom config override**: Pass `--config-file /path/to/config.ini` on any command.

```bash
uv run strava-visualizer --config
uv run strava-visualizer --edit-config
```

## Running Tests

```bash
uv run python -m unittest discover -s tests -v
```
