from playwright.sync_api import sync_playwright
A="/workspace/rayls-w6-canton-vs-ethereum/assets"
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox","--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1600,"height":900})
    for src,out in [("term_canton","terminal-canton-3participant"),("term_ethrayls","terminal-eth-rayls-rpc"),("term_raylspn","terminal-rayls-private-network"),("term_raylspn2","terminal-rayls-5ledger")]:
        pg.goto(f"file://{A}/html/{src}.html"); pg.wait_for_timeout(600)
        print(out, pg.evaluate("()=>{const p=document.querySelector('pre'),t=document.querySelector('.term');return {pre:p.scrollHeight,term:t.clientHeight-46, wide:p.scrollWidth>p.clientWidth}}"))
        pg.screenshot(path=f"{A}/{out}.png")
    b.close()