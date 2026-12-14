"""Pure functions: normalization, evidence-backed calculations and rendering."""
from collections import Counter
from datetime import datetime, timezone
from statistics import median, quantiles
import re
from .models import MarketBrief, Insight, SalaryBand, Recommendations, Evidence

CURRENCIES = {'in':'INR','us':'USD','gb':'GBP','au':'AUD','ca':'CAD','de':'EUR','fr':'EUR','it':'EUR','nl':'EUR','at':'EUR','es':'EUR','pl':'PLN','nz':'NZD','sg':'SGD','za':'ZAR','br':'BRL','mx':'MXN','ch':'CHF'}
ALIASES = {'postgres':'PostgreSQL','postgresql':'PostgreSQL','js':'JavaScript','javascript':'JavaScript','typescript':'TypeScript','ts':'TypeScript','nodejs':'Node.js','node.js':'Node.js','reactjs':'React','react.js':'React','react':'React','python':'Python','sql':'SQL','excel':'Excel','aws':'AWS','power bi':'Power BI','ms excel':'Excel','microsoft excel':'Excel','machine learning':'Machine Learning','c++':'C++','c#':'C#','rest api':'REST API','rest apis':'REST API'}
ALIASES.update({'ai':'Artificial Intelligence','artificial intelligence':'Artificial Intelligence','dax':'DAX','etl':'ETL','sas':'SAS','sap':'SAP','pl/sql':'PL/SQL','pyspark':'PySpark','api':'API','apis':'API','powerbi':'Power BI','bi':'Business Intelligence','business intelligence':'Business Intelligence','ml':'Machine Learning'})
KNOWN = list(ALIASES) + ['tableau','spark','pandas','numpy','docker','kubernetes','java','git','linux','django','fastapi','flask','azure','tensorflow','pytorch','autocad','solidworks','matlab','communication','project management','statistics','data analysis']

def normalize_skill(s):
    s = ' '.join(s.strip().split()).strip('.,;')
    return ALIASES.get(s.casefold(), s.title())

def contains(text, term):
    return bool(re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', text, re.I))

def verified_skills(posting, proposed):
    text = posting['title'] + ' ' + posting['description']
    found = set()
    for skill in proposed:
        if not skill.strip(): continue
        canonical = normalize_skill(skill)
        variants = [k for k,v in ALIASES.items() if v == canonical] + [skill]
        if any(contains(text,v) for v in variants): found.add(canonical)
    return sorted(found)

def positive(value):
    try:
        n = float(value)
        return n if 0 < n < 1e10 else None
    except (ValueError, TypeError): return None

def normalize_posting(row):
    flag = row.get('salary_is_predicted')
    predicted = False if str(flag).lower() in ('0','false') else True if str(flag).lower() in ('1','true') else None
    return {'id':str(row.get('id') or row.get('redirect_url') or ''), 'title':str(row.get('title') or ''),
            'employer':str((row.get('company') or {}).get('display_name') or 'Unknown'),
            'location':str((row.get('location') or {}).get('display_name') or ''), 'created':str(row.get('created') or ''),
            'url':str(row.get('redirect_url') or ''), 'description':str(row.get('description') or '')[:3000],
            'salary_min':positive(row.get('salary_min')), 'salary_max':positive(row.get('salary_max')), 'salary_is_predicted':predicted}

def dedupe(rows):
    result=[]; ids=set(); fingerprints=set()
    for p in rows:
        if not p['id'] or not p['title']: continue
        fp=tuple(' '.join(str(p[k]).casefold().split()) for k in ('title','employer','location','description'))
        if p['id'] in ids or fp in fingerprints: continue
        ids.add(p['id']); fingerprints.add(fp); result.append(p)
    return result

def confidence(n, total, degraded=False):
    if degraded: return 'Low'
    if n >= 30 and n / max(total,1) >= .5: return 'High'
    if n >= 10: return 'Medium'
    return 'Low'

def salary_value(p):
    # Adzuna's search salary fields are annual, in the market currency.
    # Exclude estimates and unknown disclosure status; no guessed FX or hourly conversions.
    if p.get('salary_is_predicted') is not False: return None
    # When source text explicitly gives a nonannual salary, exclude it conservatively.
    if re.search(r'(?:[$£€₹]\s*\d[\d,.]*|\d[\d,.]*\s*(?:USD|GBP|EUR|INR|dollars|rupees))\s*(?:/|per\s+|an?\s+)(?:h(?:ou)?r|hour|day|week|month)\b',p.get('description',''),re.I): return None
    lo, hi = p.get('salary_min'), p.get('salary_max')
    if lo and hi and lo > hi: return None
    return (lo+hi)/2 if lo and hi else lo or hi

def make_brief(state):
    intake=state['intake']; all_rows=state.get('postings',[]); assessed=state.get('assessed',{})
    rows=[p for p in all_rows if assessed.get(p['id'],{}).get('relevant')]
    n=len(rows); errors=state.get('errors',[]); degraded=bool(errors)
    currency=CURRENCIES.get(intake.get('country'),'UNKNOWN'); wanted=intake.get('currency','').upper()
    skills=Counter(s for p in rows for s in {normalize_skill(x) for x in assessed[p['id']].get('skills',[]) if x.strip()})
    employers=Counter(p['employer'] for p in rows if p['employer']!='Unknown')
    salaries=[v for p in rows if (v:=salary_value(p)) is not None]
    recent=dated=0
    for p in rows:
        try:
            dt=datetime.fromisoformat(p['created'].replace('Z','+00:00'))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
            age=(datetime.now(timezone.utc)-dt).total_seconds()/86400
            if age>=0: dated+=1; recent+=int(age<=7)
        except (ValueError,TypeError): pass
    insight=[]
    def add(text,count): insight.append(Insight(finding=text,posting_count=count,confidence=confidence(count,n,degraded)))
    add(f'{n} relevant unique postings in the retrieved sample; this is not a market-wide vacancy census.',n)
    add(f'{recent} of {dated} postings with valid dates were posted within the past 7 days.',dated)
    add('Top employers: '+(', '.join(f'{k} ({v})' for k,v in employers.most_common(5)) or 'No employer evidence.'),sum(employers.values()))
    add('Top explicitly mentioned skills: '+(', '.join(f'{k} ({v}/{n})' for k,v in skills.most_common(8)) or 'No verified skills.'),sum(bool(assessed[p['id']].get('skills')) for p in rows))
    add(f'{len(salaries)}/{n} postings ({100*len(salaries)/n if n else 0:.1f}%) contain usable non-predicted salary data.' if n else 'Salary disclosure rate unavailable: no relevant postings.',len(salaries))
    band=None
    if len(salaries)>=4 and currency!='UNKNOWN' and (not wanted or wanted==currency):
        q=quantiles(salaries,n=4,method='inclusive'); band=SalaryBand(currency=currency,low=round(q[0],2),median=round(median(salaries),2),high=round(q[2],2),posting_count=len(salaries))
        add(f'Annual {currency} salary midpoint median {band.median:,.2f}; middle 50% {band.low:,.2f}–{band.high:,.2f}.',len(salaries))
    else: add('Salary band withheld: fewer than four usable salaries, unknown currency, or requested currency differs from source.',len(salaries))
    # Postings measure demand, not available candidates. Never claim a supply estimate.
    if n>=100 and len(employers)>=20 and recent>=30:
        outlook='Hard to fill'; reason='High observed posting competition and recency signal elevated hiring pressure; talent supply remains unknown.'
    elif n>=50 and len(employers)>=10:
        outlook='Competitive'; reason='Many sampled competing employers; candidate supply is not measured.'
    else:
        outlook='Competitive'; reason='Provisional neutral classification: postings alone cannot establish candidate supply or hiring difficulty.'
    notes={'source':'The Adzuna API (https://www.adzuna.co.uk/)','generated_at':datetime.now(timezone.utc).isoformat(),'request':state['request'],'intake':intake,'questions_and_answers':state.get('qa',[]),'postings_retrieved_unique':len(all_rows),'postings_analysed':n,'search_plan':state.get('plan',{}),'search_log':state.get('search_log',[]),'retries':state.get('retries',0),'warnings':errors,'assumptions':state.get('assumptions',[])+['Provider annual local-currency fields; estimated/unknown salaries excluded.','No FX conversion or inference of candidate supply; outlook is a conservative demand-pressure heuristic, not a supply estimate.','Counts are bounded by retrieval coverage; job descriptions may be truncated.','Confidence: High >=30 supporting postings and >=50% coverage; Medium >=10; otherwise Low; any run error lowers confidence.']}
    batches=state.get('batch_audit',[])
    notes['batch_audit']=batches
    notes['analysis_metrics']={'batches_dispatched':len(batches),'batches_completed':sum(b['status']=='completed' for b in batches),'postings_classified':sum(b['classified'] for b in batches),'usable_salaries':len(salaries),'dated_postings':dated,'recent_postings':recent,'skills':dict(skills.most_common(12)),'employers':dict(employers.most_common(10))}
    if state.get('retries',0)>=2 and n<min(30,state.get('plan',{}).get('target',30)): notes['warnings']=notes['warnings']+['Two search expansions exhausted; continuing with the available evidence.']
    if n<20: notes['warnings'] = notes['warnings']+['Fewer than 20 relevant postings; findings are directional only.']
    if wanted and wanted!=currency: notes['assumptions'].append(f'Requested {wanted}, source {currency}; salary recommendation withheld rather than guessing an exchange rate.')
    return MarketBrief(summary=f"The search retrieved {n} relevant unique postings for {intake.get('role') or 'the requested role'} in {intake.get('location') or 'the requested location'}. Findings describe the retrieved sample, not the entire labor market; candidate supply is unmeasured.",insights=insight,recommendations=Recommendations(job_title=intake.get('role') or 'Clarification needed',salary_band=band,top_skills=[k for k,v in skills.most_common(5)]),hiring_outlook=outlook,outlook_reason=reason,run_notes=notes,evidence=[Evidence(**{**p,'skills':sorted({normalize_skill(x) for x in assessed[p['id']].get('skills',[]) if x.strip()})}) for p in rows])

def markdown(brief):
    b=MarketBrief.model_validate(brief); r=b.recommendations
    lines=['# Talent Market Brief','','Data source: [The Adzuna API](https://www.adzuna.co.uk/).','',b.summary,'','## Insights']
    lines += [f'- **{i.confidence}** ({i.posting_count} supporting postings): {i.finding}' for i in b.insights]
    lines += ['','## Recommendations',f'- Job title: {r.job_title}',f'- Lead skills: {", ".join(r.top_skills) or "Insufficient evidence"}']
    s=r.salary_band
    lines += [f'- Salary: {s.currency} {s.low:,.2f}–{s.high:,.2f} per year (median {s.median:,.2f})' if s else '- Salary: insufficient comparable disclosed pay.','',f'## Hiring outlook: {b.hiring_outlook}',b.outlook_reason,'','## Run notes']
    import json
    lines += ['```json',json.dumps(b.run_notes,indent=2,ensure_ascii=False),'```','','## Evidence (Adzuna job postings)']
    lines += [f'- {p.title} — {p.employer}, {p.location} | {p.created} | {p.url}' for p in b.evidence]
    return '\n'.join(lines)+'\n'
