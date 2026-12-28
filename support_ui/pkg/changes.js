// В демо роль client уже ограничена своими ветками, имя оператора заменяет ID.
// На сервере проверить доступ к ветке и ID автора из сессии. В одной транзакции
// сверить версию, сохранить прежний текст и обновить тело, версию и время БД.
// Отдавать историю отдельным запросом только сотрудникам с правом просмотра.
function canEditMessage(t,m,role,me){
  if(!m || !Array.isArray(t?.messages) || !t.messages.includes(m))return false
  if(m.client_hidden_at!=null || m.voice || m.type==='voice' || m.delivery!=='ok' || m.from!==role)return false
  return role==='client' || (role==='op' && !!me && m.author===me && t.agent===me)
}

function supportVersionText(body,lang){
  if(Array.isArray(body))return body[lang==='en'?1:0]??body[0]??''
  return body??''
}

function applyMessageEdit(t,m,{role,me,text,version=0,at,lang}){
  if(!canEditMessage(t,m,role,me))return {ok:false,reason:'forbidden'}
  const previousAt=m.editedAt??m.at
  if(!Number.isSafeInteger(version) || version<0 || version>=Number.MAX_SAFE_INTEGER ||
     version!==(m.version??0) || !Number.isFinite(at) || at<previousAt)
    return {ok:false,reason:'conflict'}
  if(typeof text!=='string')return {ok:false,reason:'empty'}
  const body=text.trim(), photo=Array.isArray(m.images)&&m.images.length>0
  if(!body&&!photo)return {ok:false,reason:'empty'}
  if(body.length>(role==='client'?1000:3000))return {ok:false,reason:'length'}
  const before=supportVersionText(m.body,lang)
  if(body===before.trim())return {ok:false,reason:'unchanged'}
  const history=[...(m.history??[]),{body:before,at:previousAt}]
  Object.assign(m,{history,body,editedAt:at,version:version+1})
  return {ok:true}
}

function readVersions(m,role){
  if((role!=='op' && role!=='star') || m?.delivery!=='ok')return []
  const versions=(m.history??[]).map(v=>({body:supportVersionText(v.body),at:v.at}))
  versions.push({body:supportVersionText(m.body),at:m.editedAt??m.at})
  return versions
}
