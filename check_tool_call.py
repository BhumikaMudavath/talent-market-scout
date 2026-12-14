"""Live smoke test: independently check the model-bound job search, not the full graph."""
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from scout.jobs import search_jobs
from scout.tool_calling import invoke_approved_search

if __name__ == '__main__':
    load_dotenv()
    model = ChatGoogleGenerativeAI(model=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'), timeout=60, max_retries=1)
    approved = dict(country='in', titles=['Data Analyst'], location='Bangalore', days=30, target=20)
    data, mode, audit, warnings = invoke_approved_search(model, search_jobs, approved)
    print('Execution mode:', mode)
    for item in audit:
        print(item)
    print('Real unique postings:', len(data.get('postings', [])))
    print('Warnings:', warnings + data.get('errors', []))
    if mode != 'model_tool_call' or not data.get('postings') or data.get('errors'):
        raise SystemExit('Live native-tool test not passed; inspect the safe diagnostic output.')
    print('PASS: Gemini produced a validated tool call and Adzuna returned real postings.')
