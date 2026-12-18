const $ = id => document.getElementById(id);
let csrf = '', current = null, transactionRequest = 0, caseRequest = 0, clients = [], allCases = [];
const searchText = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function setBusy(value) { for (const id of ['prepare','client','transaction','reason','reviewed']) $(id).disabled = value; }
const statusLabel = value => ({settled:'Liquidada',pending:'Pendente',refunded:'Estornada',open:'Aberta',under_review:'Em análise'}[value] || value);
const money = cents => (cents / 100).toLocaleString('pt-BR', {style:'currency', currency:'BRL'});
async function api(path, body) {
  const response = await fetch(path, body ? {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)} : {});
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
  const clientId = $('protocol-client').value, status = $('protocol-status').value;
  const query = searchText($('protocol-search').value.trim());
  const visible = allCases.filter(item =>
    (!clientId || item.client_id === clientId) &&
    (status === 'all' || (status === 'active' ? ['open', 'under_review'].includes(item.status) : item.status === status)) &&
    searchText(`${item.id} ${item.transaction_id} ${item.reason} ${clients.find(client => client.id === item.client_id)?.name || item.client_id}`).includes(query)
  );
  $('protocol-rows').replaceChildren();
  for (const item of visible) {
    const row = document.createElement('tr');
    const values = [item.id, clients.find(client => client.id === item.client_id)?.name || item.client_id,
      item.transaction_id, item.reason, statusLabel(item.status), new Date(item.created_at).toLocaleString('pt-BR')];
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
    cell.colSpan = 6; cell.className = 'protocol-empty';
    cell.textContent = 'Nenhum protocolo encontrado para os filtros selecionados.';
    row.append(cell); $('protocol-rows').append(row);
  }
  $('protocol-count').textContent = `${visible.length} de ${allCases.length} protocolos`;
}
async function loadCases() {
  const requestId = ++caseRequest;
  $('protocol-error').hidden = true;
  $('protocol-count').textContent = 'Carregando protocolos…';
  $('refresh-protocols').disabled = true;
  try {
    const results = await Promise.all(clients.map(client => api('/api/cases/' + encodeURIComponent(client.id))));
    if (requestId !== caseRequest) return;
    allCases = results.flatMap(result => result.cases).sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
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
function selectTab(name) {
  const attendance = name === 'attendance';
  $('attendance-intro').hidden = !attendance;
  $('protocols-intro').hidden = attendance;
  $('attendance-view').hidden = !attendance;
  $('protocols-view').hidden = attendance;
  $('tab-attendance').setAttribute('aria-selected', String(attendance));
  $('tab-protocols').setAttribute('aria-selected', String(!attendance));
  if (!attendance) loadCases();
}
function show(data) {
  current = data; $('empty').hidden = true; $('result').hidden = false;
  const ctx = data.context, eligible = ctx.eligibility.eligible;
  $('status').textContent = data.state === 'DONE' ? 'SOLICITAÇÃO REGISTRADA' : eligible ? 'ELEGÍVEL PELAS REGRAS SIMULADAS' : 'ABERTURA BLOQUEADA';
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
$('tab-protocols').addEventListener('click', () => selectTab('protocols'));
$('refresh-protocols').addEventListener('click', loadCases);
for (const id of ['protocol-client', 'protocol-status', 'protocol-search']) {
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
clients=boot.clients;
for(const client of clients){for(const id of ['client','protocol-client']){const option=document.createElement('option');option.value=client.id;option.textContent=client.name;$(id).append(option);}}await loadTransactions();}catch(error){feedback(error.message);}})();
