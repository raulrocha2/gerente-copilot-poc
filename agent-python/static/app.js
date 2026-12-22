const $ = id => document.getElementById(id);
let csrf = '', current = null, transactionRequest = 0, caseRequest = 0, clients = [], allProtocols = [];
let cardClients = [], historyOffset = 0, historyRequest = 0, recommendationRequest = 0, chatRequest = 0;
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
const categoryLabel = value => ({online:'Compras online',flight:'Passagens',hotel:'Hospedagem',everyday:'Dia a dia'}[value] || value);
async function loadCardClients() {
  const data = await api('/api/card-clients');
  const order = ['cli-101', 'cli-102', 'cli-103', 'cli-001', 'cli-002'];
  cardClients = [...data.clients].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  clients = cardClients;
  $('card-client').replaceChildren();
  $('client').replaceChildren();
  $('chat-client').replaceChildren();
  $('protocol-client').replaceChildren();
  const all = document.createElement('option'); all.value = ''; all.textContent = 'Todos os clientes'; $('protocol-client').append(all);
  for (const client of cardClients) {
    for (const id of ['card-client','client','chat-client','protocol-client']) {
      const option = document.createElement('option'); option.value = client.id; option.textContent = client.name;
      $(id).append(option);
    }
  }
  if (cardClients.length) {
    await loadHistory();
  }
}
async function loadHistory() {
  if (!$('card-client').value) return;
  const requestId = ++historyRequest;
  const params = new URLSearchParams({limit:'20', offset:String(historyOffset), category:$('history-category').value, month:$('history-month').value});
  $('history-count').textContent = 'Carregando compras…';
  try {
    const data = await api(`/api/card-history/${encodeURIComponent($('card-client').value)}?${params}`);
    if (requestId !== historyRequest) return;
    $('history-rows').replaceChildren();
    for (const item of data.events) {
      const row = document.createElement('tr');
      [item.date, item.merchant, categoryLabel(item.category), item.country, money(item.amount_cents), statusLabel(item.status)].forEach(value => {
        const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
      });
      $('history-rows').append(row);
    }
    if (!data.events.length) {
      const row = document.createElement('tr'), cell = document.createElement('td');
      cell.colSpan = 6; cell.className = 'protocol-empty'; cell.textContent = 'Nenhuma compra encontrada para os filtros selecionados.';
      row.append(cell); $('history-rows').append(row);
    }
    $('history-count').textContent = `${data.total} compras · exibindo ${data.events.length ? historyOffset + 1 : 0}–${historyOffset + data.events.length}`;
    $('history-prev').disabled = historyOffset === 0;
    $('history-next').disabled = historyOffset + data.events.length >= data.total;
  } catch (error) {
    if (requestId === historyRequest) $('history-count').textContent = error.message;
  }
}
function renderRecommendation(data) {
  const {ranking, briefing} = data, profile = ranking.profile;
  $('recommendation-empty').hidden = true; $('recommendation-result').hidden = false;
  $('card-period').textContent = `Compras de ${profile.period_start} a ${profile.period_end} · ${profile.settled_count} compras liquidadas`;
  $('card-metrics').replaceChildren();
  for (const [label, value] of [['Gasto no período', profile.total_spend_cents], ['Compras internacionais', profile.international_spend_cents], ['Viagens', profile.travel_spend_cents]]) {
    const box = document.createElement('div'), span = document.createElement('span'), strong = document.createElement('strong');
    box.className = 'card-metric'; span.textContent = label; strong.textContent = money(value); box.append(span, strong); $('card-metrics').append(box);
  }
  $('card-months').replaceChildren();
  const max = Math.max(1, ...profile.monthly.map(item => item.amount_cents));
  for (const item of profile.monthly) {
    const col = document.createElement('div'), track = document.createElement('div'), fill = document.createElement('span'), label = document.createElement('b');
    col.className = 'month-column'; track.className = 'bar-track'; fill.className = 'bar-fill';
    fill.style.height = `${Math.round(item.amount_cents / max * 100)}%`;
    track.title = `${item.key}: ${money(item.amount_cents)}`; label.textContent = item.key.slice(5);
    track.append(fill); col.append(track, label); $('card-months').append(col);
  }
  $('card-categories').replaceChildren();
  for (const item of profile.categories) {
    const pill = document.createElement('div'); pill.className = 'category-pill';
    pill.textContent = `${categoryLabel(item.key)} · ${money(item.amount_cents)}`;
    $('card-categories').append(pill);
  }
  $('history-month').replaceChildren();
  const all = document.createElement('option'); all.value = ''; all.textContent = 'Todos os meses'; $('history-month').append(all);
  for (const item of [...profile.monthly].reverse()) {
    const option = document.createElement('option'); option.value = item.key; option.textContent = item.key; $('history-month').append(option);
  }
  const recommended = ranking.cards.find(item => item.product.id === briefing.content.recommended_id);
  const currentCard = ranking.cards.find(item => item.product.id === ranking.current_card_id);
  $('current-card-name').textContent = currentCard?.product.name || 'Não informado';
  const changing = Boolean(recommended && recommended.product.id !== ranking.current_card_id);
  $('card-change-label').textContent = changing ? 'Ganho anual estimado com a troca' : 'Indicação';
  $('card-gain').textContent = changing ? money(ranking.estimated_gain_cents) : recommended ? 'Manter cartão atual' : 'Sem indicação';
  $('card-name').textContent = recommended ? recommended.product.name : 'Sem recomendação';
  $('card-explanation').textContent = briefing.content.explanation;
  $('card-caveat').textContent = briefing.content.caveat;
  $('card-source').textContent = `Texto: ${briefing.source}`;
  $('card-warning').hidden = !briefing.warning; $('card-warning').textContent = briefing.warning;
  $('card-rows').replaceChildren();
  for (const score of ranking.cards) {
    const row = document.createElement('tr');
    if (score.product.id === briefing.content.recommended_id) row.className = 'card-recommended';
    const returnText = score.points ? `${score.points.toLocaleString('pt-BR')} pontos` : money(score.cashback_cents);
    [score.product.name, score.product.benefit, returnText, money(score.product.annual_fee_cents), money(score.net_benefit_cents)].forEach((value, index) => {
      const cell = document.createElement(index === 0 ? 'th' : 'td'); if (index === 0) cell.scope = 'row'; cell.textContent = value; row.append(cell);
    });
    $('card-rows').append(row);
  }
}
function selectTab(name) {
  const attendance = name === 'attendance';
  const recommendation = name === 'recommendation';
  const chat = name === 'chat';
  $('recommendation-intro').hidden = !recommendation;
  $('recommendation-view').hidden = !recommendation;
  $('attendance-intro').hidden = !attendance;
  $('chat-intro').hidden = !chat;
  $('chat-view').hidden = !chat;
  $('protocols-intro').hidden = name !== 'protocols';
  $('observability-intro').hidden = name !== 'observability';
  $('attendance-view').hidden = !attendance;
  $('protocols-view').hidden = name !== 'protocols';
  $('observability-view').hidden = name !== 'observability';
  $('tab-recommendation').setAttribute('aria-selected', String(recommendation));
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
    note.textContent = 'Pergunte sobre o cartão atual, os gastos ou um protocolo deste cliente.';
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
$('tab-recommendation').addEventListener('click', () => selectTab('recommendation'));
$('tab-attendance').addEventListener('click', () => selectTab('attendance'));
$('tab-chat').addEventListener('click', () => { if ($('card-client').value) $('chat-client').value = $('card-client').value; selectTab('chat'); });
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
$('card-client').addEventListener('change', () => {
  ++recommendationRequest; $('analyze-cards').disabled = false;
  $('recommendation-result').hidden = true; $('recommendation-empty').hidden = false;
  $('history-month').value = ''; $('history-category').value = ''; historyOffset = 0;
  loadHistory();
});
for (const id of ['history-month', 'history-category']) $(id).addEventListener('change', () => {historyOffset = 0; loadHistory();});
$('history-prev').addEventListener('click', () => {historyOffset = Math.max(0, historyOffset - 20); loadHistory();});
$('history-next').addEventListener('click', () => {historyOffset += 20; loadHistory();});
$('recommendation-form').addEventListener('submit', async event => {
  event.preventDefault();
  const requestId = ++recommendationRequest;
  $('analyze-cards').disabled = true; $('recommendation-feedback').textContent = 'Analisando histórico e preparando sugestão…';
  try {
    const data = await api('/api/card-recommendations', {client_id:$('card-client').value});
    if (requestId !== recommendationRequest) return;
    renderRecommendation(data); historyOffset = 0; loadHistory(); $('recommendation-feedback').textContent = 'Comparação pronta para revisão.';
  } catch (error) {
    if (requestId === recommendationRequest) $('recommendation-feedback').textContent = error.message;
  } finally {
    if (requestId === recommendationRequest) $('analyze-cards').disabled = false;
  }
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
await loadTransactions();}catch(error){feedback(error.message);$('recommendation-feedback').textContent=error.message;}})();
