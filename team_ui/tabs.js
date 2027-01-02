 // ── вкладки: чаты, контакты, звонки (ставит tools/build_team_ui.py внутрь hub.js) ──
 // На телефоне прежняя страница тает поверх новой, как в телеграме (glide.js, partTabs). В две колонки таять нечему: там на своих
 // местах проступает новое.
 let moving=[],restTop=0,reel=null,pageEnd=null
 const part=partTabs({layout,inbox,pane,settle(){layout.dataset.view=view;pane.hidden=view==='chats'}})
 function settleSection(){
   part.end()
   for(const a of moving)a.cancel()
   moving=[]
 }
 function glideSection(way){
   const page=view==='chats'?inbox:pane
   if(!page.clientWidth||displayed==='external')return part.end()
   const play=(el,frames,ms,how)=>{const a=el&&motion(el,frames,ms,how);if(a)moving.push(a);return a}
   const end=(a,ms=0)=>{if(a)a.onfinish=()=>setTimeout(()=>{if(moving.includes(a))settleSection()},ms);else settleSection()}
   if(part.sheet)return end(play(part.sheet,[{opacity:1},{opacity:0}],100,{easing:'ease-in-out',fill:'both'}),300)
   const come=(what,dx,ms,opacity=.18)=>play($(what,page),[{opacity,transform:'translateX('+way*dx+'px)'},{opacity:1,transform:'none'}],ms,{easing:teamPageEase})
   come('h1',6,265);come('.listAction svg,.newChat svg',4,210);come('.editRooms',3,225)
   come('.reelKinds .tabItems',7,240);come('.invShelf',9,290)
   end(come('.rows,.hubRows',12,315,.24))
 }
 // Страница контактов или звонков собрана заново — у неё своя прокрутка под шапкой (reel.js).
 function mountReel(){
   pageEnd?.abort();pageEnd=new AbortController()
   reel=makeReel({pane,icon,signal:pageEnd.signal,clean(){search='';render()}})
 }
 signal.addEventListener('abort',()=>pageEnd?.abort(),{once:true})
