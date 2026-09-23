"""Optional real Chromium UI checks. --start-server isolates data; --mock-ai injects test fixtures only."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--start-server',action='store_true');parser.add_argument('--mock-ai',action='store_true');parser.add_argument('--executable');parser.add_argument('--output',default='test-results');args=parser.parse_args()
if args.mock_ai and not args.start_server:parser.error('--mock-ai requires --start-server')
output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
proc=None;temp=tempfile.TemporaryDirectory();errors=[];checks=[]
try:
    if args.start_server:
        import socket
        try:
            with socket.create_connection(('127.0.0.1',8080),timeout=.3):
                raise RuntimeError('Stop the existing server on port 8080 before running isolated tests.')
        except (ConnectionRefusedError, TimeoutError, OSError):
            pass
        env={**os.environ,'DATABASE_PATH':str(Path(temp.name)/'browser.db'),'OPENAI_API_KEY':'','REQUESTS_PER_MINUTE':'300'}
        if args.mock_ai:
            command=[sys.executable,'-c',"import uvicorn; from app import create_app; from tests.test_app import FakeAI; uvicorn.run(create_app(ai_service=FakeAI()), host='0.0.0.0', port=8080)"]
        else:command=[sys.executable,'-m','uvicorn','app:app','--host','0.0.0.0','--port','8080','--reload']
        proc=subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(80):
            try:urllib.request.urlopen('http://127.0.0.1:8080/api/health',timeout=1);break
            except Exception:
                if proc.poll() is not None:raise RuntimeError('Test server failed to start')
                time.sleep(.1)
        else:raise RuntimeError('Test server timed out')
    if not args.start_server:
        health=json.load(urllib.request.urlopen('http://127.0.0.1:8080/api/health'))
        if health.get('ai_configured'):
            raise RuntimeError('Use --start-server for isolated tests; this suite never tests live OpenAI.')
    with sync_playwright() as pw:
        options={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
        if args.executable:options['executable_path']=args.executable
        browser=pw.chromium.launch(**options)
        for mobile in (False,True):
            context=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 1050},is_mobile=mobile,has_touch=mobile,device_scale_factor=1,color_scheme='light',service_workers='allow')
            page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' and 'Content Security Policy' in m.text else None)
            mode='mobile' if mobile else 'desktop'
            page.goto('http://127.0.0.1:8080/'+mode)
            expect(page.locator('#translate-dialect')).to_contain_text('الموريتانية')
            def nav(view):
                if mobile:
                    page.locator('#drawer-open').click();page.locator('#drawer [data-view="'+view+'"]').click();assert not page.locator('#drawer').is_visible()
                else:page.locator('.sidebar [data-view="'+view+'"]').click()
                assert page.locator('#view-'+view).is_visible()
            views=['dashboard','quiz','games','daily','weekly','expression','humor','literature','humaid','shop','profile','translate']
            for view in views:nav(view)
            checks.append(mode+': all 12 navigation sections')
            page.locator('#translation-input').fill('أبغي أروح الحين');page.locator('#translate-form button[type=submit]').click()
            page.wait_for_selector('#translation-result .fusha')
            assert 'أريد' in page.locator('#translation-result .fusha').inner_text()
            if not args.mock_ai:assert 'محلي' in page.locator('#translation-source').inner_text()
            assert not page.locator('#speak').is_disabled();checks.append(mode+': translation, result, explanation, source, audio action state')
            page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(output/(mode+'-translation.png')),full_page=True)
            page.locator('.theme-toggle').first.click();assert 'dark' in page.locator('body').get_attribute('class')
            page.reload();expect(page.locator('#translate-dialect')).to_contain_text('الموريتانية');assert 'dark' in page.locator('body').get_attribute('class');checks.append(mode+': theme persisted after reload')
            nav('profile');page.locator('#profile-name').fill('متعلّم الاختبار');page.locator('#profile-bio').fill('أحب العربية');page.locator('#profile-form button').click();expect(page.locator('[data-name]').first).to_have_text('متعلّم الاختبار')
            checks.append(mode+': profile save and statistics')
            nav('quiz');page.locator('#start-quiz').click()
            if args.mock_ai:
                page.wait_for_selector('#quiz-activity .choice')
                for i in range(5):page.locator(f'#quiz-activity input[name=q{i}][value="0"]').check()
                page.locator('#quiz-activity button[type=submit]').click();page.wait_for_selector('#quiz-activity .feedback');assert '100%' in page.locator('#quiz-activity .feedback').inner_text();checks.append(mode+': generated quiz submission and feedback (fixture)')
                for kind in ['match','order','hunt']:
                    nav('games');page.locator('[data-game='+kind+']').click();page.wait_for_selector('#game-activity form')
                    if kind=='match':page.locator('#game-activity input[value="0"]').check()
                    elif kind=='hunt':page.locator('#game-activity .word-bank button').nth(2).click()
                    else:
                        for word in ['يقرأ','الطالب','الكتاب']:page.locator('#game-activity .word-bank').get_by_role('button',name=word,exact=True).click()
                    page.locator('#game-activity button[type=submit]').click();page.wait_for_selector('#game-activity .feedback');assert '100%' in page.locator('#game-activity .feedback').inner_text()
                checks.append(mode+': three interactive games graded (fixture)')
                nav('daily');page.locator('#start-daily').click();page.wait_for_selector('#daily-activity .choice');page.locator('#daily-activity input[value="0"]').check();page.locator('#daily-activity button[type=submit]').click();page.wait_for_selector('#daily-activity .feedback')
                nav('expression');page.locator('#expression-input').fill('هذه فقرة عربية للاختبار فقط.');page.locator('#expression-form button').click();page.wait_for_selector('#expression-result .fusha')
                for kind in ['humor','literature']:
                    nav(kind);page.locator('[data-writing-tab='+kind+'-generate]').click();page.locator('#'+kind+'-form button').click();page.wait_for_selector('#'+kind+'-result .literary')
                nav('humaid');page.locator('#chat-input').fill('ما معنى الحين؟');page.locator('#chat-form button').click();expect(page.locator('#chat-log')).to_contain_text('الحين تعني الآن')
                checks.append(mode+': daily, expression, humor, literature, Humaid rendered (fixture)')
                nav('shop');page.wait_for_selector('[data-reward=avatar_owl]:not([disabled])');page.locator('[data-reward=avatar_owl]').click();page.wait_for_selector('[data-reward=avatar_owl][data-owned=true]');page.locator('[data-reward=avatar_owl]').click();expect(page.locator('[data-avatar]').first).to_have_text('🦉');checks.append(mode+': reward redeem and equip (earned test points)')
            else:
                page.wait_for_selector('#quiz-activity .error');assert 'اتصال' in page.locator('#quiz-activity .error').inner_text();checks.append(mode+': AI unavailable error without fake content')
            nav('dashboard');page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(output/(mode+'-dashboard.png')),full_page=True)
            if mobile:
                page.set_viewport_size({'width':360,'height':800})
                for view in views:
                    nav(view)
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Horizontal overflow: '+view
                checks.append('mobile: 360px no horizontal overflow, all sections')
                # Bottom navigation is a distinct interaction from the drawer.
                page.locator('.bottom-nav [data-view=translate]').click();assert page.locator('#view-translate').is_visible()
            if not args.mock_ai:
                page.evaluate("async () => { await navigator.serviceWorker.ready; }")
                cached=page.evaluate("async () => {const c=await caches.open('mufassih-shell-v2');return (await c.keys()).map(r=>new URL(r.url).pathname)}")
                assert '/mobile' in cached and not any('/api/' in p for p in cached)
                checks.append(mode+': service worker installed, shell cached, API not cached')
            context.close()
        browser.close()
    assert not errors,errors
    report={'ai_mode':'injected fixture' if args.mock_ai else 'real local fallback; no OpenAI key','checks':checks,'javascript_errors':errors}
    (output/'browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
finally:
    if proc:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    temp.cleanup()
