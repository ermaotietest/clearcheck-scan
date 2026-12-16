#!/usr/bin/env python3
"""Scan recent Show HN public sites for accessibility violations and public contact emails."""
import sys, re, json, requests, datetime
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent.parent
AXE = ROOT / "tools" / "clearcheck" / "axe.min.js"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

def get_shows(limit=60):
    r = requests.get("https://hn.algolia.com/api/v1/search_by_date", params={"tags":"show_hn","hitsPerPage":limit}, headers={"User-Agent":"Mozilla/5.0"}, timeout=25)
    out = []
    for it in r.json().get("hits", []):
        u = it.get("url") or ""
        if not u.startswith("http"): continue
        host = urlparse(u).netloc.lower()
        if any(x in host for x in ["github.com","youtube.com","news.ycombinator.com","apps.apple.com","codeberg.org","sourceforge.net"]): continue
        out.append({"title": it.get("title"), "url": u, "hn_id": it.get("objectID"), "created": it.get("created_at")})
    return out

def scan_one(ctx, url):
    pg = ctx.new_page()
    try:
        resp = pg.goto(url, wait_until="domcontentloaded", timeout=18000)
        pg.wait_for_timeout(1200)
        html = pg.content()
        emails = sorted(set(re.findall(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', html)))
        emails = [e for e in emails if not e.lower().startswith(("you@","example@")) and not re.search(r'\.(png|jpg|jpeg|webp|svg)$', e, re.I)][:5]
        pg.add_script_tag(path=str(AXE))
        res = pg.evaluate("""async () => { const r = await axe.run(document, { runOnly: { type:'tag', values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] } }); return r.violations.map(v=>({id:v.id,impact:v.impact,help:v.help,nodes:v.nodes.length})); }""")
        title = pg.title()
        status = resp.status if resp else None
        return {"url": url, "final_url": pg.url, "status": status, "title": title, "emails": emails, "violations": res, "violation_count": len(res), "affected": sum(v["nodes"] for v in res)}
    except Exception as e:
        return {"url": url, "error": str(e)[:160]}
    finally:
        pg.close()

if __name__ == "__main__":
    shows = get_shows(80)
    seen = set(); targets=[]
    for s in shows:
        host=urlparse(s["url"]).netloc.lower()
        if host in seen: continue
        seen.add(host); targets.append(s)
    targets=targets[:30]
    out=[]
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True, executable_path=CHROME, args=["--no-sandbox"])
        ctx=b.new_context(viewport={"width":1280,"height":900}, user_agent="Mozilla/5.0 ClearCheckAudit/1.0", bypass_csp=True)
        for s in targets:
            res=scan_one(ctx, s["url"]); res.update({"hn_title":s["title"],"hn_id":s["hn_id"],"created":s["created"]})
            out.append(res)
            print(json.dumps({k:res.get(k) for k in ["url","status","emails","violation_count","affected","error"]}, ensure_ascii=False))
        b.close()
    (ROOT/"research"/"clearcheck_leads.json").write_text(json.dumps(out, indent=2))
    print("saved", ROOT/"research"/"clearcheck_leads.json")
