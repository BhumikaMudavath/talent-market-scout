"""Read-only dashboard: all displayed statistics originate in the validated brief."""
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from .core import markdown


def dashboard(b):
    notes=b['run_notes']; r=b['recommendations']; salary=r['salary_band']; m=notes.get('analysis_metrics',{})
    n=notes['postings_analysed']; retrieved=notes['postings_retrieved_unique']; usable=m.get('usable_salaries',0)
    st.subheader(f"{r['job_title']} · {notes['intake'].get('location','')}")
    st.caption(f"Market intelligence / {notes['intake'].get('country','').upper()} / generated {notes['generated_at'][:10]} UTC")
    a,c,d,e=st.columns(4)
    a.metric('Retrieved postings',retrieved); c.metric('Relevant postings',n)
    d.metric('Median annual pay',f"{salary['currency']} {salary['median']:,.0f}" if salary else 'Unavailable')
    e.metric('Hiring outlook',b['hiring_outlook'])
    if not b['evidence']: st.warning('No relevant evidence. This is not a successful market sample.')
    modes=[x.get('execution_mode') for x in notes.get('search_log',[])]
    if modes and all(x=='model_tool_call' for x in modes): st.success('Validated Gemini tool calling: all search attempts used the bound LangChain tool.')
    elif 'direct_fallback' in modes: st.info('At least one search used the direct fallback. See the execution audit.')
    for warning in notes['warnings']: st.warning(warning)
    st.caption(b['summary'])
    overview, insights, evidence, audit=st.tabs(['Market overview','Insights & recommendations','Job evidence','Execution audit'])
    with overview:
        a,c=st.columns(2)
        with a:
            st.markdown('#### Top requested skills')
            if m.get('skills'):
                df=pd.DataFrame(m['skills'].items(),columns=['Skill','Postings']).sort_values('Postings')
                fig=px.bar(df,x='Postings',y='Skill',orientation='h',color_discrete_sequence=['#147D83'],text='Postings')
                fig.update_layout(height=360,margin=dict(l=5,r=20,t=15,b=10),yaxis_title=None,xaxis_title='Relevant postings mentioning skill')
                st.plotly_chart(fig,use_container_width=True)
            else: st.caption('Insufficient verified skill evidence.')
        with c:
            st.markdown('#### Top hiring employers')
            if m.get('employers'):
                df=pd.DataFrame(m['employers'].items(),columns=['Employer','Postings']).sort_values('Postings')
                fig=px.bar(df,x='Postings',y='Employer',orientation='h',color_discrete_sequence=['#395CB0'],text='Postings')
                fig.update_layout(height=360,margin=dict(l=5,r=20,t=15,b=10),yaxis_title=None)
                st.plotly_chart(fig,use_container_width=True)
            else: st.caption('No employer evidence.')
        a,c=st.columns(2)
        with a:
            st.markdown('#### Salary disclosure')
            if n:
                fig=go.Figure(go.Pie(labels=['Usable disclosed salary','Missing / excluded'],values=[usable,max(0,n-usable)],hole=.68,marker_colors=['#147D83','#B9C5D5'],sort=False))
                fig.update_layout(height=280,margin=dict(l=5,r=5,t=10,b=10),showlegend=True,annotations=[dict(text=f'{usable/n:.1%}',x=.5,y=.5,showarrow=False,font_size=24)])
                st.plotly_chart(fig,use_container_width=True)
                st.caption(f'{usable} of {n} relevant postings have usable non-predicted salary data.')
            else: st.caption('No relevant postings.')
        with c:
            st.markdown('#### Annual compensation · middle 50%')
            if salary:
                st.caption(f"{salary['currency']} · {salary['posting_count']} usable salaries · not market-wide")
                fig=go.Figure(); fig.add_trace(go.Scatter(x=[salary['low'],salary['high']],y=[0,0],mode='lines+markers',line=dict(color='#147D83',width=12),name='Q1–Q3'))
                fig.add_trace(go.Scatter(x=[salary['median']],y=[0],mode='markers',marker=dict(color='#182F50',size=17),name='Median'))
                fig.update_layout(height=200,margin=dict(l=10,r=10,t=10,b=10),yaxis=dict(visible=False),xaxis_title=salary['currency'])
                st.plotly_chart(fig,use_container_width=True)
                st.write(f"Q1: {salary['low']:,.0f} · Median: {salary['median']:,.0f} · Q3: {salary['high']:,.0f}")
                if salary['posting_count']<10: st.caption('Low salary confidence: fewer than ten usable salaries.')
            else: st.info('Salary band withheld: insufficient comparable evidence or currency mismatch.')
            st.markdown('#### Posting recency')
            st.write(f"{m.get('recent_postings',0)} postings in the last 7 days, among {m.get('dated_postings',0)} with valid dates.")
    with insights:
        for item in b['insights']:
            st.markdown(f"**{item['confidence']} confidence · {item['posting_count']} supporting postings**")
            st.write(item['finding']); st.divider()
        st.markdown('#### Recommendations')
        st.write('Job title:',r['job_title']); st.write('Lead skills:',', '.join(r['top_skills']) or 'Insufficient evidence')
        if salary: st.write(f"Observed salary band: {salary['currency']} {salary['low']:,.0f}–{salary['high']:,.0f} per year (median {salary['median']:,.0f}).")
        st.write('Hiring outlook:',b['hiring_outlook']); st.write(b['outlook_reason'])
    with evidence:
        st.caption('Provider: [The Adzuna API](https://www.adzuna.co.uk/). Evidence contains relevant postings only.')
        if b['evidence']:
            df=pd.DataFrame(b['evidence']); query=st.text_input('Filter title, employer or location')
            if query.strip():
                mask=pd.Series(False,index=df.index)
                for k in ['title','employer','location']: mask|=df[k].fillna('').str.contains(query,case=False,regex=False)
                df=df[mask]
            st.dataframe(df,hide_index=True,use_container_width=True,column_config={'url':st.column_config.LinkColumn('Source link')})
    with audit:
        a,c,d=st.columns(3); a.metric('Batches dispatched',m.get('batches_dispatched',0)); c.metric('Batches completed',m.get('batches_completed',0)); d.metric('Postings classified',m.get('postings_classified',0))
        st.write(f"Search expansions: {notes['retries']} / 2")
        if notes.get('batch_audit'): st.dataframe(pd.DataFrame(notes['batch_audit']),hide_index=True,use_container_width=True)
        st.markdown('#### Search and tool-call audit'); st.json(notes.get('search_log',[]))
        with st.expander('Clarifications and assumptions'): st.json({'questions_and_answers':notes['questions_and_answers'],'assumptions':notes['assumptions']})
        with st.expander('Complete run notes'): st.json(notes)
    st.markdown('#### Export market brief')
    a,c,d=st.columns(3)
    a.download_button('Download JSON',json.dumps(b,indent=2,ensure_ascii=False),'brief.json','application/json')
    c.download_button('Download Markdown',markdown(b),'brief.md','text/markdown')
    d.download_button('Download questions',json.dumps(notes['questions_and_answers'],indent=2,ensure_ascii=False),'questions.json','application/json')
