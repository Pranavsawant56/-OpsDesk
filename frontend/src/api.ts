import {useEffect,useState} from 'react'
export type User={id:number,name:string,email:string,role:string,is_active:boolean}
export type Ticket={id:number,ticket_number:string,subject:string,description:string,priority:string,status:string,version:number,assigned_to:number|null,created_by:number,requester:string,assignee:string|null,category:string,created_at:string,resolution_note:string|null}
export type Page<T>={data:T,total:number,page:number,page_size:number,unread:number}
let refreshing:Promise<Response>|undefined
function send(path:string,method:string,body?:object){
 const file=body instanceof FormData
 const cookie=path==='/auth/refresh'?'csrf_refresh_token':'csrf_access_token'
 const token=document.cookie.split('; ').find(c=>c.startsWith(cookie+'='))?.split('=')[1]||''
 return fetch('/api'+path,{method,headers:{'X-OpsDesk':'1','X-CSRF-TOKEN':token,...(file?{}:{'Content-Type':'application/json'})},body:file?body:JSON.stringify(body)})
}
export async function api<T=unknown>(path:string,method='GET',body?:object,download=false):Promise<Page<T>>{
 let r=await send(path,method,body)
 if(r.status===401 && path!='/auth/login'){
  refreshing??=send('/auth/refresh','POST').finally(()=>refreshing=undefined)
  if((await refreshing).ok)r=await send(path,method,body)
  if(r.status===401)window.dispatchEvent(new Event('expired'))
 }
 if(!r.ok)throw Error((await r.json().catch(()=>null))?.error?.message||'Service unavailable. Please retry.')
 if(download){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(await r.blob())
  a.download=r.headers.get('Content-Disposition')?.split('filename=')[1]?.replaceAll('"','')||'download'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  return {} as Page<T>
 }
 return r.json()
}
export async function all<T>(path:string){
 const items:T[]=[]
 for(let p=1;;p++){
  const r=await api<T[]>(path+(path.includes('?')?'&':'?')+'page_size=100&page='+p)
  items.push(...r.data)
  if(items.length>=r.total||!r.data.length)return items
 }
}
export function useData<T>(path:string,revision:number){
 const [result,set]=useState<{data?:T,error?:string}>({})
 useEffect(()=>{
  let live=true
  set({})
  api<T>(path).then(r=>live&&set({data:r.data})).catch(e=>live&&set({error:e.message}))
  return ()=>{live=false}
 },[path,revision])
 return result
}
