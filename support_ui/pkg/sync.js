// Controller primitives. Convert the API into this shape in one adapter.
// Keep one instance per authorized viewer and thread. Cursors are opaque.
function createSupportFeed(scope) {
  let cursor=null, flight=null
  const rows=new Map(), outbox=new Map(), receipts=new Map()
  // One set per authorized viewer + thread. Client-only event. Never feed staff changes to it.
  const hidden=new Set()
  function cleanQuote(m){
    if(!hidden.has(m.reply_to_id)&&!hidden.has(m.quote?.id)&&!hidden.has(m.quote))return m
    const {quote,reply_to_id,reply_to_text,reply_to_role,...rest}=m
    return rest
  }
  function hideForViewer(event){
    if(event?.scope!==scope||event.type!=='message_hidden'||event.message_id==null)throw Error('scope')
    const id=event.message_id
    if(hidden.has(id))return false
    hidden.add(id)
    rows.delete(id)
    for(const list of [rows,outbox])for(const [k,m] of list){
      const next=cleanQuote(m)
      if(next!==m)list.set(k,next)
    }
    return true
  }
  function stage(m){
    if(!m.nonce || m.scope!==scope) throw Error('scope')
    // A retry can race a successful poll after the connection to POST was lost.
    if(receipts.get(m.nonce)?.has(m.author) || outbox.has(m.nonce))return
    outbox.set(m.nonce,cleanQuote({...m}))
  }
  function validate(m){
    if(m?.scope!==scope || m.id==null || !Number.isSafeInteger(m.seq)) throw Error('scope')
  }
  function merge(m){
    const old=rows.get(m.id)
    const version=x=>x.version??x.rev??0
    if(!hidden.has(m.id)&&(!old || version(old)<=version(m))) rows.set(m.id,cleanQuote(m))
    if(!m.nonce)return
    if(!receipts.has(m.nonce))receipts.set(m.nonce,new Set())
    receipts.get(m.nonce).add(m.author)
    if(outbox.get(m.nonce)?.author===m.author)outbox.delete(m.nonce)
  }
  function ack(m){validate(m);merge(m)}
  function poll(request){
    if(flight)return flight
    const step=async()=>{
      const page=await request(scope,cursor)
      if(page.scope!==scope || !Array.isArray(page.items) || page.next==null) throw Error('page')
      // Reject a mixed page before changing any local rows or receipts.
      for(const m of page.items)validate(m)
      page.items.forEach(merge)
      cursor=page.next
      return page.more===true
    }
    flight=Promise.resolve().then(step).finally(()=>{flight=null})
    return flight
  }
  return {stage,ack,poll,hideForViewer,cursor:()=>cursor,
    items:()=>[...Array.from(rows.values()).sort((a,b)=>a.seq-b.seq),...outbox.values()]}
}
function supportTransition(t,e) {
  // Hydrated summaries may expose only the latest customer ID and wait start.
  const waiting=()=>t.unanswered??(t.wait!=null && t.lastCustomer!=null
    ? [{id:t.lastCustomer,at:t.wait}] : [])
  switch(e.type) {
    case 'open':return {...t,seen:true}
    case 'client':{
      const pending=waiting()
      if(e.id==null || e.id===t.lastCustomer || pending.some(m=>m.id===e.id))return t
      return {...t,unanswered:[...pending,{id:e.id,at:e.at}],wait:t.wait??e.at,
        phase:t.agent?'work':'new',lastCustomer:e.id,seen:false}
    }
    case 'claim':return {...t,agent:e.agent,phase:t.phase==='new'?'work':t.phase}
    case 'reply':{
      if(!e.accepted || t.phase==='done')return t
      if(e.through===t.lastCustomer)return {...t,unanswered:[],wait:null,phase:'answered'}
      // Later questions remain open, timed from the first uncovered message.
      const pending=waiting(), index=pending.findIndex(m=>m.id===e.through)
      if(index<0 || index===pending.length-1)return t
      const unanswered=pending.slice(index+1)
      return {...t,unanswered,wait:unanswered[0].at,phase:t.agent?'work':'new'}
    }
    case 'resolve':
      if(t.phase==='done' || e.through!==t.lastCustomer || t.call || t.wait!=null || t.deliveryIssue)return t
      return {...t,phase:'done',rating:null}
    default:return t
  }
}
function queueFor(threads,filter,owner) {
  const group=threads.filter(t=>!t.prospect)
  const urgent=t=>t.wait!=null || t.deliveryIssue || t.call
  const cmp=(a,b)=>Number(!!urgent(b))-Number(!!urgent(a)) || ((a.wait??Infinity)-(b.wait??Infinity)) ||
    b.updated-a.updated || (a.id<b.id?-1:a.id>b.id?1:0)
  const tests={all:()=>true,waiting:urgent,mine:t=>t.agent===owner&&t.phase!=='done',done:t=>t.phase==='done'}
  return {rows:group.filter(tests[filter]).sort(cmp),count:Object.fromEntries(Object.entries(tests).map(([k,f])=>[k,group.filter(f).length]))}
}
