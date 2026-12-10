from contextlib import asynccontextmanager
from fastapi import FastAPI,Header,HTTPException
from pydantic import BaseModel,Field
from . import config,store,engine
@asynccontextmanager
async def lifespan(app): store.init_db(); yield
app=FastAPI(title='Max AI Pro API',version='1.0.0',lifespan=lifespan)
class Chat(BaseModel):
 client_id:str=Field(min_length=1,max_length=100)
 user_id:str=Field(min_length=1,max_length=150)
 message:str=Field(min_length=1,max_length=12000)
def auth(value):
 if not config.MAX_API_KEYS: raise HTTPException(503,'MAX_API_KEYS is not configured')
 if not value or not value.startswith('Bearer ') or value[7:] not in config.MAX_API_KEYS: raise HTTPException(401,'Invalid API key')
@app.get('/health')
async def health(): return {'ok':True,'service':'max-ai-pro'}
@app.post('/v1/chat/completions')
async def chat(body:Chat,authorization:str|None=Header(default=None)):
 auth(authorization)
 try: answer=await engine.reply(body.client_id,body.user_id,body.message)
 except Exception as e: raise HTTPException(502,f'Model error: {type(e).__name__}: {e}')
 return {'id':'max-ai','object':'chat.completion','model':config.MODEL_NAME,'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}]}
@app.post('/v1/sessions/reset')
async def reset(client_id:str,user_id:str,authorization:str|None=Header(default=None)):
 auth(authorization); store.clear(client_id,user_id); return {'ok':True}
