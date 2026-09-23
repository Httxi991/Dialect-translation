"""Browser coverage for v1.1 writing features, with FakeAI on an isolated local server."""
import argparse,json,os,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--executable');p.add_argument('--output',default='test-results/writing');args=p.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
checks=[];errors=[]
with tempfile.TemporaryDirectory() as tmp:
 env={**os.environ,'DATABASE_PATH':str(Path(tmp)/'test.db'),'OPENAI_API_KEY':'','REQUESTS_PER_MINUTE':'500','COOKIE_SECURE':'false'}
 command=[sys.executable,'-c',"import uvicorn;from app import create_app;from tests.test_app import FakeAI;uvicorn.run(create_app(ai_service=FakeAI()),host='127.0.0.1',port=8081)"]
 proc=subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   try:urllib.request.urlopen('http://127.0.0.1:8081/api/health',timeout=1);break
   except Exception:
    if proc.poll() is not None:raise RuntimeError('Test server failed')
    time.sleep(.1)
  with sync_playwright() as pw:
   opts={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
   if args.executable:opts['executable_path']=args.executable
   browser=pw.chromium.launch(**opts)
   for mobile in [False,True]:
    mode='mobile' if mobile else 'desktop'
    ctx=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 1000},is_mobile=mobile,has_touch=mobile,service_workers='block')
    page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8081/'+mode)
    expect(page.locator('#humor-example')).to_contain_text('صديق الكتب')
    def nav(view):
     if mobile:
      page.locator('#drawer-open').click();page.locator('#drawer [data-view='+view+']').click()
     else:page.locator('.sidebar [data-view='+view+']').click()
     expect(page.locator('#view-'+view)).to_be_visible()
    nav('expression')
    for style in ['فصيح مباشر','فصيح مجازي','بلاغي']:
     page.locator('#expression-input').fill('هذه عبارتي الأصلية عن يوم جميل.')
     page.locator('#expression-style').select_option(style)
     page.locator('#expression-form button').click()
     expect(page.locator('#expression-result .rubric-item')).to_have_count(4)
     expect(page.locator('#expression-result .original-text')).to_have_text('هذه عبارتي الأصلية عن يوم جميل.')
     if style!='فصيح مباشر':expect(page.locator('#expression-result')).to_contain_text('الصور المجازية')
    checks.append(mode+': three expression styles, original, four-part rubric, rhetoric, no duplicate reward')
    nav('humor');page.locator('#humor-input').fill('قلت لصاحبي: من يوقظ المنبه؟');page.locator('#humor-style').select_option('ذكي وسريع');page.locator('#humor-rewrite-form button').click()
    expect(page.locator('#humor-rewrite-result')).to_contain_text('ملاحظة عن الطرافة');expect(page.locator('#humor-rewrite-result')).to_contain_text('اقتراح بديل')
    page.locator('#humor-example').select_option('humor-clock');page.locator('#humor-rewrite-form button').click();expect(page.locator('#humor-rewrite-result')).to_contain_text('لا يدخل في درجات كتابتك')
    page.locator('[data-writing-tab=humor-generate]').click();page.locator('#humor-topic').fill('المدرسة');page.locator('#humor-form button').click();expect(page.locator('#humor-result .literary')).to_be_visible()
    expect(page.locator('#humor-result')).to_contain_text('لا يدخل في تقييم كتابتك')
    checks.append(mode+': humor process/example/generate tabs, descriptive humor, labeled alternative')
    nav('literature');page.locator('#literature-input').fill('عاد سالم من المكتبة، ثم قرأ كتابه حتى المساء.')
    page.locator('#literature-type').select_option('قصة قصيرة');page.locator('#literature-tone').select_option('أقوى تعبيرًا');page.locator('#literature-refine-form button.primary').click();expect(page.locator('#literature-refine-result .rubric-item')).to_have_count(4)
    expect(page.locator('#save-literature-form')).to_be_visible();page.locator('#saved-title').fill('قصتي <img src=x onerror=alert(1)>');page.locator('#save-literature-form button').click()
    page.locator('#literature-input-method').select_option('library');expect(page.locator('#saved-text-select option')).to_have_count(2)
    page.locator('#literature-input').fill('تغيير لم يتم تحليله.');sid=page.locator('#saved-text-select option').nth(1).get_attribute('value');page.locator('#saved-text-select').select_option(sid);page.locator('#open-saved-text').click()
    expect(page.locator('#literature-input')).to_have_value('عاد سالم من المكتبة، ثم قرأ كتابه حتى المساء.');expect(page.locator('#literature-refine-result .fusha')).to_have_text('هذه فقرة عربية سليمة.')
    expect(page.locator('#literature-refine-result img')).to_have_count(0)
    checks.append(mode+': typed literature, text type/tone, save original+rewrite, reopen both, safe title')
    page.locator('#literature-example').select_option('description-garden');expect(page.locator('#literature-type')).to_have_value('وصف');page.locator('#literature-refine-form button.primary').click();expect(page.locator('#literature-refine-result')).to_contain_text('لا يدخل في درجات كتابتك')
    page.locator('#literature-input-method').select_option('upload')
    upload='<script>window.INJECTED=true</script> نص من ملف عربي.'
    page.locator('#literature-file').set_input_files({'name':'story.txt','mimeType':'text/plain','buffer':upload.encode()});expect(page.locator('#upload-status')).to_contain_text('تم تحميل النص');expect(page.locator('#literature-input')).to_have_value(upload)
    page.locator('#literature-refine-form button.primary').click();expect(page.locator('#literature-refine-result .original-text')).to_have_text(upload)
    assert page.evaluate('window.INJECTED === undefined');expect(page.locator('#literature-refine-result script')).to_have_count(0)
    for name,raw,message in [('bad.pdf',b'abc','TXT'),('huge.txt',b'a'*17000,'16'),('binary.txt',b'abc\x00','بيانات ثنائية'),('empty.txt',b'','فارغ'),('too-long.txt',b'a'*4001,'4000')]:
     page.locator('#literature-file').set_input_files({'name':name,'mimeType':'text/plain','buffer':raw});expect(page.locator('#upload-status')).to_contain_text(message);expect(page.locator('#literature-input')).to_have_value(upload)
    checks.append(mode+': TXT import, binary/empty/type/size/character errors, previous input kept, HTML stays text')
    page.locator('[data-writing-tab=literature-generate]').click();page.locator('#literature-topic').fill('الأمل');page.locator('#literature-form button').click();expect(page.locator('#literature-result .literary')).to_be_visible();expect(page.locator('#literature-result')).to_contain_text('لا يدخل في تقييم كتابتك')
    for selector in ['#literature-result','#humor-result','#expression-result']:
     assert page.locator(selector+' .result-actions button').count()==2
    checks.append(mode+': literary generation retained, generated origin marked, copy/listen actions present')
    nav('expression');page.locator('#expression-input').fill('هذا نص لن يُحذف عند فشل الاتصال.')
    page.route('**/api/expression',lambda route:route.fulfill(status=503,content_type='application/json',body=json.dumps({'error':{'message':'اتصال الذكاء الاصطناعي غير متاح.'}})))
    page.locator('#expression-form button').click();expect(page.locator('#expression-result .error')).to_be_visible();expect(page.locator('#expression-input')).to_have_value('هذا نص لن يُحذف عند فشل الاتصال.');expect(page.locator('#expression-form button')).to_be_enabled();expect(page.locator('#expression-result .rubric-item')).to_have_count(0)
    page.unroute('**/api/expression');checks.append(mode+': failure preserves input, no fake scores, button recovers')
    nav('dashboard');expect(page.locator('#writing-stats')).to_contain_text('تهذيب الأدب');expect(page.locator('#writing-stats')).to_contain_text('معيار سابق');checks.append(mode+': distinct statistics and legacy score group')
    for dark in [False,True]:
     page.evaluate('(dark)=>document.body.classList.toggle("dark",dark)',dark)
     for view in ['expression','humor','literature','dashboard']:
      nav(view)
      if mobile:page.set_viewport_size({'width':360,'height':800})
      assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(mode,view,dark)
    nav('literature');page.locator('[data-writing-tab=literature-process]').click();page.evaluate('scrollTo(0,0)');page.screenshot(path=str(out/(mode+'-writing.png')),full_page=True)
    checks.append(mode+': light/dark RTL, navigation and no horizontal overflow at tested viewport')
    ctx.close()
   browser.close()
  assert not errors,errors
  report={'mode':'injected FakeAI; no real OpenAI calls','checks':checks,'javascript_errors':errors}
  (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
 finally:
  proc.terminate()
  try:proc.wait(timeout=10)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
