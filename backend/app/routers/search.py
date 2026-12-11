from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .. import search
from ..models import User
from ..security import current_user

router = APIRouter(prefix="/api/search", tags=["search"])

class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=300)

@router.post("")
async def run(body: SearchIn, _: User = Depends(current_user)):
    try:
        return {"results": await search.search(body.query)}
    except search.SearchError as e:
        raise HTTPException(502, str(e))

@router.get("/sources")
def sources(_: User = Depends(current_user)):
    return search.providers_available()
