"""Bounded, read-only job search; never surface credentials in error messages."""
import os
import time
import requests
from langchain_core.tools import tool
from .core import normalize_posting, dedupe, CURRENCIES

@tool
def search_jobs(country: str, titles: list[str], location: str, days: int, target: int) -> dict:
    """Retrieve real Adzuna job ads for title variants, location and age. Returns normalized postings and errors."""
    if country not in CURRENCIES or not titles or not location.strip():
        return {'postings': [], 'errors': ['Invalid or unsupported search parameters.']}
    key, app_id = os.getenv('ADZUNA_APP_KEY'), os.getenv('ADZUNA_APP_ID')
    if not key or not app_id:
        return {'postings': [], 'errors': ['Missing Adzuna credentials.']}
    target=max(1,min(target,250)); days=max(1,min(days,90))
    rows=[]; errors=[]; requests_made=0
    # Rotate variants by page instead of exhausting a single variant.
    active=list(dict.fromkeys(titles[:4]))
    for page in range(1,7):
        for title in active.copy():
            if len(dedupe(rows)) >= target: break
            for attempt in range(3):
                requests_made+=1
                try:
                    response=requests.get(f'https://api.adzuna.com/v1/api/jobs/{country}/search/{page}',params={'app_id':app_id,'app_key':key,'what':title,'where':location,'max_days_old':days,'results_per_page':50,'content-type':'application/json'},timeout=(5,20))
                    if response.status_code in (401,403): return {'postings':dedupe(rows)[:target],'errors':errors+['Adzuna authorization failed. Check credentials and access.'],'requests':requests_made}
                    if response.status_code==429 or response.status_code>=500:
                        if attempt<2:
                            try: delay=min(10,max(1,float(response.headers.get('Retry-After',2**attempt))))
                            except ValueError: delay=2**attempt
                            time.sleep(delay); continue
                        errors.append(f'Adzuna HTTP {response.status_code} after retries.'); return {'postings':dedupe(rows)[:target],'errors':errors,'requests':requests_made}
                    if response.status_code!=200:
                        errors.append(f'Adzuna HTTP {response.status_code}; check country and query.'); active.remove(title); break
                    raw=response.json().get('results',[])
                    if not isinstance(raw,list): raise ValueError('Invalid results')
                    rows.extend(normalize_posting(x) for x in raw if isinstance(x,dict))
                    if len(raw)<50: active.remove(title)
                    break
                except (requests.RequestException, ValueError, TypeError, AttributeError):
                    if attempt<2: time.sleep(2**attempt); continue
                    errors.append('Adzuna request timed out or returned invalid data.'); active.remove(title)
        if not active or len(dedupe(rows))>=target: break
    return {'postings':dedupe(rows)[:target],'errors':errors,'requests':requests_made}
