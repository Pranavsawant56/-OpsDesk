import {useEffect,useState,type ReactNode,type FormEvent} from 'react'
import {Link} from 'react-router-dom'
import {api,type Page,type Ticket} from './api'
export function filterQuery(form:HTMLFormElement){
 const params=new URLSearchParams()
 new FormData(form).forEach((value,key)=>{
  if(typeof value==='string')params.append(key,value.trim())
 })
 return params.toString()
}
export const label=(s:string)=>s.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase())
export const date=(s:string)=>new Date(s).toLocaleString()
export const priorities=['low','medium','high','critical']
export const states=['open','assigned','in_progress','resolved','closed']
export function Chip({value}:{value:string}){return <span className={'chip '+value}>{label(value)}</span>}
export function Form({submit,children,confirm=false}:{submit:(f:FormData)=>Promise<unknown>,children:ReactNode,confirm?:boolean}){
 const [busy,set]=useState(false),[error,fail]=useState('')
 async function save(e:FormEvent<HTMLFormElement>){
  e.preventDefault()
  if(busy||confirm&&!window.confirm('Apply this change?'))return
  const form=e.currentTarget, data=new FormData(form)
  set(true);fail('')
  try{await submit(data);form.reset()}catch(e){fail((e as Error).message)}finally{set(false)}
 }
 return <form onSubmit={save}><fieldset disabled={busy}>{children}</fieldset>{error&&<p role="alert">{error}</p>}</form>
}
export function Input({name,title=label(name),type='text',min=1,max=100}:{name:string,title?:string,type?:string,min?:number,max?:number}){
 return <label>{title}{type==='area'?<textarea required name={name} minLength={min} maxLength={max}/>:<input name={name} type={type} required minLength={min} maxLength={max}/>}</label>
}
export function Options({items}:{items:string[]}){return items.map(i=><option key={i} value={i}>{label(i)}</option>)}
export function List<T>({path,rev,render}:{path:string,rev:number,render:(items:T[])=>ReactNode}){
 const [page,setPage]=useState(1),[result,set]=useState<Page<T[]>>(),[error,fail]=useState('')
 useEffect(()=>{
  let live=true
  set(undefined);fail('')
  api<T[]>(path+(path.includes('?')?'&':'?')+'page='+page).then(r=>{if(live){if(page>1&&!r.data.length)setPage(1);else set(r)}}).catch(e=>live&&fail(e.message))
  return ()=>{live=false}
 },[page,path,rev])
 if(error)return <p role="alert">{error}</p>
 if(!result)return <p>Loading…</p>
 if(!result.total)return <p>No records found.</p>
 return <>{render(result.data)}{result.total>result.page_size&&<div className="row"><button disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button>Page {page} of {Math.ceil(result.total/result.page_size)}<button disabled={page*result.page_size>=result.total} onClick={()=>setPage(page+1)}>Next</button></div>}</>
}
export function Table({items}:{items:Ticket[]}){
 return items.length?<div className="overflow-x-auto"><table><thead><tr>{['Ticket','Subject','Priority','Status','Assigned to'].map(i=><th key={i}>{i}</th>)}</tr></thead><tbody>{items.map(t=><tr key={t.id}><td><Link to={'/tickets/'+t.id}>{t.ticket_number}</Link></td><td>{t.subject}</td><td><Chip value={t.priority}/></td><td><Chip value={t.status}/></td><td>{t.assignee||'Unassigned'}</td></tr>)}</tbody></table></div>:<p>No tickets yet.</p>
}
