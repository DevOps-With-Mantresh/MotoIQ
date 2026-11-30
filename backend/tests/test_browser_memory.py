"""Chromium DOM integration with a Python TestClient bridge; no live HTTP navigation."""
import os, shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import maps
from browser_support import search, route, complete_discovery

pytestmark=pytest.mark.skipif(os.getenv('MOTOIQ_BROWSER_TEST')!='1',reason='Opt-in browser test')

def test_ui_with_api_bridge(monkeypatch):
    from playwright.sync_api import sync_playwright, expect
    for key in ('AI_API_KEY','AI_MODEL','OSRM_BASE_URL','ENABLE_OPEN_METEO'):monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY','mock-browser-only')
    monkeypatch.setattr(maps,'search',search)
    monkeypatch.setattr(maps,'compute_route',route)
    root=Path(__file__).resolve().parents[2]/'frontend'
    html=(root/'index.html').read_text().replace('<link rel="stylesheet" href="style.css">','').replace('<script type="module" src="app.js"></script>','')
    core=(root/'core.js').read_text().replace('export ','')
    js=(root/'app.js').read_text().split('\n',1)[1]
    with TestClient(app) as client, sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or shutil.which('chromium') or None,args=['--no-sandbox'])
        try:
            for width,height in [(1440,900),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height});errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                def bridge(path, options):
                    import json
                    response=client.request(options.get('method','GET'),path,json=json.loads(options['body']) if options.get('body') else None)
                    return {'ok':response.is_success,'data':response.json()}
                page.expose_function('apiBridge',bridge)
                page.set_content(html);page.add_style_tag(content=(root/'style.css').read_text())
                page.evaluate("""() => {window.fetch=async (path,options={})=>{const r=await window.apiBridge(path,options);return {ok:r.ok,json:async()=>r.data}}; const m=new Map(); Object.defineProperty(window,'localStorage',{value:{getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}});} """)
                page.add_script_tag(content='(async()=>{'+core+'\n'+js+'\n})();')
                expect(page.locator('#status')).to_have_text('Offline engine');complete_discovery(page)
                page.locator('#ride-form button').click();expect(page.locator('#ride-result')).to_contain_text('Suggested gear');page.locator('#question').fill('What if my budget increases?');page.locator('#chat-form button').click();expect(page.locator('#chat-result')).to_contain_text('OFFLINE / RULE ENGINE')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth');assert page.evaluate("JSON.parse(localStorage.getItem('motoiq-profile')).favourite_id")=='himalayan450';assert not errors
                stored=page.evaluate("localStorage.getItem('motoiq-profile')")
                assert 'Indiranagar' not in stored and 'Manyata' not in stored
                assert page.evaluate("JSON.parse(localStorage.getItem('motoiq-profile')).route_context") is None
                if os.getenv('MOTOIQ_SCREENSHOT_DIR'):
                    out=Path(os.environ['MOTOIQ_SCREENSHOT_DIR']);out.mkdir(parents=True,exist_ok=True);page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(out/f'motoiq-{width}.png'),full_page=True)
                page.locator('#budget_inr').fill('200000')
                expect(page.locator('#results')).to_be_hidden()
                page.locator('#chat-form button').click()
                expect(page.locator('#error')).to_contain_text('Analyze your current routes first')
                page.locator('#reset').click()
                expect(page.locator('#home_query')).to_have_value('')
                assert page.evaluate("localStorage.getItem('motoiq-profile')") is None
                page.close()
        finally:browser.close()
