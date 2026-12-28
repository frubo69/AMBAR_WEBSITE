// Staff integration only. No demo imports, implicit requests or persistence.
// Create one session per visible chat pane. Methods operate only on its current account.
function createStaffProfile({role,current,authorized,request,ownerRows=()=>[],openThread}){
 if(!['op','star'].includes(role)||typeof authorized!=='function'||typeof current!=='function')return null
 const loader=ambarProfileData.createLoader()
 let scope=null,seq=0
 function drop(){scope=null;loader.cancel()}
 function belongs(row,uid,owner=false){
   const key=row?.key
   if(typeof key!=='string'||key.split('_',1)[0]!==uid)return false
   if(row.client||!owner)return String(row.client?.id)===uid
   return true
 }
 function active(s=scope){
   if(!s||s!==scope||!authorized(role))return false
   const t=current()
   return t?.key===s.key&&belongs(t,s.profile.id)
 }
 function rows(t){
   const items=role==='op'?t.others:ownerRows()
   const uid=String(t.client.id),map=new Map()
   for(const row of [t,...(Array.isArray(items)?items:[])]){
     if(!belongs(row,uid,role==='star')||map.has(row.key))continue
     const id=++seq
     const last=row.messages?.at(-1)
     const preview=row.last_text??(last?.text||last?.caption||'')
     map.set(row.key,{id,order:row.order_id||'',preview:String(preview).slice(0,160),
       updated:row.last_ts||last?.ts||null,current:row.key===t.key})
   }
   return map
 }
 function view(){
   if(!active())return null
   return {profile:scope.profile,preview:false,related:Array.from(scope.map.values()),phase:scope.phase}
 }
 function begin(){
   drop()
   if(!authorized(role))return null
   const t=current()
   // The STAR brief has no authenticated phone field.
   const client=role==='star'?{...t?.client,phone:null,phone_verified:null}:t?.client
   const profile=ambarProfileData.read({client})
   if(!profile||!belongs(t,profile.id))return null
   scope={profile,map:rows(t),key:t.key,phase:'brief'}
   return view()
 }
 async function details(){
   if(!active()||scope.phase==='loading')return null
   const s=scope
   s.phase='loading'
   try{
     const p=await loader.load(current(),{role,request,isCurrent:()=>active(s)})
     if(!active(s))return null
     if(!p){drop();return null}
     s.profile=p
     s.phase='ready'
   }catch(error){
     if(!active(s))return null
     if([401,403,404].includes(Number(error?.status??error?.response?.status))){drop();return null}
     s.phase='offline'
   }
   return view()
 }
 function actionGuard(){
   const s=scope
   return ()=>active(s)
 }
 function select(id){
   const s=scope
   if(!active(s)||typeof openThread!=='function')return false
   const hit=Array.from(s.map).find(([,r])=>r.id===id)
   if(!hit)return false
   const [key]=hit
   if(!rows(current()).has(key))return false
   const same=key===s.key
   drop()
   if(!same)openThread(key)
   return true
 }
 return {begin,details,view,select,actionGuard,drop}
}
