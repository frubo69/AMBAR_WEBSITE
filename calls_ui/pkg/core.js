/* AMBAR Phone. Pure decisions. No transport, persistence, demo data or DOM. */
const PhoneCore=(()=>{
  const canVideo=(role,peer)=>!!peer&&role==='star'&&['star','driver'].includes(peer.role)
  function route(peer){
    if(!peer||peer.allowed===false) return 'forbidden'
    if(peer.online===true) return 'online'
    if(peer.pushAvailable===true) return 'native'
    return peer.tg===true?'telegram':'offline'
  }
  function missed(r){return r.dir==='in'&&['timeout','declined'].includes(r.result)}
  function history(rows,filter=()=>true){
    const unique=new Map()
    for(const r of rows) if(r.id!=null&&!unique.has(r.id)) unique.set(r.id,r)
    const src=[...unique.values()].sort((a,b)=>b.seq-a.seq).slice(0,12)
    let groups=[],prev, count=0
    for(const r of src){
      if(!filter(r)){prev=null;continue}
      const isMiss=missed(r)
      if(isMiss)count++
      if(!prev||prev.key!==r.key||prev.day!==r.day||prev.dir!==r.dir||prev.result!==r.result||prev.kind!==r.kind) groups.push({...r,miss:isMiss,n:1})
      else groups.at(-1).n++
      prev=r
    }
    return {src,groups,count}
  }
  function unread(rows,seen){return history(rows).src.filter(r=>missed(r)&&!seen.has(r.id))}
  const blank=()=>({id:null,phase:'idle',muted:false,quiet:false,cam:false,remote:false,back:false,torch:false,torchLevel:0,light:0,grant:false,swap:false,link:'ok',mini:false,connectedAt:null,keys:null,e2eeActive:false})
  function transition(s,e){
    if(e.type==='start'){
      if(s.phase!=='idle' || !e.id || !e.peer || !['in','out'].includes(e.dir))return s
      if(e.dir==='out'&&['offline','forbidden'].includes(route(e.peer)))return s
      if(e.dir==='in'&&e.peer.allowed===false)return s
      const video=e.video===true&&(e.dir==='out'?canVideo(e.role,e.peer):canVideo(e.peer.role,{role:e.role}))
      return {...blank(),role:e.role,id:e.id,peer:e.peer,requested:!!video,dir:e.dir,phase:e.dir==='in'?'ring':'dial',grant:e.role!=='driver'||e.peer.role==='star',via:e.dir==='out'?route(e.peer):null}
    }
    if(!s.id||e.id!==s.id)return s
    if(e.type==='end')return blank()
    if(e.type==='accept'&&s.phase==='ring')return {...s,phase:'joining'}
    if(e.type==='mini'&&s.phase!=='ring')return {...s,mini:e.value===true,...(e.value===true?{torch:false,torchLevel:0,light:0}:{})}
    if(e.type==='mute'&&s.phase!=='ring')return {...s,muted:e.value===true}
    if(e.type==='connected'&&['joining','dial'].includes(s.phase)&&Number.isFinite(e.at))return {...s,phase:'live',connectedAt:e.at}
    if(s.phase!=='live')return s
    switch(e.type){
      case 'peerMute':return {...s,quiet:e.value===true}
      case 'link':return ['ok','weak','lost'].includes(e.value)?{...s,link:e.value,...(e.value==='lost'?{keys:null,e2eeActive:false,torch:false,torchLevel:0,light:0,back:false,cam:false,remote:false,swap:false,grant:s.role!=='driver'||s.peer.role==='star'}:{})}:s
      case 'keys':{
        const keys=s.link!=='lost'&&e.confirmed===true&&Array.isArray(e.value)&&e.value.length===4&&
          e.value.every(x=>typeof x==='string'&&x.trim().length)?e.value.slice():null
        return {...s,keys,e2eeActive:!!keys&&e.e2eeActive===true}
      }
      case 'grant':if(s.role==='driver'&&s.peer.role==='op')return e.value===true&&s.link!=='lost'?{...s,grant:true}:{...s,grant:false,cam:false,swap:false,back:false,torch:false,torchLevel:0,light:0};break
      case 'localTrack':return e.value===true?(s.link!=='lost'&&s.grant&&e.consent===true?{...s,cam:true}:s):{...s,cam:false,back:false,light:0,torch:false,torchLevel:0,swap:false}
      case 'peerTrack':if(s.link==='lost'||(s.role==='driver'&&s.peer.role==='driver'))return s;return {...s,remote:e.value===true,swap:s.swap&&e.value===true}
      case 'swap':if(s.cam&&s.remote)return {...s,swap:!s.swap};break
      case 'flip':if(s.cam)return {...s,back:!s.back,torch:false,torchLevel:0,light:0};break
      case 'torch':{
        if(!s.cam||!s.back||s.mini||e.available!==true)return s
        const level=Number.isFinite(e.value)?Math.max(0,Math.min(100,Math.round(e.value))):e.value===true?50:0
        return {...s,torch:level>0,torchLevel:level}
      }
      case 'light':if(s.cam&&!s.mini&&!s.back&&Number.isFinite(e.value))return {...s,light:Math.min(100,Math.max(0,e.value))};break
    }
    return s
  }
  function clock(n){
    n=Number.isFinite(n)?Math.max(0,Math.floor(n)):0
    return [n>=3600?Math.floor(n/3600):null,Math.floor(n/60)%60,n%60].filter(v=>v!==null).map(v=>String(v).padStart(2,'0')).join(':')
  }
  function levels(s,local,remote){
    const allow=s.phase==='live'&&s.link!=='lost'
    const norm=n=>Number.isFinite(n)?Math.min(1,Math.max(0,n)):0
    return [allow&&!s.muted?norm(local):0,allow&&!s.quiet?norm(remote):0]
  }
  return {canVideo,route,missed,history,unread,blank,transition,clock,levels}
})()
if(typeof module!=='undefined'&&module.exports)module.exports=PhoneCore
