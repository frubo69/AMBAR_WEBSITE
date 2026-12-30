// One ephemeral session per mount. Message drafts, filenames and audio never enter a pulse.
function wirePresence({service,signal,uid}){
  if(service.demo||signal.aborted){
    const skip=()=>{}
    return {start:skip,enter:skip,typing:skip,recording:skip,idle:skip}
  }
  const session=uid()
  let started=false,online=false,room=null,activity=null
  let beat,quiet,typedAt=0,busy=false,pending=null,last=''

  // Only one write in flight. If the state changes several times during a slow
  // request, publish only the newest one when the previous write has settled.
  async function flush(){
    if(busy||!pending)return
    const {body,key,force}=pending
    pending=null
    if(!force&&key===last)return
    busy=true
    try{
      await service.act(body)
      last=key
    }catch{
      // Best effort. An offline device must not interrupt typing or sending.
      last=''
    }finally{
      busy=false
      if(pending)flush()
    }
  }
  function publish(force=false){
    clearTimeout(beat)
    beat=null
    if(!started)return
    const target=online&&activity?room:null
    const body={op:'presence',session,online,activity:target?activity:null,room:target}
    pending={body,key:JSON.stringify([online,target,body.activity]),force}
    flush()
    if(activity==='typing')typedAt=Date.now()
    else if(online)beat=setTimeout(()=>publish(true),activity?3500:16000)
  }
  function appear(visible){
    const next=visible&&started&&!signal.aborted
    if(next===online)return
    online=next
    activity=null
    clearTimeout(quiet)
    publish()
  }
  function idle(){
    clearTimeout(quiet)
    if(!activity)return
    activity=null
    publish()
  }
  function typing(hasText){
    if(!online||!room||activity==='recording')return
    if(!hasText){idle();return}
    if(activity!=='typing'){activity='typing';publish()}
    else if(!beat)beat=setTimeout(()=>publish(true),Math.max(0,typedAt+3500-Date.now()))
    clearTimeout(quiet)
    quiet=setTimeout(idle,4000)
  }
  function recording(active){
    if(!active){if(activity==='recording')idle();return}
    if(!online||!room||activity==='recording')return
    clearTimeout(quiet)
    activity='recording'
    publish()
  }
  function enter(rid){
    if(room===rid)return
    room=rid||null
    idle()
  }
  function start(){
    if(started||signal.aborted)return
    started=true
    const show=()=>appear(!document.hidden)
    document.addEventListener('visibilitychange',show,{signal})
    window.addEventListener('pagehide',()=>appear(false),{signal})
    window.addEventListener('pageshow',show,{signal})
    signal.addEventListener('abort',()=>appear(false),{once:true})
    show()
  }
  return {start,enter,typing,recording,idle}
}
