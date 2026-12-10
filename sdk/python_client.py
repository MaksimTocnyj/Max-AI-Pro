import httpx
async def ask(base_url,api_key,client_id,user_id,message):
 async with httpx.AsyncClient(timeout=180) as c:
  r=await c.post(base_url.rstrip('/')+'/v1/chat/completions',headers={'Authorization':f'Bearer {api_key}'},json={'client_id':client_id,'user_id':user_id,'message':message})
  r.raise_for_status(); return r.json()['choices'][0]['message']['content']
