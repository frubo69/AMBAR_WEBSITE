 // ── фото переписки во весь экран ──
 // Сам просмотр — viewer.js, один на чат и на карточку человека. Здесь — какие снимки в нём листают и что с ними можно сделать.
 const shots=()=>messages(room()).filter(m=>!m.deleted&&type(m.file)==='image').map(m=>({
   id:m.id,file:m.file,name:get(m.author).name,ts:m.ts,caption:m.text||'',album:m.album&&m.author+' '+m.album
 }))
 function openShot(mid){
   const items=shots(),index=items.findIndex(item=>item.id===mid),stage=document.createElement('div')
   if(index<0)return
   gestures.reset();closeAttach();$('.layout').after(stage);modal='photos'
   gallery.open({stage,items,index})
 }
 function wireShots(){
   const feed=()=>$('.feed'),picture=item=>$('.feed img[data-img="'+item.id+'"]')
   return wirePhotoViewer({
     signal:events.signal,icon,motion,reduced,grow:keyMenu,
     load:item=>getUrl(item.file),save:item=>media(item.id,true),
     seat:picture,draft(item){const img=picture(item);keepStill(item.file.id,img,img.naturalWidth,img.naturalHeight);return lend(item.file)},home:()=>$('.roomAir'),area:feed,behind:feed,
     can(item){
       const m=msg(item.id)
       if(!m)return {}
       return {find:true,reply:!sending&&!rec?.active(),forward:!m.folder,
         erase:[...(m.author===me?[['eraseAll','Удалить у всех']]:[]),['eraseMine','Удалить у меня']]}
     },
     act(name,ids){
       if(name==='forward')return openRelay(loadHaul(ids))
       gallery.dismiss({isAway:true})
       if(name==='find')jump(ids[0])
       else if(name==='reply')respond(ids[0])
       else{haptic('rigid');name==='eraseAll'?erase(ids).catch(fail):eraseMine(ids)}
     },
     leave(){if(modal==='photos'){modal='';readLast()}},
     close(stage){stage.remove();if(modal==='photos')modal=''}
   })
 }
 // Лист «Переслать» поднимался над фото и ушёл — под ним снова оно.
 function backToShot(){
   const stage=$('.pvStage')
   modal='photos';stage.inert=false;$('.pvViewer',stage).focus({preventScroll:true})
 }

