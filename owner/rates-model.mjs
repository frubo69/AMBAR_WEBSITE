// Keep decimal strings intact. Exchange quotes and editable client rates have different precision rules.
export function rateDecimal(input){
 if(typeof input!=='string'&&typeof input!=='number')return null;
 const raw=String(input).trim().replace(',','.');
 if(!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(raw))return null;
 const [integer,fraction='']=raw.split('.');
 const whole=integer.replace(/^0+/,'')||'0',significant=fraction.replace(/0+$/,'');
 return {whole,fraction,significant,value:whole+(fraction?'.'+fraction:'')};
}
export function quote(value){
 if(typeof value==='number'&&value>0&&value<1e-6)return '0.0000';
 const d=rateDecimal(value);
 if(!d||(d.whole==='0'&&!d.significant))return '—';
 const digits=d.whole==='0'?4:2;
 return d.whole+'.'+d.fraction.slice(0,digits).padEnd(digits,'0');
}
export function parseClient(text,current){
 const prev=rateDecimal(current),d=rateDecimal(text);
 const keep=kind=>({kind,value:String(current??'')});
 if(!d||(d.whole==='0'&&!d.significant))return keep('invalid');
 if(d.whole.length>2||Number(d.whole)>50||(d.whole==='50'&&d.significant))return keep('over');
 if(prev&&d.whole===prev.whole&&d.significant===prev.significant)return keep('same');
 return {kind:'changed',value:d.value};
}
export function findRates(rows,query){
 const norm=s=>String(s??'').toLowerCase().replace(/ё/g,'е').trim();
 const terms=norm(query).split(/\s+/).filter(Boolean);
 return rows.filter(row=>{
  const label=norm(row.code+' '+row.name);
  return terms.every(term=>label.includes(term));
 });
}
export function rateStamp(received,stale,now=Date.now()){
 const date=new Date(received),reference=new Date(now);
 if(received==null||!Number.isFinite(date.getTime()))return 'не удалось загрузить';
 const fmt=new Intl.DateTimeFormat('ru-RU',{timeZone:'Asia/Dubai',year:'numeric',month:'long',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
 const parts=d=>Object.fromEntries(fmt.formatToParts(d).map(x=>[x.type,x.value]));
 const then=parts(date),today=Number.isFinite(reference.getTime())?parts(reference):{};
 const time=then.hour+':'+then.minute;
 if(!stale&&['year','month','day'].every(k=>then[k]===today[k]))return 'сегодня в '+time;
 return (stale?'молчит · последнее ':'')+then.day+' '+then.month+', '+time;
}
