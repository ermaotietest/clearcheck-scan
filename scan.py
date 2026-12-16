#!/usr/bin/env python3
"""Run a quick public-page accessibility scan with Playwright + axe-core and write a Markdown report."""
import sys, os, json, time, datetime, re
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent.parent
AXE = ROOT / "tools" / "clearcheck" / "axe.min.js"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

def scan(url, outdir=None, viewport="desktop"):
    from playwright.sync_api import sync_playwright
    outdir = Path(outdir) if outdir else ROOT / "products" / "clearcheck_samples"
    outdir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", url.split("//", 1)[-1].split("/", 1)[0]).strip("-")[:60]
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    vp = {"width": 1280, "height": 900} if viewport == "desktop" else {"width": 390, "height": 844}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME, args=["--no-sandbox"])
        ctx = b.new_context(viewport=vp, user_agent="Mozilla/5.0 ClearCheckAudit/1.0", bypass_csp=True)
        pg = ctx.new_page()
        resp = pg.goto(url, wait_until="domcontentloaded", timeout=30000)
        try: pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception: pass
        pg.wait_for_timeout(1500)
        status = resp.status if resp else None
        title = pg.title()
        metrics = pg.evaluate("""() => {
          const perf = performance.getEntriesByType('navigation')[0] || {};
          const res = performance.getEntriesByType('resource') || [];
          const bytes = res.reduce((s,r)=>s+(r.transferSize||0),0);
          return {
            dom_nodes: document.getElementsByTagName('*').length,
            images: document.images.length,
            images_without_alt: Array.from(document.images).filter(i=>!i.hasAttribute('alt')).length,
            links: document.links.length,
            scripts: document.scripts.length,
            resource_count: res.length,
            resource_transfer_bytes: bytes,
            load_event_ms: perf.loadEventEnd ? Math.round(perf.loadEventEnd) : null,
            viewport: [window.innerWidth, window.innerHeight],
          };
        }""")
        pg.add_script_tag(path=str(AXE))
        axe_res = pg.evaluate("""async () => {
          const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] } });
          return {
            violations: r.violations.map(v => ({
              id: v.id, impact: v.impact, help: v.help, helpUrl: v.helpUrl, description: v.description,
              nodes: v.nodes.slice(0, 8).map(n => ({ target: n.target, html: (n.html||'').slice(0,300), failureSummary: (n.failureSummary||'').slice(0,400) }))
            })),
            passes: r.passes.length,
            incomplete: r.incomplete.length,
          };
        }""")
        shot = outdir / f"{slug}-{viewport}-{ts}.png"
        try: pg.screenshot(path=str(shot), full_page=False)
        except Exception: shot = None
        b.close()
    result = {"url": url, "final_url": pg.url if False else url, "status": status, "title": title, "viewport": viewport,
              "scanned_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "metrics": metrics, "axe": axe_res, "screenshot": str(shot) if shot else None}
    (outdir / f"{slug}-{viewport}-{ts}.json").write_text(json.dumps(result, indent=2))
    md = render_md(result)
    (outdir / f"{slug}-{viewport}-{ts}.md").write_text(md)
    return result, md, outdir / f"{slug}-{viewport}-{ts}.md"

def render_md(r):
    v = r["axe"]["violations"]
    lines = [f"# Quick accessibility scan — {r['url']}", "", f"- Scanned (UTC): {r['scanned_at']}", f"- HTTP status: {r['status']}", f"- Page title: {r['title']}", f"- Viewport: {r['viewport']} ({r['metrics']['viewport'][0]}×{r['metrics']['viewport'][1]})", f"- DOM nodes: {r['metrics']['dom_nodes']}; images: {r['metrics']['images']}; links: {r['metrics']['links']}; resource transfer: {r['metrics']['resource_transfer_bytes']/1024:.0f} KiB", "", f"**Automated WCAG A/AA violations found: {len(v)}** ({sum(len(x['nodes']) for x in v)} affected elements in top nodes). Automated scans catch only part of accessibility; manual keyboard/screen-reader testing is still needed.", "", "## Prioritized findings", ""]
    if not v:
        lines.append("No automated WCAG 2.x A/AA violations were detected by axe-core on this page. That is a clean automated result, not proof of full WCAG conformance.")
    for i, x in enumerate(v, 1):
        lines.append(f"### {i}. {x['impact'].upper()} — {x['help']} (`{x['id']}`)")
        lines.append(f"{x['description']} Reference: {x['helpUrl']}")
        for n in x['nodes'][:5]:
            tgt = ", ".join(str(t) for t in (n.get('target') or []))
            lines.append(f"- Target `{tgt}`: `{n.get('html','')[:180]}`")
            if n.get('failureSummary'):
                lines.append(f"  - {n['failureSummary'].replace(chr(10),' ')[:280]}")
        lines.append("")
    lines += ["## Suggested next step", "", "Fix the items above in order of impact. If you want a hand, ClearCheck delivers a concise prioritized audit with exact code-level fixes and a re-scan after your changes.", ""]
    return "\n".join(lines)

if __name__ == "__main__":
    url = sys.argv[1]
    vp = sys.argv[2] if len(sys.argv) > 2 else "desktop"
    res, md, path = scan(url, viewport=vp)
    print(json.dumps({"url": res["url"], "status": res["status"], "title": res["title"], "violations": len(res["axe"]["violations"]), "report": str(path), "impacts": {k: sum(1 for v in res["axe"]["violations"] if v["impact"]==k) for k in ["critical","serious","moderate","minor"]}}, ensure_ascii=False))
    print(md[:4000])
