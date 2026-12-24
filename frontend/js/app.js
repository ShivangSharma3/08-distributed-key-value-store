const el = id => document.getElementById(id);
const node = (tag, text) => {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
};
let busy = false;
let revision = 0;

async function api(path, method='GET', body) {
  const res = await fetch('/api/'+path, {method,cache:'no-store',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data = await res.json();
  if (!res.ok) throw Error(res.status+' · '+(typeof data.detail==='string'?data.detail:'Check key, quorum and JSON size.'));
  return data;
}

function key() {
  const value = el('key').value.trim();
  if (!/^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}$/.test(value)) throw Error('Use a key such as user:101.');
  return encodeURIComponent(value);
}

function overlap() {
  el('overlap').textContent = Number(el('r').value)+Number(el('w').value)>3 ?
    'R + W > 3 · Successful read and write sets overlap.' :
    'R + W ≤ 3 · Disjoint read and write sets are possible.';
}
async function inspect() {
  const id = ++revision;
  const current = key();
  const data = await api('placement/'+current);
  if (revision!==id) return;
  el('caption').textContent = data.key+' · Clockwise owner order';
  el('replicas').replaceChildren();
  data.owners.forEach((name,i)=>{
    const record = data.replicas[name];
    const stale = record?.version !== data.record?.version;
    const row = node('div','');
    row.className = 'replica'+(stale || record===undefined?' off':'');
    const label = record===undefined?'Unavailable':record===null?'Missing':
      'v'+record.version+(record.deleted?' · Deleted':'')+(stale?' · Stale':'');
    row.append(node('b',name),node('small',i===0?'Primary':'Replica '+i),node('span',label));
    el('replicas').append(row);
  });
  return data;
}

async function refresh() {
  const data = await api('cluster');
  const active = data.nodes.filter(n=>n.active);
  el('health').textContent = active.filter(n=>n.online).length+' / '+active.length+' active nodes online';
  el('expand').disabled = active.length===4 || data.nodes.some(n=>!n.online);
  el('expand').textContent = active.length===4?'Delta joined':'Add Delta to ring';
  el('keys').replaceChildren(...data.keys.map(k=>new Option(k,k)));
  for(const n of data.nodes) {
    let card=el(n.name);
    if (!card) {
      card=node('div','');
      card.id=n.name;
      card.append(node('b',n.name),node('small',''),node('button',''));
      el('nodes').append(card);
    }
    card.className='node'+(n.online?'':' off');
    card.querySelector('small').textContent=(n.paused?'Paused':!n.online?'Offline':n.active?'Active':'Standby')
      +(n.online?' · '+n.records+' records':'');
    const button=card.querySelector('button');
    button.textContent=n.paused?'Resume':'Pause';
    button.setAttribute('aria-label',button.textContent+' '+n.name);
    button.onclick=()=>run(()=>api('nodes/'+n.name+'?paused='+!n.paused,'PUT'));
  }
}
async function run(task) {
  if (busy) return;
  busy=true;
  el('code').textContent='Working…';
  try {
    const data=await task();
    el('response').textContent=JSON.stringify(data,null,2);
    el('code').textContent='200 OK';
  } catch (error) {
    el('code').textContent='Request failed';
    el('response').textContent=error.message;
  } finally {
    busy=false;
    await refresh().catch(()=>el('health').textContent='Disconnected');
    await inspect().catch(()=>el('replicas').replaceChildren());
  }
}
el('r').onchange=el('w').onchange=overlap;
el('key').oninput=()=>{revision++;el('replicas').replaceChildren();el('caption').textContent='Inspect a key to see the three owners.';};
el('write').onclick=()=>run(()=>api('keys/'+key()+'?w='+el('w').value,'PUT',{value:JSON.parse(el('value').value)}));
el('delete').onclick=()=>{
  if(confirm('Write a deletion marker for this key?'))run(()=>api('keys/'+key()+'?w='+el('w').value,'DELETE'));
};
el('read').onclick=()=>run(async()=>{
  const data=await api('keys/'+key()+'?r='+el('r').value);
  el('value').value=JSON.stringify(data.record.value,null,2);
  return {key:data.key,...data.record,repaired:data.repaired};
});
el('inspect').onclick=()=>run(()=>api('placement/'+key()));
el('expand').onclick=()=>{
  if(confirm('Permanently expand this local cluster to four nodes and rebalance the stored keys?')) run(async()=>{
    const result=await api('expand','POST');
    el('migration').textContent=result.primaries_moved+' of '+result.keys+' primaries moved · '+result.replica_sets_changed+' replica sets changed';
    return result;
  });
};
overlap();
async function poll() {
  try {await refresh();} catch {el('health').textContent='Disconnected';}
  setTimeout(poll,3000);
}
poll();
inspect().catch(()=>{});
