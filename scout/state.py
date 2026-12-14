"""Typed graph state plus the Pydantic models used for structured LLM output.

Design notes:
- GraphState is a TypedDict because LangGraph merges node outputs into it by key.
- Pydantic models are converted with model_dump() before being stored in state,
  so the checkpointer only ever persists plain JSON-serialisable values.
- `notes` is the only field with a reducer (operator.add): every node appends
  to the run log and nothing overwrites it. That log becomes the brief's run notes.
"""
from __future__ import annotations

import operator
from typing import Annotated, Literal, Optional, TypedDict

from pydantic import BaseModel, Field


# ---------- Structured output from the LLM ----------

class RequestSpec(BaseModel):
    role: str = Field(description="Job title as an employer would search it, e.g. 'Data Analyst'.")
    location: str = Field(description="Location exactly as specific as the user gave it, e.g. 'Bangalore' or 'Texas'.")
    country: Optional[str] = Field(default=None, description="Lowercase ISO 2-letter Adzuna country code, e.g. 'in', 'us', 'gb'.")
    seniority: Optional[str] = None
    work_mode: Optional[Literal["remote", "hybrid", "on-site"]] = None
    currency: Optional[str] = None


class RequestAssessment(BaseModel):
    spec: RequestSpec
    is_clear: bool = Field(description="False if role or location is ambiguous enough to change the search.")
    clarifying_questions: list[str] = Field(default_factory=list, max_length=3)


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(min_length=1, max_length=5)
    location: str
    max_days_old: int = Field(default=30, ge=1, le=90)
    target_postings: int = 30


class Insight(BaseModel):
    finding: str
    confidence: Literal["High", "Medium", "Low"]
    confidence_reason: str
    postings_count: int = Field(ge=0)


class Recommendations(BaseModel):
    job_title: str
    salary_band: str
    lead_skills: list[str] = Field(max_length=6)


class MarketBrief(BaseModel):
    summary: str = Field(max_length=800, description="2-3 sentences on the market for this role and location.")
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    run_notes: list[str] = Field(default_factory=list)


# ---------- Graph state ----------

class GraphState(TypedDict, total=False):
    request: str                         # raw user request, kept for the LLM and the run log
    spec: dict                           # RequestSpec, dumped
    clarification_questions: list[str]   # set by intake when the request is unclear
    clarified: bool                      # True once the user has answered the pause
    clarification_answers: str
    search_plan: dict                    # SearchPlan, dumped; widened by the broaden node
    fetch_round: int                     # number of fetch passes completed
    postings: list[dict]                 # deduplicated normalised postings
    stats: dict                          # deterministic analysis output
    brief: dict                          # MarketBrief, dumped
    notes: Annotated[list[str], operator.add]
