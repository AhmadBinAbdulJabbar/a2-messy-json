from typing import Optional, Literal
from pydantic import BaseModel, Field

class Extracted(BaseModel):
    is_job_post: bool                      # lets junk input be handled sensibly
    job_title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[Literal["full-time", "part-time", "contract", "internship"]] = None
    remote: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    skills: list[str] = Field(default_factory=list)