from datetime import datetime, timezone, timedelta

def today():
    return datetime.now(timezone.utc).date()
def week_id():
    y,w,_=today().isocalendar()
    return f'{y}-W{w:02}'
def weekly_path(events):
    now=today(); monday=now-timedelta(days=now.weekday())
    recent=[e for e in events if e['day']>=monday.isoformat()]
    themes=['المدرسة والتعلّم','الأسرة والوقت','السفر والأماكن','الطبيعة والحياة']
    kinds=[('translate','كلمات من يومك','translate'),('translate','من الكلمة إلى الجملة','translate'),
           ('quiz','اختبر فهمك','quiz'),('game','العب وتعلّم','games'),('expression','عبّر بلغتك','expression'),
           ('content','اقرأ وتأمّل','literature'),('daily','تحدّي ختام الأسبوع','daily')]
    counts={k:sum(e['kind']==k for e in recent) for k,_,_ in kinds}
    counts['content']+=sum(e['kind']=='literature_refine' for e in recent)
    tasks=[]
    for i,(kind,title,route) in enumerate(kinds):
        threshold=2 if i==1 else 1
        tasks.append({'day':i+1,'title':title,'route':route,'done':counts[kind]>=threshold})
    return {'week':week_id(),'theme':themes[now.isocalendar().week%len(themes)],'tasks':tasks,
            'complete':all(t['done'] for t in tasks),'timezone':'UTC'}
