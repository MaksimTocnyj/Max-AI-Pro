export async function askMaxAI({baseUrl,apiKey,clientId,userId,message}) {
 const r=await fetch(baseUrl.replace(/\/$/,'')+'/v1/chat/completions',{method:'POST',headers:{Authorization:`Bearer ${apiKey}`,'Content-Type':'application/json'},body:JSON.stringify({client_id:clientId,user_id:userId,message})});
 if(!r.ok) throw new Error(`Max AI HTTP ${r.status}: ${await r.text()}`);
 return (await r.json()).choices[0].message.content;
}
