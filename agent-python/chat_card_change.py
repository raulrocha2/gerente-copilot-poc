"""Card change requests remain pending until an exact manager confirmation."""
import time
from mcp_client import connect, MCPError
from telemetry import operation_id

async def prepare(agent, client_id, target_id, sid):
    op=operation_id()
    async with agent.connector(agent.settings,op) as mcp:
        ranking=await mcp.call_tool('rank_card_recommendations',{'client_id':client_id})
        protocols=await mcp.call_tool('list_customer_protocols',{'client_id':client_id,'limit':100,'offset':0})
    products={item['product']['id']:item['product'] for item in ranking['cards']}
    current=ranking['current_card_id']
    if target_id not in products or target_id==current:
        raise ValueError('Escolha um cartão de destino diferente do cartão atual.')
    for item in protocols['protocols']:
        if item['type']=='card_change' and item['requested_card_id']==target_id and item['status'] in ('open','under_review'):
            raise ValueError(f"Já existe uma solicitação de troca para {products[target_id]['name']}: protocolo {item['id']} ({item['status']}).")
    return {'proposal':{'client_id':client_id,'target_card_id':target_id,'session_id':sid,'idempotency_key':op},
            'current':products[current], 'target':products[target_id], 'token':None,'request':None,'expires':time.monotonic()+900}

async def confirm(agent, entry):
    if entry['request'] is not None:return entry['request']
    proposal=entry['proposal']
    if entry['token'] is None:
        from mcp_client import approve_card_change
        entry['token']=await approve_card_change(agent.settings,proposal)
    async with agent.connector(agent.settings,proposal['idempotency_key']) as mcp:
        try:
            entry['request']=await mcp.call_tool('open_card_change_request',{**proposal,'approval_token':entry['token']})
        except Exception as exc:
            from mcp_client import ApprovalExpired
            if not isinstance(exc,ApprovalExpired):raise
            from mcp_client import approve_card_change
            entry['token']=await approve_card_change(agent.settings,proposal)
            entry['request']=await mcp.call_tool('open_card_change_request',{**proposal,'approval_token':entry['token']})
    return entry['request']
