function openFolderEditor({container,folder,rooms,mode,signal,title,face,icon,esc,motion,haptic,save,back}){
 const find=s=>container.querySelector(s)
 const groups={direct:'Личные чаты',group:'Группы'}
 const colors={'':['Без цвета','transparent'],blue:['Синий','#3299ff'],green:['Зелёный','#4ecc83'],orange:['Оранжевый','#ffa443'],red:['Красный','#ff6262'],purple:['Фиолетовый','#ad82fa'],cyan:['Бирюзовый','#4ed2dc'],pink:['Розовый','#fa75ad']}
 const emoji=['💼','🏠','🚗','📦','📋','📌','💬','⭐','💡','🤝','🎯','💎','❤️','🔥','⚡','🌙']
 const smile='<svg viewBox="0 0 24 24" width="23" height="23" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"><circle cx="12" cy="12" r="9.5"/><path d="M8.2 14a4.5 4.5 0 0 0 7.6 0M9 9.5v.7m6-.7v.7"/></svg>'
 const key=s=>String(s).toLowerCase().replaceAll('ё','е')
 const catalog=rooms.map(r=>({r,label:title(r),type:r.type==='group'?'group':'direct'}))
 const byId=new Map(catalog.map(row=>[row.r.id,row]))
 const clone=f=>({types:new Set(f.types),include:new Set(f.include),exclude:new Set(f.exclude)})
 let draft=clone(folder),color=folder.color||'',pick=null,section='',busy=false
 const more={include:false,exclude:false}
 const button=(action,cls,content,label='',attr='')=>'<button type="button" class="cursor-interaction fe'+cls+'" data-fe="'+esc(action)+'"'+(label?' aria-label="'+esc(label)+'"':'')+' '+attr+'>'+content+'</button>'
 function bar(heading,picker){
  return '<div class="feBar">'+button('back','Round',icon(picker&&mode!=='add'?'ChevronLeft':'X',22),picker&&mode!=='add'?'Назад':'Отменить')+'<h2>'+esc(heading)+'</h2>'+button(picker?'apply':'save','Round feDone',icon('Check',24),picker?'Готово':'Сохранить')+'</div><div class="feError" role="alert" hidden></div>'
 }
 const block=(id,label)=>'<section><h3>'+label+'</h3><div class="feGroup">'+button(id,'Row feAdd',icon('Plus',22)+'<span>'+(id==='include'?'Добавить чаты':'Исключить чаты')+'</span>')+'<div class="feRows" data-fe-list="'+id+'"></div></div></section>'
 const header=mode==='create'?'Новая папка':'Изменить папку'
 container.innerHTML='<div class="fePage feEditor">'+bar(header,false)+
 '<div class="feBody"><div class="feInner"><section><h3>Название папки</h3><div class="feGroup"><div class="feField"><input class="feName" aria-label="Название папки" autocomplete="off" placeholder="Название" enterkeyhint="done"><span class="feCount"></span>'+
 button('emoji','Smile',smile,'Эмодзи','aria-expanded="false"')+'</div><div class="feGlyphs" hidden>'+emoji.map((e,i)=>button('glyph:'+i,'Glyph',e)).join('')+'</div></div></section>'+
 block('include','Чаты в папке')+block('exclude','Исключения')+
 '<section><h3>Цвет метки</h3><div class="feGroup feColors">'+Object.entries(colors).map(([id,[label,tone]])=>button('color:'+id,'Color','<span style="--fe-tone:'+tone+'">'+icon(id?'Check':'X',17)+'</span>',label)).join('')+'</div></section></div></div></div>'+
 '<div class="fePage fePicker" hidden><div class="feTop"></div><div class="feFind"><div class="feField">'+icon('Search',19)+'<input class="feSearch" autocomplete="off" aria-label="Поиск чатов" placeholder="Поиск" enterkeyhint="search">'+button('clear','Clear',icon('X',16),'Очистить поиск','hidden')+'</div></div><div class="feBody"><div class="feInner"></div></div></div>'
 const editor=find('.feEditor'),picker=find('.fePicker'),name=find('.feName'),search=find('.feSearch'),glyphs=find('.feGlyphs')
 name.value=folder.name||''
 function problem(text=''){
  const box=(pick?picker:editor).querySelector('.feError')
  box.textContent=text
  box.hidden=!text
 }
 function valid(){
  const n=Array.from(name.value.trim()).length
  find('.feCount').textContent=n>=25?n+'/32':''
  name.setAttribute('aria-invalid',n>32)
  find('.feEditor .feDone').disabled=!n||n>32||busy
  if(n>32)problem('Сократите название до 32 символов.')
 }
 function paintColor(){
  editor.querySelectorAll('.feColor').forEach(el=>el.setAttribute('aria-pressed',el.dataset.fe==='color:'+color))
 }
 function openEmoji(show){
  glyphs.hidden=!show
  find('.feSmile').setAttribute('aria-expanded',show)
  if(show)motion(glyphs,[{opacity:0,transform:'translateY(-8px)'},{opacity:1,transform:'none'}],210)
 }
 function typeIcon(t){
  return '<span class="feType">'+icon(t==='direct'?'UserRound':'UsersRound',22)+'</span>'
 }
 function rows(which){
  const list=find('[data-fe-list="'+which+'"]')
  const entries=[]
  if(which==='include')for(const t of draft.types)entries.push(['removeType:'+t,()=>typeIcon(t),groups[t]])
  for(const id of draft[which]){
   const row=byId.get(id)
   if(row)entries.push(['remove:'+which+':'+id,()=>face(row.r,36),row.label])
  }
  list.innerHTML=entries.slice(0,more[which]?undefined:4).map(([act,img,label])=>'<div class="feRow">'+button(act,'Minus','<span></span>','Убрать '+label)+img()+'<span class="feLabel">'+esc(label)+'</span></div>').join('')+
   (entries.length>4?button('more:'+which,'Row feMore',icon(more[which]?'ChevronUp':'ChevronDown',19)+(more[which]?'Свернуть':'Показать ещё '+(entries.length-4))):'')
 }
 function render(){
  valid()
  rows('include')
  rows('exclude')
  paintColor()
 }
 function selected(row){
  const id=row.r.id
  return section==='exclude'?pick.exclude.has(id):!pick.exclude.has(id)&&(pick.include.has(id)||pick.types.has(row.type))
 }
 function choice(act,img,label,on){
  return button(act,'Row feChoice',img+'<span class="feLabel">'+esc(label)+'</span><span class="feTick">'+icon('Check',16)+'</span>','','aria-pressed="'+on+'"')
 }
 function listPicker(){
  const query=key(search.value.trim())
  const filtered=catalog.filter(row=>key(row.label).includes(query))
  const types=section==='include'&&!query
  const typeRows=types?'<section><h3>Типы чатов</h3><div class="feGroup">'+Object.keys(groups).map(t=>choice('type:'+t,typeIcon(t),groups[t],pick.types.has(t))).join('')+'</div></section>':''
  const roomRows=filtered.map(row=>choice('room:'+row.r.id,face(row.r,40),row.label,selected(row))).join('')
  find('.feClear').hidden=!search.value
  find('.fePicker .feInner').innerHTML=typeRows+'<section><h3>Чаты</h3>'+(roomRows?'<div class="feGroup">'+roomRows+'</div>':'<div class="feEmpty">'+(query?'Ничего не найдено':'Пока нет чатов')+'</div>')+'</section>'
  find('.fePicker .feBody').scrollTop=0
 }
 function refreshTicks(){
  picker.querySelectorAll('.feChoice').forEach(el=>{
   const [action,id]=split(el.dataset.fe)
   const on=action==='type'?pick.types.has(id):selected(byId.get(id))
   if(el.getAttribute('aria-pressed')!==String(on))el.setAttribute('aria-pressed',on)
  })
 }
 function showPicker(which){
  openEmoji(false)
  section=which
  pick=clone(draft)
  find('.feTop').innerHTML=bar(which==='include'?'Добавить чаты':'Исключить чаты',true)
  search.value=''
  editor.inert=true
  editor.hidden=true
  picker.hidden=false
  listPicker()
  picker.querySelector('.feRound').focus({preventScroll:true})
  motion(picker,[{opacity:.55,transform:'translateX(32px)'},{opacity:1,transform:'none'}],240)
 }
 function closePicker(apply){
  if(apply)draft=pick
  pick=null
  picker.hidden=true
  editor.hidden=false
  editor.inert=false
  if(apply)render()
  motion(editor,[{opacity:.7,transform:'translateX(-22px)'},{opacity:1,transform:'none'}],240)
  find('[data-fe="'+section+'"]').focus({preventScroll:true})
 }
 function goBack(){
  if(!busy&&!signal.aborted){
   if(mode==='add')back()
   else if(pick)closePicker(false)
   else if(!glyphs.hidden)openEmoji(false)
   else back()
  }
  return true
 }
 async function commit(source){
  if(busy||signal.aborted)return
  const page=pick?picker:editor
  const tick=page.querySelector('.feDone')
  if(tick.disabled)return
  busy=true
  page.setAttribute('aria-busy','true')
  page.inert=true
  tick.disabled=true
  try{
   await save({...folder,name:name.value.trim(),types:[...source.types],include:[...source.include],exclude:[...source.exclude],color})
  }catch(e){
   if(signal.aborted)return
   page.inert=false
   tick.disabled=false
   page.removeAttribute('aria-busy')
   busy=false
   problem(e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Не удалось сохранить папку.')
  }
 }
 function split(value){
  const at=value.indexOf(':')
  return at<0?[value,'']:[value.slice(0,at),value.slice(at+1)]
 }
 function toggle(set,id){if(set.has(id))set.delete(id);else set.add(id)}
 function toggleRoom(id){
  const row=byId.get(id)
  if(!row)return
  if(section==='exclude'){
   toggle(pick.exclude,id)
   if(pick.exclude.has(id))pick.include.delete(id)
  }else if(selected(row)){
   pick.include.delete(id)
   if(pick.types.has(row.type))pick.exclude.add(id)
  }else{
   pick.exclude.delete(id)
   if(!pick.types.has(row.type))pick.include.add(id)
  }
  refreshTicks()
 }
 container.addEventListener('click',e=>{
  const control=e.target.closest('[data-fe]')
  if(!control||busy)return
  e.stopPropagation()
  const [action,id]=split(control.dataset.fe)
  problem()
  haptic?.()
  switch(action){
   case 'back':goBack();break
   case 'save':commit(draft);break
   case 'apply':if(mode==='add')commit(pick);else closePicker(true);break
   case 'include':case 'exclude':showPicker(action);break
   case 'color':color=id;paintColor();break
   case 'emoji':openEmoji(glyphs.hidden);break
   case 'glyph':{
    name.setRangeText(emoji[Number(id)],name.selectionStart,name.selectionEnd,'end')
    openEmoji(false)
    name.focus({preventScroll:true})
    valid()
    break
   }
   case 'removeType':draft.types.delete(id);rows('include');break
   case 'remove':{const [which,rid]=split(id);draft[which].delete(rid);rows(which);break}
   case 'more':more[id]=!more[id];rows(id);break
   case 'type':toggle(pick.types,id);refreshTicks();break
   case 'room':toggleRoom(id);break
   case 'clear':search.value='';listPicker();search.focus();break
  }
 },{signal})
 container.addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();goBack()}
  if(e.key==='Enter'&&!e.isComposing&&(e.target===name||e.target===search))e.target.blur()
 },{signal})
 name.addEventListener('input',()=>{problem();valid()},{signal})
 search.addEventListener('input',listPicker,{signal})
 render()
 if(mode==='add')showPicker('include')
 else editor.querySelector('.feRound').focus({preventScroll:true})
 return {back:goBack}
}
