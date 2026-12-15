from fastapi import APIRouter, Body, Query, Response

router = APIRouter(prefix="/mock", tags=["mock"])


@router.get("/echo")
def echo_get(response: Response, status: int = Query(200), message: str = Query("ok")):
    response.status_code = status
    return {"message": message, "requested_status": status}


@router.post("/echo")
def echo_post(payload: dict = Body(default={})):
    return {"received": payload, "message": "ok"}
