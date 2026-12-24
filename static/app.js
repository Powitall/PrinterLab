'use strict';
const $ = id => document.getElementById(id);
const set = (id, value) => { $(id).textContent = value == null ? '—' : String(value); };
const finite = v => typeof v === 'number' && Number.isFinite(v);
const fmt = (v, places=1) => finite(v) ? v.toFixed(places) : '—';
const pct = v => finite(v) ? Math.round(v*100) : '—';
const get = (obj, key) => (obj && typeof obj === 'object') ? obj[key] : undefined;
const statusOf = (data, key) => get(get(data,'status'), key) || {};
const bytes = n => !finite(n) ? '—' : n >= 1048576 ? (n/1048576).toFixed(2)+' MiB' : n >= 1024 ? (n/1024).toFixed(0)+' KiB' : Math.round(n)+' B';
const absolute = value => String(value || '').split(/[\\/]/).pop();
let historySamples = [];
let lastData = null;
let lastSuccess = 0;
let historyError = '';
let statusBusy = false, historyBusy = false;

function prettyDuration(seconds) {
  if (!finite(seconds) || seconds<0) return '—';
  const h=Math.floor(seconds/3600), m=Math.floor(seconds%3600/60), s=Math.floor(seconds%60);
  return h ? h+'h '+String(m).padStart(2,'0')+'m' : m ? m+'m '+String(s).padStart(2,'0')+'s' : s+'s';
}
function timeLabel(value) {
  const d=new Date(value);
  return Number.isNaN(d.getTime()) || !value ? 'Waiting for data' : d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',second:'2-digit'});
}
function validStatus(data) {
  return data && typeof data==='object' && typeof data.connected==='boolean' && data.status && typeof data.status==='object';
}
function renderNotice(message) {
  $('notice').hidden=!message;
  $('notice').textContent=message || '';
}
function setFlag(id,value,yes,no){
  set(id,typeof value==='boolean'?(value?yes:no):'—');
  $(id).classList.toggle('good',value===true);
}
function render(data, requestFailure='') {
  lastData=data;
  const mode=data && data.mode;
  set('mode',mode==='demo'?'Demo mode':mode==='live'?'Live mode':'Unknown mode');
  $('mode').classList.toggle('demo',mode==='demo');
  const stale=!!requestFailure || !!(data && data.stale);
  const online=!!(data && data.connected) && !stale;
  const statusText=online ? (mode==='demo'?'Simulated':'Connected') : stale?'Stale':'Disconnected';
  $('connection').className='connection '+(online?'online':'offline');
  $('connection').querySelector('span').textContent=statusText;
  const message=requestFailure || (data && data.error);
  const notices=[];
  if(mode==='demo') notices.push('Demo mode — simulated telemetry, no printer connection.');
  if(stale) notices.push('Stale data — the displayed readings are the last available sample, not the current machine state.');
  else if(!online) notices.push('No active telemetry connection.');
  if(message) notices.push(String(message));
  renderNotice(notices.join(' '));
  set('sample-time',timeLabel(data && data.sampled_at));
  const ex=statusOf(data,'extruder'), bed=statusOf(data,'heater_bed'), gc=statusOf(data,'gcode_move'), th=statusOf(data,'toolhead'), sd=statusOf(data,'virtual_sdcard'), ps=statusOf(data,'print_stats'), pause=statusOf(data,'pause_resume');
  set('nozzle-temp',fmt(ex.temperature));set('nozzle-target',fmt(ex.target,0));
  set('bed-temp',fmt(bed.temperature));set('bed-target',fmt(bed.target,0));
  set('speed',pct(gc.speed_factor));set('flow',pct(gc.extrude_factor));
  set('extrude',ex.can_extrude===true?'Extrusion ready':ex.can_extrude===false?'Extrusion blocked':'—');
  $('extrude').className='indicator '+(ex.can_extrude===true?'good':ex.can_extrude===false?'bad':'');
  const job=absolute(ps.filename || sd.file_path);
  set('filename',job||'No job data');
  $('filename').title=job;
  let jobState=typeof ps.state==='string'?ps.state : sd.is_active===true?'printing':sd.is_active===false?'idle':'unknown';
  if(pause.is_paused===true)jobState='paused';
  set('job-state',jobState);
  $('job-state').className='state-chip '+(jobState==='printing'?'active':jobState==='paused'?'paused':/error|shutdown/i.test(jobState)?'error':'');
  const p=finite(sd.progress)?Math.max(0,Math.min(1,sd.progress)):null;
  set('progress-text',p==null?'—':(100*p).toFixed(1)+'%');
  $('progress-fill').style.width=(p==null?0:100*p)+'%';
  if(p==null)$('progressbar').removeAttribute('aria-valuenow');
  else {$('progressbar').setAttribute('aria-valuenow',(100*p).toFixed(1));$('progressbar').setAttribute('aria-valuemin','0');$('progressbar').setAttribute('aria-valuemax','100');}
  set('file-position',finite(sd.file_position)&&finite(sd.file_size)?bytes(sd.file_position)+' / '+bytes(sd.file_size):'—');
  set('layer',finite(sd.layer)?sd.layer+(finite(sd.layer_count)?' / '+sd.layer_count:''):'—');
  set('duration',prettyDuration(ps.print_duration));
  const machine=Array.isArray(th.position)?th.position:gc.position;const logical=gc.gcode_position;const offsets=gc.homing_origin;
  for(let i=0;i<3;i++){const a='xyz'[i];set('m'+a,fmt(Array.isArray(machine)?machine[i]:null,3));set('g'+a,fmt(Array.isArray(logical)?logical[i]:null,3));const o=Array.isArray(offsets)?offsets[i]:null;set('o'+a,finite(o)?(o>0?'+':'')+fmt(o,3):'—');}
  const homed=typeof th.homed_axes==='string'?th.homed_axes.toLowerCase():null;
  $('homed-axes').replaceChildren();
  if(homed==null) $('homed-axes').textContent='—';
  else for(const a of 'xyz'){const el=document.createElement('span');el.className='axis '+a+(homed.includes(a)?'':' unhomed');el.textContent=a.toUpperCase();el.title=homed.includes(a)?'Homed':'Not homed';$('homed-axes').append(el);}
  const allHomed=homed!=null && ['x','y','z'].every(a=>homed.includes(a));
  set('homed-label',allHomed?'XYZ homed':homed==null?'Homing unavailable':'Homing incomplete');
  $('homed-label').classList.toggle('good',allHomed);
  setFlag('can-extrude',ex.can_extrude,'Available','Blocked');set('pressure',fmt(ex.pressure_advance,3));setFlag('file-active',sd.is_active,'Active','Not active');setFlag('paused',pause.is_paused,'Paused','Not paused');
  set('raw-json',data?JSON.stringify(data,null,2):'No telemetry');
}
async function requestJSON(url) {
  const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),8000);
  try {
    const response=await fetch(url,{cache:'no-store',signal:controller.signal});
    if(!response.ok) throw new Error('HTTP '+response.status);
    return await response.json();
  } finally {clearTimeout(timeout);}
}
async function pollStatus(){
  if(statusBusy)return;statusBusy=true;
  try {
    const data=await requestJSON('/api/status');
    if(!validStatus(data))throw new Error('Invalid telemetry response');
    lastSuccess=Date.now();render(data);
  } catch(e) {render(lastData,'Unable to retrieve telemetry: '+String(e.message||e));}
  finally{statusBusy=false;}
}
async function pollHistory(){
  if(historyBusy)return;historyBusy=true;
  try{
    const data=await requestJSON('/api/history');
    if(!Array.isArray(data.samples))throw new Error('Invalid history response');
    historySamples=data.samples.map(s=>({...s,ts:Date.parse(s.timestamp)})).filter(s=>Number.isFinite(s.ts)).sort((a,b)=>a.ts-b.ts);
    historyError='';
  } catch(e){historyError='History unavailable: '+String(e.message||e);}
  finally{historyBusy=false;drawChart();}
}
function drawChart(){
  const cn=$('chart'), rect=cn.getBoundingClientRect();
  const width=Math.max(1,rect.width), height=Math.max(1,rect.height), ratio=Math.max(1,window.devicePixelRatio||1);
  cn.width=Math.round(width*ratio);cn.height=Math.round(height*ratio);
  const ctx=cn.getContext('2d');ctx.scale(ratio,ratio);
  const range=Number($('history-range').value);
  const end=historySamples.length?historySamples[historySamples.length-1].ts:Date.now();
  const samples=historySamples.filter(s=>range===0||s.ts>=end-range*60000);
  const xStart=samples[0]?.ts,xEnd=samples[samples.length-1]?.ts;
  const keys=['nozzle','bed','nozzle_target','bed_target'];
  const values=samples.flatMap(s=>keys.map(k=>s[k])).filter(finite);
  const enough=samples.length>=2&&xEnd>xStart&&values.length;
  $('chart-empty').hidden=!!enough;
  $('chart-empty').textContent=historyError||'History will appear after at least two recorded samples.';
  set('history-caption',historyError || (samples.length? samples.length+' recorded '+(samples.length===1?'sample':'samples')+' · '+timeLabel(samples[samples.length-1].timestamp):'Waiting for recorded samples'));
  if(!enough)return;
  const margin={left:34,right:10,top:15,bottom:29};
  const plotWidth=width-margin.left-margin.right,plotHeight=height-margin.top-margin.bottom;
  const top=Math.max(50,Math.ceil(Math.max(...values)/50)*50), step=top/5;
  const x=t=>margin.left+(t-xStart)/(xEnd-xStart)*plotWidth;
  const y=v=>margin.top+plotHeight-(Math.max(0,v)/top)*plotHeight;
  ctx.font='10px ui-monospace, SFMono-Regular, Consolas, monospace';ctx.textBaseline='middle';
  for(let i=0;i<=5;i++){
    const value=i*step,yPos=y(value);
    ctx.strokeStyle='#2c3831';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(margin.left,yPos);ctx.lineTo(width-margin.right,yPos);ctx.stroke();
    ctx.fillStyle='#84978b';ctx.textAlign='right';ctx.fillText(String(Math.round(value)),margin.left-7,yPos);
  }
  ctx.textAlign='center';ctx.textBaseline='top';
  const ticks=width<430?3:5;
  for(let i=0;i<ticks;i++){
    const t=xStart+(xEnd-xStart)*i/(ticks-1),xPos=x(t);
    const label=new Date(t).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',...(xEnd-xStart<120000?{second:'2-digit'}:{})});
    ctx.fillStyle='#84978b';ctx.textAlign=i===0?'left':i===ticks-1?'right':'center';ctx.fillText(label,xPos,height-margin.bottom+9);
  }
  const lines=[['nozzle_target','#f4a46f80',true],['bed_target','#73d3d580',true],['nozzle','#f4a46f',false],['bed','#73d3d5',false]];
  for(const [key,color,dashed] of lines){
    ctx.save();ctx.beginPath();ctx.rect(margin.left,margin.top,plotWidth,plotHeight);ctx.clip();ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=dashed?1.2:2;ctx.lineJoin='round';ctx.lineCap='round';ctx.setLineDash(dashed?[5,4]:[]);
    let active=false, previousTs=null;
    for(const s of samples){
      if(!finite(s[key])){active=false;previousTs=null;continue;}
      // Break unusually long sampling gaps instead of inventing continuity.
      if(previousTs!==null && s.ts-previousTs>30000)active=false;
      if(active)ctx.lineTo(x(s.ts),y(s[key]));else ctx.moveTo(x(s.ts),y(s[key]));
      active=true;previousTs=s.ts;
    }
    ctx.stroke();ctx.restore();
  }
}
$('history-range').addEventListener('change',drawChart);
window.addEventListener('resize',drawChart);
pollStatus();pollHistory();setInterval(pollStatus,3000);setInterval(pollHistory,10000);
