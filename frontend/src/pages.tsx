import {useState} from 'react'
import {Link} from 'react-router-dom'
import {api,useData,type User,type Ticket} from './api'
import {Select,type Props,type Category} from './tickets'
import {filterQuery,Form,Input,List,Options,Table,label,date} from './ui'

type Counts=Record<string,number>
type Summary={total:number,status:Counts,priority:Counts,category:Counts,trend:Counts,recent:Ticket[],average_hours:number|null}
function Chart({title,data}:{title:string,data:Counts}){
 const max=Object.values(data).reduce((largest,n)=>Math.max(largest,n),1)
 return <section><h2>{title}</h2>{Object.entries(data).map(([k,n])=><div className="bar" key={k}><span>{label(k)}</span><div><i style={{width:100*n/max+'%'}}/></div><b>{n}</b></div>)}{!Object.keys(data).length&&'No data'}</section>
}
function Filters({set,audit=false}:{set:(s:string)=>void,audit?:boolean}){
 return <form className="row" onSubmit={e=>{e.preventDefault();set(filterQuery(e.currentTarget))}}>
 <label>From<input name="from" type="date"/></label><label>Through<input name="to" type="date"/></label>
 {audit&&<><Select path="/users" title="Actor" name="actor_id" empty="All"/><label>Action<input name="action"/></label></>}
 <button>Filter</button></form>
}
export function Dashboard({report=false,rev,user}:Props&{report?:boolean}){
 const [q,set]=useState('')
 const {data:s,error}=useData<Summary>(report?'/reports/tickets?'+q:'/dashboard/stats',rev)
 const queue=user.role==='admin'?'/admin/tickets':user.role==='engineer'?'/assigned':'/tickets'
 return <>{report&&<section><Filters set={set}/><Form submit={()=>api('/reports/tickets/export?'+q,'GET',undefined,true)}><button>Export CSV</button></Form></section>}
 {s?<><div className="grid grid-cols-2 xl:grid-cols-4 gap-4">{Object.entries({total:s.total,open:s.status.open,in_progress:s.status.in_progress,resolved:s.status.resolved}).map(([k,n])=><section className={'stat '+k} key={k}>{label(k)}<strong>{n}</strong></section>)}</div>
 <div className="grid md:grid-cols-2 gap-4"><Chart title={report?'Tickets by date':'Last seven days'} data={s.trend}/><Chart title="Priority" data={s.priority}/></div>
 <section>Active workload <b>{s.status.assigned+s.status.in_progress}</b> · Average resolution <b>{s.average_hours===null?'No resolutions':s.average_hours+' h'}</b></section>
 {report?<div className="grid md:grid-cols-2 gap-4"><Chart title="Categories" data={s.category}/><Chart title="Status" data={s.status}/></div>:<section><Link className="float-right" to={queue}>View queue →</Link><h2>Recently updated</h2><Table items={s.recent}/></section>}</>:<p>{error||'Loading…'}</p>}</>
}
const roles=['employee','engineer','admin']
export function Manage({categories=false,user,rev,reload}:Props&{categories?:boolean}){
 const [q,set]=useState('')
 const path=categories?'/categories':'/users'
 return <><section><h2>{categories?'New category':'New account'}</h2>
 <Form confirm submit={async f=>{await api(path,'POST',Object.fromEntries(f));reload()}}>
 <Input name="name" max={categories?80:100}/>{!categories&&<><Input name="email" type="email" max={191}/><Input name="password" type="password" min={12} max={256}/><label>Role<select name="role"><Options items={roles}/></select></label></>}
 <button>Create</button></Form></section>
 <section>{!categories&&<label>Search users<input value={q} onChange={e=>set(e.target.value)}/></label>}
 <List<User&Category> key={q} path={path+'?all=1&search='+encodeURIComponent(q)} rev={rev} render={rows=>rows.map(r=><article key={r.id}><b>{r.name}</b> {r.email} · {r.is_active?'Active':'Inactive'}
 {(categories||r.id!==user.id)&&<Form confirm submit={async f=>{
 await api(path+'/'+r.id,'PATCH',{...Object.fromEntries(f),is_active:f.has('is_active')});reload()
 }}>
 {categories?<label>Name<input name="name" required maxLength={80} defaultValue={r.name}/></label>:<label>Role<select name="role" defaultValue={r.role}><Options items={roles}/></select></label>}
 <label>Active<input type="checkbox" name="is_active" defaultChecked={r.is_active}/></label><button>Save</button></Form>}</article>)}/></section></>
}
type Log={id:number,actor:string,action:string,entity_type:string,entity_id:number,created_at:string,message:string,read_at:string,ticket_id:number}
export function Activity({audit=false,rev,reload}:Props&{audit?:boolean}){
 const [q,set]=useState('')
 async function read(path:string){await api('/notifications/'+path,'PATCH');reload()}
 return <section>{audit?<Filters set={set} audit/>:<div className="row"><label>Unread only<input type="checkbox" onChange={e=>set(e.target.checked?'unread=1':'')}/></label><Form submit={()=>read('read-all')}><button>Mark all read</button></Form></div>}
 <List<Log> key={q} path={(audit?'/audit-logs?':'/notifications?')+q} rev={rev} render={rows=>rows.map(r=><article key={r.id}><small>{date(r.created_at)}</small><br/>{audit?<>{r.actor||'Anonymous'} · {label(r.action)} · {r.entity_type} {r.entity_id}</>:<><Link to={'/tickets/'+r.ticket_id}>{r.message}</Link>{!r.read_at&&<Form submit={()=>read(r.id+'/read')}><button>Mark read</button></Form>}</>}</article>)}/></section>
}
