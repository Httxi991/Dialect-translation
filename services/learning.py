import json
import random
import re
from services.schemas import Quiz, Match, Order, Hunt, Question
from services.progress import today
SCHEMAS={'quiz':Quiz,'match':Match,'order':Order,'hunt':Hunt,'daily':Question}
PROMPTS={
 'quiz':'أنشئ 5 أسئلة جديدة متنوعة عن اللهجة والفصحى حسب المستوى، بينها معنى كلمة، مقابل فصيح، نحو وصياغة. لكل سؤال 4 خيارات فريدة وإجابة واحدة صحيحة حرفيا داخل الخيارات وشرح واضح. لا تجعل موضع الإجابة ثابتا.',
 'match':'أنشئ سؤال طابق الكلمة: كلمة عامية ذات معنى واضح في سياق صغير و4 خيارات فصيحة فريدة. correct_answer مطابق لخيار واحد. اشرح المعنى.',
 'order':'أنشئ لعبة ترتيب جملة فصيحة غير ملتبسة من 4 إلى 10 كلمات، بدون علامات ترقيم أو تشكيل. words تحوي نفس كلمات correct_answer.split بالضبط بما فيها التكرار. اشرح البناء النحوي.',
 'hunt':'أنشئ لعبة اصطد العامية: جملة مناسبة تحوي كلمة أو كلمتين عاميتين واضحتين. words كلمات الجملة، target_indices فهارس الكلمات العامية تبدأ من صفر وreplacements بدائل فصيحة بنفس ترتيب الفهارس. تجنب الكلمات الصحيحة في الفصحى أيضًا. اشرح.',
 'daily':'أنشئ تحديا يوميا جديدا لتحويل جملة عامية إلى الفصحى بصيغة اختيار من 4 صيغ. إجابة واحدة صحيحة مطابقة لخيار وشرح تعليمي.'}
def public_attempt(row):
    data=json.loads(row['payload']); kind=row['kind']
    public={k:v for k,v in data.items() if k not in ('correct_answer','explanation','target_indices','replacements')}
    if kind=='quiz':public['questions']=[{'question':q['question'],'choices':q['choices']} for q in data['questions']]
    if kind=='order':
        words=list(public['words']);random.SystemRandom().shuffle(words)
        if words==data['correct_answer'].split():words=words[1:]+words[:1]
        public['words']=words
    return {'id':row['id'],'kind':kind,'activity':public,'result':json.loads(row['result']) if row['result'] else None,'source':'ai'}
async def generate_activity(kind,data,ai,repo,uid):
    slot='daily:'+today().isoformat() if kind=='daily' else None
    if slot:
        old=repo.slot(uid,slot)
        if old:return public_attempt(old)
    payload=data.model_dump();payload.pop('kind',None)
    payload['seed']=random.SystemRandom().randint(0,10**9)
    if kind=='daily':payload['date']=today().isoformat()
    result=await ai.generate(SCHEMAS[kind],PROMPTS[kind],payload,uid,repo)
    return public_attempt(repo.create_attempt(uid,kind,{**result.model_dump(),'dialect':data.dialect,'level':data.level},slot))
def normalize(text):
    return ' '.join(re.sub(r'[\u064b-\u065f\u0670ـ.,،!؟؛:]', '',text).split())
def grade(kind,payload,answers):
    qs=payload['questions'] if kind=='quiz' else [payload]
    if len(answers)!=len(qs):raise ValueError('أجب عن جميع الأسئلة قبل التسليم.')
    details=[]
    for q,a in zip(qs,answers):
        if kind=='hunt':
            if not isinstance(a,list) or len(a)!=len(set(a)) or any(i<0 or i>=len(q['words']) for i in a):raise ValueError('اختيار كلمات غير صالح.')
            ok=set(a)==set(q['target_indices']);correct='، '.join(q['words'][i]+' ← '+v for i,v in zip(q['target_indices'],q['replacements']))
        else:
            if not isinstance(a,str) or len(a)>2000:raise ValueError('صيغة الإجابة غير صالحة.')
            if kind!='order' and a not in q['choices']:raise ValueError('اختر إجابة من الخيارات المتاحة.')
            ok=normalize(a)==normalize(q['correct_answer']) if kind=='order' else a==q['correct_answer']
            correct=q['correct_answer']
        details.append({'correct':ok,'correct_answer':correct,'explanation':q['explanation']})
    return {'score':round(sum(d['correct'] for d in details)*100/len(details)),'details':details}
