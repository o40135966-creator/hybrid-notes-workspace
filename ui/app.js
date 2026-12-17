(()=>{
"use strict";
const $ = (s, el=document) => el.querySelector(s);
const $$ = (s, el=document) => [...el.querySelectorAll(s)];
const root = $("#root"), modal = $("#modal"), bar=$("#bar");
const token = $('meta[name="session"]').content;
const icons = {
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  sendPlane:'<path d="m21 3-6.5 18-4-7.5L3 10l18-7Zm-10.5 10.5L21 3"/>',
  pause:'<rect x="5" y="4" width="4.5" height="16" rx="1"/><rect x="14.5" y="4" width="4.5" height="16" rx="1"/>',
  folder:'<path d="M3 18.5V6a2 2 0 0 1 2-2h5l2 2.6h7a2 2 0 0 1 2 2v9.9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><path d="M3 10h18"/>',
  circle:'<circle cx="12" cy="12" r="9.5"/>',
  refresh:'<path d="M20 9a8.5 8.5 0 1 0-.4 7M20 4v5h-5"/>',
  bubble:'<path d="M20.5 11.5c0 5-3.8 8.7-9 8.7-1.6 0-3.2-.4-4.5-1L2.5 21l1.6-4.8A8 8 0 0 1 3 11.5a8.8 8.8 0 1 1 17.5 0Z"/><path d="M8 10h8m-8 4h5"/>',
  send:'<path d="M12 20V4M5 11l7-7 7 7"/>',
  stop:'<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/>',
  trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
  box:'<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 3v18m0-12h12"/>',
  book:'<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/>',
  layers:'<path d="m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5"/>',
  list:'<path d="M9 6h12M9 12h12M9 18h12M3 6l1 1 2-2M3 12l1 1 2-2M3 18l1 1 2-2"/>',
  lab:'<path d="M9 3h6m-5 0v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8"/>',
  clock:'<path d="M3 10a9 9 0 1 1 1 7M3 4v6h6M12 7v5l4 2"/>',
  gear:'<path d="m10 2-.6 2.2-2.2 1.3L5 5 3 8.5l1.6 1.7v3.6L3 15.5 5 19l2.2-.5 2.2 1.3L10 22h4l.6-2.2 2.2-1.3 2.2.5 2-3.5-1.6-1.7v-3.6L21 8.5 19 5l-2.2.5-2.2-1.3L14 2Z"/><circle cx="12" cy="12" r="3.5"/>',
  down:'<path d="m6 9 6 6 6-6"/>', right:'<path d="m9 6 6 6-6 6"/>', arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
  plus:'<path d="M5 12h14M12 5v14"/>', search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  file:'<path d="M13.5 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9.5ZM13 3v7h7M8 13h8M8 17h6"/>',
  filter:'<path d="M3 6h18M6 12h12M10 18h4"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2"/>',
  help:'<circle cx="12" cy="12" r="9.5"/><path d="M9.5 9a2.6 2.6 0 1 1 4.3 2c-1.4 1.2-1.8 1.3-1.8 2.5M12 17h.01"/>',
  info:'<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5M12 7.5h.01"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4"/>',
  download:'<path d="M12 3v13m5-5-5 5-5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4"/>',
  check:'<path d="m5 12 4.5 4.5L19 7"/>',
  tick:'<circle cx="12" cy="12" r="9.5"/><path d="m7.5 12 3 3 6-6"/>',
  fail:'<circle cx="12" cy="12" r="9.5"/><path d="m9 9 6 6m0-6-6 6"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  spark:'<path d="m10 4 2.2 6.8L19 13l-6.8 2.2L10 22l-2.2-6.8L1 13l6.8-2.2ZM19 2v6m-3-3h6"/>',
  branch:'<circle cx="6" cy="5" r="2.3"/><circle cx="6" cy="19" r="2.3"/><circle cx="18" cy="5" r="2.3"/><path d="M6 7v10m0-1c0-8 12-2 12-9"/>',
  link:'<path d="M10 13a5 5 0 0 0 7 .2l3-3a5 5 0 0 0-7-7l-2 2m3 6a5 5 0 0 0-7-.2l-3 3a5 5 0 0 0 7 7l2-2"/>',
  play:'<path d="m6 3 14 9-14 9Z"/>', menu:'<path d="M3 5h18M3 12h18M3 19h18"/>',
  lock:'<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M7 10V7a5 5 0 0 1 10 0v3M12 15v2"/>',
  undo:'<path d="m9 5-6 6 6 6M3 11h11q7 0 7 8"/>',
  monitor:'<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M12 18v3m-4 0h8"/>',
  edit:'<path d="m4 16-1 5 5-1L21 7l-4-4L4 16ZM14 6l4 4"/>',
};
function icon(name,size=18) {
  return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+icons[name]+'</svg>';
}
function h(x){return String(x??'').replace(/[<>&"']/g,c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;","'":"&#39;"}[c]))}
const num = (x,len=2)=>String(x).padStart(len,'0');
const titles={unknown:'證據不足',negation:'否定與矛盾',time:'時間關係',units:'數字與單位',cause:'因果判斷',citation:'引用核對',coverage:'命題完整性'};
const tag = (text, tone='neutral', symbol='')=>`<span class="badge ${tone}">${symbol?icon(symbol,15):''}${h(text)}</span>`;
function button(a,text,ic='',kind='btn',attrs=''){
  return `<button type="button" data-a="${a}" class="${kind}" ${attrs}>${ic?icon(ic):''}${text}</button>`
}
const xbtn=(a,ic,label)=>button(a,'',ic,'iconBtn',`title="${label}" aria-label="${label}"`);
let state={}, page=({'#chat':'chat','#lab':'lab','#history':'history','#tasks':'tasks','':'tasks'})[globalThis.location?.hash]||'notes', note=null, trial=null, tab='checks', search='', filter='all', focusSource=0, showIdle=true;
let toastID, seq=0, watch=0, busy=false, jobID='', draftAfterSetup=null;
function toast(msg,bad=false){
  const el=$("#toast");
  el.textContent=msg; el.hidden=false; el.className=bad?'bad':'';
  clearTimeout(toastID);toastID=setTimeout(()=>el.hidden=true,bad?6500:3200);
}
function warn(err){
  const txt=err.message||String(err);
  if(modal.open && $('#modal-error')){ $('#modal-error').textContent=txt; $('#modal-error').hidden=false; }
  else toast(txt,true);
}
async function api(a,p={}){
  let res;
  try{res=await fetch('/api/'+a,{method:'POST',headers:{'Content-Type':'application/json','X-Notes-Token':token},
                                    body:JSON.stringify({...p,rev:state.rev})});}
  catch {throw Error('無法連線至本機服務，請確認 web.py 仍在執行。')}
  const v=await res.json();
  if(!res.ok)throw Error(v.error||'請重新整理後再試。');
  return v;
}
// Task center. Keep selection and unsent composer content local to this tab.
let sessionId=0, chosen='', detail=null, detailRequest=0, taskQuery='', statusFilter='', typeFilter='';
let mobileDetail=false, editTask=null, returnToJob=null, appliedTemplate='', useSoul=true;
const kinds={chat:['模型指令','bubble'],run:['筆記核對','file'],evaluate:['RSI 實驗','lab']};
const statuses={draft:['待下發','clock'],queued:['排隊中','layers'],running:['執行中','play'],
  done:['已完成','tick'],error:['失敗','fail'],cancelled:['已取消','stop'],interrupted:['已中斷','info']};
const sessions=()=>state.sessions??state.chats??[];
const tasks=()=>state.tasks||[];
let bySession=new Map(), grouped=new Map();
function indexSessions(){
  bySession=new Map(sessions().map(s=>[s.id,s]));
  grouped=new Map();
  for(const t of tasks()){
    if(!grouped.has(t.session))grouped.set(t.session,[]);
    grouped.get(t.session).push(t);
  }
}
const sessionBy=i=>bySession.get(i);
function rememberView(){
  // IDs only. Keep tab selections separate, even with several profiles on one port.
  try{
    if(state.workspace)sessionStorage.setItem('view/'+state.workspace,JSON.stringify({
      sessionId,chosen,thread:thread?.id||0,startBlank
    }));
  }catch{}
}
function previousView(){
  try{return JSON.parse(sessionStorage.getItem('view/'+state.workspace))||{}}catch{return {}}
}
const taskBy=uid=>tasks().find(t=>t.id===uid);
const isActive=t=>['queued','running'].includes(t.state);
const inScope=()=>tasks().filter(t=>!sessionId||t.session===sessionId);
const statusGroup=t=>['cancelled','interrupted','error'].includes(t.state)?'issues':t.state;
const kindIcon=k=>'<span class="kindIcon '+k+'">'+icon(kinds[k][1],20)+'</span>';
function stateLabel(t){
  const [name,ic]=statuses[t.state];
  return '<span class="taskBadge '+t.state+'">'+(t.state==='running'?'<span class="spinner"></span>':icon(ic,14))+
    (t.state==='running'&&t.stop?'停止中':name)+'</span>';
}
function stamp(dt){
  if(!dt)return '—';
  const d=new Date(dt), now=new Date();
  return (d.getFullYear()===now.getFullYear()?'':d.getFullYear()+'/')+
    num(d.getMonth()+1)+'/'+num(d.getDate())+' '+num(d.getHours())+':'+num(d.getMinutes());
}
function sessionSide(chatMode=false){
  return '<aside class="sessionSide">'+
    button('createSession','新增工作階段','plus','btn wide '+(chatMode?'primary':''))+
    '<label class="search">'+icon('search',17)+'<input id="query" type="search" placeholder="搜尋工作階段" aria-label="搜尋工作階段" value="'+h(chatFilter)+'"><kbd>/</kbd></label>'+
    (chatMode?button('newThread','新對話','bubble','quickAll') :
     button('allTasks','全部任務<span>'+tasks().length+'</span>','grid','quickAll '+(!sessionId?'selected':'')))+
    '<div class="sideLabel">工作階段 <span>'+sessions().length+'</span></div>'+
    '<div id="threadList" class="scroll"></div><div class="sidefooter">'+
    button(chatMode?'chatInfo':'context',chatMode?'對話與隱私':'Context 與 Token',chatMode?'info':'layers','plain')+icon('right',15)+'</div></aside>';
}
function sessionIndex(){
  const target=$('#threadList');if(!target)return;
  const found=sessions().filter(s=>s.title.toLowerCase().includes(chatFilter.toLowerCase()));
  target.innerHTML=found.map(s=>{
    const related=grouped.get(s.id)||[], active=related.filter(isActive);
    const selected=page==='chat'?thread?.id===s.id:sessionId===s.id;
    const status=active.some(t=>t.state==='running')?'執行中':active.length?'排隊中':s.count+' 輪對話';
    return button(page==='chat'?'openThread':'sessionTasks',
      '<span class="sessionIcon color'+(s.id%5)+'">'+icon('folder',18)+'</span><span class="itemtext"><b>'+h(s.title)+'</b>'+
      '<small>'+related.length+' 項任務<em>·</em>'+status+'</small></span>'+(active.length?'<i class="dot green"></i>':''),
      '','item sessionItem '+(selected?'selected':''),'data-id="'+s.id+'" title="'+h(s.title)+'"'+(selected?' aria-current="true"':''));
  }).join('')||'<div class="empty chatEmptyList">'+icon('folder',24)+'<p>'+
    (chatFilter?'找不到符合的工作階段':'新增工作階段，分開管理各主題的任務和對話。')+'</p></div>';
}
function taskStats(){
  const rows=inScope(), done=rows.filter(t=>t.state==='done').length;
  const pc=rows.length?Math.round(done*100/rows.length):0;
  const items=[['draft','待下發','edit'],['queued','排隊中','layers'],['running','執行中','play'],['done','已完成','tick'],['issues','未成功','info']];
  return '<section class="taskSummary" aria-label="任務概況">'+
    button('statusFilter','<span class="meter '+(!pc?'zero':'')+'"><svg viewBox="0 0 88 88" aria-hidden="true"><circle cx="44" cy="44" r="38"/><circle cx="44" cy="44" r="38" pathLength="100" stroke-dasharray="'+pc+' 100"/></svg><strong>'+pc+'<small>%</small></strong></span>'+
    '<span class="completeText"><b>任務完成率</b><small>已完成 '+done+' / '+rows.length+' 項</small></span>','','completion','data-filter="" aria-label="顯示全部狀態"')+
    '<div class="statsGroup">'+items.map(([key,name,ic])=>button('statusFilter','<span>'+icon(ic,16)+name+'</span><strong>'+
    rows.filter(t=>statusGroup(t)===key).length+'</strong>','','stat '+key+(key===statusFilter?' picked':''),'data-filter="'+key+'" aria-pressed="'+(key===statusFilter)+'"')).join('')+
    '</div><img class="plane" src="/plane.svg" alt=""></section>';
}
function taskRows(){
  const needle=taskQuery.trim().toLowerCase();
  const rank=t=>({running:0,queued:1,draft:2}[t.state]??3);
  return inScope().filter(t=>(!statusFilter||statusGroup(t)===statusFilter)&&(!typeFilter||typeFilter===t.kind)&&
    (t.title+' '+(sessionBy(t.session)?.title||'')).toLowerCase().includes(needle))
    .sort((a,b)=>rank(a)-rank(b)||(a.state==='queued'?a.position-b.position:0));
}
function listMarkup(rows){
  if(!rows.length){
    const filtered=taskQuery||typeFilter||statusFilter;
    return '<div class="noTasks">'+icon(filtered?'search':'layers',34)+'<h3>'+(filtered?'沒有符合的任務':'尚未下發任務')+'</h3><p>'+
      (filtered?'試試其他名稱或狀態。':'選擇工作階段，交代要完成的事。')+'</p>'+
      (filtered?button('clearTaskFilters','清除篩選','','btn small'):button('dispatch','下發第一個任務','plus','btn small'))+'</div>';
  }
  return rows.map(t=>{
    const active=t.id===chosen;
    const session=sessionBy(t.session)?.title||'未指定工作階段';
    return button('selectTask',kindIcon(t.kind)+'<span class="taskText"><b>'+h(t.title)+'</b><small>'+
      '<span>'+h(session)+'</span><em>·</em>'+kinds[t.kind][0]+'</small></span>'+stateLabel(t)+icon('right',15),
      '','taskEntry '+(active?'picked':''),'data-job="'+t.id+'" aria-pressed="'+active+'" title="'+h(t.title)+'"');
  }).join('');
}
function chooseVisible(rows){
  if(!rows.some(t=>t.id===chosen)){chosen=rows[0]?.id||'';detail=null;mobileDetail=false}
}
function queueText(){
  const n=tasks().filter(t=>t.state==='queued').length;
  return state.paused?'佇列已暫停':state.job?.state==='running'?'執行中'+(n?' · '+n+' 項排隊':''):'佇列就緒';
}
function board(){
  const rows=taskRows();chooseVisible(rows);
  const s=sessionBy(sessionId);
  return '<main class="taskMain"><div class="desk">'+
    '<div class="deskHead"><div class="deskTitle"><h1>'+h(s?.title||'任務中心')+'</h1>'+
    (s?xbtn('renameSession','edit','重新命名工作階段')+button('sessionChat','開啟對話','bubble','text'):
    '<span class="queueState"><i class="dot '+(state.paused?'yellow':'green')+'"></i>'+queueText()+'</span>')+
    '</div><div class="actions">'+button('pauseQueue',state.paused?'恢復佇列':'暫停佇列',state.paused?'play':'pause','btn')+
    button('dispatch','下發任務','sendPlane','btn primary')+'</div></div>'+
    (state.paused?'<p class="pauseNotice">佇列已暫停。正在執行的任務會完成，新任務會留在佇列中。</p>':'')+
    '<div id="statsBox">'+taskStats()+'</div>'+
    '<div class="deskGrid"><section class="taskPane taskTable"><div class="taskTop"><h2>任務清單 <span id="visibleCount" class="count">'+rows.length+'</span></h2>'+
      '<div class="taskSearch"><label>'+icon('search',16)+'<input id="taskQuery" type="search" placeholder="搜尋任務" aria-label="搜尋任務" value="'+h(taskQuery)+'"></label>'+
      '<label class="kindPick">'+icon('filter',16)+'<select aria-label="任務類型" id="taskType"><option value="">全部類型</option>'+
      Object.entries(kinds).map(([k,[name]])=>'<option value="'+k+'" '+(typeFilter===k?'selected':'')+'>'+name+'</option>').join('')+
      '</select>'+icon('down',14)+'</label></div></div>'+
    '<div id="taskList">'+listMarkup(rows)+'</div></section>'+
    '<button class="detailShade" type="button" data-a="hideTask" aria-label="關閉任務詳情" '+(mobileDetail?'':'hidden')+'></button>'+
    '<section class="taskPane inspector '+(mobileDetail?'isOpen':'')+'" aria-label="任務詳情"><div class="taskTop"><h2>任務詳情</h2>'+
    '<span class="inspectorIcons">'+xbtn('refreshTask','refresh','更新任務')+xbtn('hideTask','close','返回任務清單')+'</span></div>'+
    '<div id="taskDetail">'+taskPanel()+'</div></section></div>'+
    '<div class="deskFooter">'+icon(state.demo?'monitor':'lock',15)+(state.demo?'離線示範使用內建範例，不會呼叫模型。':'目前使用 '+h(state.model)+'。關閉頁籤後，任務仍由本機服務依序執行。')+
    (state.demo||!state.hasKey?button('setup',state.demo?'連接模型':'輸入金鑰','arrow','text'):'')+'</div></div></main>';
}
function taskFacts(t,d){
  if(!d)return '<div class="empty">正在讀取內容…</div>';
  if(t.kind==='run'){
    const rows=d.rows||[], n=d.claims.length;
    return '<div class="factTitle">筆記核對進度<b>'+rows.length+' / '+n+'</b></div><progress aria-label="已核對命題" value="'+rows.length+'" max="'+n+'"></progress>'+
      '<div class="checkDetails">'+d.claims.map((c,i)=>{
        const r=rows.find(x=>x.id===i+1);
        return '<div class="'+(r?'reviewed':'')+'">'+icon(r?'tick':'circle',16)+'<span>'+h(c)+'</span>'+
          (r?'<small>'+h(r.label)+'</small>':'')+'</div>';
      }).join('')+'</div>'+(d.ideas?'<p class="ideasCount">已產生 '+d.ideas+' 個延伸觀點。</p>':'');
  }
  if(t.kind==='evaluate'){
    if(!d.scores)return '<div class="factTitle">實驗內容</div><p>用開發題與兩組保留題比較新舊提示規則。實驗結果須經你核准才會套用。</p>';
    return '<div class="factTitle">評估結果 · '+h(titles[d.card])+'</div>'+d.scores.map(r=>'<div class="factLine">'+h(r.title)+'<b>'+r.before+' → '+r.after+' / '+r.count+'</b></div>').join('');
  }
  return '<div class="factTitle">任務指令</div><div class="taskPrompt">'+h(d.text)+'</div>'+
    (d.answer?'<div class="factTitle">模型回覆'+button('copyTask','複製','copy','plain')+'</div><div class="replyText">'+messageHTML(d.answer)+'</div>':
      t.state==='running'?'<div class="replyText" id="taskLive">'+h(state.job?.partial||'等待回覆…')+'</div>':'')+
    (d.usage?.length?turnMeter(d):'');
}
function taskPanel(){
  const t=taskBy(chosen);
  if(!t)return '<div class="noTasks">'+icon('file',32)+'<p>選取任務即可查看內容與執行結果。</p></div>';
  const d=detail?.id===chosen?detail:null;
  const s=sessionBy(t.session);
  const noteMeta=state.notes.find(n=>n.id===t.note);
  const retry=t.state!=='done'&&!isActive(t)&&(!t.note||noteMeta?.calls&&!tasks().some(j=>isActive(j)&&j.note===t.note));
  const preview=t.kind==='run'?'查看筆記':t.kind==='evaluate'?'查看實驗':'開啟對話';
  const actionLink=t.note||t.result||t.kind==='chat';
  const cancel=t.state==='queued'||t.state==='running'&&(t.kind==='chat'||t.step<t.total);
  return '<div class="detailBody"><div class="taskKind">'+kindIcon(t.kind)+kinds[t.kind][0]+stateLabel(t)+'</div>'+
    '<h3>'+h(t.title)+'</h3>'+
    '<dl><dt>工作階段</dt><dd>'+(s?button('detailSession',h(s.title),'folder','sessionLink','data-id="'+s.id+'"'):'未指定')+'</dd>'+
    '<dt>建立時間</dt><dd>'+stamp(t.created)+'</dd>'+
    (t.ended&&!t.sample?'<dt>結束時間</dt><dd>'+stamp(t.ended)+'</dd>':'')+
    '<dt>執行方式</dt><dd>'+(state.demo?'離線示範':h(state.model))+'</dd>'+
    (t.soul?'<dt>SOUL</dt><dd>'+h(t.soul)+'</dd>':'')+(t.prompt?'<dt>核對 prompt</dt><dd>'+h(t.prompt)+'</dd>':'')+'</dl>'+
    (t.state==='running'?'<p class="stage" id="taskStage">'+h(t.stage)+' · '+t.step+' / '+t.total+'</p>':'')+
    (t.state==='queued'?'<p class="stage">'+('佇列第 '+t.position+' 項 · '+(state.paused?'等待恢復':'等待執行'))+'</p>':'')+
    (t.error?'<p class="message '+(t.state==='cancelled'?'':'error')+'">'+h(t.error)+'</p>':'')+
    taskFacts(t,d)+'</div><div class="detailActions">'+
    (t.state==='draft'?xbtn('discardDraft','trash','刪除待下發任務'):'')+
    (actionLink?button('result',preview,t.kind==='chat'?'bubble':'arrow','btn '+(retry?'':'resultOnly')):'')+
    (retry?button('reviewTask',t.state==='draft'?'確認下發':'重新下發',t.state==='draft'?'sendPlane':'undo','btn primary',d?'':'disabled'):'')+
    (cancel?button('cancelSelected',t.state==='queued'?'取消排隊':t.stop?'停止中':'停止任務','stop','btn',t.stop?'disabled':''):'')+'</div>';
}
async function loadDetail(){
  const req=++detailRequest, id=chosen;
  if(page!=='tasks')return;
  rememberView();
  if(!id)return;
  const data=await api('task',{job:id});
  if(req!==detailRequest||page!=='tasks'||chosen!==id)return;
  const y=$('.detailBody')?.scrollTop||0;
  detail=data;
  $('#taskDetail').innerHTML=taskPanel();
  if($('.detailBody'))$('.detailBody').scrollTop=y;
}
function updateList(){
  const rows=taskRows(), old=chosen;chooseVisible(rows);
  $('#visibleCount').textContent=rows.length;
  $('#statsBox').innerHTML=taskStats();
  $('#taskList').innerHTML=listMarkup(rows);
  if(chosen!==old){
    hideTask();
    $('#taskDetail').innerHTML=taskPanel();
    loadDetail().catch(warn);
  }
}
function clearFilters(){
  taskQuery='';typeFilter='';statusFilter='';chosen='';detail=null;mobileDetail=false;
}
function sessionEditor(id=0){
  const s=sessionBy(id);
  dialog(s?'重新命名工作階段':'新增工作階段',
    '<label class="field">工作階段名稱<input id="sessionName" maxlength="100" autocomplete="off" value="'+h(s?.title)+'" placeholder="例如　產品研究"></label>'+
    '<p>每個工作階段都有獨立的對話紀錄與任務清單。'+(state.demo?'這裡是離線示範。使用自訂指令時，請先到模型工作區建立工作階段。':'')+'</p>',
    cancelBtn()+button('saveSession',s?'儲存名稱':'建立工作階段',s?'check':'plus','btn primary','data-id="'+id+'"'));
  $('#sessionName').focus();
}
function soulOptions(selected,none='不使用 SOUL'){
  const list=state.souls||[];
  return '<option value="">'+none+'</option>'+
    (selected&&!list.some(s=>s.name===selected)?'<option value="" disabled>'+h(selected)+'（找不到檔案）</option>':'')+
    list.map(s=>'<option value="'+h(s.name)+'" '+(s.problem?'disabled':s.name===selected?'selected':'')+'>'+h(s.name)+(s.problem?'（'+h(s.problem)+'）':'')+'</option>').join('');
}
function promptOptions(kind,selected){
  return '<option value="">不使用模板</option>'+(state.templates||[]).filter(t=>t.kind===kind).map(t=>
    '<option value="'+h(t.title)+'" '+(t.title===selected?'selected':'')+'>'+h(t.title)+'</option>').join('');
}
function templateOptions(){
  const groups=new Map();
  (state.templates||[]).forEach((t,i)=>{
    if(t.kind==='run')return;
    if(!groups.has(t.group))groups.set(t.group,[]);
    groups.get(t.group).push('<option value="'+i+'">'+h(t.title)+'</option>');
  });
  return [...groups].map(([name,items])=>'<optgroup label="'+h(name)+'">'+items.join('')+'</optgroup>').join('');
}
function applyTemplate(value){
  const box=$('#jobPrompt'), old=box.value.trim(), title=$('#jobTitle');
  const named=state.templates.some(x=>x.title===title.value.trim());
  const t=value===''?null:state.templates[Number(value)];
  if(!t){
    if(appliedTemplate&&old===appliedTemplate)box.value='';
    if(named)title.value='';
    appliedTemplate='';return;
  }
  // Never drop what the user typed. Their own text goes below the template.
  const next=!old||old===appliedTemplate?t.text:t.text+'\n\n'+old;
  if(next.length>8000){$('#jobTemplate').value='';throw Error('加上模板會超過 8,000 字，請先縮短任務指令。')}
  // The general template says nothing about the work, so let the content name the task.
  if(!title.value.trim()||named)title.value=t.title===state.prompts?.chat?'':t.title;
  box.value=next;appliedTemplate=t.text;box.focus();
}
function jobForm(t=null){
  editTask=t;appliedTemplate='';
  const kind=t?.kind||(state.demo?(availableNotes().length?'run':'evaluate'):'chat');
  const session=t?.session||(page==='chat'?thread?.id:sessionId)||0;
  const options=sessions().map(s=>'<option data-last="'+s.last+'" value="'+s.id+'" '+(s.id===session?'selected':'')+'>'+h(s.title)+'</option>').join('');
  const notes=availableNotes().map(n=>'<option value="'+n.id+'" '+(n.id===t?.note?'selected':'')+'>'+h(n.title)+'（'+n.done+'/'+n.total+'）</option>').join('');
  dialog(t?(t.state==='draft'?'確認下發任務':'重新下發任務'):'下發任務',
    '<div class="kindOptions">'+Object.entries(kinds).map(([k,[label,ic]])=>
      '<label><input type="radio" name="dispatchKind" value="'+k+'" '+(k===kind?'checked':'')+'>'+icon(ic,17)+label+'</label>').join('')+'</div>'+
    '<label class="field">工作階段<select id="dispatchSession"><option value="">＋ 建立新工作階段</option>'+options+'</select></label>'+
    '<label class="field" id="newSessionField">新工作階段名稱<input id="newSessionTitle" maxlength="100" placeholder="留空沿用任務名稱"></label>'+
    '<label class="field">任務名稱<input id="jobTitle" maxlength="100" placeholder="選填，自動從內容產生" value="'+h(t?.title)+'"></label>'+
    '<label class="field" id="jobTemplateField">套用模板<select id="jobTemplate"><option value="">不使用模板</option>'+templateOptions()+'</select></label>'+
    '<label class="field" id="jobSoulField">SOUL 角色<select id="jobSoul">'+soulOptions(t?t.soul||'':state.soul)+'</select></label>'+
    '<label class="field" id="jobPromptField">任務指令<textarea rows="5" id="jobPrompt" maxlength="8000" placeholder="寫下目標、要使用的資料與預期輸出…">'+h(t?.text)+'</textarea></label>'+
    '<div class="jobOptions" id="jobOptions"><label class="check"><input type="checkbox" id="jobStream">串流回覆</label>'+
      '<label class="check"><input type="checkbox" id="jobTool">本次允許 Context 工具</label></div>'+
    '<label class="field" id="jobNoteField">待核對筆記<select id="jobNote">'+(notes||'<option value="">沒有可核對的筆記</option>')+'</select></label>'+
    '<label class="field" id="runPromptField">核對 prompt<select id="runPrompt">'+promptOptions('run',t?t.prompt||'':state.prompts?.run)+'</select></label>'+
    '<div id="dispatchInfo" class="message"></div>',
    cancelBtn()+button('submitDraft','儲存待下發','edit','btn')+
    button('submitJob','確認下發','sendPlane','btn primary')+button('setup','連接模型','gear','btn primary')+
    button('gotoNotes','前往筆記','book','btn primary'),'large jobForm');
  const preset=(state.templates||[]).findIndex(x=>x.kind==='chat'&&x.title===state.prompts?.chat);
  if(!t&&isReady()&&preset>=0){$('#jobTemplate').value=String(preset);applyTemplate(String(preset))}
  updateJobForm();
}
function availableNotes(){
  return state.notes.filter(n=>n.calls&&(!state.demo||n.sample)&&!tasks().some(t=>isActive(t)&&t.note===n.id));
}
function jobInputs(){
  const kind=$('[name=dispatchKind]:checked').value, session=Number($('#dispatchSession').value)||null;
  const n=state.notes.find(x=>x.id===Number($('#jobNote').value));
  const text=$('#jobPrompt').value.trim(),title=$('#jobTitle').value.trim();
  const name=title||(kind==='chat'?Array.from(text.replace(/\s+/g,' ')).slice(0,42).join(''):kind==='run'?n?.title:'比較新舊提示規則');
  const tool=kind==='chat'&&$('#jobTool').checked===true;
  return {kind,session,title,text:kind==='chat'?text:undefined,id:kind==='run'?n?.id:undefined,
    soul:kind==='chat'?$('#jobSoul').value:'',prompt:kind==='run'&&!state.demo?$('#runPrompt').value:'',
    stream:kind==='chat'&&$('#jobStream').checked===true,contextTool:tool,includeUsage,
    sessionName:session?'':$('#newSessionTitle').value.trim()||name,last:Number($('#dispatchSession').selectedOptions?.[0]?.dataset.last??sessionBy(session)?.last??0),
    count:kind==='chat'?(tool?2:1):kind==='run'?n?.calls:7,fromDraft:editTask?.state==='draft'?editTask.id:null};
}
function updateJobForm(){
  const {kind,count,session}=jobInputs();
  const noNote=kind==='run'&&!count;
  const needKey=kind==='chat'?!isReady():!state.demo&&!state.hasKey;
  $('#newSessionField').hidden=!!session;
  $('#jobPromptField').hidden=kind!=='chat'||state.demo;
  $('#jobTemplateField').hidden=kind!=='chat'||state.demo||!state.templates?.length;
  $('#jobSoulField').hidden=kind!=='chat'||state.demo||!state.souls?.length;
  $('#runPromptField').hidden=kind!=='run'||state.demo||noNote;
  $('#jobOptions').hidden=kind!=='chat'||!isReady();
  $('#jobNoteField').hidden=kind!=='run';
  $('[data-a="submitJob"]',modal).hidden=needKey||noNote;
  $('[data-a="submitDraft"]',modal).hidden=noNote||kind==='chat'&&state.demo;
  $('[data-a="gotoNotes"]',modal).hidden=!noNote;
  $('[data-a="setup"]',modal).hidden=!needKey||noNote;
  const expl={chat:'只帶入此工作階段最近 8 輪成功問答，結果會回到這段對話。',
    run:'只核對尚未作答的命題，依筆記設定決定是否延伸聯想。不傳送對話。',
    evaluate:'用開發題與保留題測試規則，不傳送個人筆記或對話。為了公平比較，固定使用內建 prompt。套用前須由你核准。'};
  const target=state.demo?'使用內建範例，不會連線。':(!state.hasKey?'執行前請輸入 API Key。':
    '下發至 '+state.model+'（'+new URL(state.url).host+'），最多 '+count+' 次請求，可能計費。');
  $('#dispatchInfo').textContent=noNote?'此工作區目前沒有可核對的筆記。':kind==='chat'&&state.demo?
    '自訂指令需要連接模型。離線時可先試用筆記核對或 RSI 實驗。':
    expl[kind]+(kind==='chat'&&count===2?'允許模型唯讀查詢此對話上一筆用量與已知上限。':'')+target+(state.paused?'佇列已暫停，恢復後才會執行。':'');
}
async function submitJob(draft){
  const input=jobInputs();
  if(input.kind==='chat'&&!input.text){$('#jobPrompt').focus();throw Error('請填寫任務指令。')}
  const blank=!draft&&input.kind==='chat'&&input.text.match(/【請填：[^】]*】/g);
  if(blank){$('#jobPrompt').focus();throw Error('還有 '+blank.length+' 個欄位沒填：'+blank[0]+'。沒有資料請寫「未提供」，或先儲存待下發。')}
  const response=await api(draft?'draft':'enqueue',{...input,confirm:!draft});
  editTask=null;modal.close();hideDrawer();
  if(page==='chat'||sessionId)sessionId=response.session||0;
  page='tasks';clearFilters();chosen=response.id;mobileDetail=true;
  await refresh({reset:true});
  toast(draft?'已存入待下發清單。':state.paused?'已加入佇列，等待恢復。':'任務已下發。');
}
async function openSessionTasks(id){
  hideDrawer();page='tasks';sessionId=id;clearFilters();await refresh({reset:true});
}
async function showResult(t){
  const selected=t.kind==='chat'?t.session:t.kind==='run'?t.note:t.result;
  page=t.kind==='chat'?'chat':t.kind==='run'?'notes':'lab';
  tab='checks';focusSource=0;startBlank=false;contextTool=false;
  await refresh({id:selected,reset:true});
  if(t.turn)$('#turn-'+t.turn)?.scrollIntoView({block:'start'});
}

function renderBar(){
  const links=[['tasks','grid','任務中心'],['chat','bubble','LLM 對話'],['notes','box','筆記工作區'],['lab','lab','RSI 實驗室'],['history','clock','版本紀錄']];
  bar.innerHTML=`<div class="brand">${page!=='history'?xbtn('drawer','menu','開啟側欄'):''}<img src="/mark.svg" width="35" height="35" alt="">Hybrid Notes</div>
    <nav>${links.map(([a,i,s])=>button(a,s+(a==='tasks'&&tasks().some(isActive)?'<span class="queueBubble">'+tasks().filter(isActive).length+'</span>':''),i,'nav '+(page===a?'on':''),page===a?'aria-current="page"':'')).join('')}</nav>
    <div class="tools">${button('mode',`<i class="dot ${state.demo?'violet':state.hasKey?'green':'yellow'}"></i><span>${h(state.demo?'離線示範':state.model)}</span>${icon("down",14)}`,'','switch','aria-label="切換工作區"')}
    <span class="vline"></span>${button('setup','<span>模型設定</span>','gear','plain','aria-label="模型設定"')}</div>`;
}
function noteStatus(x){
  if(x.problem) return ['red','已暫停'];
  if(!x.done) return ['gray','待核對'];
  if(x.done<x.total) return ['yellow','部分完成'];
  if(x.calls) return ['yellow','待聯想'];
  return x.marked===x.total?['green','已覆核']:['violet','待覆核'];
}
function noteList(){
  const f=$('#noteList'); if(!f)return;
  const filtered=state.notes.filter(x=>(filter==='all'||(filter==='todo'?x.calls>0:filter==='done'?x.calls===0:x.done>x.marked))&&x.title.toLowerCase().includes(search.toLowerCase()));
  f.innerHTML=filtered.map(x=>{
    const [tone,label]=noteStatus(x);
    return button('openNote',`<span class="itemtext"><b>${h(x.title)}</b><small><i class="dot ${tone}"></i>${label}<em>·</em>${x.done}/${x.total} 項</small></span>`,'file','item '+(x.id===note?.id?'selected':''),`data-id="${x.id}"`);
  }).join('')||`<div class="empty">${state.notes.length?'沒有符合的筆記':'尚未建立筆記'}</div>`;
}
function sidebar(){
  if(page==='chat')return chatSidebar();
  const help=`<div class="sidefooter">${button('help','使用指南','help','plain')}${icon("right",15)}</div>`;
  if(page==='lab')return `<aside>${button('evaluate','執行新實驗','play','btn primary wide')}<div class="sideLabel">實驗紀錄 · ${state.trials.length}</div>
    <div class="scroll">${state.trials.map(t=>button('trial',`<span class="itemtext"><b>#${num(t.id)}　${h(titles[t.card]||t.card)}</b><small>v${t.base}　·　${t.passed?'達到門檻':'未通過'}</small></span>`,'lab','item '+(trial?.id===t.id?'selected':''),`data-id="${t.id}"`)).join('')||'<p class="empty">尚無實驗紀錄</p>'}</div>${help}</aside>`;
  return `<aside>${button('new','新增筆記','plus','btn primary wide')}
    <label class="search">${icon("search",17)}<input type="search" id="query" value="${h(search)}" aria-label="搜尋筆記" placeholder="搜尋筆記"><kbd>/</kbd></label>
    <div class="sideLabel">我的筆記 <span>${state.notes.length}</span>
      <label class="filter">${icon('filter',16)}<select id="filter" aria-label="篩選筆記">${[['all','全部'],['todo','未完成'],['done','已核對'],['mark','待覆核']].map(([v,l])=>`<option value="${v}" ${v===filter?'selected':''}>${l}</option>`).join('')}</select>${icon("down",12)}</label>
    </div><div class="scroll" id="noteList"></div>${help}</aside>`;
}
const labels=[['支持','good','tick'],['相反','opposite','fail'],['不足','unsure','help']];
function summary(){
  const a=note.rows.length,n=note.doc.claims.length, pc=Math.round(a/n*100);
  return `<section class="summary" aria-label="命題覆蓋率 ${pc}%">
    <div class="total"><div class="meter ${pc===0?'zero':''}"><svg viewBox="0 0 88 88" aria-hidden="true"><circle cx="44" cy="44" r="38"/><circle cx="44" cy="44" r="38" pathLength="100" stroke-dasharray="${pc} 100"/></svg><strong>${pc}<small>%</small></strong></div>
    <div class="covered"><b>命題覆蓋率</b><small>已核對 ${a} / ${n} 項</small></div></div><div class="sep"></div>
    <div class="numbers">${labels.map(([l,c,i])=>`<div><div class="numLabel ${c}">${icon(i,16)}${l==='不足'?'資料不足':l}</div><strong>${note.rows.filter(x=>x.label===l).length}</strong></div>`).join('')}</div></section>`;
}
function refs(ids){
  return ids.map(j=>button('source','S'+j,'','ref '+(focusSource===j?'picked':''),`data-id="${j}" aria-label="檢視來源 S${j}"`)).join('')
}
function checks(){
  return note.doc.claims.map((c,k)=>{
    const i=k+1,r=note.rows.find(x=>x.id===i),seen=note.marked.includes(i);
    const label=labels.find(x=>x[0]===r?.label);
    return `<article class="claim ${seen?'checked':''} ${r?.refs.includes(focusSource)?'highlight':''}">
      <div class="row"><span class="code">C${num(i)}</span>${label?tag(label[0]==='不足'?'資料不足':label[0],label[1],label[2]):tag('待核對')}
      ${r?`<label class="check"><input type="checkbox" class="mark" data-id="${i}" ${seen?'checked':''}><span>${seen?'已覆核':'標為已覆核'}</span></label>`:''}</div>
      <h3>${h(c)}</h3>${r?`<div class="row refLine">${icon('link',14)}${r.refs.length?'引用來源 '+refs(r.refs):'目前沒有足夠的資料支持或反駁'}</div>`:''}
    </article>`;
  }).join('');
}
function ideas(){
  return note.ideas.length?`<div class="message">${icon('info',17)}以下為延伸假設，尚未驗證。</div>`+note.ideas.map(x=>`<article class="claim ${focusSource===x.ref?'highlight':''}">
     <div class="row">${tag(x.kind,'purple','spark')}${refs([x.ref])}</div><h3>${h(x.idea)}</h3>
     <p><b>限制</b>　${h(x.limit)}</p></article>`).join(''):
    `<div class="blank">${icon('spark',28)}<h3>${note.creative?'聯想尚未產生':'這筆筆記只核對命題'}</h3>
    <p>${note.creative?'核對所有命題後即可產生類比與替代解釋。':'可複製這筆筆記，開啟延伸聯想。'}</p>
    ${note.creative?runButton():button('copy','複製並編輯','copy')}</div>`;
}
function sources(){
  return `<section class="sources"><div class="sourceHead">${icon('book',19)}<b>資料來源</b><span class="count">${note.doc.sources.length}</span>
     ${focusSource?button('unselect','清除選取','','text'):''}</div>
    ${note.doc.sources.map((s,k)=>`<button data-a="source" data-id="${k+1}" class="source ${focusSource===k+1?'picked':''}"><span class="sourceTag">S${k+1}</span><span>${h(s)}</span></button>`).join('')}</section>`;
}
function runButton(){
  if(!remainingCalls())return '';
  const transfer=state.demo&&!note.sample;
  return button(transfer?'transfer':'run',transfer?'複製到模型工作區':note.rows.length?'繼續核對':'開始核對',transfer?'copy':'play','btn primary');
}
function remainingCalls(){
  return +(note.rows.length<note.doc.claims.length) + +(note.creative&&!note.ideas.length)
}
function work(){
  if(!note)return `<div class="blank welcome">${icon("book",40)}<h1>建立第一筆筆記</h1><p>輸入資料來源與待核對的說法，或直接匯入 JSON。</p>${button('new','新增筆記','plus','btn primary')}</div>`;
  const meta=state.notes.find(x=>x.id===note.id);
  const [tone,label]=noteStatus(meta);
  return `<div class="heading"><div class="title"><div class="row"><h1>${h(note.doc.title)}</h1><span class="status"><i class="dot ${tone}"></i>${label}</span></div>
    <div class="meta"><span>${icon('file',15)}筆記 #${num(note.id,3)}</span><i></i><span>${icon('branch',15)}規則 v${note.version}</span><i></i><span>${icon('tick',15)}已覆核 ${note.marked.length} / ${note.doc.claims.length}</span></div></div>
    <div class="actions">${button('copy','<span>複製編輯</span>','copy','btn','title="複製編輯" aria-label="複製編輯"')}${button('export','匯出報告','download')}${runButton()}</div></div>
    ${note.problem?`<p class="message error">${icon('info')}${h(note.problem)}</p>`:''}
    ${state.demo&&!note.sample?'<p class="message">這是離線草稿。複製到模型工作區後，即可用自己的 Gateway 核對。</p>':''}
    ${summary()}
    <div class="bodyGrid"><section class="results"><div class="tabs">
      ${button('checks','命題核對 <span class="count">'+note.doc.claims.length+'</span>','list','nav '+(tab==='checks'?'on':''))}
      ${button('ideas','延伸聯想 <span class="count">'+note.ideas.length+'</span>','spark','nav '+(tab==='ideas'?'on':''))}
      </div><div class="stack">${tab==='checks'?checks():ideas()}</div></section>
      ${sources()}</div>`;
}
const sum=arr=>arr.filter(Boolean).length;
function answer(rows,i){
  const r=rows.find(x=>x.id===i);
  return r?h(r.label)+(r.refs.length?' · '+r.refs.map(j=>'S'+j).join(' '):''):'缺答'
}
function compare(t,k){
  const old=sum(t.before), newer=sum(t.after);
  return `<details class="compare"><summary>${icon('right',15)}${tag(k?'保留題':'開發題',k?'neutral':'purple')}<b>${h(t.title)}</b><span class="score">${old} / ${t.before.length} ${icon('arrow',16)} <strong class="${newer>old?'good':newer<old?'opposite':''}">${newer} / ${t.after.length}</strong></span></summary>
    <table><thead><tr><th>題號</th><th>原版</th><th>候選版</th></tr></thead><tbody>${t.before.map((b,j)=>`<tr><td>C${num(j+1)}</td>
    ${[b,t.after[j]].map((v,l)=>`<td><span class="${v?'good':'opposite'}">${v?'✓':'✕'}</span> ${answer(l?t.new_rows:t.old_rows,j+1)}</td>`).join('')}</tr>`).join('')}</tbody></table></details>`;
}
function rules(){
  return `<div class="ruleList">${Object.entries(state.cards).map(([id,text])=>`<div><div class="row"><b>${h(titles[id])}</b>${state.active.includes(id)?tag('使用中','good','tick'):''}</div><p>${h(text)}</p></div>`).join('')}</div>`;
}
function lab(){
  let content='';
  if(!trial){
    content=`<section class="labHero"><div>${tag('目前版本 v'+state.version,'purple','branch')}<h2>一次比較一條新規則</h2><p>模型從現有規則中擇一，程式用同一批題目比對新舊版的判斷和引用。</p>${button('evaluate','執行新實驗','play','btn primary')}</div></section>`;
  }else{
    const held=trial.results.slice(1),old=sum(held.flatMap(t=>t.before)), total=held.flatMap(t=>t.before).length,after=sum(held.flatMap(t=>t.after));
    const loss=trial.results.reduce((s,t)=>s+t.before.filter((b,j)=>b&&!t.after[j]).length,0);
    content=`<section class="panel"><div class="row"><h2>實驗 #${num(trial.id)} · ${h(titles[trial.card])}</h2>
    ${tag(trial.passed?'達到門檻':'未通過',trial.passed?'good':'unsure')}</div>
    <p>在 v${trial.base} 加入規則　${h(state.cards[trial.card])}</p>
    <div class="stats"><div>原版保留題<strong>${old} / ${total}</strong></div><div>候選版保留題<strong>${after} / ${total}</strong></div><div>全部退步題數<strong>${loss}</strong></div></div>
    ${trial.results.map(compare).join('')}
    <div class="actRow">${!trial.current?tag(state.active.includes(trial.card)?'規則已啟用':'舊基準或不同題庫'):trial.passed?button('apply','核准並套用規則','check','btn primary'):tag('保留原版')}${button('evaluate','再做一次實驗','lab')}</div></section>`;
  }
  return `<div class="heading"><div class="title"><h1>RSI 實驗室</h1><p>保留題須進步，且原本答對的題目都要維持正確，才可人工核准。</p></div></div>
    ${state.demo?'<p class="message">'+icon('info')+'離線分數來自內建劇本，僅供試用操作流程。</p>':''}
    ${content}<h2 class="subhead">核對規則 <span class="count">${state.active.length} / ${Object.keys(state.cards).length} 使用中</span></h2>${rules()}`;
}
function historyPage(){
  return `<div class="heading"><div class="title"><h1>版本紀錄</h1><p>每次核准都保留上一版。切換版本只影響新筆記。</p></div>
     ${state.version?button('rollback','回滾上一版','undo'):''}</div>
    <section class="panel"><div class="row"><h2>目前版本 v${state.version}</h2>${tag('使用中','good','tick')}</div><p>${state.active.length?'使用基礎提示詞與以下核對規則。':'目前使用基礎提示詞，尚未加入額外規則。'}</p>
      <div class="row">${state.active.map(c=>tag(titles[c],'purple')).join('')}</div>${button('lab','前往 RSI 實驗室','lab','btn')}</section>
    <h2 class="subhead">變更時間軸</h2><div class="panel timeline">${state.history.map(([dt,v,reason])=>`<div>${icon('branch')}<b>v${v}</b><span>${h(reason)}</span><time>${h(new Date(dt.replace(' ','T')+'Z').toLocaleString('zh-TW',{hour12:false}))}</time></div>`).join('')}<div>${icon('layers')}<b>v0</b><span>基礎版</span></div></div>`;
}
// Drafts stay in this tab. They never enter SQLite until the user sends.
let thread=null, startBlank=false, chatFilter='', stream=false, sending=false;
const drafts=new Map();
const suggestions=[
  ['book','釐清概念','請用一個生活例子，解釋什麼是 Agent Harness。'],
  ['layers','比較方案','請比較 SQLite 和 Markdown 在管理個人筆記時的優缺點。'],
  ['spark','一起發想','我想設計一套能每天持續的學習計畫。請先問我三個問題。']
];
function currentDraftKey(){
  return JSON.stringify([state.demo,state.url,state.model,thread?.id||0]);
}
function draftText(){return drafts.get(currentDraftKey())||''}
function isReady(){return !state.demo&&state.hasKey}
function chatIndex(){sessionIndex()}
function chatSidebar(){return sessionSide(true)}
function messageHTML(text){
  // All text is escaped. No HTML, dynamic URLs or remote Markdown images.
  return text.split(/\x60{3}/).map((part,i)=>{
    if(i%2){
      const match=part.match(/^([a-zA-Z0-9_.+#-]{0,24})\r?\n/);
      const code=match?part.slice(match[0].length):part;
      return `<div class="codeBlock"><div>${h(match?.[1]||'程式碼')}${button('copyCode','複製','copy','plain')}</div><pre><code>${h(code)}</code></pre></div>`;
    }
    const escaped=h(part);
    return escaped.replace(/\x60([^\n\x60]+)\x60|\*\*([^*\n]+)\*\*/g,(_,code,bold)=>
      code?'<code class="inlineCode">'+code+'</code>':'<strong>'+bold+'</strong>');
  }).join('');
}
let contextTool=false,includeUsage=true,usagePages=[null];
const tok=value=>Number.isSafeInteger(value)&&value>=0?value.toLocaleString('en-US'):'未回報';
const limitText=win=>win?.limit?tok(win.limit):'未知';
const requestName=r=>r.via_tool?'工具回傳':r.kind==='run'?'筆記核對／聯想':r.kind==='evaluate'?'RSI 實驗':r.streaming?'串流聊天':'聊天';
function usageText(r){
  return `輸入 ${tok(r.prompt)} · 輸出 ${tok(r.completion)} · 合計 ${tok(r.total)}${r.derived?'（加總）':''}`;
}
function useMeter(r){
  if(!r.window_size||!Number.isSafeInteger(r.total))return '';
  const percent=100*r.total/r.window_size;
  return `<span class="usedBar"><progress max="${r.window_size}" value="${r.total}"></progress>${percent.toFixed(1)}% / ${tok(r.window_size)}${r.source==='manual'?'（手填）':''}</span>`
}
function turnMeter(t){
  if(t.pending)return '';
  const rows=t.usage||[];
  if(!rows.length)return '<small class="noUsage">這輪沒有可用的 Token 紀錄</small>';
  return `<div class="turnMeter">${rows.map((r,i)=>`<div><span>${rows.length>1?'#'+(i+1)+'　':''}${r.via_tool?'工具回傳　':''}${usageText(r)} token</span>${useMeter(r)}</div>`).join('')}</div>`;
}
async function usageDialog(message=''){
  const response=await api('usage',{before:usagePages[usagePages.length-1]});
  const {rows,more}=response;
  const w=state.window=response.window;
  const source=w.api?'API 回報 · '+w.source:w.manual?'手動設定，API 未提供上限':'尚無可驗證的上限';
  const stamp=w.checked?'最近查詢 '+w.checked+' UTC':'尚未查詢';
  const pageButtons=(more||usagePages.length>1)?
    `<div class="meterPager">${usagePages.length>1?button('prevUsage','較新紀錄','','btn small'):''}${more?button('moreUsage','較早紀錄','','btn small','data-id="'+rows.at(-1).id+'"'):''}</div>`:'';
  const items=rows.map(r=>`<div class="usageItem">
    <div><b>${requestName(r)}</b> ${r.ok?'':tag('未完成','unsure')}<small>${h(r.stamp)} UTC</small></div>
    <div>${usageText(r)}</div>${useMeter(r)}
  </div>`).join('');
  dialog('Context 與 Token',`
    <div class="windowCard">
      <div><small>${h(state.model||'尚未設定模型')}</small>
      <h2>${limitText(w)}${w.limit?' <small>tokens</small>':''}</h2>
      <p>${h(source)}</p><small>${h(stamp)}</small></div>
      ${isReady()?button('discover','API 查詢上限','search','btn primary'):button('setup','模型設定','gear','btn')}
    </div>
    ${message?'<p class="message">'+h(message)+'</p>':''}
    ${state.demo?'':`<p class="meterHelp">只向已設定服務的模型資訊 API 查詢，不傳對話。顯示的是該服務回報的上限，Gateway 仍可能另有限制。</p>
    ${w.api?'':`<div class="manualWindow"><label class="field">手動填寫上限（選填）<input type="number" min="1" max="1000000000000" step="1" placeholder="例如 32768" id="manualLimit" value="${w.manual||''}"></label>${button('saveLimit','儲存','','btn')}</div>`}`}
    <label class="check usageCheck"><input type="checkbox" id="includeUsage" ${includeUsage?'checked':''}>串流時要求服務回報用量</label>
    <p class="meterHelp">若 Gateway 不支援 stream_options，可取消勾選。用量缺失會顯示「未回報」，不會用字元數代替。</p>
    <h3>每次請求 <small>每頁 50 筆</small></h3>
    <p class="meterHelp">百分比為單次合計除以當時的上限，不代表下輪剩餘空間。啟用工具可能有兩筆請求。「加總」表示以服務回報的輸入與輸出相加。</p>
    ${items||'<div class="empty">目前沒有用量紀錄。</div>'}${pageButtons}
  `,button('close','完成','','btn primary'),'large');
}
function updateChatOptions(){
  const streamEl=$('#stream'),toolEl=$('#contextTool');
  if(streamEl)streamEl.checked=stream;
  if(toolEl)toolEl.checked=contextTool;
  const info=$('#toolHint');
  if(info)info.hidden=!contextTool;
}

function chatTurn(t){
  return `<article class="exchange" id="turn-${t.id}">
    <div class="outgoing"><div class="userBubble">${h(t.question)}</div></div>
    <div class="incoming"><div class="assistantIcon">${icon('spark',19)}</div><div class="reply">
      <div class="replyMeta"><b>${h(state.model)}</b><small>帶入 ${t.used} 輪對話</small></div>
      ${t.pending&&state.job?.turn!==t.id?'<div class="replyText">等待佇列執行…</div>':t.pending?`<div id="liveText" class="replyText" role="status">${h(state.job?.partial||'等待回覆…')}</div>`:t.problem?
        `<div class="chatError"><p>${h(t.problem)}</p>${button('recoverChat','帶回輸入框','edit','btn small',`data-id="${t.id}"`)}</div>`:
        `<div class="replyText">${messageHTML(t.answer||'')}</div>${button('copyAnswer','複製回覆','copy','plain copyAnswer',`data-id="${t.id}"`)}`}
      ${turnMeter(t)}
    </div></div>
  </article>`;
}
function chatPage(){
  const active=state.job?.state==='running';
  const waiting=active && state.job.kind==='chat' && state.job.chat===thread?.id;
  const ready=isReady();
  const intro=ready?'選一個起點，或在下方直接輸入你的問題。':
      state.demo?'設定 Gateway 與 API Key，就能在這裡直接和自己的模型對話。':'輸入本次 API Key 後，即可開始或接續對話。';
  const main=thread?.turns.length?thread.turns.map(chatTurn).join(''):
    `<div class="hello"><div class="orb">${icon('spark',32)}</div>
        <h1>今天想聊什麼？</h1><p>${intro}</p>
        <div class="starters">${suggestions.map(([ic,name],i)=>button('starter',name,ic,'btn',`data-id="${i}"`)).join('')}</div>
      </div>`;
  const cta=(waiting?button('stopChat',state.job.stop?'停止中':'停止接收','stop','btn',state.job.stop?'disabled':''):'')+(
    !ready?button('setup',state.demo?'連接模型':'輸入金鑰','gear','btn primary'):
    button('sendChat',active||state.paused?'加入佇列':'傳送','send','btn primary'));
  return `<main class="chatMain">
   <div class="chatBar"><div><div class="chatTitle"><h2>${h(thread?.title||'新對話')}</h2>${thread?xbtn('renameSession','edit','重新命名工作階段'):''}</div>
     <small>${ready?'使用 '+h(state.model):state.demo?'尚未連接模型':'等待本次金鑰'}</small></div>
     <div class="row">${thread?xbtn('dispatch','sendPlane','下發任務')+button('tasks','任務 '+tasks().filter(t=>t.session===thread.id).length,'grid','btn small bySession'):''}${button('context','Context<span id="windowSize">'+(state.window?.limit?' · '+limitText(state.window):'')+'</span>','layers','btn small cxButton','title="查詢模型上限與每次 Token 用量"')}${thread?xbtn('downloadChat','download','匯出對話')+xbtn('deleteChat','trash','刪除對話'):''}${xbtn('chatInfo','info','對話與隱私')}</div></div>
   <section class="chatLog" id="chatLog" aria-label="對話內容"><div class="chatWidth ${!thread?.turns.length?'greeting':''}">${main}</div></section>
   <div class="composerWrap"><div class="chatWidth">
     <div class="composer"><textarea id="ask" rows="2" maxlength="8000" aria-label="聊天訊息" placeholder="輸入訊息，Shift + Enter 換行" autocomplete="off">${h(draftText())}</textarea>
     <p id="toolHint" class="toolHint" ${contextTool?'':'hidden'}>僅這次允許模型查詢已記錄的上限及本對話上一筆用量。自動關閉串流，最多兩次模型請求。</p>
     <div class="row chatControls"><div class="contextControls"><label class="check"><input type="checkbox" id="stream" ${stream?'checked':''}>串流回覆</label>
       <label class="check"><input type="checkbox" id="contextTool" ${contextTool?'checked':''} ${ready?'':'disabled'}>Context 工具</label>${state.soul?`<label class="check" title="${h(state.soul)}"><input type="checkbox" id="useSoul" ${useSoul?'checked':''}>SOUL</label>`:''}</div>
       <small id="msgSize">${draftText().length.toLocaleString()} / 8,000</small>${cta}</div></div>
     <p class="notice">${ready?'傳送至 '+h(new URL(state.url).host)+'，可能計費。':'未連線時不會傳送訊息。'} 本機保留記錄，最多帶入最近 8 輪。</p>
   </div></div></main>`;
}
function chatInfo(){
  dialog('對話與隱私',`<div class="guide">
    <h3>直接對話</h3><p>先設定模型與金鑰，再用 Enter 傳送，Shift + Enter 換行。每次傳送通常發出一次請求，勾選工具時最多兩次，可能計費。工作階段共用一個佇列，排隊時可在任務中心檢視或取消。可依服務支援情況勾選串流回覆。</p>
    ${!state.demo?`<div class="endpoint"><b>${h(state.model)}</b><small>${h(state.url)}</small></div>`:''}
    <h3>這一輪會帶哪些資料？</h3><p>只帶入這段對話最近 8 輪成功問答，連本次問題共最多 16,000 字。過長的歷史會從最舊的整輪開始略去。其他對話、筆記和實驗資料都不會自動傳送。勾選 SOUL 時，會另外送出模型設定選定的角色檔。</p>
    <h3>歷史紀錄</h3><p>問答明文存在本機，依模型與網址分開。按垃圾桶按鈕可刪除本機對話。刪除不影響已送往服務的資料。停止接收無法保證停止上游計費。</p>
    <p>勾選 Context 工具可允許模型唯讀查詢已記錄的上限與前一次請求用量。支援工具的模型會自行決定是否呼叫。它不會執行指令、讀取電腦檔案或調用 Skill。</p></div>`,button('close','知道了','','btn primary'));
}
function fillChat(text){
  const field=$('#ask');
  if(!field)return;
  field.value=text;
  drafts.set(currentDraftKey(),text);
  $('#msgSize').textContent=text.length.toLocaleString()+' / 8,000';
  field.focus();
}
function chatBottom(){
  const log=$('#chatLog');
  if(log)log.scrollTop=log.scrollHeight;
}
async function sendMessage(){
  if(sending||page!=='chat'||modal.open)return;
  if(!isReady()){setup();return}
  const area=$('#ask');
  const text=area.value.trim();
  if(!text){area.focus();return}
  const dk=currentDraftKey();
  sending=true;area.readOnly=true;
  try{
    const r=await api('send',{id:thread?.id||null,last:thread?.last||0,text,send:true,soul:useSoul&&state.soul||'',stream,contextTool,includeUsage,queue:true});
    contextTool=false;
    drafts.delete(dk);
    area.value='';
    startBlank=false;
    chatFilter='';
    await refresh({id:r.id,reset:true});
    $('#ask')?.focus({preventScroll:true});
  }finally{
    sending=false;
    area.readOnly=false;
  }
}
function live(j){
  const panel=$('#liveText');
  if(!panel||j.chat!==thread?.id||page!=='chat')return;
  const log=$('#chatLog'), stick=log.scrollTop+log.clientHeight>=log.scrollHeight-80;
  const out=j.stop?'正在停止接收…':j.partial||'等待回覆…';
  if(panel.textContent!==out)panel.textContent=out;
  if(stick)chatBottom();
}
async function copyPlain(text){
  if(!text)return;
  try{await navigator.clipboard.writeText(text);toast('已複製。')}
  catch{dialog('複製文字','<label class="field">請選取文字後複製<textarea id="toCopy" readonly rows="7">'+h(text)+'</textarea></label>');$('#toCopy').select()}
}
function downloadMD(name,body){
  const link=document.createElement('a'), url=URL.createObjectURL(new Blob([body],{type:'text/markdown;charset=utf-8'}));
  link.href=url;link.download=name;document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function chatExport(){
  const indent=t=>t.split(/\r?\n/).map(line=>'    '+line).join('\n');
  const turns=thread.turns.map(t=>'## 我\n\n'+indent(t.question)+'\n\n## 模型\n\n'+indent(t.answer||t.problem||'尚未完成'));
  downloadMD('chat-'+thread.id+'.md','# Hybrid Notes\n\n'+indent(state.model)+'\n\n'+turns.join('\n\n')+'\n');
}

function render(reset=false){
  if(globalThis.history?.replaceState){
    globalThis.history.replaceState(null,'',page==='chat'?'#chat':'#'+page);
  }
  renderBar();
  const oldY=$('aside .scroll')?.scrollTop||0;
  if(page==='tasks'){
    const panelY=$('.detailBody')?.scrollTop||0, listY=$('#taskList')?.scrollTop||0;
    const mainY=$('.taskMain')?.scrollTop||0;
    root.innerHTML=sessionSide()+board();
    sessionIndex();
    $('#threadList').scrollTop=oldY;
    if(!reset){
      $('#taskList').scrollTop=listY;
      if($('.detailBody'))$('.detailBody').scrollTop=panelY;
      $('.taskMain').scrollTop=mainY;
    }
    document.title='任務中心 · Hybrid Notes';return;
  }
  if(page==='chat'){
    root.innerHTML=chatSidebar()+chatPage();
    chatIndex();chatBottom();$('#threadList').scrollTop=oldY;
    document.title='LLM 對話 · Hybrid Notes';
    return;
  }
  const scroll=$('main')?.scrollTop||0;
  const y=$('aside .scroll')?.scrollTop||0;
  root.innerHTML=(page==='history'?'':sidebar())+`<main><div class="content ${page}">${page==='notes'?work():page==='lab'?lab():historyPage()}</div></main>`;
  if(page==='notes')noteList();
  if($('aside .scroll'))$('aside .scroll').scrollTop=y;
  $('main').scrollTop=reset?0:scroll;
  document.title=(page==='notes'?note?.doc.title||'筆記工作區':page==='lab'?'RSI 實驗室':'版本紀錄')+' · Hybrid Notes';
}
async function refresh({id=null,reset=false,fresh=false}={}){
  const request=++seq;
  const next=await api('state');
  if(request!==seq)return;
  const changed=state.model!==next.model||state.url!==next.url||state.demo!==next.demo;
  state=next;indexSessions();
  if(changed){clearFilters();sessionId=0;thread=null;startBlank=false;chatFilter='';stream=false;contextTool=false;note=null;trial=null}
  if(changed&&state.workspace){
    const view=previousView();
    if(sessionBy(view.sessionId))sessionId=view.sessionId;
    if(taskBy(view.chosen))chosen=view.chosen;
    if(page==='chat'&&!id&&sessionBy(view.thread))id=view.thread;
    if(page==='chat'&&!id&&view.startBlank)startBlank=true;
  }
  if(sessionId&&!sessionBy(sessionId))sessionId=0;
  if(page==='chat'){
    let target=id??thread?.id;
    if(!sessionBy(target))
      target=startBlank?null:state.chats?.[0]?.id;
    const selection=target?await api('thread',{id:target}):null;
    if(request!==seq)return;
    thread=selection;rememberView();
  }else if(page==='notes'){
    let target=id||(!fresh&&note?.id);
    if(!state.notes.find(x=>x.id===target))target=state.notes[0]?.id;
    const result=target?await api('note',{id:target}):null;
    if(request!==seq)return;
    note=result;
  }else if(page==='lab'){
    const sel=state.trials.find(t=>t.id===(id||(!fresh&&trial?.id)))||state.trials[0];
    const result=sel?{...await api('trial',{id:sel.id}),...sel}:null;
    if(request!==seq)return;
    trial=result;
  }
  render(reset);
  track(state.job);
  if(page==='tasks')await loadDetail();
  if(state.job?.state==='error'&&showIdle&&!state.job.stop) toast(state.job.error,true);
  if(state.warning)toast(state.warning,true);
  showIdle=false;
}
function hideTask(){
  mobileDetail=false;
  $('.inspector')?.classList.remove('isOpen');
  if($('.detailShade'))$('.detailShade').hidden=true;
}
function hideDrawer(){
  document.body.classList.remove("drawer");$("#mobileShade").hidden=true
}
function resetView(){
  note=null;trial=null;thread=null;if(page!=='chat'&&page!=='tasks')page='notes';filter='all';search='';focusSource=0;tab='checks';hideDrawer();
}
function dialog(title,body,foot='',cls=''){
  modal.className=cls;
  modal.innerHTML=`<div class="dialogHead"><h2 id="modal-title">${h(title)}</h2>${xbtn('close','close','關閉')}</div>
     <div class="dialogBody">${body}<p class="message error" id="modal-error" role="alert" hidden></p></div>${foot?`<div class="dialogFoot">${foot}</div>`:''}`;
  if(!modal.open)modal.showModal();
  $('.dialogBody').scrollTop=0;
}
const cancelBtn=()=>button('close','取消');
function mode(){
  dialog('切換工作區',`<div class="choices">
    ${button('toDemo',`<div><b>離線示範</b><small>內建範例採用固定回覆，其他筆記存為本機草稿。</small></div>${state.demo?icon('check'):''}`,'monitor','choice '+(state.demo?'active':''))}
    ${button('toLive',`<div><b>${h(state.model||'模型工作區')}</b><small>${h(state.url||'設定 Gateway，使用自己的模型核對筆記。')}</small></div>${state.demo?'':icon('check')}`,'layers','choice '+(state.demo?'':'active'))}
    </div><p>兩個工作區的筆記與實驗紀錄分開保存。</p>`,button('setup','模型設定','gear'));
}
function setup(transfer=false){
  if(!transfer)draftAfterSetup=null;
  dialog('模型設定',`
    <p class="intro">${transfer?'儲存設定後會複製目前的筆記內容，保留原始草稿。':'適用於 OpenAI 相容的 Chat Completions 服務。'}</p>
    <label class="field">Gateway 網址<input type="url" id="url" autocomplete="off" placeholder="http://127.0.0.1:8787/v1" value="${h(state.url)}"></label>
    <label class="field">模型 ID<input type="text" id="model" placeholder="填入服務提供的模型名稱" maxlength="180" autocomplete="off" value="${h(state.model)}"></label>
    <label class="field">API Key<input type="password" id="key" autocomplete="new-password" spellcheck="false" maxlength="4096" placeholder="${state.hasKey?'已載入，留空沿用相同連線的金鑰':'可先留空，傳送訊息前再輸入'}"></label>
    <label class="check editCheck"><input type="checkbox" id="saveKey" ${state.keySaved?'checked':''}>把 API Key 一併存入 .env（明文，下次啟動自動載入）</label>
    <label class="field">Gateway 憑證檔（選填，自簽或私有 CA 才需要）<input type="text" id="caFile" autocomplete="off" spellcheck="false" maxlength="1000" placeholder="例如 certs/gateway.crt" value="${h(state.ca)}"></label>
    <p class="meterHelp caPrint">${state.caPrint?'已載入，SHA-256 指紋　'+h(state.caPrint):'填執行本服務那台機器上的 .crt 路徑，不是私鑰 .key。相對路徑從專案根目錄算起。'}</p>
    <label class="field">預設 SOUL 角色<select id="soul">${soulOptions(state.soul)}</select></label>
    <p class="meterHelp" id="soulHint"></p>
    <div class="promptPair"><label class="field">模型指令預設 prompt<select id="promptChat">${promptOptions('chat',state.prompts?.chat)}</select></label>
    <label class="field">筆記核對預設 prompt<select id="promptRun">${promptOptions('run',state.prompts?.run)}</select></label></div>
    <div class="message">${icon('lock',17)}<span>設定存在 ${h(state.envFile||'.env')}。未勾選時，金鑰只留在記憶體，停止服務後清除。.env 是明文，請勿上傳或分享。遠端連線請使用 HTTPS。</span></div>`,
    (state.hasKey?button('clearKey','清除金鑰','','text left'):'')+cancelBtn()+button('saveSetup','儲存並進入工作區','','btn primary'));
  soulHint();
}
function soulHint(){
  const s=(state.souls||[]).find(x=>x.name===$('#soul').value);
  $('#soulHint').textContent=s?s.about+'（'+s.size.toLocaleString()+' 字，每次聊天都會送出並計入 Token）':'在 souls 資料夾放入 .md 檔即可選用，重新整理後生效。';
}
function editor(doc=null,creative=true){
  dialog(doc?'複製並編輯':'新增筆記',`
    <div class="row importRow">${button('import','匯入 JSON','upload','btn small')}${button('example','帶入範例','file','btn small')}
      <input id="file" type="file" accept=".json,application/json" hidden></div>
    <label class="field">筆記標題<input id="title" maxlength="100" placeholder="例如　讀書會試辦回顧" value="${h(doc?.title)}"></label>
    <label class="field"><span>資料來源 <small>每行一段原文，最多 30 段</small></span><textarea id="sources" rows="4" placeholder="貼上紀錄或資料，每段各佔一行。">${h(doc?.sources.join('\n'))}</textarea></label>
    <label class="field"><span>待核對命題 <small>每行一項，最多 12 項</small></span><textarea id="claims" rows="3" placeholder="填入想用原文核對的說法。">${h(doc?.claims.join('\n'))}</textarea></label>
    <label class="check editCheck"><input type="checkbox" id="creative" ${creative?'checked':''}>加入延伸聯想 · 類比與替代解釋</label>
    <p>${state.demo?'離線示範僅能核對內建範例。自訂內容會保留在離線區，可再複製到模型工作區。':'先儲存筆記，開始核對前會請你確認模型與請求數。'}</p>`,cancelBtn()+button('saveNote','儲存筆記','check','btn primary'),'large');
  $('#title').focus();
}
function help(){
  dialog('使用指南',`<div class="guide">
      <h3>01　先看離線示範</h3><p>按上方工作區選單可隨時切換。示範使用固定回覆，不會連線。選「圖書館開放計畫」可以試續跑。</p>
      <h3>02　連接自己的模型</h3><p>在模型設定填入 Gateway 網址、模型 ID 和 API Key。確認下發的任務會在輪到時送到模型，對話會依工作階段分開。請先移除筆記中的敏感內容。</p>
      <h3>03　逐項核對</h3><p>新增筆記時每行放一段資料或一項命題。點擊 S1 等引用編號可定位原文。覆蓋率只計算已作答項目，請人工判斷結果，勾選已覆核的項目。</p>
      <h3>04　改善提示規則</h3><p>在 RSI 實驗室檢視開發題與保留題的成績。每次比較一條規則，人工作出採用決定。版本紀錄可回滾，舊筆記保有建立時的規則。</p>
      <p>在 LLM 對話分頁可直接傳送文字。按 / 搜尋筆記或對話，Esc 關閉對話框。請在終端機按 Ctrl+C 停止服務。</p></div>`,button('close','知道了','','btn primary'));
}
function preflight(action){
  const run=action==='run', count=run?remainingCalls():7;
  const body=run?`「${h(note.doc.title)}」的資料來源、未答命題${note.creative?'與聯想需要的核對資料':''}`:'開發題、保留題和提示規則，不會傳送日常筆記';
  const need=!state.demo&&!state.hasKey;
  if(need){setup();return}
  const previous=tasks().find(t=>t.state==='draft'&&(run?t.note===note.id:t.kind==='evaluate'));
  const target=sessionId||previous?.session;
  const options=sessions().map(s=>'<option value="'+s.id+'" '+(s.id===target?'selected':'')+'>'+h(s.title)+'</option>').join('');
  const assign='<label class="field">所屬工作階段<select id="preflightSession"><option value="">未指定</option>'+options+'</select></label>';
  const pick=run&&!state.demo?'<label class="field">核對 prompt<select id="preflightPrompt">'+promptOptions('run',state.prompts?.run)+'</select></label>':'';
  dialog(run?'確認核對筆記':'確認執行實驗',assign+pick+(state.demo?
    `<p>示範將使用預設回覆，不會傳送資料或消耗 API 額度。${run?'':'示範分數僅用來展示版本比較。'}</p>`:
    `<p class="intro">這次會傳送${body}。</p>
     <div class="endpoint"><b>${h(state.model)}</b><small>${h(state.url)}</small></div>
     <p>本輪最多發送 <b>${count} 次</b>請求，可能產生費用。</p>`),
    cancelBtn()+button(run?'goRun':'goEval',run?'確認核對':'開始實驗','play','btn primary'));
}
function progress(j){
  const box=$('#running');
  box.hidden=true;
  if(!j||j.state!=='running')return;
  if(page==='tasks'){
    if(chosen===j.id){
      if($('#taskStage'))$('#taskStage').textContent=(j.stop?'停止中':j.stage)+' · '+j.step+' / '+j.total;
      if($('#taskLive')&&j.partial)$('#taskLive').textContent=j.partial;
    }
    return;
  }
  if(page==='chat'){
    if(j.kind==='chat'&&thread?.id===j.chat)live(j);
    return;
  }
  box.hidden=false;
  box.innerHTML='<span class="spinner"></span><b>'+h(j.stage)+' · '+j.step+' / '+j.total+'</b>'+
    button('tasks','查看佇列','right','text');
}
function track(j){
  clearTimeout(watch);
  jobID=j?.id||'';progress(j);
  watch=setTimeout(poll,j?.state==='running'?(j.stream?250:650):3800);
}
async function poll(){
  const request=seq, old=state.job;
  try{
    const {job:j,pulse,changed}=await api('progress');
    if(changed&&request===seq){
      if(busy||sending||modal.open){track(old);return}
      await refresh();toast('工作區已更新。');return;
    }
    if(request!==seq)return;
    if(busy||sending){track(old);return}
    if(pulse!==state.pulse||j?.id!==old?.id||j?.state!==old?.state){
      const typing=document.activeElement, field=['ask','taskQuery','query'].includes(typing?.id)?typing.id:'';
      const pos=typing?.selectionStart,end=typing?.selectionEnd;
      const log=$('#chatLog');
      const keep=log&&log.scrollTop+log.clientHeight<log.scrollHeight-90?log.scrollTop:null;
      const same=page==='lab'&&j?.kind==='evaluate'&&j?.state==='done'&&j?.id===old?.id;
      await refresh({id:same?j.result:null});
      if(field&&!modal.open&&$('#'+field)){
        $('#'+field).focus({preventScroll:true});
        if(pos!=null)$('#'+field).setSelectionRange(pos,end);
      }
      if(keep!==null&&$('#chatLog'))$('#chatLog').scrollTop=keep;
      if(j?.state==='error'&&!j.stop&&old?.state==='running')toast(j.error,true);
    }else{
      state.job=j;track(j);
    }
  }catch(e){
    $('#running').hidden=true;warn(e);
    clearTimeout(watch);watch=setTimeout(poll,6000);
  }
}
async function start(a){
  const r=await api(a,{id:note?.id,session:Number($('#preflightSession').value)||null,confirm:true,queue:true,prompt:a==='run'&&!state.demo?$('#preflightPrompt').value:'',count:a==='run'?remainingCalls():7});
  modal.close();await refresh();
  if(state.paused||state.job?.id!==r.id)toast('已加入任務佇列。');
}
async function saveNew(doc,creative){
  const {id}=await api('create',{doc,creative});
  modal.close();page='notes';resetView();await refresh({id,reset:true});
  toast('筆記已儲存，相同內容會沿用既有進度。');
}
async function jump(fresh=true){
  modal.close();resetView();
  await refresh({fresh,reset:true});
}
function getDoc(){
  const parts=s=>$(s).value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  return {title:$('#title').value.trim(),sources:parts('#sources'),claims:parts('#claims')}
}
async function refreshChatFromBoard(){
  const id=page==='tasks'&&sessionId?sessionId:null;
  if(id)startBlank=false;
  page='chat';await refresh({id,reset:true});
}
async function action(a,id,el){
  switch(a){
    case 'tasks':await openSessionTasks(page==='chat'&&thread?thread.id:0);break;
    case 'allTasks':case 'sessionTasks':case 'detailSession':await openSessionTasks(id);break;
    case 'sessionChat':await showResult({kind:'chat',session:sessionId});break;
    case 'createSession':hideDrawer();sessionEditor();break;
    case 'renameSession':sessionEditor(page==='chat'?thread.id:sessionId);break;
    case 'saveSession':{
      const r=await api(id?'session_rename':'session_create',{id,title:$('#sessionName').value.trim()});
      chatFilter='';modal.close();
      if(page==='chat'){startBlank=false;contextTool=false;await refresh({id:r.id,reset:true})}
      else await openSessionTasks(r.id);
      break;
    }
    case 'statusFilter':
      statusFilter=el.dataset.filter===statusFilter?'':el.dataset.filter;
      updateList();break;
    case 'clearTaskFilters':
      clearFilters();$('#taskQuery').value='';$('#taskType').value='';updateList();break;
    case 'selectTask':
      chosen=el.dataset.job;detail=null;mobileDetail=true;
      $$('.taskEntry').forEach(row=>{
        const active=row.dataset.job===chosen;
        row.classList.toggle('picked',active);row.setAttribute('aria-pressed',String(active));
      });
      $('.detailShade').hidden=false;$('.inspector').classList.add('isOpen');$('#taskDetail').innerHTML=taskPanel();
      await loadDetail();break;
    case 'hideTask':hideTask();break;
    case 'refreshTask':await refresh();toast('任務狀態已更新。');break;
    case 'dispatch':jobForm();break;
    case 'reviewTask':if(detail?.id===chosen)jobForm(detail);break;
    case 'submitJob':case 'submitDraft':await submitJob(a==='submitDraft');break;
    case 'gotoNotes':modal.close();page='notes';await refresh({reset:true});break;
    case 'pauseQueue':
      await api('pause',{paused:!state.paused});await refresh();
      toast(state.paused?'已暫停。執行中的任務會繼續完成。':'已恢復佇列。');break;
    case 'cancelSelected':await api('cancel',{job:chosen});await refresh();break;
    case 'result':await showResult(taskBy(chosen));break;
    case 'copyTask':await copyPlain(detail?.answer);break;
    case 'discardDraft':dialog('刪除待下發任務？','<p>只移除這筆待下發的任務，保留工作階段和筆記。</p>',cancelBtn()+button('confirmDiscard','確認刪除','trash','btn danger','data-job="'+chosen+'"'));break;
    case 'confirmDiscard':await api('discard',{job:el.dataset.job});modal.close();mobileDetail=false;await refresh();break;
    case 'drawer':document.body.classList.add('drawer');$('#mobileShade').hidden=false;break;
    case 'newThread':
      contextTool=false;thread=null;startBlank=true;chatFilter='';hideDrawer();await refresh({reset:true});
      $('#ask')?.focus();break;
    case 'openThread':
      contextTool=false;startBlank=false;hideDrawer();await refresh({id,reset:true});break;
    case 'context':usagePages=[null];await usageDialog();break;
    case 'moreUsage':usagePages.push(id);await usageDialog();break;
    case 'prevUsage':usagePages.pop();await usageDialog();break;
    case 'discover':{
      el.textContent='查詢中…';el.disabled=true;
      try{
        const r=await api('discover',{confirm:true});
        const caption=r.window.api?'已取得模型回報的上限。':r.matched?'已找到對應模型，但服務未回報 context 上限。':'沒有取得對應模型的資料，請確認服務是否支援模型資訊 API。';
        if(modal.open)await usageDialog(caption);
        if($('#windowSize'))$('#windowSize').textContent=r.window.limit?' · '+limitText(r.window):'';
      }finally{el.disabled=false;el.textContent='API 查詢上限'}
      break;
    }
    case 'saveLimit':{
      const input=$('#manualLimit');
      if(!input.checkValidity()){input.reportValidity();break}
      const r=await api('manual',{limit:input.value===''?null:Number(input.value)});
      if($('#windowSize'))$('#windowSize').textContent=r.window.limit?' · '+limitText(r.window):'';
      await usageDialog(r.window.limit?'已設定。只影響之後請求的用量比例。':'已移除手動設定。');break;
    }
    case 'chatInfo':chatInfo();break;
    case 'starter':fillChat(suggestions[id][2]);break;
    case 'recoverChat':fillChat(thread.turns.find(t=>t.id===id).question);break;
    case 'sendChat':await sendMessage();break;
    case 'stopChat':
      await api('cancel',{job:jobID});
      el.disabled=true;el.textContent='停止中';break;
    case 'copyCode':await copyPlain(el.closest('.codeBlock').querySelector('code').textContent);break;
    case 'copyAnswer':await copyPlain(thread.turns.find(t=>t.id===id).answer);break;
    case 'downloadChat':chatExport();break;
    case 'deleteChat':
      dialog('刪除這段對話？','<p>將從本機刪除「'+h(thread.title)+'」的工作階段、所有問答和模型指令任務。筆記及實驗會保留。這項操作無法復原。已送到模型服務的資料不受影響。</p>',
             cancelBtn()+button('confirmRemove','確認刪除','trash','btn danger'));break;
    case 'confirmRemove':
      await api('remove_thread',{id:thread.id,last:thread.last,confirm:true});
      drafts.delete(currentDraftKey());modal.close();thread=null;startBlank=false;
      await refresh({reset:true});toast('已刪除這段本機對話。');break;
    case 'chat':
      contextTool=false;hideDrawer();await refreshChatFromBoard();break;
    case 'notes':case 'lab':case 'history':
      page=a;hideDrawer();focusSource=0;await refresh({reset:true});break;
    case 'openNote':case 'trial':
      hideDrawer();tab='checks';focusSource=0;await refresh({id,reset:true});break;
    case 'ideas':case 'checks':
      tab=a;focusSource=0;render();break;
    case 'source':case 'unselect':{
      const fromSource=el.classList.contains("source");
      focusSource=focusSource===id?0:id;
      render();
      if(focusSource){
        const target=fromSource?$('.claim.highlight'):$('.source.picked');
        if(target)target.scrollIntoView({behavior:'smooth',block:'nearest'});
      }
      break;
    }
    case 'mode':mode();break;
    case 'toDemo':case 'toLive':{
      const demo=a==='toDemo';
      if(demo===state.demo){modal.close();break}
      if(!demo&&!state.url){setup();break}
      await api('switch',{demo});await jump();break;
    }
    case 'new':editor();break;
    case 'copy':editor(note.doc,note.creative);break;
    case 'import':$('#file').click();break;
    case 'example':{
      const d=state.example;
      for(const k of ['title','sources','claims'])$('#'+k).value=Array.isArray(d[k])?d[k].join('\n'):d[k];
      break;
    }
    case 'saveNote':await saveNew(getDoc(),$('#creative').checked);break;
    case 'clearKey':await api('clear');modal.close();await refresh();toast('API Key 已從記憶體與 .env 清除。');break;
    case 'transfer':draftAfterSetup={doc:note.doc,creative:note.creative};setup(true);break;
    case 'setup':
      if(modal.open&&modal.classList.contains('jobForm')&&!state.demo){
        returnToJob={...jobInputs(),id:editTask?.id,state:editTask?.state,note:Number($('#jobNote').value),
          url:state.url,model:state.model,name:$('#newSessionTitle').value};
      }
      setup();break;
    case 'saveSetup':{
      const key=$('#key').value.trim();
      await api('configure',{url:$('#url').value.trim(),model:$('#model').value.trim(),key,reuse:state.hasKey&&!key,
        saveKey:$('#saveKey').checked===true,ca:$('#caFile').value.trim(),soul:$('#soul').value,prompts:{chat:$('#promptChat').value,run:$('#promptRun').value}});
      $('#key').value='';
      const copy=draftAfterSetup, back=returnToJob;draftAfterSetup=null;returnToJob=null;
      const unsent=page==='chat' && (state.demo||!thread)&&!copy?draftText():'';
      const oldKey=currentDraftKey();
      if(!copy && !state.demo && $('#url')?.value?.trim()===state.url && $('#model')?.value?.trim()===state.model){
        modal.close();await refresh();
      }else{await jump()}
      if(unsent&&page==='chat'&&oldKey!==currentDraftKey()){
        drafts.delete(oldKey);thread=null;startBlank=true;render();fillChat(unsent);
      }
      if(back&&back.url===state.url&&back.model===state.model&&!state.demo){
        jobForm(back);$('#newSessionTitle').value=back.name;break;
      }
      if(copy)await saveNew(copy.doc,copy.creative);
      else toast('模型設定已儲存，尚未送出請求。');
      break;
    }
    case 'close':modal.close();break;
    case 'help':help();break;
    case 'run':case 'evaluate':preflight(a);break;
    case 'goRun':await start('run');break;
    case 'goEval':await start('evaluate');break;
    case 'cancelJob':await api('cancel',{job:jobID});break;
    case 'export':{
      const {text}=await api('export',{id:note.id});
      downloadMD((state.demo?'demo-':'')+'note-'+note.id+'.md',text);break;
    }
    case 'apply':case 'rollback':{
      const approve=a==='apply';
      dialog(approve?'核准新規則':'回滾規則',`<p>${approve?'將在目前版本加入「'+h(titles[trial.card])+'」。':'將從 v'+state.version+' 回到上一版。'}只會影響之後建立的筆記，既有筆記不變。</p>${state.demo?'<p>這項變更只套用到離線示範區。</p>':''}`,cancelBtn()+button(approve?'goApply':'goRollback',approve?'確認套用':'確認回滾','check','btn primary'));break;
    }
    case 'goApply':case 'goRollback':{
      const op=a==='goApply'?'apply':'rollback';
      const r=await api(op,{id:trial?.id,version:state.version,confirm:true});
      modal.close();await refresh();toast('已切換到 v'+r.version+'。');break;
    }
  }
}
document.addEventListener('click',async e=>{
  if(e.target===$('#mobileShade'))hideDrawer();
  const el=e.target.closest('[data-a]');
  if(!el||busy)return;
  busy=true;
  try{await action(el.dataset.a, Number(el.dataset.id||0), el)}
  catch(e){warn(e)}finally{busy=false}
});
document.addEventListener('input',e=>{
  if(e.target.id==='query'){
    if(page==='chat'||page==='tasks'){chatFilter=e.target.value;chatIndex()}
    else{search=e.target.value;noteList()}
  }
  if(e.target.id==='taskQuery'){taskQuery=e.target.value;updateList()}
  if(e.target.id==='ask'){
    const value=e.target.value;
    drafts.set(currentDraftKey(),value);
    $('#msgSize').textContent=value.length.toLocaleString()+' / 8,000';
  }
});
document.addEventListener('change',async e=>{
  const el=e.target;
  try{
    if(el.id==='taskType'){typeFilter=el.value;updateList()}
    if(el.id==='jobTemplate')applyTemplate(el.value);
    if(el.id==='jobTool'&&el.checked)$('#jobStream').checked=false;
    if(el.id==='jobStream'&&el.checked)$('#jobTool').checked=false;
    if(el.name==='dispatchKind'){$('#jobTool').checked=false;$('#jobStream').checked=false}
    if(el.name==='dispatchKind'||['dispatchSession','jobNote','jobStream','jobTool'].includes(el.id))updateJobForm();
    if(el.id==='stream'){stream=el.checked;if(stream)contextTool=false;updateChatOptions()}
    if(el.id==='contextTool'){contextTool=el.checked;if(contextTool)stream=false;updateChatOptions()}
    if(el.id==='useSoul')useSoul=el.checked;
    if(el.id==='soul')soulHint();
    if(el.id==='includeUsage')includeUsage=el.checked;
    if(el.id==='filter'){filter=el.value;noteList()}
    if(el.classList.contains('mark')){
      el.disabled=true;
      const id=note.id, c=Number(el.dataset.id),value=el.checked;
      await api('mark',{id,claim:c,value});
      if(note?.id===id && page==='notes'){
        await refresh();$('.mark[data-id="'+c+'"]')?.focus({preventScroll:true});
      }
    }
    if(el.id==='file'&&el.files.length){
      const file=el.files[0];el.value='';
      if(file.size>131072)throw Error('JSON 上限為 128 KiB。');
      const doc=await api('import',{text:await file.text()});
      if(!modal.open||!$('#title'))return;
      for(const k of ['title','sources','claims'])$('#'+k).value=Array.isArray(doc[k])?doc[k].join('\n'):doc[k];
      $('#modal-error').hidden=true;
    }
  }catch(e){if(el.classList.contains('mark')){el.checked=!el.checked;el.disabled=false}warn(e)}
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!modal.open){
    hideDrawer();hideTask();
  }
  if(e.key==='Enter'&&e.target.id==='sessionName'&&!e.isComposing&&!e.repeat){
    e.preventDefault();$('[data-a="saveSession"]')?.click();return;
  }
  if(page==='chat' && e.target.id==='ask' && e.key==='Enter' && !e.shiftKey && !e.isComposing && e.keyCode!==229){
    e.preventDefault();
    if(!e.repeat&&!busy&&!sending){
      if(!isReady())setup();
      else $('[data-a="sendChat"]')?.click();
    }
    return;
  }
  if(e.key==='/'&&!modal.open&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&$('#query')&&!['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)){
    e.preventDefault();if(innerWidth<=900){document.body.classList.add('drawer');$('#mobileShade').hidden=false}
    $('#query').focus();
  }
});
modal.addEventListener('close',()=>{if(!modal.open){modal.innerHTML='';draftAfterSetup=null;returnToJob=null;editTask=null}});
refresh().catch(e=>{root.innerHTML='<p class="empty">'+h(e.message)+'</p>';warn(e)});

})();
