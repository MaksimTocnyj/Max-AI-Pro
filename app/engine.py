import httpx
from . import config, store

async def reply(client_id,user_id,message):
    msgs=[{'role':'system','content':config.SYSTEM_PROMPT},*store.history(client_id,user_id),{'role':'user','content':message}]
    headers={'Authorization':f'Bearer {config.MODEL_API_KEY}'} if config.MODEL_API_KEY else {}
    async with httpx.AsyncClient(timeout=180) as c:
        r=await c.post(config.MODEL_BASE_URL.rstrip('/')+'/chat/completions',headers=headers,json={'model':config.MODEL_NAME,'messages':msgs,'temperature':0.7})
        r.raise_for_status(); answer=r.json()['choices'][0]['message']['content'].strip()
    store.save(client_id,user_id,'user',message); store.save(client_id,user_id,'assistant',answer)
    return answer
