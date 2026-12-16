# ClearCheck scanner

A small, zero-dependency-beyond-Playwright accessibility scanner used by [ClearCheck](https://ermaotietest.github.io/clearcheck/) audits.

It loads a public page in headless Chrome, runs axe-core against WCAG 2.0/2.1/2.2 A+AA tags at desktop and mobile viewports, captures basic page metrics, and writes a Markdown + JSON report with affected selectors and exact failure summaries.

## Setup

```bash
python -m pip install playwright
python -m playwright install chromium
curl -fsSL https://cdn.jsdelivr.net/npm/axe-core@4.10.2/axe.min.js -o axe.min.js
```

Edit `CHROME` in `scan.py` if your Chrome/Chromium executable lives elsewhere.

## Usage

```bash
python scan.py https://example.com desktop
python scan.py https://example.com mobile
```

Reports are written to `products/clearcheck_samples/`.

## Notes

- Automated checks catch only part of accessibility; the service also does a manual keyboard/focus pass.
- Do not scan systems you are not authorized to test. This tool only loads public pages like a browser.
- `find_leads.py` scans recent public Show HN sites for demonstration/lead research; be respectful and do not use it for spam.

## GitHub Action

Use the composite action in `.github/workflows/accessibility.yml`:

```yaml
name: Accessibility scan
on: [pull_request]
jobs:
  clearcheck:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ermaotietest/clearcheck-scan@main
        with:
          url: https://your-preview-url.example.com
          viewport: desktop
```

The action runs the scanner and uploads the Markdown/JSON/PNG report as a build artifact. It does not post comments or require secrets.
