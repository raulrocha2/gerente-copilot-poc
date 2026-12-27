const $ = id => document.getElementById(id);
let csrf = '', current = null, transactionRequest = 0, caseRequest = 0, clients = [], allProtocols = [];
let chatRequest = 0;
let chatMessages = [], chatPending = null, chatError = null;
const searchText = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function setBusy(value) { for (const id of ['prepare','client','transaction','reason','reviewed']) $(id).disabled = value; }
const statusLabel = value => ({settled:'Liquidada',pending:'Pendente',refunded:'Estornada',open:'Aberta',under_review:'Em análise'}[value] || value);
const money = cents => (cents / 100).toLocaleString('pt-BR', {style:'currency', currency:'BRL'});
async function api(path, body, method) {
  const response = await fetch(path, method || body ? {method:method || 'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},...(body ? {body:JSON.stringify(body)} : {})} : {});
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Verifique os dados informados.');
  return data;
}
function feedback(message) { $('feedback').textContent = message; }
function invalidate() { current = null; $('result').hidden = true; $('empty').hidden = false; $('reviewed').checked = false; $('confirm').disabled = true; }
async function loadTransactions() {
  invalidate(); $('transaction').replaceChildren();
  const requestId = ++transactionRequest;
  $('prepare').disabled = true;
  let data;
  try { data = await api('/api/transactions/' + encodeURIComponent($('client').value)); }
  finally { if (requestId === transactionRequest) $('prepare').disabled = false; }
  if (requestId !== transactionRequest) return;
  for (const tx of data.transactions) {
    const option = document.createElement('option'); option.value = tx.id;
    option.textContent = `${tx.id} · ${tx.merchant} · ${money(tx.amount_cents)}`;
    $('transaction').append(option);
  }
  if (data.transactions.some(t => t.id === 'tx-1002')) $('transaction').value = 'tx-1002';
}
function renderCases() {
  const clientId = $('protocol-client').value, type = $('protocol-type').value, status = $('protocol-status').value;
  const query = searchText($('protocol-search').value.trim());
  const typeLabels = {purchase_dispute:'Contestação', card_reissue:'Segunda via', card_change:'Troca de cartão'};
  const cardLabels = {essencial:'Essencial', 'cotidiano-cashback':'Cotidiano Cashback', 'global-cashback':'Global Cashback', 'viajante-milhas':'Viajante Milhas'};
  const reference = item => item.transaction_id || (item.requested_card_id ?
    `${cardLabels[item.current_card_id] || item.current_card_id} → ${cardLabels[item.requested_card_id] || item.requested_card_id}` :
    cardLabels[item.current_card_id] || item.current_card_id || '—');
  const visible = allProtocols.filter(item =>
    (!clientId || item.client_id === clientId) &&
    (type === 'all' || item.type === type) &&
    (status === 'all' || (status === 'active' ? ['open', 'under_review'].includes(item.status) : item.status === status)) &&
    searchText(`${item.id} ${typeLabels[item.type]} ${reference(item)} ${item.description} ${clients.find(client => client.id === item.client_id)?.name || item.client_id}`).includes(query)
  );
  $('protocol-rows').replaceChildren();
  for (const item of visible) {
    const row = document.createElement('tr');
    const values = [item.id, clients.find(client => client.id === item.client_id)?.name || item.client_id,
      typeLabels[item.type] || item.type, reference(item), item.description, statusLabel(item.status), new Date(item.created_at).toLocaleString('pt-BR')];
    values.forEach((value, index) => {
      const cell = document.createElement(index === 0 ? 'th' : 'td');
      if (index === 0) cell.scope = 'row';
      cell.textContent = value;
      row.append(cell);
    });
    $('protocol-rows').append(row);
  }
  if (!visible.length) {
    const row = document.createElement('tr'), cell = document.createElement('td');
    cell.colSpan = 7; cell.className = 'protocol-empty';
    cell.textContent = 'Nenhum protocolo encontrado para os filtros selecionados.';
    row.append(cell); $('protocol-rows').append(row);
  }
  $('protocol-count').textContent = `${visible.length} de ${allProtocols.length} protocolos`;
}
async function loadCases() {
  const requestId = ++caseRequest;
  $('protocol-error').hidden = true;
  $('protocol-count').textContent = 'Carregando protocolos…';
  $('refresh-protocols').disabled = true;
  try {
    const results = await Promise.all(clients.map(async client => {
      const protocols = [];
      for (let offset = 0; offset <= 10000; offset += 100) {
        const page = await api('/api/protocols/' + encodeURIComponent(client.id) + '?limit=100&offset=' + offset);
        protocols.push(...page.protocols);
        if (page.protocols.length < 100) break;
      }
      return {protocols};
    }));
    if (requestId !== caseRequest) return;
    allProtocols = results.flatMap(result => result.protocols).sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
    renderCases();
  } catch (error) {
    if (requestId !== caseRequest) return;
    $('protocol-error').textContent = error.message;
    $('protocol-error').hidden = false;
    $('protocol-count').textContent = 'Não foi possível carregar protocolos';
  } finally {
    if (requestId === caseRequest) $('refresh-protocols').disabled = false;
  }
}
async function loadCardClients() {
  const data = await api('/api/card-clients');
  const order = ['cli-101', 'cli-102', 'cli-103', 'cli-001', 'cli-002'];
  clients = [...data.clients].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  $('client').replaceChildren();
  $('chat-client').replaceChildren();
  $('protocol-client').replaceChildren();
  const all = document.createElement('option'); all.value = ''; all.textContent = 'Todos os clientes'; $('protocol-client').append(all);
  for (const client of clients) {
    for (const id of ['client','chat-client','protocol-client']) {
      const option = document.createElement('option'); option.value = client.id; option.textContent = client.name;
      $(id).append(option);
    }
  }
}
function selectTab(name) {
  const attendance = name === 'attendance';
  const chat = name === 'chat';
  $('attendance-intro').hidden = !attendance;
  $('chat-intro').hidden = !chat;
  $('chat-view').hidden = !chat;
  $('protocols-intro').hidden = name !== 'protocols';
  $('observability-intro').hidden = name !== 'observability';
  $('attendance-view').hidden = !attendance;
  $('protocols-view').hidden = name !== 'protocols';
  $('observability-view').hidden = name !== 'observability';
  $('tab-attendance').setAttribute('aria-selected', String(attendance));
  $('tab-chat').setAttribute('aria-selected', String(chat));
  $('tab-protocols').setAttribute('aria-selected', String(name === 'protocols'));
  $('tab-observability').setAttribute('aria-selected', String(name === 'observability'));
  if (name === 'protocols') loadCases();
  if (chat) loadChat();
  if (name === 'observability') loadObservability();
}

const observabilityFlow = {chat:'Chat',recommendation:'Recomendação',dispute_prepare:'Preparar contestação',dispute_confirm:'Confirmar contestação'};
const observabilityStatus = {running:'Em andamento',success:'Sucesso',error:'Erro',fallback:'Texto determinístico'};
let observabilityOffset = 0;
function tokenLabel(item) {
  return item.input_tokens == null && item.output_tokens == null ? 'Indisponível' : `${item.input_tokens ?? '?'} entrada / ${item.output_tokens ?? '?'} saída`;
}
function metric(label, value) {
  const box = document.createElement('div'); box.className = 'observability-metric';
  const name = document.createElement('span'); name.textContent = label;
  const number = document.createElement('strong'); number.textContent = value;
  box.append(name, number); return box;
}
async function loadObservability() {
  try {
    const params = new URLSearchParams({limit:'20',offset:String(observabilityOffset)});
    if ($('observability-flow').value) params.set('flow', $('observability-flow').value);
    if ($('observability-status').value) params.set('status', $('observability-status').value);
    const [summary, list] = await Promise.all([api('/api/observability/summary'), api('/api/observability/executions?' + params)]);
    const flows = Object.values(summary.flows);
    $('observability-summary').replaceChildren(metric('Execuções', String(summary.total)),
      metric('Erros', String(flows.reduce((sum, flow) => sum + flow.errors, 0))),
      metric('Fallbacks', String(flows.reduce((sum, flow) => sum + flow.fallbacks, 0))),
      metric('Tokens de entrada', String(flows.reduce((sum, flow) => sum + flow.input_tokens, 0))),
      metric('Tokens de saída', String(flows.reduce((sum, flow) => sum + flow.output_tokens, 0))));
    $('observability-count').textContent = `${list.total} execução(ões) · tempos médios: ${Object.entries(summary.flows).filter(([, value]) => value.average_ms != null).map(([key, value]) => `${observabilityFlow[key]} ${value.average_ms} ms`).join(' · ') || 'sem dados'}`;
    $('observability-rows').replaceChildren();
    for (const item of list.items) {
      const row = document.createElement('tr');
      for (const value of [new Date(item.started_at).toLocaleString('pt-BR'), observabilityFlow[item.flow], observabilityStatus[item.status], item.duration_ms == null ? 'Em andamento' : `${item.duration_ms} ms`, tokenLabel(item)]) {
        const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
      }
      const cell = document.createElement('td'); const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary'; button.textContent = 'Abrir';
      button.addEventListener('click', () => showObservabilityDetail(item.id)); cell.append(button); row.append(cell); $('observability-rows').append(row);
    }
    if (!list.items.length) { const row = document.createElement('tr'); const cell = document.createElement('td'); cell.colSpan = 6; cell.className = 'protocol-empty'; cell.textContent = 'Nenhuma execução encontrada.'; row.append(cell); $('observability-rows').append(row); }
    $('observability-prev').disabled = observabilityOffset === 0;
    $('observability-next').disabled = observabilityOffset + list.items.length >= list.total;
  } catch (error) { $('observability-count').textContent = error.message; }
}
async function showObservabilityDetail(id) {
  try {
    const item = await api('/api/observability/executions/' + encodeURIComponent(id));
    const panel = $('observability-detail'); panel.hidden = false; panel.replaceChildren();
    const title = document.createElement('h3'); title.textContent = `${observabilityFlow[item.flow]} · ${observabilityStatus[item.status]} · ${item.duration_ms ?? '…'} ms`;
    const identifier = document.createElement('p'); identifier.className = 'hint'; identifier.textContent = `ID da execução: ${item.id}${item.operation_id ? " · Operação: " + item.operation_id : ""} · Tokens: ${tokenLabel(item)}`;
    panel.append(title, identifier);
    for (const step of item.steps) {
      const entry = document.createElement('div'); entry.className = 'observability-step';
      const heading = document.createElement('strong'); heading.textContent = `${{mcp:'MCP',openai:'OpenAI',approval:'Aprovação'}[step.kind] || step.kind} · ${step.name}`;
      const detail = document.createElement('span'); detail.textContent = `${step.offset_ms}–${(step.offset_ms + step.duration_ms).toFixed(2)} ms · ${observabilityStatus[step.status] || step.status} · ${step.duration_ms} ms${step.model ? ' · ' + step.model : ''}${step.error_code ? ' · ' + step.error_code : ''}${step.kind === 'openai' ? ' · tokens: ' + tokenLabel(step) : ''}`;
      entry.append(heading, detail); panel.append(entry);
    }
  } catch (error) { $('observability-detail').textContent = error.message; $('observability-detail').hidden = false; }
}
$('tab-observability').addEventListener('click', () => selectTab('observability'));
$('observability-refresh').addEventListener('click', loadObservability);
for (const id of ['observability-flow','observability-status']) $(id).addEventListener('change', () => { observabilityOffset = 0; loadObservability(); });
$('observability-prev').addEventListener('click', () => { observabilityOffset = Math.max(0, observabilityOffset - 20); loadObservability(); });
$('observability-next').addEventListener('click', () => { observabilityOffset += 20; loadObservability(); });

function appendChatEntry(kind, value) {
  const entry = document.createElement('div'); entry.className = 'chat-entry ' + kind;
  const label = document.createElement('strong'); label.textContent = kind === 'question' ? 'Gerente' : 'Assistente';
  const body = document.createElement('p'); body.textContent = value;
  entry.append(label, body); $('chat-messages').append(entry);
  return entry;
}

function renderChat() {
  $('chat-messages').replaceChildren();
  if (!chatMessages.length && !chatPending && !chatError) {
    const note = document.createElement('p'); note.className = 'hint';
    note.textContent = 'Pergunte sobre o cliente ou peça uma segunda via, troca de cartão ou contestação.';
    $('chat-messages').append(note);
  }
  for (const message of chatMessages) {
    appendChatEntry('question', message.question);
    appendChatEntry('answer', message.answer);
  }
  if (chatPending) {
    appendChatEntry('question', chatPending.question);
    const waiting = appendChatEntry('answer pending', 'Consultando os dados do cliente…');
    waiting.setAttribute('role', 'status');
  }
  if (chatError) {
    if (chatError.question) appendChatEntry('question', chatError.question);
    const error = appendChatEntry('answer error', chatError.message);
    error.setAttribute('role', 'alert');
    if (chatError.question) {
      const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'chat-retry';
      retry.textContent = 'Tentar novamente';
      retry.addEventListener('click', () => sendChatQuestion(chatError.question));
      error.append(retry);
    }
  }
  $('chat-messages').scrollTop = $('chat-messages').scrollHeight;
}

async function loadChat() {
  const clientId = $('chat-client').value;
  if (!clientId) return;
  if (chatPending?.clientId === clientId) { renderChat(); return; }
  const requestId = ++chatRequest;
  chatMessages = []; chatError = null; renderChat();
  try {
    const data = await api('/api/chat/' + encodeURIComponent(clientId));
    if (requestId === chatRequest) { chatMessages = data.messages; renderChat(); }
  } catch (error) {
    if (requestId === chatRequest) { chatError = {question:null, message:error.message}; renderChat(); }
  }
}
function show(data) {
  current = data; $('empty').hidden = true; $('result').hidden = false;
  const ctx = data.context, eligible = ctx.eligibility.eligible;
  $('status').textContent = data.state === 'DONE' ? 'SOLICITAÇÃO REGISTRADA' : eligible ? 'ELEGÍVEL PARA ANÁLISE' : 'ABERTURA BLOQUEADA';
  $('status').className = 'badge' + (eligible ? '' : ' blocked');
  $('source').textContent = 'Texto: ' + data.briefing.source;
  $('facts').replaceChildren();
  for (const [label, value] of Object.entries({'Cliente':ctx.client.name,'Compra':ctx.transaction.id,'Estabelecimento':ctx.transaction.merchant,'Data':ctx.transaction.date,'Valor':money(ctx.transaction.amount_cents),'Status':statusLabel(ctx.transaction.status),'Motivo':ctx.reason})) {
    const dt = document.createElement('dt'), dd = document.createElement('dd');dt.textContent=label;dd.textContent=value;$('facts').append(dt,dd);
  }
  $('summary').textContent = `Transações disponíveis: ${money(ctx.summary.settled_total_cents)} liquidados e ${money(ctx.summary.pending_total_cents)} pendentes. Não representa uma fatura.`;
  $('rules').replaceChildren();for (const rule of ctx.eligibility.reasons) {const li=document.createElement('li');li.textContent=rule;$('rules').append(li);}
  $('brief-summary').textContent = data.briefing.content.resumo;
  $('speech').textContent = data.briefing.content.fala_sugerida;
  $('warning').hidden = !data.briefing.warning;$('warning').textContent=data.briefing.warning;
  $('approval').hidden = data.state !== 'WAIT_CONFIRMATION';
  $('receipt').hidden = !data.case;
  if(data.case) { $('receipt').textContent=`Protocolo ${data.case.id} · Status: ${statusLabel(data.case.status)}. Solicitação recebida para análise. Não representa aprovação de reembolso.`; }
  $('operation').textContent = 'Atendimento: ' + data.operation_id;
  $('reviewed').checked=false;$('confirm').disabled=true;
}
$('client').addEventListener('change',()=>{loadTransactions().catch(e=>feedback(e.message));});
$('tab-attendance').addEventListener('click', () => selectTab('attendance'));
$('tab-chat').addEventListener('click', () => selectTab('chat'));
$('tab-protocols').addEventListener('click', () => selectTab('protocols'));
$('chat-client').addEventListener('change', loadChat);
async function sendChatQuestion(question) {
  const clientId = $('chat-client').value;
  if (!clientId || question.length < 2 || chatPending) return;
  ++chatRequest;
  chatPending = {clientId, question}; chatError = null;
  $('chat-question').value = '';
  $('chat-send').disabled = true; $('chat-client').disabled = true; $('chat-clear').disabled = true;
  renderChat();
  try {
    const data = await api('/api/chat/' + encodeURIComponent(clientId) + '/messages', {question});
    chatMessages = data.messages;
    if (data.message.case) loadCases().catch(() => {});
    chatPending = null;
    renderChat();
  } catch (error) {
    chatPending = null;
    chatError = {question, message:error.message};
    renderChat();
  } finally {
    $('chat-send').disabled = false; $('chat-client').disabled = false; $('chat-clear').disabled = false;
    $('chat-question').focus();
  }
}
$('chat-form').addEventListener('submit', event => {
  event.preventDefault();
  sendChatQuestion($('chat-question').value.trim());
});
$('chat-question').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault();
    $('chat-form').requestSubmit();
  }
});
$('chat-clear').addEventListener('click', async () => {
  const clientId = $('chat-client').value; if (!clientId) return;
  try { await api('/api/chat/' + encodeURIComponent(clientId), null, 'DELETE'); await loadChat(); }
  catch (error) { chatError = {question:null, message:error.message}; renderChat(); }
});
$('refresh-protocols').addEventListener('click', loadCases);
for (const id of ['protocol-client', 'protocol-type', 'protocol-status', 'protocol-search']) {
  $(id).addEventListener(id === 'protocol-search' ? 'input' : 'change', renderCases);
}
$('transaction').addEventListener('change',invalidate);
$('reason').addEventListener('input',invalidate);
$('prepare-form').addEventListener('submit',async event=>{
  event.preventDefault();invalidate();setBusy(true);feedback('Reunindo fatos e preparando o atendimento…');
  try { show(await api('/api/prepare',{client_id:$('client').value,transaction_id:$('transaction').value,reason:$('reason').value}));feedback('Contexto pronto. Revise os fatos e a sugestão de fala.'); }
  catch(error){feedback(error.message);}finally{setBusy(false);}
});
$('reviewed').addEventListener('change',()=>{$('confirm').disabled=!$('reviewed').checked;});
$('confirm').addEventListener('click',async()=>{
  if(!current || !$('reviewed').checked)return;
  $('confirm').disabled=true;setBusy(true);feedback('Registrando a solicitação…');
  try{show(await api('/api/confirm',{operation_id:current.operation_id}));feedback('Solicitação registrada. Guarde o protocolo.');}
  catch(error){feedback(error.message);$('confirm').disabled=false;}finally{setBusy(false);}
});
(async()=>{try{const boot=await api('/api/bootstrap');csrf=boot.csrf;$('mode').textContent=boot.llm_mode==='openai'?'OPENAI · ONLINE':'MODO OFFLINE';
await loadCardClients();
if ($('tab-protocols').getAttribute('aria-selected') === 'true') await loadCases();
if ($('tab-chat').getAttribute('aria-selected') === 'true') await loadChat();
await loadTransactions();}catch(error){feedback(error.message);}})();
