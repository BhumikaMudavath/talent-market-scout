"""Offline orchestration tests using deterministic fixtures, never live API data."""
import json
from uuid import uuid4
import pytest

pytest.importorskip('langgraph')
pytest.importorskip('langchain_google_genai')
from langgraph.types import Command
from scout import graph
from scout.core import normalize_posting
from scout.models import Intake, Plan, BatchAssessment


class FixtureModel:
    def __init__(self, relevant=True):
        self.relevant=relevant

    def with_structured_output(self, schema):
        outer=self
        class Response:
            def invoke(self, messages):
                data=json.loads(messages[-1].content)
                if schema is Intake:
                    if data['request']=='Engineer, Texas' and not data['qa']:
                        return Intake(questions=['Which discipline?','Which city?'])
                    if data['request']=='Engineer, Texas':
                        return Intake(role='Software Engineer',location='Austin, Texas',country='us',currency='USD')
                    return Intake(role='Data Analyst',location='Bangalore',country='in',currency='INR')
                if schema is Plan:
                    return Plan(titles=[data['role']],location=data['location'],target=250)
                if schema is BatchAssessment:
                    return BatchAssessment(postings=[{'id':p['id'],'relevant':outer.relevant,'skills':['AI','Artificial Intelligence','SQL']} for p in data['postings']])
                raise AssertionError('Unexpected schema')
        return Response()


def fixture_search(monkeypatch, count):
    calls=[]
    def search(model, tool, args):
        calls.append(dict(args))
        rows=[normalize_posting({'id':str(i),'title':args['titles'][0],'description':f'AI and SQL, test fixture {i}','company':{'display_name':'Fixture employer'},'location':{'display_name':args['location']},'salary_min':100000,'salary_max':200000,'salary_is_predicted':0}) for i in range(count)]
        return {'postings':rows,'requests':0,'errors':[]},'fixture_only',[],[]
    monkeypatch.setattr(graph,'invoke_approved_search',search)
    return calls


def config():
    return {'configurable':{'thread_id':str(uuid4())},'recursion_limit':80,'max_concurrency':3}


def test_parallel_graph_merges_216_unique_postings(monkeypatch):
    calls=fixture_search(monkeypatch,216)
    g=graph.build_graph(llm=FixtureModel())
    out=g.invoke({'request':'Data Analyst, Bangalore','approval':False,'remember':False},config())['brief']
    notes=out['run_notes']; m=notes['analysis_metrics']
    assert len(calls)==1
    assert notes['postings_retrieved_unique']==notes['postings_analysed']==216
    assert m['batches_dispatched']==m['batches_completed']==18
    assert m['postings_classified']==216
    assert sum(x['size'] for x in notes['batch_audit'])==216
    assert m['skills']['Artificial Intelligence']==216
    assert len({p['id'] for p in out['evidence']})==216


def test_retry_limit_with_insufficient_evidence(monkeypatch):
    calls=fixture_search(monkeypatch,2)
    g=graph.build_graph(llm=FixtureModel(relevant=False))
    out=g.invoke({'request':'Data Analyst, Bangalore','approval':False,'remember':False},config())['brief']
    assert len(calls)==3
    assert [c['days'] for c in calls]==[30,60,90]
    assert out['run_notes']['retries']==2 and out['evidence']==[]
    assert out['recommendations']['salary_band'] is None


def test_interrupt_resume_and_approval(monkeypatch):
    calls=fixture_search(monkeypatch,30)
    g=graph.build_graph(llm=FixtureModel()); cfg=config()
    out=g.invoke({'request':'Engineer, Texas','approval':True,'remember':False},cfg)
    assert out['__interrupt__'][0].value['kind']=='clarify' and not calls
    out=g.invoke(Command(resume='Software Engineer, Austin, Texas'),cfg)
    p=out['__interrupt__'][0].value
    assert p['kind']=='approve' and not calls
    out=g.invoke(Command(resume=p['plan']),cfg)['brief']
    assert len(calls)==1 and calls[0]['country']=='us'
    assert out['run_notes']['questions_and_answers'][0]['answer']=='Software Engineer, Austin, Texas'
