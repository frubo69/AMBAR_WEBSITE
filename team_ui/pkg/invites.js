// A single invitation opens the limited preview directly. Only the server
// supplied title and sender are used on this side of the access boundary.
function invitationRow({invites,btn,icon,esc,face,get}){
  if(!invites.length)return ''
  const count=invites.length,first=invites[0],many=count>1
  const title=many?'Приглашения':first.name
  const by=many?invites.slice(0,3).map(i=>i.name).join(', '):'Приглашает '+get(first.from).name
  const label=many?'Приглашения · '+count:'Приглашение в группу «'+title+'». '+by
  const avatar=many?icon('InviteMail',22):face({type:'group',name:first.name},42)
  const badge=many?'':'<span class="invMail">'+icon('InviteMail',12)+'</span>'
  return btn('invites',label,'<span class="invFaces" aria-hidden="true">'+avatar+badge+'</span>'+
    '<span class="invSummary"><strong class="ell"><bdi>'+esc(title)+'</bdi></strong><small class="ell"><bdi>'+esc(by)+'</bdi></small></span>'+
    (many?'<b>'+count+'</b>':'')+icon('ChevronRight',16),'invRow invBundle')
}

function invitationList({invites,btn,esc,face,get,empty,icon}){
  const cards=invites.map(inv=>{
    const avatar=face({type:'group',name:inv.name},45)
    const group='<h3><bdi>'+esc(inv.name)+'</bdi></h3>'
    const by='<p>Приглашает <bdi>'+esc(get(inv.from).name)+'</bdi></p>'
    const body='<div class="invHeading">'+avatar+'<div>'+group+by+'</div>'+icon('ChevronRight',17)+'</div>'
    return btn('previewInvite:'+inv.id,'Посмотреть '+inv.name,body,'invite invCard','data-inv-id="'+esc(inv.id)+'"')
  }).join('')
  return '<div class="scroll invDeck">'+(cards||empty('Новых приглашений нет','MailCheck'))+'</div>'
}

// No links, downloads, data-mid attributes, actions or normal feed handlers.
// Consecutive messages share one name and the last message carries the avatar.
function invitationMessages({messages,get,ava,icon,day,now,esc,type,duration,empty}){
  const same=(a,b)=>a&&b&&a.author===b.author&&day(a.ts)===day(b.ts)&&Math.abs(b.ts-a.ts)<300000
  return messages.map((m,i)=>{
    const user=get(m.author),d=day(m.ts),prev=messages[i-1]
    const date=!prev||day(prev.ts)!==d?'<div class="previewDate">'+esc(d)+'</div>':''
    const first=!same(prev,m),tail=!same(m,messages[i+1]),f=m.file
    const author=first?'<b><bdi>'+esc(user.name)+'</bdi></b>':''
    const file=f?'<div class="invFile">'+icon(f.voice?'Mic':type(f)==='image'?'Image':type(f)==='video'?'HubVideo':'FileText',18)+
      esc(f.round?'Видеосообщение · '+duration(Math.ceil(f.duration)):f.voice?'Голосовое · '+duration(Math.round(f.duration||0)):f.name||'Вложение')+'</div>':''
    return date+'<div class="invMsg'+(first?' start':'')+(tail?' tail':'')+'">'+
      (tail?ava(user,32):'')+'<div class="bub">'+author+file+'<span class="words" dir="auto">'+messageText(m.text,esc,false)+'</span><time>'+now(m.ts)+'</time></div></div>'
  }).join('')||empty('В группе пока нет сообщений','MessageCircle')
}
