import base64
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app import create_app
from services.storage import Repository
from services.schemas import Expression
from services.openai_service import AIError
from services.writing import EXAMPLES
from tests.test_app import FakeAI, writing_fixture

class WritingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.repo=Repository(Path(self.tmp.name)/'db')
        self.client=TestClient(create_app(self.repo,FakeAI()));self.client.__enter__()
        self.h={'X-Mufassih-Client':'web'}
    def tearDown(self):self.client.__exit__(None,None,None);self.tmp.cleanup()
    def post(self,path,data):return self.client.post('/api/'+path,json=data,headers=self.h)
    def stats(self):return self.client.get('/api/profile').json()['stats']
    def test_expression_three_styles_and_original_score(self):
        for i,style in enumerate(['فصيح مباشر','فصيح مجازي','بلاغي']):
            text=f'أنا أحب الكتابة وهذه فكرتي {i}.'
            r=self.post('expression',{'text':text,'style':style});self.assertEqual(r.status_code,200)
            body=r.json();self.assertEqual(body['original'],text);self.assertEqual(body['score'],sum(c['score'] for c in body['criteria']))
            if i:self.assertTrue(body['rhetoric'])
        self.assertEqual(self.stats()['writing']['expression']['count'],3)
    def test_humor_process_and_generate_are_separate(self):
        for style in ['خفيف ومباشر','مدرسي لطيف','ذكي وسريع']:
            r=self.post('humor/rewrite',{'text':'قلت لصديقي: المنبه يحتاج من ينبهه!','style':style})
            self.assertEqual(r.status_code,200);self.assertTrue(r.json()['humor_note']);self.assertTrue(r.json()['alternative'])
        before=self.stats();generated=self.post('content',{'kind':'humor','topic':'الساعة'}).json()
        self.assertEqual(generated['mode'],'generate');self.assertFalse(generated['counts_as_user_performance'])
        self.assertEqual(before,self.stats())
        self.assertEqual(before['writing']['humor_rewrite']['count'],1)
    def test_literature_types_and_tones(self):
        for kind in ['قصة قصيرة','خاطرة','وصف','مثل أو حكمة']:
            for tone in ['واضح','أدبي','أقوى تعبيرًا']:
                r=self.post('literature/refine',{'text':'عاد خالد إلى البيت ومعه الكتاب.','text_type':kind,'tone':tone})
                self.assertEqual(r.status_code,200)
        self.assertEqual(self.stats()['points'],10)
        self.assertEqual(self.stats()['writing']['literature_refine']['count'],1)
    def test_save_reopen_preserves_both_and_is_owned(self):
        original='<script>alert("x")</script> هذه قصة تعلّمية.'
        r=self.post('literature/refine',{'text':original}).json();rid=r['result_id']
        saved=self.post('literature/saved',{'result_id':rid,'title':'قصتي <img onerror=alert(1)>'}).json()
        opened=self.client.get('/api/literature/saved/'+saved['id']).json()
        self.assertEqual(opened['result']['original'],original);self.assertEqual(opened['result']['corrected'],r['corrected'])
        renamed=self.post('literature/saved',{'result_id':rid,'title':'عنوان جديد'}).json();self.assertEqual(renamed['id'],saved['id'])
        self.assertEqual(len(self.client.get('/api/literature/saved').json()['items']),1)
        before=self.stats();self.client.get('/api/literature/saved/'+saved['id']);self.assertEqual(before,self.stats())
        self.client.cookies.clear()
        self.assertEqual(self.client.get('/api/literature/saved/'+saved['id']).status_code,400)
        self.assertEqual(self.post('literature/saved',{'result_id':rid,'title':'سرقة نتيجة'}).status_code,400)
        self.assertEqual(self.client.get('/api/literature/saved').json()['items'],[])
    def test_txt_valid_utf8_bom_and_plain_html(self):
        for raw in ['نص عربي من ملف.\nسطر آخر.'.encode(),b'\xef\xbb\xbf'+ 'نص عربي'.encode(),b'<script>alert(1)</script>']:
            r=self.post('literature/import-txt',{'filename':'story.TXT','content_base64':base64.b64encode(raw).decode()})
            self.assertEqual(r.status_code,200);self.assertEqual(r.json()['text'],raw.decode('utf-8-sig').strip())
    def test_txt_rejects_bad_type_binary_encoding_empty_and_limits(self):
        for filename,raw in [('bad.pdf',b'abc'),('empty.txt',b'   '),('binary.txt',b'abc\x00'),('encoding.txt',b'\xff\xfeabc'),('long.txt',b'a'*4001),('big.txt',b'a'*16385)]:
            r=self.post('literature/import-txt',{'filename':filename,'content_base64':base64.b64encode(raw).decode()});self.assertIn(r.status_code,[400,422],filename)
        self.assertEqual(self.post('literature/import-txt',{'filename':'a.txt','content_base64':'%%%'}).status_code,400)
    def test_repeat_across_activities_styles_and_whitespace_no_extra_points(self):
        text='هذه فقرة أصلية عن المدرسة.'
        self.post('expression',{'text':text})
        self.post('expression',{'text':'هذه   فقرة أصلية عن المدرسة.','style':'بلاغي'})
        self.post('humor/rewrite',{'text':text})
        self.post('literature/refine',{'text':text})
        s=self.stats();self.assertEqual(s['points'],10)
        self.assertEqual([s['writing'][k]['count'] for k in ['expression','humor_rewrite','literature_refine']],[1,1,1])
        self.assertEqual(s['average_score'],0);self.assertEqual(s['quizzes'],0)
    def test_generated_and_examples_not_user_performance(self):
        for kind in ['humor','literature']:
            body=self.post('content',{'kind':kind}).json()['body']
            route='humor/rewrite' if kind=='humor' else 'literature/refine'
            r=self.post(route,{'text':body}).json();self.assertFalse(r['counts_as_user_performance']);self.assertEqual(r['input_origin'],'generated')
            r=self.post(route,{'text':EXAMPLES[kind][0]['text']}).json();self.assertFalse(r['counts_as_user_performance']);self.assertEqual(r['input_origin'],'example')
        s=self.stats();self.assertEqual(s['points'],0);self.assertTrue(all(g['count']==0 for g in s['writing'].values()))
    def test_proposed_rewrite_not_new_user_performance(self):
        first=self.post('expression',{'text':'أنا أحب أن أتعلم لغتي.'}).json()
        r=self.post('literature/refine',{'text':first['corrected']}).json()
        self.assertFalse(r['counts_as_user_performance']);self.assertEqual(self.stats()['points'],10)
    def test_empty_long_and_invalid_options(self):
        for route in ['expression','humor/rewrite','literature/refine']:
            for text in ['', '  ', 'ا'*4001]:self.assertEqual(self.post(route,{'text':text}).status_code,422)
        self.assertEqual(self.post('expression',{'text':'نص','style':'غير متاح'}).status_code,422)
        self.assertEqual(self.post('literature/refine',{'text':'نص','tone':'غير متاح'}).status_code,422)
    def test_ai_failure_and_invalid_response_award_nothing(self):
        class Offline(FakeAI):
            async def generate(self,*args,**kwargs):raise AIError('ai_unavailable','لا يوجد اتصال.')
        self.client.app.state.ai=Offline()
        for route in ['expression','humor/rewrite','literature/refine']:
            self.assertEqual(self.post(route,{'text':'نص أصلي مكتمل.'}).status_code,503)
        self.assertEqual(self.stats()['points'],0)
        class WrongOriginal(FakeAI):
            async def generate(self,schema,instruction,payload,uid,repo,**kwargs):
                return Expression(**writing_fixture({'text':'نص مختلف'}))
        self.client.app.state.ai=WrongOriginal()
        self.assertEqual(self.post('expression',{'text':'نصي الأصلي.'}).status_code,502)
        self.assertEqual(self.stats()['points'],0)
        class InvalidRubric(FakeAI):
            async def generate(self,schema,instruction,payload,uid,repo,**kwargs):
                invalid=writing_fixture(payload);invalid['score']=99
                return SimpleNamespace(model_dump=lambda:invalid)
        self.client.app.state.ai=InvalidRubric()
        self.assertEqual(self.post('literature/refine',{'text':'نصي الأصلي.'}).status_code,502)
        self.assertEqual(self.stats()['points'],0)
    def test_invalid_rubric(self):
        fixture=writing_fixture({'text':'نص.'});fixture['score']=99
        with self.assertRaises(ValidationError):Expression.model_validate(fixture)
        fixture=writing_fixture({'text':'نص.'});fixture['criteria'][0]['name']='الوضوح'
        with self.assertRaises(ValidationError):Expression.model_validate(fixture)
    def test_old_data_and_points_survive_additive_migration(self):
        self.client.get('/api/profile');uid=self.client.cookies.get('mufassih_session');text='نص قديم من كتابة المستخدم.'
        self.repo.update_profile(uid,{'name':'قديم','bio':'نبذة محفوظة','avatar':'🌿'})
        self.repo.event(uid,'expression',70,key='expression:'+hashlib.sha256(text.encode()).hexdigest(),points=10)
        self.repo.event(uid,'test',points=200);self.repo.redeem(uid,'theme_blue');self.repo.equip(uid,'theme_blue')
        for k in ['translate','translate','quiz','game','content','daily']:self.repo.event(uid,k,100)
        before=self.repo.snapshot(uid)
        # Simulate a v1 database by removing only newly introduced empty tables, then reopen it.
        with self.repo.connect() as c:
            for t in ['writing_credits','writing_results','saved_texts','generated_fingerprints']:c.execute('DROP TABLE '+t)
        second=Repository(self.repo.path);after=second.snapshot(uid)
        self.assertEqual(before,after);self.assertTrue(after['weekly']['complete'])
        self.assertEqual(after['stats']['writing']['legacy_expression']['count'],1)
        r=self.post('expression',{'text':text}).json();self.assertEqual(r['points'],0)
        after=self.stats();self.assertEqual(after['points'],before['stats']['points'])
        self.assertEqual(after['writing']['expression']['count'],1)
    def test_literature_progress_and_saved_survive_restart(self):
        r=self.post('literature/refine',{'text':'هذه حكاية أخرى.'}).json();saved=self.post('literature/saved',{'result_id':r['result_id'],'title':'عنوان'}).json()
        snap=self.client.get('/api/profile').json();self.assertTrue(snap['weekly']['tasks'][5]['done'])
        from services.writing_storage import get_text
        reopened=get_text(Repository(self.repo.path),self.client.cookies.get('mufassih_session'),saved['id'])
        self.assertEqual(reopened['result']['original'],'هذه حكاية أخرى.')

if __name__=='__main__':unittest.main()
