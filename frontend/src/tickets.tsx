import {useEffect,useState} from 'react'
import {useNavigate,useParams,Link,useLocation} from 'react-router-dom'
import {all,api,useData,type Ticket,type User} from './api'
import {filterQuery,Form,List,Table,Options,Input,Chip,date,label,states,priorities} from './ui'
export type Props={user:User,rev:number,reload:()=>void}
export type Category={id:number,name:string,is_active:boolean}
export function Select({path,name,title,empty}:{path:string,name:string,title:string,empty?:string}){
 const [items,set]=useState<Category[]>([]),[err,fail]=useState('')
 useEffect(()=>{all<Category>(path).then(set).catch(e=>fail(e.message))},[path])
 return <label>{title}<select required={!empty} name={name}><option value="">{empty||'Choose…'}</option>{items.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select>{err}</label>
}
function FileInput(){return <label>Attachment · PNG, JPEG or PDF up to 5 MB<input name="file" type="file" accept=".png,.jpg,.jpeg,.pdf"/></label>}
async function upload(path:string,f:FormData){
 const file=f.get('file') as File
 if(!file?.name)throw Error('Select a file.')
 const body=new FormData()
 body.set('file',file)
 await api(path+'/attachments','POST',body)
}
export function Create(){
 const nav=useNavigate()
 return <section><Form submit={async f=>{
  const {file,...body}=Object.fromEntries(f)
  const {data:t}=await api<Ticket>('/tickets','POST',{...body,category_id:Number(body.category_id)})
  const path='/tickets/'+t.id
  let warning=''
  if((file as File).name)try{await upload(path,f)}catch(e){warning='Ticket created. Upload failed. '+(e as Error).message}
  nav(path,{state:warning})
 }}>
 <Input name="subject" min={5} max={150}/><Select path="/categories" name="category_id" title="Category"/>
 <label>Priority<select name="priority" defaultValue="medium"><Options items={priorities}/></select></label>
 <Input name="description" type="area" min={10} max={5000}/><FileInput/><button>Create ticket</button>
 </Form></section>
}
export function Queue({scope,rev}:{scope:string,rev:number}){
 const [q,set]=useState('')
 return <section><form onSubmit={e=>{e.preventDefault();set(filterQuery(e.currentTarget))}} className="row">
 <label>Search<input name="search" maxLength={150} placeholder="Subject or ticket ID"/></label>
 <label>Status<select name="status"><option value="">All</option><Options items={states}/></select></label>
 <label>Priority<select name="priority"><option value="">All</option><Options items={priorities}/></select></label>
 <Select path="/categories" name="category_id" title="Category" empty="All"/>
 <label>Sort<select name="sort"><Options items={['created_at','updated_at','priority','subject']}/></select></label>
 <label>Order<select name="order"><Options items={['desc','asc']}/></select></label><button>Apply</button></form>
 <List<Ticket> key={q} path={'/tickets?scope='+scope+'&'+q} rev={rev} render={items=><Table items={items}/>}/></section>
}
type EventRow={id:number,created_at:string,author:string,message:string,actor:string,action:string,reason:string,previous:string,assignee:string,old_status:string,new_status:string,original_name:string}
export function Detail({user,rev,reload}:Props){
 const path='/tickets/'+useParams().id
 const {data:t,error}=useData<Ticket>(path,rev)
 const warning=useLocation().state
 const admin=user.role==='admin'
 if(!t)return <p>{error||'Loading…'}</p>
 const work=admin||user.role==='engineer'&&user.id===t.assigned_to
 const finish=admin||user.id===t.created_by
 const actions=t.status==='resolved'&&finish?['closed','reopen']:work&&t.status==='assigned'?['in_progress']:work&&t.status==='in_progress'?['resolved']:[]
 const editable=t.status!=='closed'
 async function update(suffix:string,body:object){await api(path+suffix,'PATCH',{version:t!.version,...body});reload()}
 return <>{warning&&<p role="alert">{warning}</p>}<div className="grid gap-5 lg:grid-cols-[3fr_2fr]"><div>
 <section><div className="row"><strong>{t.ticket_number}</strong><Chip value={t.priority}/><Chip value={t.status}/></div>
 <h2>{t.subject}</h2><small>{t.requester} · {t.category} · {date(t.created_at)}</small><p>{t.description}</p>{t.resolution_note&&<p>Resolution · {t.resolution_note}</p>}</section>
 <section><h2>Conversation</h2>{editable&&<Form submit={async f=>{await api(path+'/comments','POST',Object.fromEntries(f));reload()}}><Input name="message" type="area" title="Comment" max={2000}/><button>Post comment</button></Form>}
 <List<EventRow> path={path+'/comments'} rev={rev} render={rows=>rows.map(r=><article key={r.id}><strong>{r.author}</strong> <small>{date(r.created_at)}</small><p>{r.message}</p></article>)}/></section>
 <section><h2>Files</h2><List<EventRow> path={path+'/attachments'} rev={rev} render={rows=>rows.map(r=><Form key={r.id} submit={()=>api(path+'/attachments/'+r.id,'GET',undefined,true)}><button>{r.original_name}</button></Form>)}/>
 {editable&&<Form submit={async f=>{await upload(path,f);reload()}}><FileInput/><button>Upload</button></Form>}</section></div>
 <div><section><h2>{t.assignee||'Unassigned'}</h2>
 {admin&&editable&&t.status!=='resolved'&&<><Form confirm submit={f=>update('/assign',{assigned_to:Number(f.get('engineer'))})}><Select path="/users?active=1&role=engineer" name="engineer" title="Engineer"/><button>Assign</button></Form>
 {t.assigned_to&&<Form confirm submit={f=>update('/assign',{assigned_to:null,reason:f.get('reason')})}><Input name="reason" max={2000}/><button>Unassign</button></Form>}</>}
 {actions.map(status=><Form key={status} confirm={admin||status==='closed'} submit={f=>update('/status',{status,...Object.fromEntries(f)})}>
 {status==='resolved'&&<Input name="resolution_note" type="area" max={2000}/>}
 {(admin||status==='reopen')&&<Input name="reason" max={2000}/>}
 <button>{{closed:'Close ticket',reopen:'Reopen',in_progress:'Start investigation',resolved:'Resolve'}[status]}</button></Form>)}
 {!editable&&<Link to="/tickets/new">Report a new issue</Link>}</section>
 <section><h2>History</h2><List<EventRow> path={path+'/history'} rev={rev} render={rows=>rows.map(r=><article key={r.id}><strong>{label(r.action)}</strong> · {r.actor}<br/><small>{date(r.created_at)}</small><p>{label(r.old_status||'New')} → {label(r.new_status)}{(r.previous||r.assignee)&&' · '+(r.previous||'—')+' → '+(r.assignee||'—')}</p>{r.reason}</article>)}/></section></div></div></>
}
