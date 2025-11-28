from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import uuid
from datetime import datetime

from backend.services.db import create_room_in_db, get_room_code, save_room_code
from backend.services.autocomplete import autocomplete_service

router = APIRouter()

class CreateRoomRequest(BaseModel):
    roomId: Optional[str] = None  

class CreateRoomResponse(BaseModel):
    roomId: str
    createdAt: str


class AutocompleteRequest(BaseModel):
    code: str
    cursorPosition: int
    language: str = "python"


class AutocompleteResponse(BaseModel):
    suggestion: str
    replaceStart: int
    replaceEnd: int
    complete: bool


@router.post("/rooms", response_model=CreateRoomResponse)
def create_room(req: CreateRoomRequest):
    room_id = req.roomId or str(uuid.uuid4())

    try:
        created = create_room_in_db(room_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create room: {str(e)}")

    if not created:
        raise HTTPException(status_code=400, detail=f"Room {room_id} already exists")

    return CreateRoomResponse(roomId=room_id, createdAt=datetime.utcnow().isoformat())

@router.post("/autocomplete", response_model=AutocompleteResponse)
async def autocomplete(req: AutocompleteRequest):
    code = req.code
    pos = req.cursorPosition

    prefix = code[:pos]
    last_token = ""
    for ch in reversed(prefix):
        if ch.isalnum() or ch == "_":
            last_token = ch + last_token
        else:
            break

    replace_start = pos - len(last_token)
    replace_end = pos

    try:
        suggestion_data = await autocomplete_service.get_suggestion(
            code=code,
            cursor_position=pos,
            language=req.language
        )
        suggestion_text = suggestion_data["suggestion"]
        complete = suggestion_data.get("complete", False)

    except Exception as e:
        if last_token.startswith("pr"):
            suggestion_text = "print()"
        elif last_token == "def":
            suggestion_text = "def function_name():\n    pass"
        elif last_token.endswith("_"):
            suggestion_text = last_token + "value"
        else:
            suggestion_text = "pass"
        complete = False

    return AutocompleteResponse(
        suggestion=suggestion_text,
        replaceStart=replace_start,
        replaceEnd=replace_end,
        complete=complete
    )
