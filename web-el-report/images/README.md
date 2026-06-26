# Report Screenshots

Live UI screenshots captured from the running Cogito Hub SvelteKit frontend using Playwright.

## Capture command

```bash
cd frontend
node ../web-el-report/scripts/capture_screenshots.mjs
```

The script starts a dedicated dev server on port 5180 (with client-side API mocks for modules that require backend data), captures each route at 1440×900, and writes PNGs to `images/`.

## Module screenshots (`images/`)

| Filename | Module | Description |
|----------|--------|-------------|
| `cogito-hub-dashboard.png` | Cogito Hub | Library landing with sidebar and upload zone |
| `textbook-library.png` | Textbook pipeline | Area view with topic hierarchy |
| `textbook-anki-builder.png` | Textbook pipeline | Anki Builder export workspace |
| `coachpilot-action-plan.png` | CoachPilot | Action plan format and coaching output |
| `coursito-youtube-result.png` | Coursito | YouTube URL processing interface |
| `timetunes-timer.png` | TimeTunes | Timer and recent entries |
| `timetunes-analytics.png` | TimeTunes | Reports and project analytics |
| `habitforge-tracker.png` | HabitForge | Habit cards with streak counters |
| `insightbridge-dashboard.png` | InsightBridge | Performance trends and skill radar |
| `docker-compose-running.png` | Deployment | Compose service status (live or documented topology) |

## Charts and diagrams (`Figures/`)

Regenerate with:

```bash
python3 scripts/generate_report_images.py
```

Requires `matplotlib`. Charts use the Cogito indigo brand palette and reflect the actual project stack and test data.
