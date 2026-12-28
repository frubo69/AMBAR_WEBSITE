// Передавать существующий Telegram.WebApp. Без Telegram действия выполняются бесшумно.
function haptic(kind,app=globalThis.Telegram?.WebApp){
 try{
   if(!app?.isVersionAtLeast?.('6.1'))return
   const feedback=app.HapticFeedback
   if(kind==='select')feedback?.selectionChanged?.()
   else if(kind==='light')feedback?.impactOccurred?.('light')
   else if(kind==='error'||kind==='success')feedback?.notificationOccurred?.(kind)
 }catch{}
}
// Mount once for the active support route. The application owns native BackButton visibility.
// Pass measurements to the existing layout. Do not add the two safe areas blindly.
// Usage: const bridge = mountAmbarSupport({container, onBack, onVisible})
// On leaving the route: bridge.destroy()
function mountAmbarSupport({container, onBack, onVisible, app=window.Telegram?.WebApp}) {
  let frame=0, disposed=false
  const v=window.visualViewport, clean=[]
  const supports=version=>!!app?.isVersionAtLeast?.(version)
  function bind(target,name,fn){
    if(!target?.addEventListener)return
    target.addEventListener(name,fn)
    clean.push(()=>target.removeEventListener(name,fn))
  }
  function listen(name,fn){
    if(!app?.onEvent || !app?.offEvent)return
    app.onEvent(name,fn)
    clean.push(()=>app.offEvent(name,fn))
  }
  const px=x=>Math.max(0,Math.round(Number(x)||0))+'px'
  const names=['--support-height','--support-offset','--support-top','--support-bottom']
  const previous=names.map(n=>container.style.getPropertyValue(n))
  function apply(){
    if(disposed || v&&Math.abs(v.scale-1)>.01)return
    const available=v?.height||window.innerHeight
    const height=Math.min(available,app?.viewportHeight||available)
    const top=Math.max(app?.contentSafeAreaInset?.top||0,app?.safeAreaInset?.top||0)
    const bottom=Math.max(app?.contentSafeAreaInset?.bottom||0,app?.safeAreaInset?.bottom||0)
    const vals=[height,v?.offsetTop||0,top,bottom]
    names.forEach((name,i)=>{
      if(container.style.getPropertyValue(name)!==px(vals[i]))container.style.setProperty(name,px(vals[i]))
    })
  }
  function layout(){
    if(disposed)return
    cancelAnimationFrame(frame)
    frame=requestAnimationFrame(apply)
  }
  function resume(){
    if(!disposed && !document.hidden){layout();onVisible?.()}
  }
  bind(v,'resize',layout)
  bind(v,'scroll',layout)
  bind(window,'resize',layout)
  bind(document,'visibilitychange',resume)
  listen('viewportChanged',layout)
  if(supports('8.0')){
    listen('safeAreaChanged',layout)
    listen('contentSafeAreaChanged',layout)
    listen('activated',resume)
  }
  if(onBack&&supports('6.1')&&app.BackButton?.onClick&&app.BackButton?.offClick){
    app.BackButton.onClick(onBack)
    clean.push(()=>app.BackButton.offClick(onBack))
  }
  apply()
  return {
    dismissKeyboard(){
      if(disposed)return
      if(container.contains(document.activeElement))document.activeElement.blur()
      if(supports('9.1'))app.hideKeyboard?.()
    },
    selection(){
      if(!disposed)haptic('select',app)
    },
    failure(){
      if(!disposed)haptic('error',app)
    },
    destroy(){
      if(disposed)return
      disposed=true
      cancelAnimationFrame(frame)
      clean.forEach(fn=>fn())
      names.forEach((name,i)=>previous[i]?container.style.setProperty(name,previous[i]):container.style.removeProperty(name))
    }
  }
}
