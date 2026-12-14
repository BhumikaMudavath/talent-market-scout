from datetime import datetime, timezone
from scout.core import normalize_posting, dedupe, verified_skills, salary_value, make_brief, markdown

def posting(i, **extra):
    return normalize_posting({'id':str(i),'title':'Data Analyst','description':'Python, Postgres and PostgreSQL, SQL','company':{'display_name':'Example employer'},'location':{'display_name':'Bangalore'},'created':datetime.now(timezone.utc).isoformat(),'salary_min':100+i*10,'salary_max':200+i*10,'salary_is_predicted':0,**extra})

def test_dedupe_and_skills():
    a=posting(1)
    assert len(dedupe([a,a,posting(2)]))==1
    assert verified_skills(a,['Postgres','PostgreSQL','Python','Rust'])==['PostgreSQL','Python']

def test_salary_exclusions():
    assert salary_value(posting(1))==160
    assert salary_value(posting(1,salary_is_predicted=1)) is None
    assert salary_value(posting(1,salary_min=1000,salary_max=100)) is None
    assert salary_value(posting(1,salary_min=None,salary_max=None)) is None
    assert salary_value(posting(1,description='$20/hour')) is None

def test_report_statistics_and_empty():
    rows=[posting(i,description=f'Python and SQL, posting {i}') for i in range(4)]
    s={'request':'Data Analyst, Bangalore','intake':{'role':'Data Analyst','location':'Bangalore','country':'in'},'postings':rows,'assessed':{p['id']:{'relevant':True,'skills':['Python','SQL']} for p in rows}}
    b=make_brief(s)
    assert b.recommendations.salary_band.median==165
    assert b.run_notes['postings_analysed']==4
    assert len(b.evidence)==4
    assert 'The Adzuna API' in markdown(b.model_dump())
    b=make_brief({**s,'postings':[]})
    assert b.recommendations.salary_band is None and not b.evidence

def test_currency_mismatch():
    rows=[posting(i) for i in range(4)]
    b=make_brief({'request':'Data Analyst','intake':{'country':'in','currency':'USD'},'postings':rows,'assessed':{p['id']:{'relevant':True} for p in rows}})
    assert b.recommendations.salary_band is None
