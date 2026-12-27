"""Second-card request reviewed in chat before the manager authorizes a write."""
import time
from telemetry import operation_id
from mcp_client import ApprovalExpired

async def prepare(agent, client_id, reason, sid):
    reason=reason.strip()
    if not 3 <= len(reason) <= 280:
        raise ValueError('Informe o motivo da segunda via em 3 a 280 caracteres.')
    op=operation_id()
    async with agent.connector(agent.settings,op) as mcp:
        ranking=await mcp.call_tool('rank_card_recommendations',{'client_id':client_id})
        protocols=await mcp.call_tool('list_customer_protocols',{'client_id':client_id,'limit':100,'offset':0})
    for item in protocols['protocols']:
        if item['type']=='card_reissue' and item['status'] in ('open','under_review'):
            raise ValueError(f"Já existe pedido de segunda via para este cliente: protocolo {item['id']} ({item['status']}).")
    current=next(item['product'] for item in ranking['cards'] if item['product']['id']==ranking['current_card_id'])
    return {'proposal':{'client_id':client_id,'reason':reason,'session_id':sid,'idempotency_key':op},
            'current':current,'token':None,'request':None,'expires':time.monotonic()+900}

async def confirm(agent, entry):
    if entry['request'] is not None:return entry['request']
    from mcp_client import approve_reissue
    proposal=entry['proposal']
    if entry['token'] is None:entry['token']=await approve_reissue(agent.settings,proposal)
    async with agent.connector(agent.settings,proposal['idempotency_key']) as mcp:
        try:
            entry['request']=await mcp.call_tool('open_card_reissue_request',{**proposal,'approval_token':entry['token']})
        except ApprovalExpired:
            entry['token']=await approve_reissue(agent.settings,proposal)
            entry['request']=await mcp.call_tool('open_card_reissue_request',{**proposal,'approval_token':entry['token']})
    return entry['request']
