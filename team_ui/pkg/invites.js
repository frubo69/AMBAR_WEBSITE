// Pending entries use only the room title and inviter from state.invites.
function invitationRow({invites,btn,icon,esc,face}){
  if(!invites.length)return ''
  const count=invites.length,first=invites.slice(0,3)
  const title=count===1?'Приглашение':'Приглашения'
  const avatars=first.map(item=>face({type:'group',name:item.name},count===1?36:31)).join('')
  const names=count===1?'<bdi>'+esc(first[0].name)+'</bdi>':''
  const caption=count===1?title+' в группу «'+first[0].name+'»':title+' · '+count
  const label='<span class="invFaces" aria-hidden="true">'+avatars+'</span>'+
    '<span class="invSummary"><strong class="ell">'+title+'</strong>'+(names?'<small class="ell">'+names+'</small>':'')+'</span>'+
    '<b>'+count+'</b>'+icon('ChevronRight',15)
  return btn('invites',caption,label,'invRow invBundle','aria-haspopup="dialog"')
}

function invitationList({invites,btn,esc,face,get,empty,icon}){
  const cards=invites.map((inv,index)=>{
    const inviter=get(inv.from)?.name||'Сотрудник'
    const avatar=face({type:'group',name:inv.name},40)
    const group='<h3><bdi>'+esc(inv.name)+'</bdi></h3>'
    const by='<p>Приглашает <bdi>'+esc(inviter)+'</bdi></p>'
    const body='<div class="invHeading">'+avatar+'<div>'+group+by+'</div>'+icon('ChevronRight',18)+'</div>'
    return btn('previewInvite:'+inv.id,'Посмотреть '+inv.name,body,'invite invCard','data-inv-id="'+esc(inv.id)+'" style="--invDelay:'+Math.min(index,4)*38+'ms"')
  }).join('')
  return '<div class="scroll invDeck">'+(cards||empty('Новых приглашений нет','MailCheck'))+'</div>'
}
