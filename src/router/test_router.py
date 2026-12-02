from fastapi import APIRouter

router = APIRouter(tags=["test"])


@router.post("/test")
async def test():
    return "test"
