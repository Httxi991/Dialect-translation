"""SQLite repository: all award/check operations are atomic; replace this boundary to migrate storage."""
import json
import sqlite3
import secrets
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from services.config import ROOT, settings
from services.progress import today, weekly_path, week_id
from services.rewards import REWARDS, badges
from services.openai_service import AIError
class Repository:
    def __init__(self, path=None):
        self.path=Path(path or settings.database)
        if not self.path.is_absolute(): self.path=ROOT/self.path
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, profile TEXT NOT NULL, points INTEGER NOT NULL DEFAULT 0, earned INTEGER NOT NULL DEFAULT 0, inventory TEXT NOT NULL DEFAULT '[]', equipped TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL, day TEXT NOT NULL, score INTEGER, meta TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS events_user ON events(user_id,day);
            CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,day TEXT NOT NULL,payload TEXT NOT NULL,result TEXT,slot TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS attempt_slot ON attempts(user_id,slot) WHERE slot IS NOT NULL;
            CREATE TABLE IF NOT EXISTS usage(user_id TEXT,day TEXT,calls INTEGER DEFAULT 0,input_tokens INTEGER DEFAULT 0,output_tokens INTEGER DEFAULT 0,PRIMARY KEY(user_id,day));
            ''')
        from services.writing_storage import migrate
        migrate(self)
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=10)
        c.row_factory=sqlite3.Row
        try:
            yield c; c.commit()
        except Exception:
            c.rollback(); raise
        finally: c.close()
    def user(self, uid):
        with self.connect() as c:
            if uid and c.execute('SELECT 1 FROM users WHERE id=?',(uid,)).fetchone(): return uid
            uid=secrets.token_urlsafe(32)
            c.execute('INSERT INTO users(id,profile) VALUES(?,?)',(uid,json.dumps({'name':'متعلّم جديد','bio':'','avatar':'🌿'},ensure_ascii=False)))
            return uid
    def events(self,c,uid):
        return [dict(r) for r in c.execute('SELECT * FROM events WHERE user_id=? ORDER BY day,id',(uid,))]
    def snapshot(self,uid):
        with self.connect() as c:
            user=dict(c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())
            events=self.events(c,uid)
            usage=c.execute('SELECT calls,input_tokens,output_tokens FROM usage WHERE user_id=? AND day=?',(uid,today().isoformat())).fetchone()
        quiz=[e['score'] for e in events if e['kind']=='quiz']
        expressions=[e['score'] for e in events if e['kind']=='expression']
        dialects={}; words=set()
        for e in events:
            m=json.loads(e['meta'])
            if e['kind']=='translate':
                d=m.get('dialect','غير محددة');dialects[d]=dialects.get(d,0)+1
                words.update(m.get('words',[]))
        active={e['day'] for e in events}; day=today(); streak=0
        if day.isoformat() not in active:day-=timedelta(days=1)
        while day.isoformat() in active: streak+=1;day-=timedelta(days=1)
        stats={'translations':sum(e['kind']=='translate' for e in events),'quizzes':len(quiz),
               'average_score':round(sum(quiz)/len(quiz)) if quiz else 0,'games':sum(e['kind']=='game' for e in events),
               'hunt_wins':sum(e['kind']=='game' and e['score']==100 and json.loads(e['meta']).get('game')=='hunt' for e in events),
               'expression_best':max(expressions,default=0),'streak':streak,'points':user['points'],
               'earned':user['earned'],'level':1+user['earned']//150,'learned_words':sorted(words),
               'favorite_dialect':max(dialects,key=dialects.get) if dialects else 'لم تبدأ بعد','dialects':dialects,
               'quiz_history':quiz[-20:]}
        from services.writing_storage import writing_statistics
        stats['writing']=writing_statistics(events)
        return {'profile':json.loads(user['profile']),'stats':stats,'badges':badges(stats),
                'inventory':json.loads(user['inventory']),'equipped':json.loads(user['equipped']),
                'weekly':weekly_path(events),'usage':dict(usage) if usage else {'calls':0,'input_tokens':0,'output_tokens':0}}
    def update_profile(self,uid,profile):
        with self.connect() as c:
            inv=json.loads(c.execute('SELECT inventory FROM users WHERE id=?',(uid,)).fetchone()[0])
            if profile['avatar']=='🦉' and 'avatar_owl' not in inv: raise ValueError('افتح صورة البومة أولًا من متجر المكافآت.')
            c.execute('UPDATE users SET profile=? WHERE id=?',(json.dumps(profile,ensure_ascii=False),uid))
    def _event(self,c,uid,kind,score,meta,key,points):
        inserted=c.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?)',(uid+':'+key,uid,kind,today().isoformat(),score,json.dumps(meta,ensure_ascii=False))).rowcount
        if inserted:
            c.execute('UPDATE users SET points=points+?,earned=earned+? WHERE id=?',(points,points,uid))
        return points if inserted else 0
    def event(self,uid,kind,score=None,meta=None,key=None,points=0):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            return self._event(c,uid,kind,score,meta or {},key or secrets.token_hex(16),points)
    def reserve_ai(self,uid):
        day=today().isoformat()
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('INSERT OR IGNORE INTO usage(user_id,day) VALUES(?,?)',(uid,day))
            calls=c.execute('SELECT calls FROM usage WHERE user_id=? AND day=?',(uid,day)).fetchone()[0]
            total=c.execute('SELECT COALESCE(SUM(calls),0) FROM usage WHERE day=?',(day,)).fetchone()[0]
            if calls>=settings.daily_limit or total>=settings.global_limit:
                raise AIError('daily_limit','تم بلوغ حد طلبات الذكاء الاصطناعي اليومي. يمكنك استخدام التحويل المحلي.',429)
            c.execute('UPDATE usage SET calls=calls+1 WHERE user_id=? AND day=?',(uid,day))
    def record_tokens(self,uid,inp,out):
        with self.connect() as c:
            c.execute('UPDATE usage SET input_tokens=input_tokens+?,output_tokens=output_tokens+? WHERE user_id=? AND day=?',(inp,out,uid,today().isoformat()))
    def slot(self,uid,slot):
        with self.connect() as c:
            r=c.execute('SELECT * FROM attempts WHERE user_id=? AND slot=?',(uid,slot)).fetchone()
            return dict(r) if r else None
    def create_attempt(self,uid,kind,payload,slot=None):
        aid=secrets.token_urlsafe(24)
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if slot:
                old=c.execute('SELECT * FROM attempts WHERE user_id=? AND slot=?',(uid,slot)).fetchone()
                if old:return dict(old)
            c.execute('INSERT INTO attempts VALUES(?,?,?,?,?,NULL,?)',(aid,uid,kind,today().isoformat(),json.dumps(payload,ensure_ascii=False),slot))
            return dict(c.execute('SELECT * FROM attempts WHERE id=?',(aid,)).fetchone())
    def submit(self,uid,aid,answers,grader):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT * FROM attempts WHERE id=? AND user_id=?',(aid,uid)).fetchone()
            if not row:raise ValueError('النشاط غير موجود أو لا يخص هذا الملف الشخصي.')
            if row['result']:return {**json.loads(row['result']),'replayed':True,'awarded_now':0}
            if row['kind']=='daily' and row['day']!=today().isoformat():raise ValueError('انتهى وقت التحدي اليومي. افتح تحدي اليوم.')
            if (today()-today().fromisoformat(row['day'])).days>7:raise ValueError('انتهت صلاحية النشاط؛ أنشئ نشاطًا جديدًا.')
            payload=json.loads(row['payload']); result=grader(row['kind'],payload,answers)
            kind='game' if row['kind'] in ('match','order','hunt') else row['kind']
            score=result['score']; points=(score//10 if kind=='quiz' else 15 if score==100 else 0)
            if kind=='daily' and score==100:points=25
            previous=c.execute("SELECT MAX(score) FROM events WHERE user_id=? AND kind='quiz'",(uid,)).fetchone()[0]
            improvement=5 if kind=='quiz' and previous is not None and score>previous else 0
            points+=improvement
            result.update({'points':points,'awarded_now':points,'improvement_bonus':improvement})
            self._event(c,uid,kind,score,{'game':row['kind'],'dialect':payload.get('dialect'),'level':payload.get('level')},aid,points)
            c.execute('UPDATE attempts SET result=? WHERE id=?',(json.dumps(result,ensure_ascii=False),aid))
            return result
    def claim_week(self,uid):
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not weekly_path(self.events(c,uid))['complete']:raise ValueError('أكمل خطوات المسار الأسبوعي أولًا.')
            return self._event(c,uid,'weekly',100,{},'week:'+week_id(),50)
    def redeem(self,uid,rid):
        reward=next(r for r in REWARDS if r['id']==rid)
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();inv=json.loads(u['inventory'])
            if rid in inv:raise ValueError('هذه المكافأة موجودة في مجموعتك.')
            if u['points']<reward['cost']:raise ValueError('نقاطك غير كافية لهذه المكافأة.')
            inv.append(rid)
            c.execute('UPDATE users SET points=points-?,inventory=? WHERE id=?',(reward['cost'],json.dumps(inv),uid))
    def equip(self,uid,rid):
        with self.connect() as c:
            u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone();eq=json.loads(u['equipped'])
            if rid=='default':eq={}
            else:
                if rid not in json.loads(u['inventory']):raise ValueError('افتح المكافأة أولًا.')
                reward=next(r for r in REWARDS if r['id']==rid);eq[reward['type']]=reward['value']
            c.execute('UPDATE users SET equipped=? WHERE id=?',(json.dumps(eq,ensure_ascii=False),uid))
