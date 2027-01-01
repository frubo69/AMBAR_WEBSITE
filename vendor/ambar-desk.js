/* Просьбы водителей снять режим тетриса — карточки на рабочих экранах: «Заказы» и «События» у оператора, чек-лист
   STAR. По пакету «Режим тетриса и Локатор» (31 дек 2026): mount — компонент пакета, board — просьбы страницы, одни на
   все её экраны. Состояние держит сервер (tetris_req.py), сюда приходит готовым. Правишь — подними ?v= на страницах. */
;(function (root) {
  'use strict'
  const escape = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
  const glyphs = {
    mode:'M3 6h18v6h-6v6H9v-6H3z M9 6v6h6V6',
    close:'M6 6l12 12M18 6 6 18', check:'m5 12 4 4L19 6', next:'m9 6 6 6-6 6'
  }
  const ico = key=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+glyphs[key]+'"/></svg>'
  const tile=(icon,kind)=>'<span class="tt-d-tile tt-d-'+kind+'">'+ico(icon)+'</span>'
  const keyOf = ({id,driverId,periodId})=>JSON.stringify([driverId,periodId,id])
  const text = x=>typeof x==='string' && x.trim().length>0
  const identity = r=>r && [r.id,r.driverId,r.periodId].every(text)
  const address = r=>({id:r.id,driverId:r.driverId,periodId:r.periodId,version:r.version})
  const subtitle = r=>[r.code,r.district].filter(Boolean).join(' ')
  const line = parts=>escape(parts.filter(Boolean).join(' · '))
  const ask = r=>r.driver+' просит снять режим тетриса'
  const choices = '<div class="tt-d-err" role="alert" hidden>Не получилось — повторите</div>'+
    '<div class="tt-d-choice"><button type="button" disabled data-choice="leave">Оставить</button>'+
    '<button type="button" disabled data-choice="lift">Снять режим</button></div>'
  const copy = (title,details)=>'<span class="tt-d-copy"><strong>'+escape(title)+'</strong>'+details+'</span>'
  function checkRow(answered,details) {
    const face=answered?'div':'button'
    return '<'+face+' class="tt-d-chface '+(answered?'tt-d-ticked"':'" type="button" data-action="person"')+'>'+
      tile(answered?'check':'close',answered?'ok':'bad')+copy('Снять режим тетриса',details)+(answered?'':ico('next'))+'</'+face+'>'
  }
  function card(r,star,can) {
    if(star) return checkRow(false,'<span>'+line([r.driver,r.code,r.asked && 'просит с '+r.asked])+'</span>')+(can?choices:'')
    const details=[subtitle(r),r.since && 'в режиме с '+r.since].filter(Boolean)
    return '<div class="tt-d-head">'+tile('mode','bad')+copy(ask(r),
      (details.length?'<span>'+line(details)+'</span>':'')+(r.by?'<span>Кто включил: '+escape(r.by)+'</span>':''))+'</div>'+
      (can?'<div class="tt-d-actions">'+choices+'</div>':'')
  }
  function answer(star,result) {
    const lift=result.decision==='lift', label=lift?'Режим снят':'Оставлен в режиме'
    const message=result.mine?label:['Уже решено: '+label.toLowerCase(),result.who].filter(Boolean).join(' · ')
    const color=lift && result.mine?'tt-d-ok':'tt-d-neutral'
    if(star) return checkRow(true,'<span class="'+color+'">'+escape(message)+'</span>')
    return '<div class="tt-d-answer '+color+'">'+ico(lift?'check':'mode')+'<span>'+escape(message)+'</span></div>'
  }
  function mount(slot,opts) {
    const {role,screen,go,canDecide,decide,refresh}=opts
    if(!((role==='oper'&&['orders','events'].includes(screen))||(role==='star'&&['check','alerts'].includes(screen))))throw new TypeError('role/screen')
    const check=screen==='check', alerts=screen==='alerts', events=screen==='events'
    const desk=document.createElement('div')
    desk.className='ambar-mode-desk'
    desk.dataset.theme=role==='oper' && opts.theme==='light'?'light':'dark'
    const reduce=opts.reduce ?? !!root.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    desk.toggleAttribute('data-reduce',reduce)
    desk.innerHTML='<div class="tt-desk"><div class="'+(check?'tt-d-check':alerts?'tt-d-panel':events?'tt-d-events':'tt-d-orders')+'"></div></div>'
    const list=desk.firstChild.firstChild
    const deck=document.createElement('div')
    if(!events&&!alerts)deck.className='tt-d-deck'
    list.append(deck)
    slot.append(desk)
    let restoring=!!opts.restoring, dead=false, rev=-1, released=-Infinity, queued=false, focusId=null
    let fresh=new Map(), latest=[], results=new Map()
    const rows=new Map(), timers=new Set(), pointers=new Set(), life=new AbortController()
    const on=(target,name,handler)=>target.addEventListener(name,handler,{signal:life.signal,capture:true})
    const later=(fn,ms)=>{
      if(dead)return
      const t=setTimeout(()=>{timers.delete(t);if(!dead)fn()},ms)
      timers.add(t)
    }
    function afterTouch(fn) {
      if(dead)return
      const wait=released+333-performance.now()
      if(pointers.size||wait>0)later(()=>afterTouch(fn),pointers.size?80:Math.ceil(wait))
      else fn()
    }
    on(root,'pointerdown',e=>pointers.add(e.pointerId))
    for(const ev of ['pointerup','pointercancel'])on(root,ev,e=>{if(pointers.delete(e.pointerId))released=performance.now()})
    on(root,'blur',()=>{pointers.clear();released=performance.now()})
    const spring='cubic-bezier(.18,.83,.22,1)'
    const animate=(node,frames,duration,easing=spring)=>node.animate?.(frames,{duration,easing,fill:'backwards'})
    function permitted(r) {
      return !!r && typeof decide==='function' && typeof refresh==='function' && canDecide?.(r)===true
    }
    function valid(row) {
      const current=fresh.get(row.key)
      return !dead && rows.get(row.key)===row && !row.done && current && current.version===row.data.version
    }
    function lock(row) {
      const busy=!!row.sending
      const off=busy || !valid(row) || !permitted(fresh.get(row.key)) || row.guard>performance.now()
      row.box.querySelector('.tt-d-choice')?.setAttribute('aria-busy',String(busy))
      for(const b of row.box.querySelectorAll('[data-choice]')) {
        b.disabled=off
        b.classList.toggle('tt-d-pressed',b.dataset.choice===row.sending?.decision)
      }
      const err=row.box.querySelector('.tt-d-err')
      if(err)err.hidden=!row.error
    }
    function repaint(row,first) {
      const can=permitted(row.data)
      const html=card(row.data,check,can)
      if(html!==row.template) {
        row.template=html
        row.box.innerHTML=html
        row.guard=performance.now()+600
        later(()=>afterTouch(()=>lock(row)),605)
      }
      lock(row)
      if(first&&!focusId&&!restoring)animate(row.node,reduce?[{opacity:0},{opacity:1}]:
        [{height:'0px',opacity:0},{height:row.node.offsetHeight+'px',opacity:1}],reduce?160:350)
    }
    function focus(id) {
      if(dead||events||alerts)return false
      focusId=id
      for(const row of rows.values())if(row.data.id===id&&valid(row)){
        focusId=null
        row.node.scrollIntoView({block:'nearest',behavior:'instant'})
        if(!reduce)animate(row.box,[{borderColor:'var(--gold)'},{borderColor:'var(--line)'}],600)
        return true
      }
      return false
    }
    function arrange(action) {
      const positions=reduce?[]:[...rows.values()].map(({node})=>[node,node.offsetLeft,node.offsetTop])
      action()
      for(const [node,x,y] of positions){
        if(!node.isConnected||(node.offsetLeft===x&&node.offsetTop===y))continue
        animate(node,[{transform:'translate('+(x-node.offsetLeft)+'px,'+(y-node.offsetTop)+'px)'},{transform:'none'}],350)
      }
    }
    function remove(row) {
      rows.delete(row.key)
      row.node.remove()
    }
    function settle(row,result) {
      row.done=true
      row.node.dataset.done='1'
      lock(row)
      if(!reduce)animate(row.box,[{opacity:1},{opacity:0}],120,'ease-in')
      later(()=>afterTouch(()=>{
        const prev=row.node.offsetHeight
        row.box.innerHTML=answer(check,result)
        if(!reduce){
          animate(row.node,[{height:prev+'px'},{height:row.node.offsetHeight+'px'}],350)
          animate(row.box,[{opacity:0},{opacity:1}],160)
        }
        later(()=>afterTouch(()=>{
          if(!reduce)row.node.animate?.([{height:row.node.offsetHeight+'px',opacity:1},{height:'0px',opacity:0}],{duration:350,easing:spring,fill:'forwards'})
          later(()=>afterTouch(()=>{
            row.node.style.height='0px'
            arrange(()=>remove(row))
          }),reduce?0:350)
        }),1600)
      }),reduce?0:120)
    }
    function renderEntries() {
      if(events){
        if(!fresh.size){deck.innerHTML='';return}
        deck.innerHTML='<section class="tt-d-eventgroup">'+(opts.heading===false?'':'<h3>Требует внимания · '+fresh.size+'</h3>')+
          [...fresh.values()].map((r,i)=>'<button type="button" class="tt-d-event" data-entry="'+i+'">'+tile('mode','bad')+
            copy(ask(r),'<span>'+escape(subtitle(r))+'</span>')+'<small>'+escape(r.ago||r.asked)+'</small></button>').join('')+'</section>'
        return
      }
      deck.innerHTML=latest.map((a,i)=>'<div class="tt-d-event">'+tile('mode',a.kind==='out'||a.kind==='operOut'?'ok':'bad')+
        copy(a.title,'<span>'+line([subtitle(a),a.by,a.at])+'</span>')+
        (opts.dismiss?'<button type="button" data-entry="'+i+'" aria-label="Убрать">'+ico('close')+'</button>':'')+'</div>').join('')
    }
    let entries=[]
    function render() {
      queued=false
      if(events||alerts){entries=events?[...fresh.values()]:latest;renderEntries();return}
      arrange(reconcile)
      restoring=false
      if(focusId)focus(focusId)
    }
    function reconcile(){
      for(const row of rows.values()){
        if(row.done||fresh.has(row.key))continue
        const result=results.get(row.key)
        if(result)settle(row,result)
        else remove(row)
      }
      let last=null
      for(const [key,data] of fresh){
        let row=rows.get(key)
        const first=!row
        if(first){
          const node=document.createElement('div')
          node.className='tt-d-slot'
          node.innerHTML='<section class="tt-d-request" aria-live="polite"></section>'
          row={key,node,box:node.firstChild}
          rows.set(key,row)
        }
        // Insert around retained in-place outcomes without displacing other requests on polling.
        let next=last?last.nextSibling:deck.firstChild
        while(next?.dataset.done)next=next.nextSibling
        if(next!==row.node)deck.insertBefore(row.node,next)
        last=row.node
        row.data=data
        repaint(row,first)
      }
    }
    function update(snapshot) {
      if(dead||!snapshot||!Number.isSafeInteger(snapshot.revision)||snapshot.revision<=rev)return false
      if(alerts){
        if(!Array.isArray(snapshot.alerts)||!snapshot.alerts.every(a=>a&&text(a.id)&&text(a.title)))return false
        latest=snapshot.alerts.map(a=>({...a}))
      }else{
        const {requests,results:closed=[]}=snapshot
        if(!Array.isArray(requests)||!Array.isArray(closed))return false
        const next=new Map(), drivers=new Set(), ids=new Set()
        for(const r of requests) {
          if(!identity(r)||!text(r.driver)||!Number.isSafeInteger(r.version)||r.version<0||!Number.isFinite(r.askedAt)||
             ids.has(r.id)||drivers.has(r.driverId)||results.has(keyOf(r))||fresh.get(keyOf(r))?.version>r.version)return false
          next.set(keyOf(r),Object.freeze({...r}))
          ids.add(r.id);drivers.add(r.driverId)
        }
        for(const r of closed) {
          if(!identity(r)||!['lift','leave'].includes(r.decision)||typeof r.mine!=='boolean'||next.has(keyOf(r)))return false
        }
        for(const r of closed)if(!results.has(keyOf(r)))results.set(keyOf(r),Object.freeze({...r}))
        fresh=new Map([...next].sort((a,b)=>a[1].askedAt-b[1].askedAt))
        for(const row of rows.values()){
          if(row.sending?.uncertain && snapshot.revision>row.sending.revision){
            row.sending=null
            row.error=true
          }
          lock(row)
        }
      }
      const opening=restoring&&rev<0
      rev=snapshot.revision
      if(!queued){queued=true;opening?render():afterTouch(render)}
      return true
    }
    async function submit(row,decision) {
      if(!valid(row)||row.sending||row.guard>performance.now()||!permitted(fresh.get(row.key)))return
      const token={decision,revision:rev}
      const command=Object.freeze({...address(row.data),decision})
      row.sending=token
      row.error=false
      lock(row)
      const present=()=>!dead&&rows.get(row.key)===row&&!row.done&&row.sending===token&&fresh.has(row.key)
      try{
        const response=await decide(command,life.signal)
        if(!present())return
        if(response?.rejected===true){row.sending=null;row.error=true;lock(row);return}
        update(response)
        if(!present())return
      }catch{if(!present())return}
      token.uncertain=true
      token.revision=rev
      try{
        const response=await refresh(command,life.signal)
        if(present())update(response)
      }catch{/* keep locked until a later authoritative snapshot */}
      if(present())lock(row)
    }
    on(desk,'click',e=>{
      const b=e.target.closest('button')
      if(!b||!desk.contains(b)||b.disabled)return
      if(events||alerts){
        const r=entries[Number(b.dataset.entry)]
        if(events&&r&&fresh.has(keyOf(r)))go?.('orders',address(r))
        if(alerts&&r&&latest.some(a=>a.id===r.id))opts.dismiss?.(r.id)
        return
      }
      const node=b.closest('.tt-d-slot')
      const row=[...rows.values()].find(x=>x.node===node)
      if(!row||!valid(row))return
      if(b.dataset.action==='person')go?.('locator',address(row.data))
      else if(['leave','lift'].includes(b.dataset.choice))submit(row,b.dataset.choice)
    })
    return {update,focus,theme(t){desk.dataset.theme=role==='oper'&&t==='light'?'light':'dark'},destroy(){
      dead=true;life.abort();timers.forEach(clearTimeout);timers.clear()
      fresh.clear();rows.clear();results.clear();desk.remove()
    }}
  }
  root.AmbarDesk={mount}
})(globalThis)
;(function () {
  'use strict'
  const MONTHS='янв фев мар апр мая июн июл авг сен окт ноя дек'.split(' ')
  // часы Дубая; не сегодня — с числом: «30 дек, 23:58»
  function clock(iso) {
    const at=Date.parse(iso)
    if(!Number.isFinite(at))return ''
    const d=new Date(at+144e5), now=new Date(Date.now()+144e5), two=n=>String(n).padStart(2,'0')
    const day=d.toISOString().slice(0,10)===now.toISOString().slice(0,10)?'':d.getUTCDate()+' '+MONTHS[d.getUTCMonth()]+', '
    return day+two(d.getUTCHours())+':'+two(d.getUTCMinutes())
  }
  const age=m=>m<60?m+' мин':Math.floor(m/60)+' ч'
  // o: role, theme(), send(id, ok) — ответ сервера, read() — перечитать, go(экран, ключи), done(просьба, снят),
  // changed() — просьб стало больше или меньше
  function board(o) {
    let open=null, seen=0, seq=0, revision=0
    const closed=new Map(), views=new Map()
    const card=x=>({id:x.id,driverId:x.driver,periodId:x.period,version:x.rev||0,driver:x.driver,askedAt:Date.parse(x.at)||0,
      code:x.code,district:x.district_name,by:x.by||'водитель',since:clock(x.since),asked:clock(x.at),ago:age(x.mins||0)})
    const snapshot=()=>({revision,requests:(open||[]).map(card),results:[...closed.values()]})
    // n — номер, взятый до запроса: ответ, начатый раньше уже показанного, на экран не ложится. Просьбы не прочитались
    // (null) — остаётся то, что было: пустой список означал бы, что все решены.
    function put(rows,done,n) {
      if(!Array.isArray(rows)||(n||0)<=seen)return false
      seen=n
      for(const c of done||[])if(!closed.has(c.id))closed.set(c.id,
        {id:c.id,driverId:c.driver,periodId:c.period,decision:c.lifted?'lift':'leave',mine:!!c.mine,who:c.by||'',at:clock(c.at)})
      open=rows.filter(x=>!closed.has(x.id))
      revision++
      for(const v of views.values())v.view.update(snapshot())
      o.changed?.()
      return true
    }
    async function decide(cmd) {
      const ok=cmd.decision==='lift', row=(open||[]).find(x=>x.id===cmd.id)
      let r
      try{r=await o.send(cmd.id,ok)}
      catch(e){
        r=e&&e.payload||{}
        if(r.error!=='decided'){
          if(e&&e.status>=400&&e.status<500)return {rejected:true}
          throw e                                   // связь или сервер: чем кончилось, неизвестно — перечитываем
        }
      }
      const now=r.tetris||{}, done=(now.closed||[]).filter(c=>c.id!==cmd.id)
      const own=(now.closed||[]).find(c=>c.id===cmd.id)||{id:cmd.id,driver:cmd.driverId,period:cmd.periodId,by:r.by||''}
      done.push({...own,mine:!!r.ok,lifted:r.ok?ok:!!r.lifted})
      put(Array.isArray(now.open)?now.open:(open||[]).filter(x=>x.id!==cmd.id),done,++seq)
      if(r.ok)o.done?.(row,ok)
      return snapshot()
    }
    async function refresh() {await o.read();return snapshot()}
    function drop(screen) {
      const v=views.get(screen)
      if(v){views.delete(screen);v.view.destroy()}
    }
    return {
      next:()=>++seq, put, drop,
      rows:()=>open||[],
      show(screen,slot,more){
        if(views.get(screen)?.slot===slot)return
        drop(screen)
        const view=AmbarDesk.mount(slot,{role:o.role,screen,theme:o.theme?.(),canDecide:()=>true,decide,refresh,go:o.go,restoring:true,...more})
        views.set(screen,{view,slot})
        if(open)view.update(snapshot())
      },
      focus:(screen,id)=>views.get(screen)?.view.focus(id),
      theme(t){for(const v of views.values())v.view.theme(t)},
      close(){for(const k of [...views.keys()])drop(k);open=null;closed.clear();seen=seq}
    }
  }
  Object.freeze(Object.assign(AmbarDesk,{board,clock}))
})()
