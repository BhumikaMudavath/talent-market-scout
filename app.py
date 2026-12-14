"""Streamlit interface: graph, checkpoint and preference store scoped to browser session."""
import json
import os
from uuid import uuid4
import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command
from scout.graph import build_graph
from scout.dashboard import dashboard

load_dotenv()
st.set_page_config(page_title='Talent Market Scout',page_icon='🔎',layout='wide')
st.title('Talent Market Scout')
st.caption('HIRING INTELLIGENCE  /  Evidence-backed market research with LangGraph')
st.markdown('Data source: [The Adzuna API](https://www.adzuna.co.uk/).')
ss=st.session_state
if 'user_id' not in ss: ss.user_id=str(uuid4())
if 'result' not in ss: ss.result=None
if 'graph' not in ss: ss.graph=None
with st.sidebar:
    st.header('Workflow settings')
    approval=st.checkbox('Approve search plan before fetching',value=True)
    remember=st.checkbox('Remember currency across runs in this session',value=False)
    st.caption('The graph checkpoint and preference store live in this session. Refreshing or restarting may clear them.')
    st.markdown('**Flow:** Intake → Clarify (if needed) → Plan → Fetch → Parallel analysis → Retry or Report')
    if st.button('Reset current run'):
        ss.result=None; ss.config=None; st.rerun()
    if st.button('Clear remembered preferences and runs'):
        ss.graph=None; ss.result=None; ss.config=None; ss.user_id=str(uuid4()); st.rerun()
missing=[k for k in ['GOOGLE_API_KEY','ADZUNA_APP_ID','ADZUNA_APP_KEY'] if not os.getenv(k)]
if missing:
    st.warning('Configure server-side environment variables: '+', '.join(missing)); st.stop()

def run(value):
    try:
        with st.spinner('Running agent…'):
            if ss.graph is None: ss.graph=build_graph()
            ss.result=ss.graph.invoke(value,ss.config)
    except Exception:
        st.error('Run could not finish. Check model access, API credentials and connection; reset and retry. No fabricated results are shown.')
        ss.result=None
    st.rerun()

if ss.result is None:
    with st.form('start'):
        request=st.text_area('Hiring request',placeholder='Data Analyst, Bangalore',max_chars=2000)
        go=st.form_submit_button('Research market',type='primary')
    if go:
        if not request.strip(): st.warning('Enter a role and location.')
        else:
            ss.config={'configurable':{'thread_id':str(uuid4())},'recursion_limit':80,'max_concurrency':3}
            run({'request':request,'approval':approval,'remember':remember,'user_id':ss.user_id})
else:
    result=ss.result
    st.caption('Run '+ss.config['configurable']['thread_id'])
    if result.get('__interrupt__'):
        pause=result['__interrupt__'][0].value
        if pause['kind']=='clarify':
            st.subheader('A few clarifying questions')
            with st.form('clarify_'+str(pause['round'])):
                answers=[st.text_input(q,key=f'q{pause["round"]}_{i}') for i,q in enumerate(pause['questions'])]
                if st.form_submit_button('Resume research',type='primary'):
                    if not all(a.strip() for a in answers):
                        st.warning('Please answer every question before resuming.')
                    else:
                        run(Command(resume='\n'.join(f'{q}: {a.strip()}' for q,a in zip(pause['questions'],answers))))
        else:
            st.subheader('Review search plan')
            p=pause['plan']
            with st.form('approve'):
                titles=st.text_input('Title variants (comma separated)',', '.join(p['titles']))
                st.text('Location: '+p['location'])
                days=st.number_input('Date window (days)',7,90,p['days']); target=st.number_input('Target postings',20,250,p['target'])
                approve=st.form_submit_button('Approve and fetch',type='primary'); cancel=st.form_submit_button('Cancel')
                if approve: run(Command(resume={'titles':[t.strip() for t in titles.split(',') if t.strip()],'location':p['location'],'days':days,'target':target}))
                if cancel: run(Command(resume={'cancel':True}))
    elif 'brief' in result:
        dashboard(result['brief'])
        if st.button('Start new research'): ss.result=None; st.rerun()
