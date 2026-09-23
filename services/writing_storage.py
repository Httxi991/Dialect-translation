"""Additive migration and writing persistence. Existing tables and awards stay intact."""
import json
import secrets
from hashlib import sha256
from services.progress import today
from services.writing import fingerprint, is_example
KINDS=('expression','humor_rewrite','literature_refine')
def migrate(repo):
    with repo.connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS writing_credits(user_id TEXT NOT NULL,fingerprint TEXT NOT NULL,PRIMARY KEY(user_id,fingerprint));
        CREATE TABLE IF NOT EXISTS writing_results(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS saved_texts(id TEXT PRIMARY KEY,user_id TEXT NOT NULL,title TEXT NOT NULL,result_id TEXT NOT NULL,created TEXT NOT NULL,UNIQUE(user_id,result_id));
        CREATE TABLE IF NOT EXISTS generated_fingerprints(user_id TEXT NOT NULL,fingerprint TEXT NOT NULL,PRIMARY KEY(user_id,fingerprint));
        ''')
def mark_generated(repo,uid,text):
    with repo.connect() as c:
        c.execute('INSERT OR IGNORE INTO generated_fingerprints VALUES(?,?)',(uid,fingerprint(text)))
def writing_statistics(events):
    groups={}
    for kind in KINDS:
        scores=[e['score'] for e in events if e['kind']==kind and json.loads(e['meta']).get('rubric_version')=='writing-v2']
        groups[kind]={'count':len(scores),'average':round(sum(scores)/len(scores)) if scores else None,'best':max(scores) if scores else None,'rubric_version':'writing-v2'}
    old=[e['score'] for e in events if e['kind']=='expression' and not json.loads(e['meta']).get('rubric_version')]
    groups['legacy_expression']={'count':len(old),'average':round(sum(old)/len(old)) if old else None,'best':max(old) if old else None}
    return groups

def record_assessment(repo,uid,kind,inputs,result):
    text=inputs['text'];fp=fingerprint(text);legacy=sha256(text.encode()).hexdigest();rid=secrets.token_urlsafe(24)
    with repo.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        generated=c.execute('SELECT 1 FROM generated_fingerprints WHERE user_id=? AND fingerprint=?',(uid,fp)).fetchone()
        origin='generated' if generated else 'example' if is_example(text) else 'user'
        pts=0
        if origin=='user':
            seen=c.execute('SELECT 1 FROM writing_credits WHERE user_id=? AND fingerprint IN (?,?)',(uid,fp,legacy)).fetchone()
            old=c.execute('SELECT 1 FROM events WHERE id=?',(uid+':expression:'+legacy,)).fetchone()
            count=c.execute("SELECT COUNT(*) FROM events WHERE user_id=? AND kind IN ('expression','humor_rewrite','literature_refine') AND day=?",(uid,today().isoformat())).fetchone()[0]
            fresh=c.execute('INSERT OR IGNORE INTO writing_credits VALUES(?,?)',(uid,fp)).rowcount
            eligible=bool(fresh and not seen and not old and count<5)
            # Distinct per-activity scores; one reward per normalized original across activities/styles.
            pts=repo._event(c,uid,kind,result['score'],{'rubric_version':'writing-v2','original_hash':fp},'writing:'+kind+':'+fp,10 if eligible else 0)
        metadata={'points':pts,'counts_as_user_performance':origin=='user','input_origin':origin,
                  'score_label':'تقييم النص الأصلي' if origin=='user' else 'تقييم نص تدريبي — لا يُسجّل كمستواك'}
        if kind=='literature_refine':
            payload={**result,**metadata,'options':{k:v for k,v in inputs.items() if k!='text'},'rubric_version':'writing-v2','source':'ai','mode':'process'}
            c.execute('INSERT INTO writing_results VALUES(?,?,?,?,?)',(rid,uid,kind,json.dumps(payload,ensure_ascii=False),today().isoformat()))
        # Reusing the proposed rewrite is not independent user writing performance.
        if fingerprint(result['corrected'])!=fp:
            c.execute('INSERT OR IGNORE INTO generated_fingerprints VALUES(?,?)',(uid,fingerprint(result['corrected'])))
    return {**metadata,'result_id':rid if kind=='literature_refine' else None}

def save_text(repo,uid,data):
    with repo.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("SELECT id FROM writing_results WHERE id=? AND user_id=? AND kind='literature_refine'",(data.result_id,uid)).fetchone()
        if not row:raise ValueError('النتيجة غير موجودة أو لا تخص ملفك. هذّب النص أولًا.')
        old=c.execute('SELECT id FROM saved_texts WHERE user_id=? AND result_id=?',(uid,data.result_id)).fetchone()
        sid=old['id'] if old else secrets.token_urlsafe(20)
        if old:c.execute('UPDATE saved_texts SET title=? WHERE id=?',(data.title,sid))
        else:c.execute('INSERT INTO saved_texts VALUES(?,?,?,?,?)',(sid,uid,data.title,data.result_id,today().isoformat()))
        return {'id':sid,'title':data.title}
def list_texts(repo,uid):
    with repo.connect() as c:
        return [dict(r) for r in c.execute('SELECT id,title,created FROM saved_texts WHERE user_id=? ORDER BY created DESC,rowid DESC',(uid,))]
def get_text(repo,uid,sid):
    with repo.connect() as c:
        row=c.execute('SELECT s.id,s.title,s.created,s.result_id,r.payload FROM saved_texts s JOIN writing_results r ON r.id=s.result_id WHERE s.id=? AND s.user_id=? AND r.user_id=?',(sid,uid,uid)).fetchone()
        if not row:raise ValueError('النص المحفوظ غير موجود أو لا يخص ملفك.')
        return {'id':row['id'],'title':row['title'],'created':row['created'],'result':{**json.loads(row['payload']),'result_id':row['result_id']}}
