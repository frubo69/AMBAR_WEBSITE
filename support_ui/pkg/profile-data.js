// Staff-only view model for the existing support/thread and customer endpoints.
// Keep authenticated request functions and the active conversation scoped to a single viewer.
const ambarProfileData=(()=>{
 const has=(obj,key)=>obj!=null&&Object.prototype.hasOwnProperty.call(obj,key)
 const str=v=>typeof v==='string'&&v.trim()&&!/^(?:—|-|none|null|undefined)$/i.test(v.trim())?v.trim():null
 const id=v=>Number.isSafeInteger(v)&&v>0?String(v):typeof v==='string'&&/^[1-9]\d*$/.test(v)?v:null
 const flag=v=>typeof v==='boolean'?v:null
 const amount=v=>{
   const n=typeof v==='string'&&/^\d+(?:\.\d+)?$/.test(v.trim())?Number(v):v
   return Number.isFinite(n)&&n>=0&&n<=Number.MAX_SAFE_INTEGER?n:null
 }
 function username(value){
   const u=str(str(value)?.replace(/^@/,''))
   return u&&/^[a-z][a-z0-9_]{0,31}$/i.test(u)?u:null
 }
 function verifiedPhone(value){
   const s=Number.isSafeInteger(value)?String(value):str(value)
   return s&&/^\+?[\d ()-]+$/.test(s)&&/^[1-9]\d{6,14}$/.test(s.replace(/\D/g,''))?s:null
 }
 function read(thread,customer=null){
   const c=thread?.client,uid=id(c?.id)
   if(!uid)return null
   const d=customer??{},owner=has(d,'telegram_id')
   if(customer!=null){
     if(!owner&&!has(d,'customer_id'))return null
     for(const key of ['customer_id','telegram_id'])if(has(d,key)&&id(d[key])!==uid)return null
   }
   const count=amount(d.orders_done)
   const orders=owner?d.recent_orders:d.last
   // In an operator thread client.phone is populated from phone_verified. In an
   // owner customer response phone, phone_edited and phone_extra are different fields.
   const phone=has(d,'phone_verified')?d.phone_verified:owner?null:c.phone_verified??c.phone
   const ban=flag(c.banned),other=flag(owner?d.is_banned:d.banned)
   return {
     id:uid,name:str(d.full_name)||str(d.name)||str(c.name),
     username:username(has(d,'username')?d.username:c.username),phone:verifiedPhone(phone),
     verified:flag(d.verified)??flag(c.verified),banned:ban===true||other===true?true:other??ban,
     verify_wait:flag(c.verify_wait),verify_declined:flag(c.verify_declined),
     since:str(d.first_seen),delivered:Number.isSafeInteger(count)?count:null,spent:amount(d.total_spent),
     hasOrderHistory:Array.isArray(orders),
     last:(Array.isArray(orders)?orders:[])
       .filter(o=>str(o?.order_id)&&!o.test&&(!has(o,'customer_id')||id(o.customer_id)===uid))
       .map(o=>({id:str(o.order_id),status:str(o.status),total:amount(o.total),at:str(o.timestamp)}))
   }
 }
 function createLoader(){
   let generation=0
   function cancel(){generation++}
   async function load(thread,{role,request,isCurrent=()=>true}={}){
     const run=++generation,uid=id(thread?.client?.id),key=thread?.key
     if(!uid||!['op','star'].includes(role)||typeof request!=='function')return null
     const active=()=>generation===run&&thread.key===key&&id(thread.client?.id)===uid&&isCurrent()
     if(!active())return null
     const owner=role==='star'
     try{
       const customer=await request((owner?'/api/owner/customers/':'/api/operator/customer/')+uid)
       if(!active()||!customer||customer.error||id(customer[owner?'telegram_id':'customer_id'])!==uid)return null
       return read(thread,customer)
     }catch(error){if(active())throw error;return null}
   }
   return {load,cancel}
 }
 return {read,createLoader,...createLoader()}
})()
