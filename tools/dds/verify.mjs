// Только тесты, не импортировать из приложения. Искусственные суммы и даты.
import assert from 'node:assert/strict';
import {createReportSource,operationLedger,notebookRows,ordinal,iso,moveMonth,monthStart,amt,bookNames} from './ledger.mjs';
import {mountDds,mountDdsEntry} from './ambar-dds.mjs';
assert.equal(typeof mountDds,'function');assert.equal(typeof mountDdsEntry,'function');
const lo=ordinal('2024-02-28'),hi=ordinal('2024-03-01');
assert.equal(iso(lo+1),'2024-02-29');
assert.equal(moveMonth(lo,1),hi);assert.equal(monthStart(hi),hi);
assert.throws(()=>ordinal('2024-02-30'));
function row(n,account,amount,group,d=lo,transfer){
  return {id:'e'+n,order:n,account,amount,group,transfer,day:iso(d),posted:true,category:'Статья '+n};
}
const opening={cash:100,rpCoin:35,profitCoin:0},closing={cash:153,rpCoin:32,profitCoin:3};
const entries=[
  row(1,'rp',400,'РП+',lo-1),{...row(2,'rp',300,'РП+'),posted:false},
  {...row(3,'rp',60,'РП+'),note:'<имя> & "комментарий"'},
  row(4,'rp',-5,'РП−',lo,'p1'),row(5,'barra',5,'Барракуда+',lo,'p1'),
  row(6,'rpCoin',10,'РП+'),row(7,'rpCoin',-3,'РП−',lo,'p2'),row(8,'profitCoin',3,'ЧП+',lo,'p2'),
  row(9,'profit',-2,'ЧП+',hi),{...row(10,'rp',-14,'РП−',hi),deposit:16},
  row(11,'rpCoin',-9,'РП−',hi,'p3'),row(12,'rp',9,'Доп РП+',hi,'p3'),row(13,'rpCoin',-1,'РП−',hi),
  row(14,'rp',-10,'РП−',hi+1)
].reverse();
const raw={status:'ready',entries,opening,closing};
const source=createReportSource(raw,lo,hi);
const tuple=m=>[m.opening,m.income,m.expense,m.closing];
assert.deepEqual(tuple(source(lo,hi,1)),[100,72,-19,153]);
assert.deepEqual(tuple(source(lo,hi,2)),[35,13,-13,35]);
assert.deepEqual(tuple(source(lo,hi,0)),[135,68,-15,188]);
assert.equal(source(lo,hi,0).pairs.length,3);
assert.equal(source(lo,hi,0).counted.filter(e=>e.transfer).length,0);
assert.equal(source(lo,hi,1).counted[0].note,'&lt;имя&gt; &amp; &quot;комментарий&quot;');
assert.equal(source(lo+1,lo+1,1).counted.length,0);
assert.equal(source(hi,hi,1).inc.find(e=>e.group==='ЧП+').amount,-2);
assert.equal(source(lo,hi,1).out.find(e=>e.deposit).amount,-14);
for(const scope of [0,1,2]){
  for(let a=lo;a<=hi;a++)for(let b=a;b<=hi;b++){
    const m=source(a,b,scope),book=notebookRows(m);
    assert.equal(m.mismatches.length,0);
    assert.equal(m.opening+m.income+m.expense,m.closing);
    assert.equal(m.closing,book.days.at(-1).cells.end.value);
    assert.equal(book.totals.end.value,m.closing);
    assert.equal(book.totals.open.value,m.opening);
    assert.equal(amt(Object.keys(bookNames).map(key=>({amount:book.totals[key].value}))),m.delta);
    for(const line of book.days){
      const current=source(line.day,line.day,scope);
      assert.equal(line.cells.open.value,current.opening);
      assert.equal(line.cells.end.value,current.closing);
      let n=current.opening;
      for(const op of operationLedger(current)){
        assert.equal(op.before,n);n+=op.event.amount;assert.equal(op.after,n);
      }
      assert.equal(n,current.closing);
    }
  }
}
const broken=createReportSource({...raw,closing:{cash:151,rpCoin:34,profitCoin:3}},lo,hi);
assert.deepEqual(broken(lo,hi,0).mismatches.map(x=>x.diff),[2,-2]);
assert.throws(()=>createReportSource({...raw,entries:entries.filter(e=>e.order!==7)},lo,hi));
assert.throws(()=>createReportSource({...raw,entries:[...entries,entries.find(e=>e.order===6)]},lo,hi));
assert.throws(()=>createReportSource({...raw,entries:[row(1,'barraCoin',1,'Барракуда+')]},lo,hi));
assert.throws(()=>createReportSource({...raw,status:'missing'},lo,hi));
assert.throws(()=>createReportSource({...raw,closing:{}},lo,hi));
const empty=createReportSource({...raw,entries:[],closing:opening},lo,hi);
assert.deepEqual(tuple(empty(lo,hi,0)),[135,0,0,135]);
console.log('ДДС · проверки пройдены. Срезы, календарь, таблицы, переносы, переводы, ошибки и пустые дни.');
