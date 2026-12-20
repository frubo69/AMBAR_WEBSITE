// A live bridge uses the host's existing, same-origin session. No identity or balance comes from the game.
export function createOnlineBridge({base='/api/dr', initData, lang='ru', demo, storageKey, onBack=()=>{}, onClaim, openCatalog, openCart, haptic={}, timeout=10000}={}) {
  const source = new URL(base, location.href);
  if (source.origin !== location.origin) throw new Error('Same-origin bridge required');
  const auth = () => {
    if(!initData) return {};
    const raw=initData();
    if(!raw) throw fail('unauthorized');
    return {Authorization:'tma '+raw};
  };
  const url = (path, query={}) => {
    const u = new URL(source);
    u.pathname = u.pathname.replace(/\/$/, '') + '/' + path;
    u.search = new URLSearchParams(query);
    if (demo) u.searchParams.set('demo', demo);
    return u;
  };
  let origin = Date.now() - performance.now(), closed = false, revision;
  const inflight = new Set(), subscriptions = new Set();
  const fail = code => Object.assign(new Error(code), {code});
  const call = async (path, body, query) => {
    if (closed) throw fail('closed');
    const abort = new AbortController();
    inflight.add(abort);
    const timer = setTimeout(() => abort.abort(), timeout);
    try {
      const res = await fetch(url(path, query), {
        credentials:'same-origin', redirect:'error', headers:{...auth(),...(body===undefined?{}:{'Content-Type':'application/json'})}, cache:'no-store', signal:abort.signal,
        ...(body === undefined ? {} : {method:'POST', body:JSON.stringify(body)})
      });
      const data = await res.json();
      if (!res.ok) throw fail(res.status >= 500 ? 'offline' : data.error || 'request');
      revision = res.headers.get('X-DR-Revision') ?? revision;
      const timestamp = Number(res.headers.get('X-DR-Now')) || data.now;
      if (timestamp) origin = timestamp - performance.now();
      return data;
    } catch (err) {
      if (typeof err.code === 'string') throw err;
      throw fail(closed ? 'closed' : 'offline');
    } finally {
      clearTimeout(timer);
      inflight.delete(abort);
    }
  };
  return {
    lang, openCatalog, openCart, storageKey:storageKey || (demo?'demo_'+demo:'live'), now:()=>origin+performance.now(), back:onBack,
    haptic:Object.fromEntries(['light','medium','heavy','select','success','error','warning']
      .map(kind=>[kind,()=>haptic[kind]?.()])),
    load:()=>call('load'),
    store:()=>call('load',undefined,{view:'store'}),
    board:({from=1,limit=50}={})=>call('board',undefined,{from,limit}),
    async startRun({mode='ranked',requestId}={}) {
      if(mode!=='ranked')return call('start',{mode});
      // A lost response may already have spent the attempt. Retry with the same ticket key.
      const body={mode,requestId:requestId??Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')};
      try{return await call('start',body)}
      catch(error){
        if(error.code!=='offline'||closed||navigator.onLine===false)throw error;
        return call('start',body)
      }
    },
    estimate:score=>call('estimate',undefined,{score}),
    async finishRun({run,score,ticks,jumps}) {
      const size = 50000;
      if (!Array.isArray(jumps) || jumps.length<=size) return call('finish',{run,score,ticks,jumps});
      const parts = Math.ceil(jumps.length/size);
      for (let part=0;part<parts;part++)
        await call('part',{run,part,jumps:jumps.slice(part*size,(part+1)*size)});
      return call('finish',{run,score,ticks,parts});
    },
    setNick:nick=>call('nick',{nick}),
    async claim() {
      const reply = await call('claim',{});
      if (reply.ok && reply.state==='asked' && !closed) await onClaim?.(reply);
      return reply;
    },
    subscribe(notify) {
      if (initData && !closed) {
        // EventSource cannot carry Telegram's Authorization header. Keep initData out of URLs.
        let stopped=false, abort, retry, seen=revision, delay=1000;
        async function connect(){
          if(stopped || closed || document.hidden)return;
          const session=abort=new AbortController();
          try {
            const response=await fetch(url('events'),{credentials:'same-origin',redirect:'error',cache:'no-store',signal:session.signal,
              headers:{...auth(),Accept:'text/event-stream'}});
            if(!response.ok || !response.body)throw fail('offline');
            const reader=response.body.getReader(), decoder=new TextDecoder();
            let buffer='';
            while(!stopped && !closed){
              const {done,value}=await reader.read();
              if(done)break;
              delay=1000;buffer+=decoder.decode(value,{stream:true});
              const lines=buffer.split(/\r?\n/);buffer=lines.pop();
              for(const line of lines)if(line.startsWith('data:')){
                const rev=line.slice(5).trim();
                if(!closed&&!stopped&&seen!==undefined&&seen!==rev)notify();
                seen=rev;
              }
            }
          }catch{}finally{
            if(!closed&&!stopped&&!document.hidden&&abort===session){
              retry=setTimeout(connect,delay);delay=Math.min(delay*2,25000);
            }
          }
        }
        function visibility(){
          clearTimeout(retry);abort?.abort();abort=null;
          if(!document.hidden&&!closed&&!stopped){notify();connect()}
        }
        function stop(){
          stopped=true;clearTimeout(retry);abort?.abort();subscriptions.delete(stop);
          document.removeEventListener('visibilitychange',visibility);
        }
        subscriptions.add(stop);document.addEventListener('visibilitychange',visibility);connect();
        return stop;
      }
      if (closed || typeof EventSource==='undefined') return ()=>{};
      const events = new EventSource(url('events'));
      let seen = revision;
      events.onmessage = e => {
        const previous = seen;
        seen = e.data;
        if (previous !== seen && previous !== undefined && !closed) notify();
      };
      const stop = () => { events.close(); subscriptions.delete(stop); };
      subscriptions.add(stop);
      return stop;
    },
    destroy() {
      closed = true;
      for (const stop of subscriptions) stop();
      for (const abort of inflight) abort.abort();
    }
  };
}
