function staffMatch(u,q,match){
 const query=String(q??'').trim().normalize('NFC')
 if(!query)return true
 const handle=String(u.username||'').replace(/^@/,'')
 if(query.startsWith('@'))return !!handle&&match(handle,query.slice(1))
 return match(u.name,query)||match(handle,query)||match(u.staffCode,query)
}

// One in-flight confirmation per messenger. Ignore a late write after navigation or another tap.
function wireClipboard({root,signal,allowExternal,announce}){
 let clear
 signal.addEventListener('abort',()=>clear?.(),{once:true})
 return async function copyText(button,value,notify=announce,done){
   if(!value||signal.aborted)return
   clear?.()
   const mark=button.querySelector('.copyGlyph')
   const status=document.createElement('span')
   status.className='copyStatus'
   status.setAttribute('role','status')
   ;(button.closest('[role=dialog],.profileScreen')||root).append(status)
   let timer
   function reset(){
     clearTimeout(timer)
     mark.classList.remove('copied')
     status.remove()
     if(clear===reset)clear=null
   }
   clear=reset
   const current=()=>clear===reset&&root.contains(button)&&!button.closest('[inert],[hidden]')
   let error
   try{
     if(!allowExternal||!navigator.clipboard?.writeText)error='Копирование доступно в приложении'
     else await navigator.clipboard.writeText(value)
   }catch{error='Не удалось скопировать'}
   if(clear!==reset)return
   if(!current())return reset()
   if(error){reset();notify(error);return}
   mark.classList.add('copied')
   status.textContent='Скопировано'
   timer=setTimeout(()=>{
     const visible=current()
     reset()
     if(visible)done?.()
   },1200)
 }
}

// Keep the button mounted through tab changes, polling and username edits.
function updateAccountButton(button,user,ava){
 button.hidden=!user
 if(!user){button._avatar=null;button.replaceChildren();button.removeAttribute('aria-label');return}
 const handle=String(user.username||'').replace(/^@/,'')
 const note=handle?'@'+handle:'Выбрать имя пользователя'
 const label='Мой профиль · '+user.name+' · '+note
 const content=ava(user,45)
 if(button.getAttribute('aria-label')!==label)button.setAttribute('aria-label',label)
 if(button._avatar!==content){button.innerHTML=content;button._avatar=content}
}

function accountDialog({dialog,db,me,get,esc,icon,ava,root,act,announce,copyText}){
 const user=get(me)
 const handle=String(user.username||'').replace(/^@/,''),code=String(user.staffCode??'')
 const heading=ava(user,46)+'<span class="col"><strong class="ell">'+esc(user.name)+'</strong>'+
   (code?'<small class="ell">Код сотрудника · '+esc(code)+'</small>':'')+'</span>'
 const identity=code?'<button type="button" class="accountIdentity cursor-interaction" data-account="copy" aria-label="Скопировать код сотрудника · '+esc(code)+'">'+heading+icon('Copy',18)+'</button>':
   '<div class="accountIdentity">'+heading+'</div>'
 const formHtml='<form class="accountForm" novalidate>'+identity+
  '<label class="accountLabel"><span>Имя пользователя</span><span class="accountField"><i aria-hidden="true">@</i>'+
  '<input class="accountInput" aria-label="Имя пользователя" value="'+esc(handle)+'" placeholder="Имя в AMBAR" maxlength="80" autocomplete="off" autocorrect="off" autocapitalize="none" spellcheck="false" enterkeyhint="done"></span></label>'+
  '<small class="accountHelp">От 3 до 32 символов. Русские и латинские буквы, цифры и знак _</small>'+
  '<small class="accountError" role="alert" hidden></small>'+
  '<button class="accountSave cursor-interaction" type="submit" data-account="save" disabled>Сохранить</button></form>'
 dialog('myAccount','Мой профиль',formHtml,true)
 const form=root.querySelector('.accountForm'),input=form.querySelector('input'),save=form.querySelector('.accountSave')
 const error=form.querySelector('.accountError'),help=form.querySelector('.accountHelp'),copy=form.querySelector('[data-account="copy"]')
 let saving=false
 if(copy)copy.onclick=()=>copyText(copy,code)
 const problem=text=>{
   error.textContent=text;error.hidden=!text;help.hidden=!!text
   input.setAttribute('aria-invalid',String(!!text))
   save.disabled=!!text||saving||input.value===handle
 }
 function validate(){
   const value=input.value.normalize('NFC').replace(/^@/,'')
   if(input.value!==value)input.value=value
   if(!/^[A-Za-zА-Яа-яЁё0-9_]{3,32}$/.test(value)){
     problem(!value?'Введите имя пользователя':value.length<3||value.length>32?'Нужно от 3 до 32 символов':'Допустимы русские и латинские буквы, цифры и знак _')
     return
   }
   if(db.users.some(u=>u.id!==me&&String(u.username||'').toLowerCase()===value.toLowerCase())){
     problem('Это имя уже занято');return
   }
   problem('')
   return value
 }
 input.oninput=e=>{if(!e.isComposing)validate()}
 input.oncompositionend=validate
 form.onsubmit=async e=>{
   e.preventDefault()
   if(saving||!form.isConnected)return
   const value=validate()
   if(!value||value===handle)return
   saving=true;save.disabled=true;input.readOnly=true
   save.textContent='Сохранение…'
   try{
     const result=await act('username',{value})
     if(form.isConnected&&!result)problem('Повторите попытку')
     else if(get(me)?.username===value)announce('Имя сохранено')
   }catch(err){
     if(!form.isConnected)return
     problem(err.status===409?'Это имя уже занято':'Не удалось сохранить имя. Попробуйте ещё раз')
   }finally{
     saving=false
     if(form.isConnected){input.readOnly=false;save.textContent='Сохранить';save.disabled=false}
   }
 }
}
