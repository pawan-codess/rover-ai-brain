"""Explicit memory intent and bounded lexical retrieval, no inferred personal facts."""
import re

def memory_intent(text):
    candidate = text.strip().rstrip('?!')
    for pattern,key in [(r'(?:please )?remember (?:that )?my name is (.{1,80})','name'),
                        (r'(?:please )?remember (?:that )?my favou?rite colou?r is (.{1,80})','color')]:
        match = re.fullmatch(pattern,candidate,re.I)
        if match:
            return ('save',key,match[1].rstrip('.'))
    for pattern,key in [(r'(?:what is|what.s|do you remember) my name','name'),
                        (r'(?:what is|what.s|do you remember) my favou?rite colou?r','color')]:
        if re.fullmatch(pattern,candidate,re.I):
            return ('recall',key,None)
    return None

def relevant_facts(db, text, limit=3):
    words = set(re.findall(r'\w+',text.lower())) - {'what','is','my','the','a','i','you','do','me'}
    ranked=[]
    for key,value in db.execute("SELECT key,value FROM memory WHERE substr(key,1,1) != '_' ORDER BY key LIMIT 1000"):
        score=len(words & set(re.findall(r'\w+',key.lower())))
        if score:
            ranked.append((score,key,value))
    return [(key,value) for _,key,value in sorted(ranked,key=lambda row:(-row[0],row[1]))[:limit]]
