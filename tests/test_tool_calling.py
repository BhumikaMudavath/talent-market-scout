from types import SimpleNamespace
from scout.tool_calling import invoke_approved_search

ARGS = dict(country='us', titles=['Software Engineer'], location='Austin, Texas', days=30, target=80)

class Tool:
    name = 'search_jobs'
    def __init__(self): self.executed = []
    def invoke(self, args):
        self.executed.append(args)
        return {'postings': [], 'errors': [], 'requests': 1}

class Model:
    def __init__(self, responses): self.responses = iter(responses)
    def bind_tools(self, tools, tool_choice): return self
    def invoke(self, prompt):
        v = next(self.responses)
        if isinstance(v, Exception): raise v
        return SimpleNamespace(tool_calls=v)

def call(args): return [{'name': 'search_jobs', 'args': args, 'id': 'real-test-id'}]

def test_native_call_and_type_normalization():
    tool=Tool()
    result, mode, audit, warnings=invoke_approved_search(Model([call({**ARGS, 'days':'30', 'country':'US'})]),tool,ARGS)
    assert mode=='model_tool_call' and not warnings
    assert audit[0]['status']=='validated' and tool.executed==[ARGS]

def test_retry_scope_mismatch():
    tool=Tool()
    _, mode, audit, warnings=invoke_approved_search(Model([call({**ARGS,'location':'Dallas'}),call(ARGS)]),tool,ARGS)
    assert mode=='model_tool_call' and not warnings
    assert 'location' in audit[0]['reason'] and tool.executed==[ARGS]

def test_fallback_preserves_approved_plan_and_redacts_errors():
    tool=Tool()
    _, mode, audit, warnings=invoke_approved_search(Model([RuntimeError('secret'),call({**ARGS,'days':True}),[]]),tool,ARGS)
    assert mode=='direct_fallback' and warnings and len(audit)==3
    assert 'secret' not in str(audit) and tool.executed==[ARGS]
