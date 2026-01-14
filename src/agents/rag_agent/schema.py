from typing import Literal
from pydantic import BaseModel, Field

class SearchQuery(BaseModel):
    """Model for a search query to the knowledge base."""
    search_query: str = Field(..., description="The query string to search in the knowledge base.")

class EvaluationResult(BaseModel):
    """Result of the research quality evaluation."""

    grade: Literal["pass", "fail"] = Field(
        description="Fail if critical information is missing or depth is insufficient."
    )
    critique: str = Field(
        description="Detailed explanation of WHAT is missing (e.g., 'Missing statistical data for 2024'). Do NOT suggest queries here."
    )


class RewriterOutput(BaseModel):
    """Output schema for the query rewriter."""

    rewritten_query: SearchQuery = Field(
        description="Refined search queries based on previous research and evaluation."
    )
