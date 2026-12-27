"""Conversation analysis; only an exact user confirmation can authorize a write."""
import re
import time
import unicodedata


def command(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.strip().lower())
                   if not unicodedata.combining(c)).rstrip('.!')


def analysis_text(prepared):
    ctx = prepared['context']
    tx = ctx['transaction']
    amount = f"{tx['amount_cents'] / 100:,.2f}".replace(',', '_').replace('.', ',').replace('_', '.')
    briefing = prepared['briefing']
    lines = [f"Análise do atendimento de {ctx['client']['name']}:",
             f"Compra {tx['id']} · {tx['merchant']} · R$ {amount} · {tx['date']}",
             f"Motivo: {ctx['reason']}",
             '\n'.join(ctx['eligibility']['reasons']), briefing['content']['resumo'],
             'Fala sugerida: ' + briefing['content']['fala_sugerida']]
    if briefing.get('warning'):
        lines.append(briefing['warning'])
    lines.append('Revise os dados acima. Para registrar, digite “confirmar contestação”. Para descartar, digite “cancelar contestação”.'
                 if prepared['state'] == 'WAIT_CONFIRMATION' else
                 'A abertura está bloqueada pelas regras de elegibilidade.')
    return '\n\n'.join(lines)


async def reply_in_chat(agent, info, sid, client_id, question, history):
    drafts = info.setdefault('disputes', {})
    entry = drafts.get(client_id)
    if entry and entry['expires'] < time.monotonic():
        drafts.pop(client_id)
        entry = None
    cmd = command(question)
    from chat_card_change import prepare as prepare_change, confirm as confirm_change
    changes = info.setdefault('card_changes', {})
    pending_change = changes.get(client_id)
    if pending_change and pending_change['expires'] < time.monotonic():
        changes.pop(client_id, None)
        pending_change = None
    if cmd == 'cancelar troca de cartao':
        changes.pop(client_id, None)
        return {'answer':'Solicitação de troca pendente descartada. O cartão atual permanece inalterado.', 'sources':['cards']}
    if cmd == 'confirmar troca de cartao':
        if pending_change is None:
            return {'answer':'Não há troca de cartão pendente para confirmar.', 'sources':['cards']}
        request = await confirm_change(agent, pending_change)
        return {'answer':f"Solicitação de troca registrada. Protocolo {request['id']} · status {request['status']}. O cartão atual permanece inalterado até a análise do pedido.",
                'sources':['protocols'], 'case':request}
    from chat_reissue import prepare as prepare_reissue, confirm as confirm_reissue
    reissues = info.setdefault('card_reissues', {})
    pending_reissue = reissues.get(client_id)
    if pending_reissue and pending_reissue['expires'] < time.monotonic():
        reissues.pop(client_id, None)
        pending_reissue = None
    if cmd == 'cancelar segunda via':
        reissues.pop(client_id, None)
        return {'answer':'Pedido de segunda via pendente descartado. Protocolos já registrados permanecem inalterados.', 'sources':['protocols']}
    if cmd == 'confirmar segunda via':
        if pending_reissue is None:
            return {'answer':'Não há pedido de segunda via pendente para confirmar.', 'sources':['protocols']}
        request = await confirm_reissue(agent, pending_reissue)
        return {'answer':f"Pedido de segunda via registrado. Protocolo {request['id']} · status {request['status']}. A emissão do cartão ainda depende de análise.", 'sources':['protocols'], 'case':request}
    if cmd == 'cancelar contestacao':
        drafts.pop(client_id, None)
        return {'answer': 'Análise pendente descartada. Protocolos já registrados permanecem inalterados.', 'sources': ['transactions']}
    if cmd == 'confirmar contestacao':
        if entry is None:
            return {'answer': 'Não há análise pendente para confirmar. Informe a compra e o motivo para analisar o atendimento.', 'sources': ['transactions']}
        prepared = entry['data']
        # The caller holds the client/session lock. Retain the same operation on retries.
        if prepared['case'] is None:
            await agent.confirm(prepared)
        case = prepared['case']
        return {'answer': f"Contestação registrada. Protocolo {case['id']} · {case['status']}. A solicitação será analisada; não representa aprovação de reembolso.",
                'sources': ['protocols'], 'case': case}
    dispute = None
    if entry:
        p = entry['data']
        dispute = {'state': p['state'], 'transaction': p['context']['transaction'],
                   'reason': p['context']['reason'], 'eligibility': p['context']['eligibility']}
    change_context = None
    if pending_change:
        change_context = {'current_card_id':pending_change['current']['id'],
                          'target_card_id':pending_change['target']['id'],
                          'status':'registered' if pending_change['request'] else 'awaiting_confirmation'}
    reissue_context = None
    if pending_reissue:
        reissue_context = {'current_card_id':pending_reissue['current']['id'],
                           'reason':pending_reissue['proposal']['reason'],
                           'status':'registered' if pending_reissue['request'] else 'awaiting_confirmation'}
    reply = await agent.chat_reply(client_id, question, history, dispute=dispute,
                                   card_change=change_context, card_reissue=reissue_context)
    if reply.get('dispute_action') == 'card_reissue':
        reissues.pop(client_id, None)
        try:
            prepared = await prepare_reissue(agent, client_id, reply.get('reissue_reason', ''), sid)
        except ValueError as exc:
            return {'answer':str(exc), 'sources':['protocols']}
        reissues[client_id] = prepared
        return {'answer':f"Pedido de segunda via para revisão: cartão atual {prepared['current']['name']}. Motivo: {prepared['proposal']['reason'].rstrip('.!?')}. Revise e digite “confirmar segunda via” para registrar, ou “cancelar segunda via” para descartar. O registro não significa que o cartão já foi emitido.", 'sources':['cards']}
    if reply.get('dispute_action') == 'card_change':
        target_id = reply.get('target_card_id', '')
        changes.pop(client_id, None)
        try:
            prepared = await prepare_change(agent, client_id, target_id, sid)
        except ValueError as exc:
            return {'answer':str(exc), 'sources':['cards', 'protocols']}
        changes[client_id] = prepared
        current, target = prepared['current'], prepared['target']
        fee = f"{target['annual_fee_cents']/100:,.2f}".replace(',', '_').replace('.', ',').replace('_', '.')
        return {'answer':f"Solicitação de troca para revisão: {current['name']} → {target['name']}. Anuidade do cartão de destino: R$ {fee}. Esta etapa não altera o cartão do cliente. Revise os dados e digite “confirmar troca de cartão” para abrir o pedido, ou “cancelar troca de cartão” para descartar. A abertura não garante aprovação da troca.", 'sources':['cards']}
    if reply.get('dispute_action') == 'prepare':
        # Validate again at the boundary; the model can request analysis, never a write.
        transaction_id = reply.get('transaction_id', '')
        reason = reply.get('dispute_reason', '').strip()
        if not re.fullmatch(r'tx-\d{4}', transaction_id) or not 3 <= len(reason) <= 280:
            raise ValueError('Informe uma compra válida e um motivo entre 3 e 280 caracteres.')
        drafts.pop(client_id, None)  # Old analysis cannot authorize a modified request.
        prepared = await agent.prepare(client_id, transaction_id, reason, sid)
        if prepared['state'] == 'WAIT_CONFIRMATION':
            drafts[client_id] = {'data': prepared, 'expires': time.monotonic() + 900}
        return {'answer': analysis_text(prepared), 'sources': ['transactions']}
    return {'answer': reply['answer'], 'sources': reply['sources']}
