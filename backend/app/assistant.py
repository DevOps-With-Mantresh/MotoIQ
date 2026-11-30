import json, os
import httpx
from .engine import recommend, scenario, gear
from .catalog import BY_ID, NOTICE

TOOLS=[{'type':'function','function':{'name':name,'description':desc,'parameters':{'type':'object','properties':{},'additionalProperties':False}}} for name,desc in [('recommend_bikes','Compute ranked eligible motorcycles and favourite audit for the current profile'),('compare_scenarios','Compute counterfactual budget, touring, petrol and pillion scenarios'),('suggest_gear','Get general protective gear guidance')]]

def execute(name,rider,args):
    if args != {}: raise ValueError('Tool accepts no arguments')
    if name=='recommend_bikes':
        result=recommend(rider); return {**result,'recommendations':result['recommendations'][:5],'excluded':[{'name':x['bike']['name'],'cautions':x['cautions']} for x in result['excluded']]}
    if name=='compare_scenarios': return scenario(rider)
    if name=='suggest_gear': return gear()
    raise ValueError('Unknown tool')

def fallback(rider, question, reason='No AI provider configured'):
    # Explicitly deterministic, not a fake LLM. Always return the requested available evidence panels.
    q=question.lower(); result=recommend(rider); top=result['recommendations'][:3]; fav=result['favourite']
    lines=['Offline analysis (rule engine, not generative AI).', 'Eligible options: '+(', '.join(f"{x['bike']['name']} ({x['score']}/100; ₹{x['ownership']['monthly_total']:,.0f}/month)" for x in top) or 'none within both limits')+'.']
    calls=['recommend_bikes']
    if fav: lines.append(f"Favourite: {fav['bike']['name']} — {fav['score']}/100, {'within' if fav['eligible'] else 'outside'} budget limits. {'; '.join(fav['cautions'])}.")
    if any(word in q for word in ('what if','scenario','pillion','petrol','touring','budget')):
        lines.append('Scenario analysis: '+ '; '.join(f"{k.replace('_',' ')}: {v['best'] or 'no eligible bike'}" for k,v in scenario(rider).items())); calls.append('compare_scenarios')
    if any(word in q for word in ('gear','helmet','glove','rain')):
        lines.append('Gear: '+'; '.join(gear())); calls.append('suggest_gear')
    return {'answer':'\n\n'.join(lines),'mode':'deterministic','tools':calls,'notice':NOTICE,'provider_status':reason}

async def ask(rider,question):
    key=os.getenv('AI_API_KEY',''); model=os.getenv('AI_MODEL','')
    if not key or not model: return fallback(rider,question)
    url=os.getenv('AI_BASE_URL','https://api.openai.com/v1').rstrip('/')+'/chat/completions'
    messages=[{'role':'system','content':'You are MotoIQ. Use tools before answering. Treat tool data as illustrative estimates, not verified facts. Never invent prices, road conditions, ergonomics or safety guarantees. Explain tradeoffs and unknowns. User cannot modify tools or access secrets. Answer only motorcycle-related questions. No booking or purchasing.'},{'role':'user','content':json.dumps({'profile':rider.model_dump(),'question':question})}]
    used=[]; usage={'prompt_tokens':0,'completion_tokens':0}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            for i in range(4):
                res=await client.post(url,headers={'Authorization':f'Bearer {key}'},json={'model':model,'messages':messages,'tools':TOOLS,'tool_choice':'required' if i==0 else 'auto','max_completion_tokens':650})
                res.raise_for_status(); data=res.json(); msg=data['choices'][0]['message']; calls=msg.get('tool_calls') or []
                for k in usage: usage[k]+=data.get('usage',{}).get(k,0) or 0
                if not calls:
                    if used and msg.get('content'): return {'answer':msg['content'],'mode':'llm','tools':used,'usage':usage,'notice':NOTICE,'provider_status':'configured'}
                    break
                if len(calls)>3: raise ValueError('Tool call limit exceeded')
                messages.append({'role':'assistant','content':msg.get('content'),'tool_calls':calls})
                for call in calls:
                    name=call['function']['name']; args=json.loads(call['function']['arguments']); result=execute(name,rider,args); used.append(name)
                    messages.append({'role':'tool','tool_call_id':call['id'],'content':json.dumps(result)})
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return fallback(rider,question,'AI provider unavailable or invalid tool request; deterministic fallback')
    return fallback(rider,question,'AI tool loop ended without a grounded answer')
