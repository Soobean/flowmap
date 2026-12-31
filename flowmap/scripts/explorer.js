(() => {
  const $ = s => document.querySelector(s);
  const [g, old] = JSON.parse($('#graphs').textContent);
  const svg = $('#scene'), panel = $('#details'), state = $('#state');
  const index = data => new Map([...data.nodes,...data.edges].map(x => [x.id,x]));
  const items = index(g), prior = old ? index(old) : new Map();
  const key = x => x.dataset.id || x.dataset.e;
  const shapes = [...svg.querySelectorAll('[data-id],[data-e]')];
  function stage(s) {
    if (/Outage|Blocked/.test(s)) return 'blocked';
    if (/Verified|Observed/.test(s)) return 'observed';
    if (/Deployed|Deployment confirmed/.test(s)) return 'deployed';
    if (/In development|In progress|개발 중|구현 중/.test(s)) return 'building';
    if (/Review|Unknown|Deferred|Withdrawn|검토|미확인|보류|철회/.test(s)) return 'reviewing';
    if (/Approved|Planned|Proposed|예정|설계|결정/.test(s)) return 'planned';
    return 'recorded';
  }
  const status = x => x.status || x.meta?.state || 'Unknown';
  const flow = x => x.meta?.flow || 'Unassigned';
  const label = (x, source=items) => x.name || [x.a,x.b].map(i => source.get(i)?.name || i).join(' → ');
  const related = (x,id) => x.a === id || x.b === id || x.id === id;
  const fields = x => {
    const {meta,id,...rest} = x;
    return {...rest,...meta};
  };
  const changes = new Map();
  if (old) {
    for (const [id,x] of items) {
      const y = prior.get(id);
      if (!y) changes.set(id,'add');
      else {
        const a=fields(y), b=fields(x);
        if (Object.keys({...a,...b}).some(k=>a[k]!==b[k])) changes.set(id,'edit');
      }
    }
    for (const id of prior.keys()) if (!items.has(id)) changes.set(id,'del');
  }
  const labels = {source:'Source',check:'Open questions',role:'Role',zone:'Boundary',placement:'Placement source',scope:'Scope',vpc:'VPC',subnet:'Subnet',payload:'Payload',phase:'Phase',control:'Control',protocol:'Protocol',port:'Port',reason:'Reason',before:'Before',after:'After',kind:'Type',name:'Name',note:'Note',status:'Status',state:'Status',flow:'Flows',a:'From',b:'To'};
  const modes = {all:'Architecture',network:'Network boundaries',data:'Data processing',agent:'Agent requests',security:'Security connections',pending:'Needs review',diff:'Changes'};
  const delta = {add:'Added',edit:'Changed',del:'Removed'};
  let mode='all', selected='', picked='', edges=[], visible=new Set();
  for (const value of new Set(g.edges.map(status))) state.add(new Option(value,value));
  function matches(e) {
    const m=e.meta || {}, f=flow(e);
    switch(mode) {
      case 'network': {
        const zone = id => { const n=items.get(id).meta || {}; return [n.scope,n.vpc,n.subnet,n.zone].join('|'); };
        return zone(e.a)!==zone(e.b);
      }
      case 'agent': return /질의|응답|답변 생성|Agent|query|inference|chat/i.test(f);
      case 'data': return /적재|색인|구축|게시|데이터|수집|상품 조회|저장|조회|ETL|ingest|index|data|storage/i.test(f);
      case 'security': return e.kind==='Policy' || /가드레일|준법|인증|권한|마스킹|보안|암호화|auth|security|guardrail/i.test([label(e),m.control,m.payload,f].join(' '));
      case 'pending': return Boolean(m.check) || /Review|Unknown|Deferred|Pending|Undecided|검토|미확인|보류|협의|미정/.test(status(e));
      case 'diff': return !old || changes.has(e.id);
      default: return true;
    }
  }
  function put(tag,text,cls='',parent=panel) {
    const el=document.createElement(tag);
    el.className=cls; el.textContent=text; parent.append(el); return el;
  }
  function entry(x, subtitle='', parent=panel) {
    const b=put('button','','entry',parent);
    put('strong',label(x),'',b);
    put('small',subtitle || [x.kind,status(x)].join(' · '),'',b);
    b.onclick=()=>choose(x.id);
    return b;
  }
  function details() {
    panel.replaceChildren(); panel.scrollTop=0;
    const x=items.get(selected);
    if (x) {
      const top=put('div','','row');
      put('span',status(x),'tag '+stage(status(x)),top);
      put('button','Close ×','',top).onclick=()=>choose('');
      put('h3',label(x)); put('small',x.kind);
      if (x.note) put('p',x.note);
      for (const [k,v] of Object.entries(x.meta || {})) {
        if (!v || k==='state') continue;
        put('h4', labels[k] || k); put('p',v);
      }
      if (x.name) {
        const linked=edges.filter(e=>related(e,x.id));
        put('h4','Connections in this view · '+linked.length);
        for (const e of linked) {
          const b=entry(e);
          if(e.meta?.check) put('small',e.meta.check,'edit',b);
        }
      } else {
        put('h4','Endpoints');
        entry(items.get(x.a)); entry(items.get(x.b));
      }
      return;
    }
    put('h3',modes[mode]);
    if(mode==='diff') {
      if(!old) { put('p',g.rev===1?'No earlier version to compare.':'The previous version is unavailable.'); return; }
      put('p','v'+old.rev+' → v'+g.rev+' · Compared by ID');
      if(old.title!==g.title) put('p',old.title+' → '+g.title,'edit');
      for(const [type,name] of Object.entries(delta)){
        const group=[...changes].filter(([,v])=>v===type);
        put('h4',name+' '+group.length+'',type);
        for(const [id] of group){
          const x=items.get(id), y=prior.get(id);
          if(!x) {
            const row=put('div',label(y,prior),'entry del');
            put('small',[y.kind,status(y),y.meta?.source].filter(Boolean).join(' · '),'',row);
            continue;
          }
          const b=entry(x,[status(x),x.meta?.reason,x.meta?.source].filter(Boolean).join(' · '));
          if(y){
            const a=fields(y), c=fields(x);
            for(const k of Object.keys({...a,...c})) if(a[k]!==c[k])
              put('small',(labels[k]||k)+' · '+(a[k]??'None')+' → '+(c[k]??'None'),'edit',b);
          }
        }
      }
      return;
    }
    put('p','Components '+[...visible].filter(id=>items.get(id).name).length+' · Connections '+edges.length+'');
    if (mode==='network') put('small','Links that cross a scope, VPC, subnet or logical zone.');
    if (mode==='security') put('small','Matches policies and security terms in names, controls and payloads.');
    if (mode==='pending') put('small','Connections with open questions or an unresolved status.');
    if (!visible.size) put('p','No matches. Choose Reset to clear the filters.');
    if (mode==='all' && !picked && !state.value) {
      put('h4','Connection status');
      for(const s of new Set(edges.map(status))) {
        const b=put('button','','entry row');
        b.style.display='flex';
        put('span',s,'tag '+stage(s),b); put('strong',edges.filter(e=>status(e)===s).length+'','',b);
        b.onclick=()=>{state.value=s;refresh();};
      }
      put('small','Solid lines show recorded connections. Dashes indicate plans and dots indicate review. Verify deployment and traffic separately.');
      put('h4','Explore the map');
      put('p','Select a component or connection to inspect its sources. Drag the map to pan. Zoom with the controls or Ctrl/⌘ + scroll.');
      put('h4','Components');
      for(const n of g.nodes) entry(n);
    } else for (const e of edges) {
      const b=entry(e,flow(e)+' · '+status(e));
      if(e.meta?.check) put('small',e.meta.check,'edit',b);
    }
  }
  function highlight(id) {
    const ids=new Set([id]);
    if(id) for(const e of edges) if(related(e,id)) [e.a,e.b,e.id].forEach(i=>ids.add(i));
    for(const el of shapes){
      el.classList.toggle('faint',Boolean(id)&&!ids.has(key(el)));
      el.classList.toggle('focus',Boolean(id)&&ids.has(key(el)));
    }
  }
  function choose(id) {
    selected=id===selected?'':id;
    highlight(selected); details();
  }
  function refresh(){
    selected='';
    const diff=mode==='diff';
    edges=g.edges.filter(e=>matches(e) && (!picked||flow(e)===picked) && (!state.value||status(e)===state.value));
    visible=new Set(edges.flatMap(e=>[e.id,e.a,e.b]));
    if(!picked&&!state.value) for(const n of g.nodes)
      if(mode==='all'||(diff&&changes.has(n.id))||(diff&&!old)) visible.add(n.id);
    for(const el of shapes){
      const id=key(el), muted=!visible.has(id);
      el.classList.toggle('muted',muted);
      if(el.matches('.q,.hit')) el.setAttribute('tabindex',muted?'-1':'0');
      for(const t of ['add','edit']) el.classList.toggle(t,diff&&changes.get(id)===t);
      el.dataset.stage=stage(status(items.get(id)));
    }
    state.disabled=diff;
    for(const b of document.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed',b.dataset.mode===mode);
    for(const b of document.querySelectorAll('[data-flow]')){
      b.disabled=diff; b.setAttribute('aria-pressed',b.dataset.flow===picked);
    }
    highlight('');details();
  }
  function setMode(m){mode=m;state.value='';picked='';refresh();}
  for(const b of document.querySelectorAll('[data-mode]')) b.onclick=()=>setMode(b.dataset.mode);
  for(const b of document.querySelectorAll('[data-flow]')) b.onclick=()=>{picked=b.dataset.flow;refresh();};
  state.onchange=refresh;
  for(const el of svg.querySelectorAll('.q,.hit')){
    const id=key(el);
    el.setAttribute('role','button'); el.setAttribute('aria-label',label(items.get(id)));
    el.onpointerenter=()=>{if(!drag && visible.has(id) && matchMedia('(hover:hover)').matches) highlight(id);};
    el.onpointerleave=()=>highlight(selected);
    el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(id);}};
  }
  const box=svg.viewBox.baseVal, w=box.width, h=box.height;
  let zoom=1, drag=null;
  function scale(f, x=box.x+box.width/2,y=box.y+box.height/2){
    const next=Math.max(1,Math.min(6,zoom*f)), ratio=zoom/next;
    box.x=x+(box.x-x)*ratio;box.y=y+(box.y-y)*ratio;
    box.width=w/next;box.height=h/next;zoom=next;
    if(zoom===1) box.x=box.y=0;
    $('#scale').textContent=Math.round(zoom*100)+'%';
  }
  $('#fit').onclick=()=>scale(0);
  $('#reset').onclick=()=>{setMode('all');scale(0);};
  $('#plus').onclick=()=>scale(1.3);
  $('#minus').onclick=()=>scale(1/1.3);
  svg.onwheel=e=>{
    if(!e.ctrlKey&&!e.metaKey)return;
    e.preventDefault();
    const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    scale(Math.exp(-e.deltaY*.005),p.x,p.y);
  };
  svg.onpointerdown=e=>{
    if(e.button!==0||drag)return;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,left:box.x,top:box.y,item:e.target.closest('.q,.hit'),moved:false};
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove=e=>{
    if(!drag||drag.id!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(Math.hypot(dx,dy)>4)drag.moved=true;
    if(drag.moved){box.x=drag.left-dx/svg.getScreenCTM().a;box.y=drag.top-dy/svg.getScreenCTM().d;}
  };
  svg.onpointerup=e=>{
    if(!drag||drag.id!==e.pointerId)return;
    if(!drag.moved)choose(drag.item?key(drag.item):'');
    drag=null;
  };
  svg.onpointercancel=()=>{drag=null;};
  document.addEventListener('keydown',e=>{if(e.key==='Escape')choose('');});
  scale(1);refresh();
})();
