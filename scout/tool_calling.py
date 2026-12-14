"""Validate model-generated tool arguments against the authoritative search plan."""
import json
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    country: str
    titles: list[str] = Field(min_length=1, max_length=4)
    location: str
    days: int = Field(ge=7, le=90)
    target: int = Field(ge=20, le=250)

    @field_validator('days', 'target', mode='before')
    @classmethod
    def reject_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError('Boolean is not a search count')
        return value


def canonical(args):
    """Allow harmless whitespace/case changes and integer coercion, not scope changes."""
    v = SearchArgs.model_validate(args)
    norm = lambda text: ' '.join(text.split()).casefold()
    return dict(country=norm(v.country), titles=[norm(t) for t in v.titles],
                location=norm(v.location), days=v.days, target=v.target)


def invoke_approved_search(model, tool, approved):
    """Return data, actual execution path, audit details, and warnings.

    Never make API requests using unapproved parameters. After a valid native
    tool call, execute the bound tool with the equivalent approved arguments.
    The direct fallback remains explicitly distinguishable from native calling.
    """
    expected = canonical(approved)
    audit = []
    mode = 'direct_fallback'
    call_id = None
    warnings = []
    for choice in ('any', tool.name, 'any'):
        try:
            prompt = (
                f'Call {tool.name} exactly once with the approved JSON arguments below. '
                'Copy every value; do not modify the country, title list, location, '
                'days or target. Do not answer in prose.\n'
                f'{json.dumps(approved, ensure_ascii=False)}'
            )
            if audit:
                prompt += '\nPrevious attempt rejected: ' + audit[-1]['reason']
            response = model.bind_tools([tool], tool_choice=choice).invoke(prompt)
            calls = getattr(response, 'tool_calls', []) or []
            if len(calls) != 1:
                reason = f'Expected one tool call; received {len(calls)}.'
            elif calls[0].get('name') != tool.name:
                reason = 'Unexpected tool name.'
            else:
                try:
                    actual = canonical(calls[0].get('args'))
                    differences = [key for key in expected if actual[key] != expected[key]]
                    if differences:
                        reason = 'Approved argument mismatch: ' + ', '.join(differences)
                    else:
                        mode = 'model_tool_call'
                        call_id = calls[0].get('id')
                        audit.append({'choice': choice, 'status': 'validated', 'tool': tool.name, 'call_id': call_id})
                        break
                except ValidationError:
                    reason = 'Tool arguments failed schema validation.'
        except Exception as exc:
            # Only class names are logged: provider exception messages may contain secrets.
            reason = 'Model/binding exception: ' + type(exc).__name__
        audit.append({'choice': choice, 'status': 'rejected', 'reason': reason})
    if mode == 'direct_fallback':
        warnings.append('Model tool call failed validation after retries; executed the approved search directly as fallback.')
    try:
        result = tool.invoke(approved)
        if not isinstance(result, dict):
            raise TypeError('Unexpected tool result')
    except Exception:
        result = {'postings': [], 'errors': ['Search tool failed.'], 'requests': 0}
    return result, mode, audit, warnings
