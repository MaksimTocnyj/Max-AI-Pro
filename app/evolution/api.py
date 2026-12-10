from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from .engine import EvolutionEngine
router=APIRouter(prefix="/v1/evolution",tags=["experimental-evolution"]); _engine=None
def configure(db_connect):
    global _engine
    _engine=EvolutionEngine(db_connect); _engine.init_db()
def _owner(auth):
    from ..main import admin_auth
    admin_auth(auth)
    if _engine is None: raise HTTPException(status_code=503,detail="Evolution subsystem is not initialized")
class StepRequest(BaseModel): epochs:int=Field(default=12,ge=1,le=50)
@router.get("/status")
def status(authorization:str|None=Header(default=None)):
    _owner(authorization); return _engine.status()
@router.post("/seed")
def seed(authorization:str|None=Header(default=None)):
    _owner(authorization); return _engine.seed()
@router.post("/step")
def step(body:StepRequest,authorization:str|None=Header(default=None)):
    _owner(authorization)
    try: return _engine.step(body.epochs)
    except Exception as exc: raise HTTPException(status_code=500,detail="Evolution step failed: "+str(exc)[:200])
