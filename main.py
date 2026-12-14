"""Interactive command line runner; creates reproducible JSON and Markdown outputs."""
import argparse
import json
from pathlib import Path
from uuid import uuid4
from dotenv import load_dotenv
from langgraph.types import Command
from scout.graph import build_graph
from scout.core import markdown

def save_run(brief, directory):
    p=Path(directory); p.mkdir(parents=True,exist_ok=True)
    (p/'brief.json').write_text(json.dumps(brief,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (p/'brief.md').write_text(markdown(brief),encoding='utf-8')
    (p/'questions.json').write_text(json.dumps(brief['run_notes']['questions_and_answers'],indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def main():
    load_dotenv()
    ap=argparse.ArgumentParser(); ap.add_argument('request',nargs='?'); ap.add_argument('--out',default='output'); ap.add_argument('--approve',action='store_true'); args=ap.parse_args()
    graph=build_graph(); config={'configurable':{'thread_id':str(uuid4())},'recursion_limit':80,'max_concurrency':3}
    result=graph.invoke({'request':args.request or input('Hiring request: '),'approval':args.approve},config)
    while result.get('__interrupt__'):
        pause=result['__interrupt__'][0].value
        if pause['kind']=='clarify':
            print('\n'.join(pause['questions'])); answer=input('Answer all questions: ')
        else:
            print(json.dumps(pause['plan'],indent=2)); answer=input('Enter to approve, cancel, or edited plan JSON: ').strip()
            if answer.lower()=='cancel': answer={'cancel':True}
            elif answer:
                try: answer=json.loads(answer)
                except json.JSONDecodeError: print('Invalid JSON; please try again.'); continue
            else: answer=True
        result=graph.invoke(Command(resume=answer),config)
    brief=result['brief']; save_run(brief,args.out); print(markdown(brief))
    if not brief['evidence']: print('WARNING: no real relevant evidence. Do not submit as a successful sample run.')
if __name__=='__main__': main()
