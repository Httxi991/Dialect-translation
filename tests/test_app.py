"""Deterministic contract tests. AI fixtures are injected; never served in production."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app import create_app
from services.storage import Repository
from services.openai_service import OpenAIService, AIError
from services.schemas import Translation, Quiz, Match, Order, Hunt, Question, Expression, Content, ChatReply
from services.translation import local_translate
from services.config import settings

QUESTION={'question':'ما المقابل الفصيح لكلمة «الحين»؟','choices':['الآن','أمس','غدًا','قريبًا'],'correct_answer':'الآن','explanation':'الحين تعني الآن في هذا السياق.'}
def writing_fixture(payload):
    return {'original':payload['text'],'corrected':'هذه فقرة عربية سليمة.','score':85,
            'criteria':[{'name':n,'score':v,'explanation':'شرح تعليمي للمعيار في الأصل.'} for n,v in zip(['سلامة اللغة','الوضوح','الترابط','ملاءمة الأسلوب'],[22,21,21,21])],
            'level':'جيد','corrections':[],'dialect_words':[],'dialect_changes':[],
            'strengths':['الفكرة مفهومة.'],'improvements':['يمكن ربط الجمل بصورة أوضح.'],
            'rhetoric':['صورة مجازية تعليمية في بيانات الاختبار.'] if payload.get('style') in ['فصيح مجازي','بلاغي'] else [],
            'humor_note':'ملاحظة وصفية عن الطرافة.' if payload.get('activity')=='humor_rewrite' else '',
            'alternative':'اقتراح بديل معلن.' if payload.get('activity')=='humor_rewrite' else '',
            'vocabulary':[],'feedback':'تابع التعلّم.','exercise':'اكتب جملة جديدة.'}
class FakeAI:
    enabled=True
    async def close(self):pass
    async def generate(self,schema,instruction,payload,uid,repo,**kwargs):
        if schema is Translation:
            result={'original':payload['text'],'fusha':'أريد أن أذهب إلى المكتبة الآن.','detected_dialect':'إماراتية محتملة','confidence':.7,'explanation':'حافظنا على المعنى.','changes':[{'original':'أبغي','replacement':'أريد','reason':'مقابل فصيح.'}],'learning_note':'نستخدم أن بعد أريد عند إتباعه بفعل.'}
        elif schema is Quiz:result={'questions':[{**QUESTION,'question':f'{i+1}: '+QUESTION['question']} for i in range(5)]}
        elif schema in (Question,Match):result=QUESTION.copy()
        elif schema is Order:result={'question':'رتّب الجملة','words':['الطالب','يقرأ','الكتاب'],'correct_answer':'يقرأ الطالب الكتاب','explanation':'الفعل ثم الفاعل ثم المفعول.'}
        elif schema is Hunt:result={'question':'اكتشف العامية','words':['هذا','الكتاب','وايد','مفيد'],'target_indices':[2],'replacements':['جدًا'],'explanation':'وايد كلمة عامية.'}
        elif schema is Expression:result=writing_fixture(payload)
        elif schema is Content:result={'title':'عنوان تعليمي','body':'محتوى تعليمي جديد.','explanation':'شرح المحتوى.','vocabulary':[],'attribution':'نص مولد، ليس اقتباسًا.'}
        elif schema is ChatReply:result={'answer':'الحين تعني الآن.','suggestions':['اكتب مثالًا.']}
        else:raise AssertionError(schema)
        return schema.model_validate(result)
class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.repo=Repository(Path(self.temp.name)/'test.db')
        self.client=TestClient(create_app(self.repo,FakeAI()));self.client.__enter__()
        self.headers={'X-Mufassih-Client':'web'}
    def tearDown(self):self.client.__exit__(None,None,None);self.temp.cleanup()
    def post(self,path,data={}):return self.client.post('/api/'+path,json=data,headers=self.headers)
    def test_routes_device_and_manifest(self):
        self.assertEqual(self.client.get('/',follow_redirects=False).headers['location'],'/desktop')
        self.assertEqual(self.client.get('/',headers={'User-Agent':'iPhone Mobile'},follow_redirects=False).headers['location'],'/mobile')
        for p in ['/desktop','/mobile','/api/health','/api/bootstrap','/api/profile','/manifest.json','/service-worker.js']:
            with self.subTest(path=p):self.assertEqual(self.client.get(p).status_code,200)
        self.assertIn('sidebar',self.client.get('/desktop').text);self.assertIn('bottom-nav',self.client.get('/mobile').text)
        self.assertNotIn('class="sidebar"',self.client.get('/mobile').text)
        m=self.client.get('/manifest.json').json()
        for i in m['icons']:self.assertEqual(self.client.get(i['src']).status_code,200)
        self.assertEqual(self.client.get('/service-worker.js').headers['service-worker-allowed'],'/')
        self.assertEqual(self.client.get('/.env').status_code,404)
    def test_translation_and_validation(self):
        for text in ['', '   ', 'ا'*2001]:self.assertEqual(self.post('translate',{'text':text}).status_code,422)
        self.assertEqual(self.post('translate',{'text':'أبغي أروح','level':'مجهول'}).status_code,422)
        r=self.post('translate',{'text':'أبغي أروح','level':'بليغ'});self.assertEqual(r.status_code,200);self.assertEqual(r.json()['source'],'ai')
        self.assertEqual(self.client.get('/api/profile').json()['stats']['translations'],1)
    def test_local_unavailable_all_ai_routes(self):
        class Offline(FakeAI):
            enabled=False
            async def generate(self,*args,**kwargs):raise AIError('ai_unavailable','هذه الميزة تحتاج إلى اتصال بالذكاء الاصطناعي.')
        self.client.app.state.ai=Offline()
        r=self.post('translate',{'text':'أبغي أروح الحين'}).json();self.assertEqual(r['source'],'local');self.assertEqual(r['fusha'],'أريد أن أذهب الآن')
        for route,data in [('quiz',{}),('games',{}),('daily',{}),('expression',{'text':'فقرة عربية طويلة للتجربة.'}),('content',{'kind':'humor'}),('humaid',{'message':'مرحبًا'})]:
            with self.subTest(route=route):self.assertEqual(self.post(route,data).status_code,503)
    def test_word_boundaries_and_unsupported_dialect(self):
        self.assertEqual(local_translate('وشاح جديد','auto')['fusha'],'وشاح جديد')
        self.assertEqual(local_translate('كلمة غير معروفة','الموريتانية')['fusha'],'كلمة غير معروفة')
        self.assertEqual(local_translate('ماشي','الإماراتية')['fusha'],'ماشي')
        self.assertEqual(local_translate('مش كويس','المصرية')['fusha'],'مش جيد') # negation retained
    def test_quiz_no_answers_and_replay(self):
        r=self.post('quiz').json();self.assertNotIn('correct_answer',json.dumps(r))
        bad=self.post(f"activities/{r['id']}/submit",{'answers':['الآن']});self.assertEqual(bad.status_code,400)
        path=f"activities/{r['id']}/submit";payload={'answers':['الآن']*5}
        self.assertEqual(self.post(path,payload).json()['score'],100)
        again=self.post(path,payload).json();self.assertTrue(again['replayed']);self.assertEqual(again['awarded_now'],0)
        self.assertEqual(self.client.get('/api/profile').json()['stats']['points'],10)
    def test_daily_cached_and_owned(self):
        a=self.post('daily').json();b=self.post('daily',{'dialect':'المصرية'}).json();self.assertEqual(a['id'],b['id'])
        self.assertEqual(self.post(f"activities/{a['id']}/submit",{'answers':['الآن']}).json()['points'],25)
        self.assertIsNotNone(self.post('daily').json()['result'])
        self.client.cookies.clear()
        self.assertEqual(self.post(f"activities/{a['id']}/submit",{'answers':['الآن']}).status_code,400)
    def test_all_game_types(self):
        for kind,answer in [('match','الآن'),('order','يقرأ الطالب الكتاب'),('hunt',[2])]:
            r=self.post('games',{'kind':kind}).json()
            for secret in ['correct_answer','target_indices','replacements','explanation']:self.assertNotIn(secret,r['activity'])
            result=self.post(f"activities/{r['id']}/submit",{'answers':[answer]});self.assertEqual(result.status_code,200);self.assertEqual(result.json()['score'],100)
        self.assertEqual(self.client.get('/api/profile').json()['stats']['games'],3)
    def test_content_expression_humaid_profile(self):
        for kind in ['humor','literature']:self.assertEqual(self.post('content',{'kind':kind}).status_code,200)
        for _ in range(2):self.assertEqual(self.post('expression',{'text':'هذه فقرة للتجربة لا أكثر.'}).status_code,200)
        self.assertEqual(self.client.get('/api/profile').json()['stats']['points'],10)
        self.assertEqual(self.post('humaid',{'message':'ما معنى الحين؟'}).status_code,200)
        self.assertEqual(self.post('profile',{'name':'سلامة','bio':'أحب العربية','avatar':'🌿'}).json()['profile']['name'],'سلامة')
        self.assertEqual(self.post('profile',{'name':'اسم','points':999}).status_code,422)
        self.assertEqual(self.post('profile',{'name':'اسم','avatar':'🦉'}).status_code,400)
    def test_shop_weekly_and_atomic_awards(self):
        self.client.get('/api/profile');uid=self.client.cookies.get('mufassih_session')
        self.assertEqual(self.post('shop/redeem',{'reward_id':'theme_blue'}).status_code,400)
        self.repo.event(uid,'test',key='award',points=300)
        r=self.post('shop/redeem',{'reward_id':'theme_blue'});self.assertEqual(r.json()['stats']['points'],180)
        self.assertEqual(self.post('shop/redeem',{'reward_id':'theme_blue'}).status_code,400)
        self.assertEqual(self.post('shop/equip',{'reward_id':'theme_blue'}).json()['equipped']['theme'],'blue')
        self.assertEqual(self.post('weekly/claim').status_code,400)
        for k in ['translate','translate','quiz','game','expression','content','daily']:self.repo.event(uid,k,100)
        self.assertEqual(self.post('weekly/claim').json()['points'],50);self.assertEqual(self.post('weekly/claim').json()['points'],0)
        with ThreadPoolExecutor(max_workers=5) as pool:
            points=list(pool.map(lambda _:self.repo.event(uid,'test',key='same',points=10),range(5)))
        self.assertEqual(sum(points),10)
    def test_security_and_size(self):
        self.assertEqual(self.client.post('/api/quiz',json={}).status_code,403)
        self.assertEqual(self.client.post('/api/quiz',json={},headers={**self.headers,'Sec-Fetch-Site':'cross-site'}).status_code,403)
        self.assertEqual(self.post('translate',{'text':'a'*41000}).status_code,413)
        self.assertIn("script-src 'self'",self.client.get('/desktop').headers['content-security-policy'])
        self.assertEqual(self.client.get('/api/profile').headers['cache-control'],'no-store')
    def test_validation_rejects_inconsistent_ai(self):
        for schema,data in [(Question,{**QUESTION,'correct_answer':'غير موجود'}),(Question,{**QUESTION,'choices':['الآن']*4}),
             (Order,{'question':'رتب','words':['واحد','اثنان','ثلاثة'],'correct_answer':'أربعة','explanation':'شرح'}),
             (Hunt,{'question':'حدد','words':['واحد','اثنان','ثلاثة'],'target_indices':[3],'replacements':['بديل'],'explanation':'شرح'})]:
            with self.subTest(schema=schema):
                with self.assertRaises(ValidationError):schema.model_validate(data)
    def test_repository_persistence(self):
        self.post('profile',{'name':'محفوظ'});uid=self.client.cookies.get('mufassih_session')
        second=Repository(self.repo.path);self.assertEqual(second.snapshot(uid)['profile']['name'],'محفوظ')

class AIBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_invalid_then_valid_and_usage(self):
        with tempfile.TemporaryDirectory() as temp:
            repo=Repository(Path(temp)/'db');uid=repo.user(None);service=OpenAIService();service.enabled=True
            calls=[]
            async def parse(**kwargs):
                calls.append(kwargs)
                if len(calls)==1:raise ValueError('invalid')
                return SimpleNamespace(status='completed',output_parsed=Question(**QUESTION),usage=SimpleNamespace(input_tokens=20,output_tokens=30))
            service.client=SimpleNamespace(responses=SimpleNamespace(parse=parse))
            result=await service.generate(Question,'instruction',{},uid,repo)
            self.assertEqual(result.correct_answer,'الآن');self.assertEqual(len(calls),2)
            self.assertFalse(calls[0]['store']);self.assertEqual(calls[0]['model'],'gpt-5.6-luna')
            self.assertEqual(repo.snapshot(uid)['usage']['calls'],2)
            self.assertEqual(repo.snapshot(uid)['usage']['output_tokens'],30)
    async def test_bad_response_twice_yields_safe_error(self):
        with tempfile.TemporaryDirectory() as temp:
            repo=Repository(Path(temp)/'db');uid=repo.user(None);service=OpenAIService();service.enabled=True
            async def parse(**kwargs):return SimpleNamespace(status='incomplete',output_parsed=None,usage=None)
            service.client=SimpleNamespace(responses=SimpleNamespace(parse=parse))
            with self.assertRaises(AIError) as e:await service.generate(Question,'instruction',{},uid,repo)
            self.assertEqual(e.exception.code,'ai_invalid')


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_transport_errors_are_sanitized(self):
        import httpx
        from openai import APIStatusError, APITimeoutError
        req=httpx.Request('POST','https://api.openai.com/v1/responses')
        with tempfile.TemporaryDirectory() as temp:
            repo=Repository(Path(temp)/'db');uid=repo.user(None)
            cases=[(APIStatusError('sensitive upstream body',response=httpx.Response(code,request=req),body=None),label) for code,label in [(401,'ai_auth'),(429,'ai_quota'),(404,'ai_model'),(500,'ai_failed')]]
            cases.append((APITimeoutError(request=req),'ai_connection'))
            for error,code in cases:
                service=OpenAIService();service.enabled=True
                async def parse(**kwargs):raise error
                service.client=SimpleNamespace(responses=SimpleNamespace(parse=parse))
                with self.assertRaises(AIError) as caught:await service.generate(Question,'instruction',{},uid,repo)
                self.assertEqual(caught.exception.code,code)
                self.assertNotIn('sensitive',caught.exception.message)
    async def test_daily_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            repo=Repository(Path(temp)/'db');uid=repo.user(None)
            with patch('services.storage.settings',SimpleNamespace(daily_limit=1,global_limit=2)):
                repo.reserve_ai(uid)
                with self.assertRaises(AIError):repo.reserve_ai(uid)
                second=repo.user(None);repo.reserve_ai(second)
                with self.assertRaises(AIError):repo.reserve_ai(repo.user(None))

if __name__=='__main__':unittest.main()
