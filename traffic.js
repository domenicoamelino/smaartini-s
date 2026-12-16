'use strict';
const $=id=>document.getElementById(id),base='/meeting-ui/dashboard/api/';let csrf='',loading=false;
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
function notice(text,error=false){$('notice').textContent=text;$('notice').hidden=!text;$('notice').classList.toggle('error',error);}
async function api(path,body){const options={credentials:'same-origin',headers:{'X-Meeting-Origin':location.origin}};if(body){options.method='POST';options.headers['Content-Type']='application/json';options.headers['X-Meeting-CSRF']=csrf;options.body=JSON.stringify(body);}const r=await fetch(base+path,options);let data;try{data=await r.json();}catch(_){throw Error('Dashboard unavailable. Refresh before retrying.');}if(!r.ok)throw Error(data.error||'Request failed. Sign in to Open WebUI and refresh.');return data;}
function stamp(value){return value?new Date(value*1000).toLocaleString():'Not reported for this stage';}
function confirmCancel(job){return new Promise(resolve=>{const d=el('dialog',undefined,'knowledge-confirm'),heading=el('h2','Cancel waiting job?'),p=el('p','Prevent “'+job.title+'” ('+job.stage+') from starting? Its source and previous revisions will stay saved. A running job cannot be cancelled.'),actions=el('div',undefined,'knowledge-actions'),no=el('button','Keep waiting','secondary'),yes=el('button','Cancel waiting job','danger');heading.id='cancel-title';d.setAttribute('aria-labelledby',heading.id);const done=v=>{d.close();d.remove();resolve(v);};no.onclick=()=>done(false);yes.onclick=()=>done(true);d.oncancel=e=>{e.preventDefault();done(false);};actions.append(no,yes);d.append(heading,p,actions);document.body.append(d);d.showModal();no.focus();});}
async function stop(job) {
  const consequence = job.kind === 'audio'
    ? 'An unfinished transcription and its upload will be removed. A completed transcript will be kept.'
    : 'The unfinished recap will be removed. The transcript and any previous recap will be kept.';
  if (!confirm('Stop “' + job.title + '”? ' + consequence)) return;
  if (!confirm('Confirm stop and cleanup for “' + job.title + '”?')) return;
  try {
    const data = await api('traffic', {action:'stop-running', kind:job.kind, key:job.key,
                                      acknowledge:true, confirm_stop:true});
    notice(data.message);
  } catch (error) {
    notice(error.message, true);
  }
  await load();
}
async function cancel(job){if(!await confirmCancel(job))return;try{const data=await api('traffic',{action:'cancel-waiting',kind:job.kind,key:job.key,acknowledge:true});notice(data.message);await load();}catch(e){notice(e.message,true);await load();}}
function showMemoryAdmission(decisions) {
  const rows = $('memory-admission');
  rows.replaceChildren();
  for (const [app, name] of [['smartinis', 'SMARTINI’s'], ['open-webui', 'Open WebUI']]) {
    const decision = decisions?.[app];
    if (!decision) {
      rows.append(el('li', name + ' · No RAM decision recorded'));
      continue;
    }
    const available = decision.available_mib === null ? 'RAM reading unavailable' :
      (decision.available_mib / 1024).toFixed(1) + ' GiB available';
    const required = (decision.required_mib / 1024).toFixed(1) + ' GiB required';
    rows.append(el('li', name + ' · ' + (decision.admitted ? 'RAM check passed' : 'Deferred for RAM') +
      ' · ' + available + ' · ' + required + ' · ' + stamp(decision.time)));
  }
}
async function load(){if(loading)return;loading=true;try{const data=await api('traffic');showMemoryAdmission(data.memory_admission);$('rows').replaceChildren();for(const job of data.jobs){const row=el('tr'),title=el('td');title.append(el('strong',job.title),el('small',job.kind==='audio'?'Audio transcription':job.kind==='notes'?'Handwritten Notes':job.kind==='research'?'Research':'Audio recap'),el('small',job.id));row.append(title);const state=el('td');state.append(el('span',job.status==='queued'?'Waiting · position '+job.position:job.status==='running'?'Running':job.status==='stopping'?'Stopping':job.status==='needs_review'?(job.kind==='notes'?'Needs manual review':'Waiting for query approval'):'Cancelled','badge'),el('div',job.stage));if(job.percent!==null)state.append(el('div',job.percent.toFixed(1)+'%'));if(job.reason)state.append(el('small',job.reason));row.append(state,el('td',stamp(job.created)),el('td',stamp(job.activity)));const action=el('td');if(job.status==='queued'){const button=el('button','Cancel waiting job','danger');button.onclick=()=>cancel(job);action.append(button);}else if(job.status==='running'&&['audio','meeting-recap'].includes(job.kind)){const button=el('button','Stop','danger');button.onclick=()=>stop(job);action.append(button);}else if(job.status==='needs_review'&&job.kind==='notes'){const link=el('a','Review Notes');link.href='/meeting-ui/notes#'+encodeURIComponent(job.id);action.append(link);}else action.append(el('span',job.status==='running'?'Monitoring only':job.status==='needs_review'?'Review the queries in the research chat':job.status==='stopping'?'Cleaning up':'See job status','hint'));row.append(action);$('rows').append(row);}$('empty').hidden=!!data.jobs.length;const m=data.resources;$('resources').textContent=(m.available_mb===null?'Available memory unavailable':(m.available_mb/1024).toFixed(1)+' GiB available / '+(m.total_mb/1024).toFixed(1)+' GiB RAM')+' · Processing slot: '+(data.slot_busy===null?'unknown':data.slot_busy?'busy':'available');$('updated').textContent='Last refreshed '+new Date(data.server_time*1000).toLocaleTimeString()+'. Updates every 5 seconds. Activity timestamps indicate reported progress; some stages do not report intermediate progress.';}catch(e){notice(e.message,true);}finally{loading=false;}}
$('refresh').onclick=load;(async()=>{try{const session=await api('session');csrf=session.csrf;$('account').textContent=session.user.name||'Your workspace';
await load();
setInterval(()=>{if(!document.hidden)load();},5000);
if(session.system_control){
  try{
    const {mountSystemControl}=await import('./system-control.js');
    await mountSystemControl({api});
  }catch(_){notice('System Control is unavailable. Try refreshing the page.',true);}
}}catch(e){notice(e.message,true);}})();
