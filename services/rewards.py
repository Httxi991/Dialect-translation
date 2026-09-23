REWARDS = [
 {'id':'avatar_owl','name':'صورة بومة المعرفة','cost':80,'type':'avatar','value':'🦉'},
 {'id':'theme_blue','name':'سمة الحبر الأزرق','cost':120,'type':'theme','value':'blue'},
 {'id':'title','name':'لقب سفير الفصحى','cost':150,'type':'title','value':'سفير الفصحى'},
 {'id':'background','name':'خلفية الحديقة','cost':100,'type':'background','value':'garden'},
 {'id':'badge_star','name':'شارة نجم المجتمع','cost':200,'type':'badge','value':'نجم المجتمع'}]
def badges(stats):
    checks=[(stats['translations']>=1,'مبتدئ الفصحى'),(stats['hunt_wins']>=3,'صياد العامية'),
            (stats['games']>=5,'فارس الكلمات'),(stats['expression_best']>=80,'متقن التعبير'),
            (stats['quizzes']>=3 and stats['average_score']>=85,'بليغ')]
    return [name for ok,name in checks if ok]
