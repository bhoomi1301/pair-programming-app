from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from ..services.autocomplete import autocomplete_service

router = APIRouter()

class AutocompleteRequest(BaseModel):
    code: str
    cursor_position: int
    language: Optional[str] = "python"

class AutocompleteResponse(BaseModel):
    suggestions: List[str]
    language: str
    complete: bool

@router.post("", response_model=AutocompleteResponse)
async def get_autocomplete_suggestion(request: AutocompleteRequest):
    """
    Get autocomplete suggestions based on the current code and cursor position.

    - **code**: The current code in the editor
    - **cursor_position**: The current cursor position in the code
    - **language**: The programming language (default: "python")
    """
    try:
        return await autocomplete_service.get_suggestion(
            code=request.code,
            cursor_position=request.cursor_position,
            language=request.language
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating autocomplete suggestions: {str(e)}"
        )
