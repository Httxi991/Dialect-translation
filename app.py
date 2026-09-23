from contextlib import asynccontextmanager
from collections import defaultdict, deque
from hashlib import sha256
from time import monotonic
import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware
from services.config import ROOT, settings
from services.storage import Repository
from services.openai_service import OpenAIService, AIError
from services.schemas import (TranslateInput, LearningInput, GameInput, Submission, ExpressionInput,
                              ContentInput, ChatInput, ProfileInput, RewardInput, EquipInput, HumorInput, LiteratureInput, TextUploadInput, SaveTextInput)
from services.translation import translate, DIALECTS
from services.learning import generate_activity, grade
from services.content import expression, content, chat
from services.rewards import REWARDS

NAV=[('translate','التحويل','✦'),('dashboard','لوحة التقدم','◫'),('quiz','الاختبارات','✓'),('games','الألعاب','◇'),
     ('daily','التحدي اليومي','☀'),('weekly','المسار الأسبوعي','↗'),('expression','نافذة التعبير','✎'),
     ('humor','اضحك مع الفصحى','☺'),('literature','أدبنا الفصيح','❧'),('humaid','Humaid','✧'),
     ('shop','المكافآت','♧'),('profile','ملفي الشخصي','◉')]
def create_app(repository=None, ai_service=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.repo=repository or Repository()
        app.state.ai=ai_service or OpenAIService()
        yield
        await app.state.ai.close()
    app=FastAPI(title='مُفصّح اللسان',version='1.1.0',lifespan=lifespan,docs_url=None,redoc_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=settings.allowed_hosts.split(','))
    templates=Jinja2Templates(directory=ROOT/'templates')
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    windows=defaultdict(deque)
    @app.middleware('http')
    async def guard(request:Request,call_next):
        path=request.url.path
        if path.startswith('/api/'):
            if request.method not in ('GET','HEAD'):
                if request.headers.get('x-mufassih-client')!='web' or request.headers.get('sec-fetch-site')=='cross-site':
                    return JSONResponse({'error':{'code':'forbidden','message':'طلب غير مسموح. افتح التطبيق من صفحته الأصلية.'}},403)
                if request.headers.get('content-type','').split(';')[0]!='application/json':
                    return JSONResponse({'error':{'code':'content_type','message':'نوع الطلب غير صالح.'}},415)
                # Bound the actual body, not just the untrusted Content-Length.
                body=b''
                async for chunk in request.stream():
                    body+=chunk
                    if len(body)>40000:return JSONResponse({'error':{'code':'too_large','message':'النص طويل جدًا.'}},413)
                request._body=body
            ip=request.client.host if request.client else 'local'
            now=monotonic()
            if len(windows)>10000:
                for k in list(windows):
                    if not windows[k] or now-windows[k][-1]>60:del windows[k]
            q=windows[ip]
            while q and now-q[0]>60:q.popleft()
            if request.method=='POST':
                if len(q)>=settings.rpm:return JSONResponse({'error':{'code':'rate_limit','message':'طلبات كثيرة خلال دقيقة. انتظر قليلًا ثم حاول.'}},429)
                q.append(now)
            uid=app.state.repo.user(request.cookies.get('mufassih_session'))
            request.state.uid=uid
        response=await call_next(request)
        if path.startswith('/api/'):
            response.headers['Cache-Control']='no-store'
            if request.cookies.get('mufassih_session')!=request.state.uid:
                response.set_cookie('mufassih_session',request.state.uid,httponly=True,samesite='strict',secure=settings.secure,max_age=60*60*24*365)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='same-origin'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        return response
    @app.exception_handler(AIError)
    async def ai_error(request,exc):return JSONResponse({'error':{'code':exc.code,'message':exc.message}},exc.status)
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):return JSONResponse({'error':{'code':'validation','message':'تحقق من المدخلات: النص مطلوب ويجب ألا يتجاوز الحد المسموح، والخيارات يجب أن تكون صحيحة.'}},422)
    @app.exception_handler(ValueError)
    async def bad_value(request,exc):return JSONResponse({'error':{'code':'invalid_action','message':str(exc)}},400)
    @app.exception_handler(Exception)
    async def unexpected(request,exc):
        logging.getLogger('mufassih').error('Unhandled error type: %s',type(exc).__name__)
        return JSONResponse({'error':{'code':'server_error','message':'تعذر إتمام العملية. حاول مرة أخرى.'}},500)
    @app.get('/',response_class=HTMLResponse)
    async def root(request:Request):
        agent=request.headers.get('user-agent','').lower()
        return RedirectResponse('/mobile' if any(x in agent for x in ('android','iphone','ipad','mobile')) else '/desktop',status_code=307,headers={'Vary':'User-Agent'})
    @app.get('/desktop',response_class=HTMLResponse)
    async def desktop(request:Request):return templates.TemplateResponse(request=request,name='desktop.html',context={'nav':NAV,'mode':'desktop'})
    @app.get('/mobile',response_class=HTMLResponse)
    async def mobile(request:Request):return templates.TemplateResponse(request=request,name='mobile.html',context={'nav':NAV,'mode':'mobile'})
    @app.get('/manifest.json')
    async def manifest():return FileResponse(ROOT/'static/manifest.json',media_type='application/manifest+json')
    @app.get('/service-worker.js')
    async def worker():return FileResponse(ROOT/'static/service-worker.js',media_type='application/javascript',headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})
    @app.get('/api/health')
    async def health():return {'ok':True,'ai_configured':app.state.ai.enabled,'model':settings.model,'timezone':'UTC'}
    @app.get('/api/bootstrap')
    async def bootstrap(request:Request):
        return {**app.state.repo.snapshot(request.state.uid),'dialects':DIALECTS,'rewards':REWARDS,'ai_configured':app.state.ai.enabled,'model':settings.model,'daily_ai_limit':settings.daily_limit}
    @app.get('/api/profile')
    async def profile(request:Request):return app.state.repo.snapshot(request.state.uid)
    @app.post('/api/profile')
    async def save_profile(request:Request,data:ProfileInput):
        app.state.repo.update_profile(request.state.uid,data.model_dump());return app.state.repo.snapshot(request.state.uid)
    @app.post('/api/translate')
    async def translation(request:Request,data:TranslateInput):
        uid=request.state.uid;repo=app.state.repo
        result=await translate(data,app.state.ai,repo,uid)
        repo.event(uid,'translate',meta={'dialect':result['detected_dialect'],'words':[c['replacement'] for c in result['changes']]})
        return result
    @app.post('/api/quiz')
    async def quiz(request:Request,data:LearningInput):return await generate_activity('quiz',data,app.state.ai,app.state.repo,request.state.uid)
    @app.post('/api/games')
    async def games(request:Request,data:GameInput):return await generate_activity(data.kind,data,app.state.ai,app.state.repo,request.state.uid)
    @app.post('/api/daily')
    async def daily(request:Request,data:LearningInput):return await generate_activity('daily',data,app.state.ai,app.state.repo,request.state.uid)
    @app.post('/api/activities/{activity_id}/submit')
    async def submit(request:Request,activity_id:str,data:Submission):
        if len(activity_id)>100:raise HTTPException(404)
        return app.state.repo.submit(request.state.uid,activity_id,data.answers,grade)
    @app.post('/api/weekly/claim')
    async def claim(request:Request):return {'points':app.state.repo.claim_week(request.state.uid)}
    @app.post('/api/expression')
    async def evaluate(request:Request,data:ExpressionInput):
        return await expression(data,app.state.ai,app.state.repo,request.state.uid)
    @app.post('/api/humor/rewrite')
    async def rewrite_humor(request:Request,data:HumorInput):
        from services.writing import assess
        return await assess('humor_rewrite',data,app.state.ai,app.state.repo,request.state.uid)
    @app.post('/api/literature/refine')
    async def refine_literature(request:Request,data:LiteratureInput):
        from services.writing import assess
        return await assess('literature_refine',data,app.state.ai,app.state.repo,request.state.uid)
    @app.get('/api/writing/examples')
    async def examples():
        from services.writing import EXAMPLES
        return EXAMPLES
    @app.post('/api/literature/import-txt')
    async def import_txt(data:TextUploadInput):
        from services.writing import decode_txt
        return decode_txt(data)
    @app.get('/api/literature/saved')
    async def saved_texts(request:Request):
        from services.writing_storage import list_texts
        return {'items':list_texts(app.state.repo,request.state.uid)}
    @app.post('/api/literature/saved')
    async def save_text(request:Request,data:SaveTextInput):
        from services.writing_storage import save_text
        return save_text(app.state.repo,request.state.uid,data)
    @app.get('/api/literature/saved/{text_id}')
    async def get_saved_text(request:Request,text_id:str):
        from services.writing_storage import get_text
        return get_text(app.state.repo,request.state.uid,text_id)
    @app.post('/api/content')
    async def generate_content(request:Request,data:ContentInput):
        result=await content(data,app.state.ai,app.state.repo,request.state.uid)
        from services.writing_storage import mark_generated
        mark_generated(app.state.repo,request.state.uid,result.body)
        app.state.repo.event(request.state.uid,'content',meta={'kind':data.kind,'mode':'generate'})
        return {**result.model_dump(),'source':'ai','mode':'generate','counts_as_user_performance':False}
    @app.post('/api/humaid')
    async def humaid(request:Request,data:ChatInput):return (await chat(data,app.state.ai,app.state.repo,request.state.uid)).model_dump()
    @app.post('/api/shop/redeem')
    async def redeem(request:Request,data:RewardInput):
        app.state.repo.redeem(request.state.uid,data.reward_id);return app.state.repo.snapshot(request.state.uid)
    @app.post('/api/shop/equip')
    async def equip(request:Request,data:EquipInput):
        app.state.repo.equip(request.state.uid,data.reward_id);return app.state.repo.snapshot(request.state.uid)
    return app
app=create_app()
