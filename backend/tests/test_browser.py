"""Real Chromium smoke tests; run with MOTOIQ_HTTP_BROWSER_TEST=1 and a browser installed."""
import os, subprocess, sys, time, socket, shutil
import pytest, httpx
from pathlib import Path
from browser_support import complete_discovery

pytestmark=pytest.mark.skipif(os.getenv('MOTOIQ_HTTP_BROWSER_TEST')!='1',reason='Opt-in browser test')

@pytest.fixture(scope='module')
def live():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    env={k:v for k,v in os.environ.items() if k not in ['AI_API_KEY','AI_MODEL','OSRM_BASE_URL','ENABLE_OPEN_METEO','GOOGLE_MAPS_API_KEY','GOOGLE_MAPS_ENABLE_ELEVATION']}
    env['PYTHONPATH']=str(Path(__file__).resolve().parent)
    script=f"from browser_support import configure; configure(); import uvicorn; uvicorn.run('app.main:app',host='127.0.0.1',port={port})"
    p=subprocess.Popen([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f'http://127.0.0.1:{port}'
    try:
        for _ in range(60):
            try:
                if httpx.get(url+'/api/health',timeout=1).status_code==200:break
            except httpx.HTTPError: time.sleep(.1)
        else:raise RuntimeError('Server did not start')
        yield url
    finally:p.terminate();p.wait(timeout=10)

def test_desktop_and_mobile_flow(live):
    from playwright.sync_api import sync_playwright, expect
    with sync_playwright() as p:
        executable=os.getenv('CHROMIUM_PATH') or shutil.which('chromium') or None
        browser=p.chromium.launch(executable_path=executable,args=['--no-sandbox'])
        try:
            for viewport in [{'width':1440,'height':900},{'width':390,'height':844}]:
                page=browser.new_page(viewport=viewport); errors=[]
                page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(live);expect(page.locator('#status')).to_have_text('Offline engine')
                complete_discovery(page)
                page.locator('#ride-form button').click();expect(page.locator('#ride-result')).to_contain_text('Suggested gear')
                page.locator('#question').fill('What if my budget increases?');page.locator('#chat-form button').click();expect(page.locator('#chat-result')).to_contain_text('OFFLINE / RULE ENGINE')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                if os.getenv('MOTOIQ_SCREENSHOT_DIR'):
                    output=Path(os.environ['MOTOIQ_SCREENSHOT_DIR']);output.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output/f"motoiq-{viewport['width']}.png"),full_page=True)
                page.reload();expect(page.locator('#favourite_id')).to_have_value('himalayan450');expect(page.locator('#home_query')).to_have_value('');expect(page.locator('#results')).to_be_hidden();assert not errors
                page.close()
        finally:browser.close()
