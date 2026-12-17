# GEMINI.md — Profile Repository Rules & Engineering Standards

These rules govern all human and AI-agent contributions to the `ThanhQuy-coder` Special GitHub Profile Repository.

## 1. Special Profile Repository Hygiene
- **Keep the root directory minimal**: Only essential profile and project control files belong at the root (`README.md`, `CONTEXT.md`, `GEMINI.md`, `.gitignore`). Never commit scratch files, temporary SVGs, logs, or standalone report markdown files to the repository.
- **Keep `README.md` clean and accurate**: Ensure section headings, captions, and `<img>` `alt` attributes stay synchronized with the actual behavior and visuals generated into `assets/*.svg`.
- **Design for both GitHub themes**: Card backgrounds and pixel scenes must remain legible and well-framed on both GitHub Light and Dark modes.

## 2. Single Source of Truth (`scripts/generate.py`)
- **Never hand-edit `assets/*.svg`**: Any manual edit under `assets/` will be overwritten on the next scheduled GitHub Actions run. Always modify `scripts/generate.py` and regenerate.
- **Zero external dependencies**: `scripts/generate.py` must run using only the Python 3.12 standard library. Do not introduce third-party `pip` packages or external asset build steps without explicit approval.
- **Escape all dynamic text**: Every dynamic string interpolated into SVG markup (commit messages, repo descriptions, weather/location labels, banner text) must pass through `html.escape()` so generated SVGs remain strictly valid XML.

## 3. GitHub Camo & SVG Craftsmanship
- **Pure static + CSS SVG only**:
  - Zero `<script>` elements or inline JavaScript event handlers (`onload`, `onclick`, etc.).
  - Zero external URLs inside SVG (`<image href="https://...">`, CSS `@import`, external fonts). Use the system monospace stack (`FONT`) and base64 data URIs.
- **CSS animations over SMIL, with reduced-motion support**:
  - Prefer CSS `@keyframes` so `@media (prefers-reduced-motion: reduce) { * { animation: none !important } }` reliably freezes all motion.
  - Anchor rotated/moving groups (such as clock hands and the walking cat) so that when animations are disabled, the static fallback pose is still accurate and naturally positioned.
- **Pixel-art geometry discipline**:
  - Preserve `viewBox="0 0 480 240"` and `shape-rendering="crispEdges"` on `pixel-room.svg`.
  - Verify bounding boxes before adding or moving props so elements never overlap unintentionally (window vs. wall plaque vs. clock, single always-on monitor vs. bookshelf vs. coffee mug, walking cat patrol path vs. potted plant and status footer).
  - Preserve `xml:space="preserve"` on multi-row ASCII Art `<text>` elements inside the terminal monitor so column alignment stays exact across renderers.

## 4. Git, Secrets & Workflow Sync Discipline
- **Pull before editing**: Because `github-actions[bot]` pushes asset refreshes to `main` every 30 minutes, always synchronize local `main` (`git pull --ff-only` or `--rebase`) before starting work.
- **Preserve live stats during offline work**: Never overwrite live `about.svg`, `stats.svg`, `activity.svg`, or `project-*.svg` with `--offline` sample data. Use `--room-only` when regenerating `pixel-room.svg` locally, `--cards-only` when refreshing only the live cards, and let GitHub Actions refresh the full asset suite with live tokens on `push` to `scripts/**`.
- **Never commit secrets**: `GH_PAT` and `GITHUB_TOKEN` belong in GitHub Actions Secrets and environment variables; any local `GH_TOKEN` may only reside in a gitignored `.env` file (never tracked or committed).

## 5. Mandatory Verification Checklist
Before finishing any change to `scripts/generate.py` or `.github/workflows/update-profile.yml`:
1. Parse every modified/generated SVG with `xml.etree.ElementTree.fromstring()` to verify well-formed XML.
2. Test time-dependent branches deterministically into a scratch/temp directory using `--room-only --hour <H> --minute <M> --out <DIR>` across all 4 window phases (`night` `18:00–05:59`, `dawn` `06:00–07:59`, `day` `08:00–14:59`, `afternoon` `15:00–17:59`) as well as morning (`06:00–11:59`) vs. non-morning (`12:00–05:59`) cat states.
3. Confirm `git status` shows no unintended overwrites of live data cards and no stray temporary files in the workspace.
