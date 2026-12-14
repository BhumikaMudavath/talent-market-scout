from typing import Literal, TypedDict, Annotated
import operator

def merge_dicts(left: dict, right: dict) -> dict:
    return {**left, **right}
from pydantic import BaseModel, Field

class Intake(BaseModel):
    role: str = ""
    location: str = ""
    country: str = ""  # Adzuna country code
    seniority: str = ""
    work_mode: str = ""
    currency: str = ""
    questions: list[str] = Field(default_factory=list, max_length=3)
    assumptions: list[str] = Field(default_factory=list)

class Plan(BaseModel):
    titles: list[str] = Field(min_length=1, max_length=4)
    location: str
    days: int = Field(default=30, ge=7, le=90)
    target: int = Field(default=80, ge=20, le=250)

class PostingAssessment(BaseModel):
    id: str
    relevant: bool
    skills: list[str] = Field(default_factory=list)

class BatchAssessment(BaseModel):
    postings: list[PostingAssessment]

class Insight(BaseModel):
    finding: str
    confidence: Literal['High','Medium','Low']
    posting_count: int = Field(ge=0)

class SalaryBand(BaseModel):
    currency: str
    period: Literal['annual'] = 'annual'
    low: float
    median: float
    high: float
    posting_count: int

class Recommendations(BaseModel):
    job_title: str
    salary_band: SalaryBand | None = None
    top_skills: list[str]

class Evidence(BaseModel):
    id: str
    title: str
    employer: str
    location: str
    created: str
    url: str
    salary_min: float | None = None
    salary_max: float | None = None
    salary_is_predicted: bool | None = None
    skills: list[str] = Field(default_factory=list)

class MarketBrief(BaseModel):
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: Literal['Favourable','Competitive','Hard to fill']
    outlook_reason: str
    run_notes: dict
    evidence: list[Evidence]

class ScoutState(TypedDict, total=False):
    request: str
    intake: dict
    questions: list[str]
    qa: list[dict]
    clarification_rounds: int
    plan: dict
    retries: int
    postings: list[dict]
    assessed: Annotated[dict[str, dict], merge_dicts]
    batch_warnings: Annotated[list[str], operator.add]
    batch_audit: Annotated[list[dict], operator.add]
    approval: bool
    remember: bool
    blocked: bool
    user_id: str
    profile: dict
    batch: list[dict]
    errors: list[str]
    assumptions: list[str]
    search_log: list[dict]
    brief: dict
