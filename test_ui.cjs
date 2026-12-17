/* Optional Node.js tests for UI view functions. They do not need a graphical browser. */
const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const path = require('node:path');
const fs = require('node:fs');
const orig = fs.readFileSync(path.join(__dirname,'ui','app.js'),'utf8');
const input = {
  rev:'demo',demo:true,model:'',url:'',hasKey:false,version:0,active:[],cards:{unknown:'規則內容'},
  notes:[{id:4,title:'讀書會',done:2,total:3,calls:1,marked:0,problem:false}],
  trials:[],history:[],job:null,warning:'',example:{title:'讀書會',claims:['甲','乙','丙'],sources:['資料一','資料二']}
};
const note = {id:4,doc:input.example,rows:[{id:1,label:'支持',refs:[1]},{id:2,label:'不足',refs:[]}],
  marked:[],version:0,creative:false,sample:true,ideas:[]};
function run(name,code) {
  test(name,async()=>{
    const calls=[], nodes={};
    const node=selector=>nodes[selector]??={
      innerHTML:'',value:'',querySelector:node,classList:{add(){},remove(){},contains(){return false}},
      addEventListener(){},focus(){},showModal(){this.open=true},close(){this.open=false},
      append(){},scrollIntoView(){},click(){this.clicked=true},remove(){}
    };
    const doc={querySelector:node,querySelectorAll(){return []},addEventListener(name,cb){this[name]=cb},createElement:node,body:node('body')};
    const ctx=vm.createContext({
      sessionStorage:{values:{},getItem(k){return this.values[k]},setItem(k,v){this.values[k]=v}},
      document:doc, input:structuredClone(input), fixture:structuredClone(note), assert,calls,node,
      top:Object.freeze({}), setTimeout(){},clearTimeout(){}, console, Blob, URL,
      fetch:async(url,options)=>{
        const data=JSON.parse(options.body);
        calls.push({url,data});
        const results={'/api/task':ctx.details?.[data.job],'/api/pause':{},'/api/cancel':{},
          '/api/draft':ctx.queued,'/api/enqueue':ctx.queued,'/api/session_create':{id:7},'/api/session_rename':{id:data.id},
          '/api/usage':ctx.usageData,'/api/discover':ctx.probe,'/api/mark':{},'/api/state':ctx.input,'/api/note':ctx.fixture,'/api/create':{id:4},
          '/api/send':{id:10,turn:22},'/api/thread':ctx.currentThread,'/api/remove_thread':{},'/api/export':{text:'Markdown'},'/api/configure':{},'/api/trial':ctx.currentTrial};
        assert.ok(url in results,url);
        return {ok:true,json:async()=>results[url]};
      }
    });
    const src=orig.slice(0,orig.indexOf('refresh().catch('));
    const result=src.replace('(()=>{','(async()=>{')+'\n await refresh();\n'+code+'\n})();';
    await vm.runInContext(result,ctx);
  });
}
run("筆記、覆蓋率與來源",`
  assert.match(root.innerHTML,/讀書會/);
  assert.match(root.innerHTML,/67%/);
  assert.match(root.innerHTML,/C03/);
  assert.match(root.innerHTML,/繼續核對/);
  assert.match(root.innerHTML,/資料一/);
  await action('source',1,node('a'));
  assert.match(root.innerHTML,/source picked/);
  assert.match(root.innerHTML,/claim .*highlight/);
  await action('ideas');
  assert.match(root.innerHTML,/只核對命題/);
  await action('checks'); await action('run');
  assert.match(modal.innerHTML,/確認核對/);
`);
run("不把使用者內容當標記執行",`
  note.doc.title='<img src=x onerror="oops">';
  note.doc.sources[0]='</button><script>oops</script>';
  render();
  assert.ok(root.innerHTML.includes('&lt;img'));
  assert.ok(!root.innerHTML.includes('<script>'));
  await action('copy');
  assert.ok(!modal.innerHTML.includes('</button><script>'));
`);
run("搜尋、編輯、重新開啟及匯出",`
  search='讀書';noteList();assert.match(node('#noteList').innerHTML,/讀書會/);
  filter='done';noteList();assert.match(node('#noteList').innerHTML,/沒有符合/);
  await action('new');await action('example');
  await action('saveNote');
  const req=calls.find(x=>x.url==='/api/create');
  assert.equal(req.data.doc.title,'讀書會');
  assert.equal(req.data.doc.claims.length,3);
  await action('export');
  assert.equal(node('a').download,'demo-note-4.md');
  assert.ok(node('a').clicked);
`);
run("實驗分數、審核與回滾按鈕",`
  input.trials=[{id:1,base:0,card:'unknown',passed:true,current:true}];
  globalThis.currentTrial={results:[0,1].map(x=>({title:'問卷',before:[false],after:[true],old_rows:[],new_rows:[{id:1,label:'支持',refs:[1]}]}))};
  await action('lab');assert.match(root.innerHTML,/核准並套用/);
  await action('apply');assert.match(modal.innerHTML,/確認套用/);
  modal.close();input.version=1;input.active=['unknown'];
  await action('history');assert.match(root.innerHTML,/目前版本 v1/);
  await action('rollback');assert.match(modal.innerHTML,/確認回滾/);
`);
run("模型設定欄、要求確認與連線資訊",`
  await action('setup');assert.match(modal.innerHTML,/type="password"/);
  node('#key').value='fake-for-tests';node('#url').value='http://127.0.0.1:8787/v1';node('#model').value='mock';
  input.demo=false;input.model='mock';input.hasKey=true;input.url=node('#url').value;
  await action('saveSetup');assert.equal(node('#key').value,'');
  assert.ok(calls.some(x=>x.url==='/api/configure'&&x.data.model==='mock'));
  await action('run');assert.match(modal.innerHTML,/1 次/);
  assert.ok(!modal.innerHTML.includes('fake-for-tests'));
  await action('evaluate');assert.match(modal.innerHTML,/7 次/);
`);
run("聊天入口與未連線的設定提示",`
  await action('chat');
  assert.match(root.innerHTML,/今天想聊什麼/);
  assert.match(root.innerHTML,/連接模型/);
  assert.match(node('#bar').innerHTML,/LLM 對話/);
  await action('starter',1);
  assert.match(node('#ask').value,/SQLite/);
  await action('sendChat');
  assert.ok(modal.open);
  assert.equal(calls.some(c=>c.url==='/api/send'),false);
`);
run("聊天傳送、續接、匯出與另開新對話",`
  input.demo=false;input.hasKey=true;input.url='http://127.0.0.1:8787/v1/chat/completions';
  input.model='tiny';input.chats=[{id:10,count:1,updated:'2026-10-22',title:'測試'}];
  globalThis.currentThread={id:10,last:21,title:'測試',turns:[
    {id:21,question:'提問',answer:'一般回答',used:0}]};
  await action('chat');
  assert.match(root.innerHTML,/一般回答/);
  fillChat('再說明一次');
  stream=true;
  await action('sendChat');
  const send=calls.find(c=>c.url==='/api/send');
  assert.equal(send.data.text,'再說明一次');
  assert.equal(send.data.id,10);
  assert.equal(send.data.stream,true);
  assert.equal(send.data.last,21);
  await action('downloadChat');
  assert.equal(node('a').download,'chat-10.md');
  await action('deleteChat');
  assert.match(modal.innerHTML,/確認刪除/);
  assert.equal(calls.some(c=>c.url==='/api/remove_thread'),false);
  modal.close();
  await action('newThread');
  assert.equal(thread,null);
  assert.doesNotMatch(root.innerHTML,/一般回答/);
`);
run("聊天文字與程式碼只顯示內容",`
  const text=messageHTML('**主題**<img onerror="error">\\n' + String.fromCharCode(96).repeat(3)+'html\\n<script>1</script>'+String.fromCharCode(96).repeat(3));
  assert.match(text,/&lt;script&gt;/);
  assert.match(text,/&lt;img/);
  assert.match(text,/codeBlock/);
  assert.match(text,/<strong>主題<.strong>/);
  assert.doesNotMatch(text,/<img|<script/);
`);
run("中文組字與換行不會提早送出",`
  input.demo=false;input.hasKey=true;input.url='http://127.0.0.1:8787/v1';input.model='tiny';
  await action('chat');
  const sendBtn=node('[data-a="sendChat"]');
  const press={key:'Enter',keyCode:13,target:{id:'ask'},preventDefault(){}};
  document.keydown({...press,isComposing:true});
  document.keydown({...press,keyCode:229});
  document.keydown({...press,shiftKey:true});
  assert.equal(sendBtn.clicked,undefined);
  document.keydown(press);
  assert.equal(sendBtn.clicked,true);
`);
run("草稿與其他對話分開保存",`
  input.demo=false;input.hasKey=true;input.url='https://mock.invalid/v1';input.model='tiny';
  input.chats=[{id:10,count:1,title:'主題',updated:'2026-01-01'}];
  globalThis.currentThread={id:10,last:21,title:'主題',turns:[{id:21,question:'內容',answer:'正確',used:0}]};
  await action('chat');fillChat('未傳送的訊息');
  await action('newThread');assert.equal(draftText(),'');
  await action('openThread',10);assert.equal(draftText(),'未傳送的訊息');
  assert.ok(!calls.some(c=>c.url==='/api/send'));
`);
run("用量顯示與未回報欄位",`
  const missing={usage:[{prompt:null,completion:0,total:null}]};
  assert.match(turnMeter(missing),/輸入 未回報/);
  assert.match(turnMeter(missing),/輸出 0/);
  const measured={usage:[{prompt:1024,completion:1024,total:2048,window_size:8192,derived:1}]};
  assert.match(turnMeter(measured),/25.0%/);
  assert.match(turnMeter(measured),/2,048/);
  assert.match(turnMeter(measured),/加總/);
  measured.usage.push({via_tool:1,prompt:8,completion:2,total:10});
  assert.match(turnMeter(measured),/工具回傳/);
  assert.doesNotMatch(turnMeter(measured),/2,058/);
`);
run("查詢上限與來源顯示",`
  input.demo=false;input.hasKey=true;input.url='https://example.invalid/v1';input.model='tiny';
  globalThis.usageData={window:{},rows:[],more:false};
  await action('chat');await action('context');
  assert.match(modal.innerHTML,/API 查詢上限/);
  const win={api:32768,limit:32768,source:'models · max_model_len'};
  globalThis.usageData.window=win;
  globalThis.probe={matched:true,window:win};
  await action('discover',0,node('button'));
  assert.match(modal.innerHTML,/32,768/);
  assert.match(modal.innerHTML,/max_model_len/);
  assert.equal(calls.find(x=>x.url==='/api/discover').data.confirm,true);
  assert.equal(calls.some(x=>x.url==='/api/send'),false);
`);
run("唯讀工具單次啟用，與串流互斥",`
  input.demo=false;input.hasKey=true;input.url='https://example.invalid/v1';input.model='tiny';
  await action('chat');
  const s=node('#stream'),tool=node('#contextTool');
  s.id='stream';s.checked=true;
  await document.change({target:s});
  tool.id='contextTool';tool.checked=true;
  await document.change({target:tool});
  assert.equal(stream,false);
  assert.equal(contextTool,true);
  fillChat('用量為何？');await action('sendChat');
  assert.equal(calls.find(c=>c.url==='/api/send').data.contextTool,true);
  assert.equal(contextTool,false);
`);
const deskInput=`
  input.chats=input.sessions=[{id:7,title:'會議記錄',last:8,count:2},{id:9,title:'課程',last:1,count:1}];
  input.workspace='demo';
  const makeTask=(id,session,kind,title,state)=>({id,session,kind,title,state,created:'2026-01-04T02:00:00Z'});
  input.tasks=[
    {...makeTask('a',7,'run','核對報名數','draft'),note:4},
    {...makeTask('b',9,'chat','摘要','done'),turn:1,result:9},
    makeTask('c',7,'evaluate','分數比較','error'),
    {...makeTask('d',7,'chat','排第二','queued'),position:2},
    {...makeTask('e',9,'chat','排第一','queued'),position:1}
  ];
  globalThis.details=Object.fromEntries(input.tasks.map(t=>[t.id,t]));
  details.a.claims=['甲','乙'];details.a.rows=[{id:1,label:'支持'}];
  details.b.answer='<img src=secret>**內容**';details.b.text='問題';
  details.b.usage=[{prompt:22,completion:5,total:27}];
  await action('tasks');
`;
run("任務中心清單、順序、選取與手機詳情",deskInput+`
  assert.match(root.innerHTML,/任務中心/);
  assert.match(root.innerHTML,/20<small>%/);
  assert.equal(chosen,'e');
  assert.match(node('#taskDetail').innerHTML,/佇列第 1 項/);
  assert.match(node('#threadList').innerHTML,/會議記錄/);
  assert.ok(root.innerHTML.indexOf('排第一')<root.innerHTML.indexOf('排第二'));
  await action('selectTask',0,{dataset:{job:'a'}});
  assert.ok(mobileDetail);
  assert.ok(node('#taskDetail').innerHTML.includes("1 / 2"));
  assert.match(node('#taskDetail').innerHTML,/確認下發/);
  await action('hideTask');assert.equal(mobileDetail,false);
  assert.equal(previousView().chosen,'a');
`);
run("工作階段、搜尋與狀態篩選互不混入",deskInput+`
  await action('sessionTasks',7);
  assert.equal(taskRows().length,3);
  assert.equal(previousView().sessionId,7);
  assert.ok(!root.innerHTML.includes('排第一'));
  await action('statusFilter',0,{dataset:{filter:'issues'}});
  assert.equal(chosen,'c');
  assert.equal(taskRows().length,1);
  await action('clearTaskFilters');
  document.input({target:{id:'taskQuery',value:'報名'}});
  assert.equal(chosen,'a');
  assert.match(node('#taskList').innerHTML,/核對報名數/);
  await action('allTasks',0);
  await document.change({target:{id:'taskType',value:'chat',classList:node('any').classList}});
  assert.equal(taskRows().length,3);
`);
run("對話結果顯示用量並隔離標記",deskInput+`
  await action('selectTask',0,{dataset:{job:'b'}});
  const html=node('#taskDetail').innerHTML;
  assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img/);
  assert.match(html,/合計 27/);assert.match(html,/開啟對話/);
  globalThis.currentThread={id:9,last:1,title:'課程',turns:[{id:1,answer:'答覆',question:'題目',used:0}]};
  await action('result');
  assert.equal(page,'chat');assert.equal(thread.id,9);
  await action('tasks');assert.equal(sessionId,9);
`);
run("模型指令下發、選定工作階段與待下發草稿",deskInput+`
  input.demo=false;input.model='test';input.url='https://example.invalid/v1/chat/completions';
  input.hasKey=true;input.workspace='live';
  await action('sessionTasks',7);
  node('[name=dispatchKind]:checked').value='chat';
  node('#dispatchSession').value='7';
  await action('dispatch');
  assert.match(modal.innerHTML,/工作階段/);
  assert.match(node('#dispatchInfo').textContent,/最多 1 次/);
  node('#jobPrompt').value='整理重點';
  node('#jobTitle').value='自訂名稱';
  globalThis.queued={session:7,id:'d'};
  await action('submitJob');
  const req=calls.find(c=>c.url==='/api/enqueue').data;
  assert.equal(req.session,7);assert.equal(req.last,8);assert.equal(req.confirm,true);
  assert.equal(req.text,'整理重點');assert.equal(req.title,'自訂名稱');
  assert.equal(chosen,'d');
  await action('dispatch');await action('submitDraft');
  assert.equal(calls.find(c=>c.url==='/api/draft').data.confirm,false);
  assert.equal(calls.filter(c=>c.url==='/api/enqueue').length,1);
`);
run("離線隔離、筆記與 RSI 請求上限",deskInput+`
  input.notes[0].sample=true;
  const radio=node('[name=dispatchKind]:checked');
  radio.value='chat';await action('dispatch');
  assert.ok(node('[data-a="submitJob"]').hidden);
  assert.ok(!node('[data-a="setup"]').hidden);
  radio.value='evaluate';updateJobForm();assert.equal(jobInputs().count,7);
  assert.equal(node('[data-a="submitJob"]').hidden,false);
  radio.value='run';node('#jobNote').value='4';updateJobForm();
  assert.equal(jobInputs().count,1);assert.equal(jobInputs().id,4);
  assert.equal(calls.some(c=>c.url==='/api/enqueue'),false);
`);
run("排隊時可在其他工作階段送出訊息",deskInput+`
  input.demo=false;input.hasKey=true;input.model='test';input.url='https://example.invalid/v1/chat/completions';
  input.job={id:'m',kind:'chat',turn:88,chat:9,state:'running',partial:'另一段回覆'};
  globalThis.currentThread={id:7,last:8,title:'會議記錄',turns:[{id:8,pending:true,question:'已加入'}]};
  await action('sessionTasks',7);await action('sessionChat');
  assert.match(root.innerHTML,/加入佇列/);
  assert.match(root.innerHTML,/等待佇列執行/);
  assert.doesNotMatch(root.innerHTML,/另一段回覆/);
  fillChat('下一筆');await action('sendChat');
  const sent=calls.find(c=>c.url==='/api/send').data;
  assert.equal(sent.queue,true);assert.equal(sent.id,7);
`);
run("任務表單的 Context 與串流互斥，並顯示正確請求數",deskInput+`
  input.demo=false;input.hasKey=true;input.model='mock';input.url='https://example.invalid/v1';
  await action('sessionTasks',7);
  node('[name=dispatchKind]:checked').value='chat';await action('dispatch');
  const streamField=node('#jobStream'),toolField=node('#jobTool');
  streamField.id='jobStream';toolField.id='jobTool';
  streamField.checked=true;toolField.checked=true;
  await document.change({target:toolField});
  assert.equal(streamField.checked,false);
  assert.equal(jobInputs().count,2);
  assert.match(node('#dispatchInfo').textContent,/最多 2 次/);
  streamField.checked=true;await document.change({target:streamField});
  assert.equal(toolField.checked,false);
  assert.equal(jobInputs().stream,true);
  assert.equal(jobInputs().count,1);
`);

const live=`
  input.demo=false;input.hasKey=true;input.model='tiny';input.url='http://127.0.0.1:8787/v1/chat/completions';
  input.templates=[{group:'1 準備',title:'範圍',text:'確認範圍\\n目標：【請填：網域】'},{group:'4 報告',title:'<b>摘要</b>',text:'寫摘要'}];
  input.sessions=[{id:7,last:0,count:0,title:'甲案'}];input.tasks=[];
  globalThis.queued={id:'task1',session:7};globalThis.details={task1:{id:'task1'}};
  page='tasks';await refresh();
  node('[name=dispatchKind]:checked').value='chat';node('#dispatchSession').value='7';
`;
run("模板分組、轉義與保留已輸入的內容",live+`
  await action('dispatch');
  assert.match(modal.innerHTML,/<optgroup label="1 準備"><option value="0">範圍/);
  assert.ok(!modal.innerHTML.includes('<b>摘要</b>'));
  applyTemplate('0');
  assert.equal(node('#jobTitle').value,'範圍');
  applyTemplate('1');
  assert.equal(node('#jobPrompt').value,'寫摘要');
  node('#jobPrompt').value='我的資料';
  applyTemplate('0');
  assert.ok(node('#jobPrompt').value.startsWith('確認範圍'));
  assert.ok(node('#jobPrompt').value.endsWith('我的資料'));
  node('#jobPrompt').value='x'.repeat(7999);
  assert.throws(()=>applyTemplate('0'),/8,000/);
  assert.equal(node('#jobPrompt').value.length,7999);
`);
run("未填完的模板不能下發，但可存成待下發",live+`
  await action('dispatch');applyTemplate('0');
  await assert.rejects(action('submitJob'),/1 個欄位沒填/);
  assert.equal(calls.some(c=>c.url==='/api/enqueue'),false);
  await action('submitDraft');
  assert.ok(calls.some(c=>c.url==='/api/draft'));
  await action('dispatch');node('#jobPrompt').value='目標：example.com';
  await action('submitJob');
  assert.ok(calls.some(c=>c.url==='/api/enqueue'));
`);

run("各任務預設 prompt、SOUL 選擇與取消",live+`
  input.templates=[{kind:'run',group:'核對',title:'核對用',text:'x'},{kind:'chat',group:'通用',title:'一般',text:'任務：【請填：事項】'}];
  input.prompts={chat:'一般',run:'核對用'};input.soul='a.md';
  input.souls=[{name:'a.md',size:5,about:'說明',problem:''},{name:'bad<.md',size:0,about:'',problem:'太長'}];
  await refresh();await action('dispatch');
  assert.equal(node('#jobTemplate').value,'1');
  assert.equal(node('#jobPrompt').value,'任務：【請填：事項】');
  assert.match(modal.innerHTML,/<option value="a.md" selected>/);
  assert.match(modal.innerHTML,/bad&lt;.md" disabled/);
  assert.match(modal.innerHTML,/<option value="核對用" selected>/);
  assert.ok(!templateOptions().includes('核對用'));
  applyTemplate('');assert.equal(node('#jobPrompt').value,'');
  node('#jobPrompt').value='做事';node('#jobSoul').value='a.md';
  await action('submitJob');
  assert.equal(calls.find(c=>c.url==='/api/enqueue').data.soul,'a.md');
  node('[name=dispatchKind]:checked').value='run';node('#runPrompt').value='核對用';
  assert.equal(jobInputs().prompt,'核對用');assert.equal(jobInputs().soul,'');
`);
run("模型設定送出 SOUL、預設 prompt 與金鑰保存選項",live+`
  input.souls=[{name:'a.md',size:5,about:'角色說明',problem:''}];input.soul='';input.envFile='/x/.env';
  await refresh();await action('setup');
  assert.match(modal.innerHTML,/\\/x\\/.env/);
  assert.ok(!/id="saveKey" checked/.test(modal.innerHTML));
  node('#soul').value='a.md';soulHint();assert.match(node('#soulHint').textContent,/角色說明/);
  node('#url').value=input.url;node('#model').value='tiny';node('#key').value='';node('#saveKey').checked=true;
  node('#promptChat').value='一般';node('#promptRun').value='';node('#caFile').value=' certs/g.crt ';
  await action('saveSetup');
  const sent=calls.find(c=>c.url==='/api/configure').data;
  assert.equal(sent.ca,'certs/g.crt');
  assert.equal(sent.soul,'a.md');assert.equal(sent.saveKey,true);
  assert.equal(sent.prompts.chat,'一般');assert.equal(sent.prompts.run,'');
`);
