from scout.core import normalize_posting, make_brief, verified_skills


def test_aliases_count_once_per_posting():
    p=normalize_posting({'id':'1','title':'Data Analyst','description':'AI, Artificial Intelligence, DAX, SQL'})
    skills=verified_skills(p,['AI','Artificial Intelligence','Dax','SQL'])
    assert skills==['Artificial Intelligence','DAX','SQL']
    b=make_brief({'request':'Data Analyst','intake':{'role':'Data Analyst','country':'in'},'postings':[p],'assessed':{'1':{'relevant':True,'skills':['AI','Artificial Intelligence','SQL']}},'batch_audit':[{'size':1,'classified':1,'relevant':1,'status':'completed'}]})
    m=b.run_notes['analysis_metrics']
    assert m['skills']=={'Artificial Intelligence':1,'SQL':1}
    assert m['postings_classified']==1 and m['batches_completed']==1
    assert b.evidence[0].skills==['Artificial Intelligence','SQL']
