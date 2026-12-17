# CONTEXT.md — ThanhQuy-coder GitHub Profile Repository

## 1. Repository Role
This is the **Special GitHub Profile Repository** (`ThanhQuy-coder/ThanhQuy-coder`). Its `README.md` is rendered directly on `https://github.com/ThanhQuy-coder` and showcases a dynamically generated pixel-art workspace alongside live GitHub stats, featured projects, and contribution activity.

## 2. Repository Map
| Path | Purpose |
| --- | --- |
| `README.md` | Profile entry page rendered on GitHub; embeds generated SVG cards from `assets/`. |
| `scripts/generate.py` | **Single source of truth** for all generated SVGs (Python 3.12, standard library only). |
| `.github/workflows/update-profile.yml` | Scheduled & push-triggered GitHub Actions workflow that regenerates and commits `assets/`. |
| `assets/pixel-room.svg` | Animated pixel-art developer room (4-phase weather window, single always-on Linux terminal, wall sign, clock, bookshelf, time-aware cat). |
| `assets/about.svg` | Profile summary card (name, bio, active repo, avatar/identicon, follower/repo/star counts). |
| `assets/stats.svg` | Key metrics bar (commits, pull requests, stars, best streak). |
| `assets/section-projects.svg` | Section divider banner for featured projects. |
| `assets/project-*.svg` | Individual cards for featured repositories (`RepairShop`, `SAP`, `PPE.LandingPage`, `my-portfolio`). |
| `assets/activity.svg` | 52-week contribution heatmap and streak summary. |
| `CONTEXT.md` | Architecture and technical context reference (this file). |
| `GEMINI.md` | Senior-developer rulebook and invariants for AI agents working on this repository. |
| `.gitignore` | Excludes local `.env` secrets and Python cache files from version control. |

## 3. Generation Pipeline (`scripts/generate.py`)
- **Runtime**: Python 3.12 using **only the Python standard library** (`argparse`, `base64`, `colorsys`, `datetime`, `hashlib`, `html`, `json`, `math`, `os`, `pathlib`, `random`, `sys`, `textwrap`, `urllib.request`). No `pip` dependencies are required.
- **Data Sources**:
  - **GitHub GraphQL API (`load_github`)**: Avatar URL, follower count, public repo count, total stars, top languages by byte size, annual commits, pull requests, and 52-week contribution calendar.
  - **GitHub REST API (`load_projects`)**: Per-repo description, stars, primary language, and 5 latest commits authored by `ThanhQuy-coder`.
  - **Open-Meteo API (`load_weather`)**: Current weather code, `is_day`, and temperature for Ho Chi Minh City (`LAT=10.8231`, `LON=106.6297`, `TZ=UTC+7`).
  - **Avatar Fetch**: Downloads GitHub avatar (`s=24`) and embeds it as a `data:image/png;base64,...` URI (falls back to deterministic pixel identicon when offline).
  - **Offline Fallback (`sample_data`)**: Deterministic sample stats/commits and `("clear", 6 <= now.hour < 18, 30)` weather when `--offline` is passed or API calls fail.
- **CLI Options & Local Secrets**:
  - `--offline`: Skip all network requests and use fallback sample data.
  - `--room-only`: Write only `pixel-room.svg` without overwriting live `about.svg`, `stats.svg`, `activity.svg`, `project-*.svg`, or `section-projects.svg`.
  - `--cards-only`: Write only profile/project/stats/activity cards (`about.svg`, `stats.svg`, `section-projects.svg`, `project-*.svg`, `activity.svg`) without touching `pixel-room.svg`; aborts cleanly if live GitHub GraphQL data cannot be fetched.
  - `--hour <0-23>`: Override the current UTC+7 hour for deterministic testing (e.g., morning vs. night states).
  - `--minute <0-59>`: Override the current UTC+7 minute for deterministic clock testing.
  - `--out <DIR>`: Write generated SVGs to an alternate directory instead of `assets/`.
  - Local `.env` (gitignored via `.gitignore`): Automatically loaded by `load_dotenv()` for local `GH_TOKEN` runs without committing secrets.

## 4. `assets/pixel-room.svg` Architecture
- **Canvas**: `viewBox="0 0 480 240"`, rendered at `830×415` with `shape-rendering="crispEdges"` and rounded outer clip (`#round`).
- **Scene Zones**:
  - **Weather Window (`#win`, `x=18..126`)**: Uses 4 deterministic `UTC+7` time phases (`time_phase(now.hour)`) driving wall color, lamp glow, sky palette, and celestial visuals — `dawn` (`06:00–07:59` sunrise gradient & low rising sun), `day` (`08:00–14:59` bright sky & high sun), `afternoon` (`15:00–17:59` warm golden-hour gradient & setting sun), and `night` (`18:00–05:59` dark sky, crescent moon, and twinkling stars) — layered beneath live Open-Meteo weather overlays (`clear`, `cloudy`, `rain`, `storm`, `snow`).
  - **Wall Banner Plaque (`x=136..370`)**: Displays `ENGLISH IS KEY TO SUCCESS` in uppercase pixel-plaque styling.
  - **Near-Real-Time Wall Clock (`cx=398, cy=40`)**: 12 hour marks with CSS-animated hour (`.clk-h`), minute (`.clk-m`), and ticking second (`.clk-s`) hands initialized to the exact UTC+7 sync timestamp, paired with a digital `HH:MM ICT` readout in the bottom-right status footer (`Ho Chi Minh City · HH:MM ICT · XX°C · <kind>`).
  - **Bookshelf (`x=340..456`)**: Renders one color-coded pixel book per top GitHub language (`LANG_COLORS` + deterministic hash fallback).
  - **Single Always-On Linux Terminal (`x=128..324`)**:
    - **Header & Always-On Indicator**: `quy@linux:~` title bar with window control dots and green power LED.
    - **Centered ASCII Art Banner (`#mon`)**: 5-row Pure-ASCII FIGlet `small` `ThanhQuy-coder` banner pinned in cyan/teal/green (`xml:space="preserve"`).
    - **Unified Scrolling Feed (`#scr`)**: Scrolls DevOps/Backend CLI commands (`docker ps`, `dotnet test`, `kubectl get pods`, `git log`) together with the latest live repository commits.
    - **Pinned Prompt Bar**: `quy@linux:~$` with blinking cursor (`.cursor`) and `[ONLINE]` status indicator.
    - **Desk Accessories**: Desk lamp with phase-aware glow cone, keyboard, mouse, and steaming coffee mug on the right desk edge.
  - **Time-Aware Tabby Cat (`UTC+7`)**:
    - **Morning (`06:00 <= hour < 12:00`)**: Awake orange tabby patrolling horizontally across the foreground wooden floor (`x=82..402`, 24s cycle) with stepping legs (`.paw-a`/`.paw-b`), body bob (`.cat-body`), raised wagging tail (`.tail-up`), blinking eyes (`.cat-eye`), and instant `steps(1)` horizontal flip at turnarounds (`.cat-flip`).
    - **Outside Morning (`12:00–05:59`)**: Curled sleeping tabby at `x=364..434` with gentle tail wag (`.tail`) and rising `Z`/`z` particles (`.zz`).

## 5. Automation & GitHub Camo Constraints
- **Workflow (`.github/workflows/update-profile.yml`)**: Runs every 30 minutes (`cron: "*/30 * * * *"`), on `workflow_dispatch`, and on `push` to `main` modifying `scripts/**`. Uses `concurrency` (`group: update-profile`, `cancel-in-progress: false`) and commits/pushes only when `assets/` changes.
- **GitHub Camo Rendering**: GitHub proxies profile SVGs via `camo.githubusercontent.com` inside `<img>` tags. External HTTP assets, `@import` fonts, `<script>` tags, and inline JS handlers are stripped or blocked. All animations must rely purely on CSS `@keyframes` and respect `@media (prefers-reduced-motion: reduce)`.
