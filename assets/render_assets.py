import sys
from playwright.sync_api import sync_playwright
A = "/workspace/rayls-w6-canton-vs-ethereum/assets"
JOBS = {"hero":"hero-competitor-spy-test","bench":"benchmark-finality-cost","canton":"proof-canton-3participant","ethrayls":"proof-eth-rayls-rpc","raylspn":"proof-rayls-private-network","five":"proof-5ledger-visibility-boundary"}
only = sys.argv[1:] or list(JOBS)
CHK = """() => { const r=[]; for (const e of document.querySelectorAll('*')) { const b=e.getBoundingClientRect(); if (b.width&&(b.right>1600.5||b.bottom>900.5||b.left<-0.5)) r.push('OUT '+e.tagName+'.'+e.className+' '+Math.round(b.right)+'x'+Math.round(b.bottom)); if (['col','right','left','pre','brow','crow','note','term','cal'].some(c=>e.classList.contains(c)||e.tagName.toLowerCase()===c) && e.scrollHeight>e.clientHeight+1) r.push('OVERFLOW '+e.tagName+'.'+e.className+' '+e.scrollHeight+'>'+e.clientHeight+'  ');
 if (e.scrollWidth>e.clientWidth+1 && getComputedStyle(e).overflow!=='visible') r.push('HOVER '+e.tagName+'.'+e.className);}
 const f=document.querySelector('.foot'); if(f){const ft=f.getBoundingClientRect().top; for(const e of document.querySelectorAll('body > *:not(.foot):not(.grid):not(.glow)')){const b=e.getBoundingClientRect(); if(b.bottom>ft+0.5&&b.height>0) r.push('OVERLAP FOOT '+e.className+' '+Math.round(b.bottom)+'>'+Math.round(ft));}}
 return r; }"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width":1600,"height":900})
    for k in only:
        pg.goto(f"file://{A}/html/{k}.html"); pg.wait_for_timeout(700)
        print(JOBS[k], "issues:", pg.evaluate(CHK)[:8]); pg.screenshot(path=f"{A}/{JOBS[k]}.png")
    b.close()
