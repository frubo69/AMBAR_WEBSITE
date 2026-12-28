// STAR only. One instance per signed-in owner. Pass ownerApi.ownerFetch as request.
// Render mapped text with textContent. Keep ownerRows() and raw threads in staff code.
const createStarSource=({authorized,request})=>{
  const seq={list:0,thread:0}
  const ids=new Map()
  let serial=0, visible=new Map(), skew=0
  const now=()=>Date.now()+skew
  function utc(value){
    if(typeof value!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(value))return null
    const n=Date.parse(value)
    return Number.isFinite(n)&&n>0?n:null
  }
  // Absent fields are unknown on legacy servers. Explicit null means no assignee or no wait.
  function staffFields(t,serverTime){
    const data={}
    if(t.assignee_name===null)data.agent=null
    else if(text(t.assignee_name))data.agent=text(t.assignee_name)
    if(t.waiting_since===null||t.status==='resolved')data.wait=null
    else{
      const since=utc(t.waiting_since)
      if(since!==null&&since<=serverTime)data.wait=since
    }
    return data
  }
  const text=value=>typeof value==='string'?value.trim():''
  const orderId=value=>text(value).replace(/^#/,'')
  const validOrder=value=>value!=='general'&&/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(value)
  function parse(key){
    const match=typeof key==='string'&&/^([1-9]\d*)(?:_([A-Za-z0-9][A-Za-z0-9_-]*))?$/.exec(key)
    if(!match)return null
    return {uid:match[1],order:match[2]==='general'?'':match[2]||''}
  }
  function cancelOpen(){seq.thread++}
  function drop(){
    seq.list++
    cancelOpen()
    skew=0
    ids.clear()
    visible.clear()
    // Never recycle handles after a role change.
  }
  function allowed(){
    if(typeof authorized==='function'&&authorized('star'))return true
    drop()
    return false
  }
  async function load(kind,params,accept){
    const ticket=++seq[kind]
    const current=()=>ticket===seq[kind]&&allowed()
    if(!current()||!params)return null
    const list=kind==='list'
    let data
    try{
      data=await request('/api/owner/support-thread'+(list?'s':''),list?{}:{params})
    }catch(error){
      if(!current())return null
      if([401,403].includes(Number(error?.status??error?.response?.status))){drop();return null}
      throw error
    }
    if(!current())return null
    if(!data||data.error||!Array.isArray(list?data.threads:data.messages))
      throw new Error('Invalid owner support response')
    return accept(data)
  }
  function list(){
    return load('list',{},({threads,server_now})=>{
      const local=Date.now(),serverTime=utc(server_now)??local
      const next=new Map(),rows=[]
      for(const t of threads){
        const key=t?.key,parts=parse(key)
        if(!parts||parts.order!==orderId(t.order_id))continue
        if(!ids.has(key))ids.set(key,++serial)
        const id=ids.get(key)
        if(next.has(id))continue
        const order=parts.order, preview=text(t.last_text), ts=text(t.last_ts), ms=Date.parse(ts)
        const username=text(t.username).replace(/^@/,'')
        const name=text(t.name)
        next.set(id,{key,order_id:order,last_text:preview,last_ts:ts})
        rows.push({id,name:name&&name!==parts.uid?name:username?'@'+username:'Клиент',
          username,order,updated:Number.isFinite(ms)?ms:null,preview,...staffFields(t,serverTime),
          author:t.last_role==='operator'?'op':t.last_role==='user'?'client':''})
      }
      if(threads.length&&!rows.length)throw new Error('Invalid owner support rows')
      skew=serverTime-local
      visible=next
      return rows
    })
  }
  function thread(params,id){
    return load('thread',params,data=>{
      const parsed=parse(data.key), uid=data.client?.id
      if(!parsed||(!Number.isSafeInteger(uid)&&typeof uid!=='string')||String(uid)!==parsed.uid)return null
      if(parsed.order!==orderId(data.order_id))return null
      if(params.key?params.key!==data.key:params.order!==parsed.order)return null
      if(id!==undefined&&visible.get(id)?.key!==data.key)return null
      return data
    })
  }
  function open(id){
    const key=visible.get(id)?.key
    return thread(key?{key}:null,id)
  }
  function byKey(key){return thread(parse(key)?{key}:null)}
  function byOrder(value){
    const order=orderId(value)
    return thread(validOrder(order)?{order}:null)
  }
  function ownerRows(){return allowed()?Array.from(visible.values(),row=>({...row})):null}
  return {list,open,byKey,byOrder,ownerRows,cancelOpen,drop,now}
}
