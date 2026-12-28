// Staff integration. Supply a checked model and the current staff session on every action.
const ambarContacts=(()=>{
 function number(value){
   const raw=String(value??'').trim()
   if(!/^\+?[\d ()-]+$/.test(raw))return ''
   const digits=raw.replace(/\D/g,'')
   return /^[1-9]\d{6,14}$/.test(digits)?'+'+digits:''
 }
 function label(raw){
   const n=number(raw)
   if(/^\+971\d{9}$/.test(n))return n.slice(0,4)+' '+n.slice(4,6)+' '+n.slice(6,9)+' '+n.slice(9,11)+' '+n.slice(11)
   return n
 }
 function route(person){
   const user=String(person?.username||'').replace(/^@/,'')
   const handle=/^[a-z][a-z0-9_]{0,31}$/i.test(user)&&!['share','login','proxy','socks','joinchat','contact','invoice','addstickers','addlist','boost','iv','c','s'].includes(user.toLowerCase())?user:''
   const path=handle||number(person?.phone)
   return path?{href:'https://t.me/'+path,handle}:null
 }
 function open(person,{app=globalThis.Telegram?.WebApp,active,openWeb,preview=false}={}){
   if(!active?.())return 'stale'
   const link=route(person)
   if(!link)return 'missing'
   if(preview)return 'preview'
   try{
     if(typeof app?.openTelegramLink==='function'&&(!app.isVersionAtLeast||app.isVersionAtLeast('6.1'))){
       app.openTelegramLink(link.href)
       return 'requested'
     }
   }catch{}
   try{
     if(openWeb&&active()&&openWeb(link.href)!==false)return 'requested'
   }catch{}
   return 'unavailable'
 }
 // Only report success when the system has acknowledged the write.
 async function copy(value,pane,button,active){
   if(!value||!active()||!pane?.isConnected||pane.copyPending)return
   pane.copyPending=true
   const live=()=>pane.isConnected&&button?.isConnected&&active()
   let ok=false
   try{
     if(typeof navigator.clipboard?.writeText==='function'){
       await navigator.clipboard.writeText(value)
       ok=true
     }
   }catch{}
   if(!ok&&live()){
     const focus=document.activeElement
     try{ok=writeCopySelection(value,pane)}catch{}
     if(live()&&focus?.isConnected&&pane.contains(focus))focus.focus({preventScroll:true})
   }
   pane.copyPending=false
   return live()?ok:undefined
 }
 return {number,label,route,open,copy}
})()
