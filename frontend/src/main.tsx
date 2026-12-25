import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter,Link,NavLink,Routes,Route,Navigate,useLocation,useNavigate} from 'react-router-dom'
import {api,type User} from './api'
import {Form,Input} from './ui'
import {Login,brand} from './login'
import {Create,Detail,Queue} from './tickets'
import {Manage,Dashboard,Activity} from './pages'
import './style.css'


function App(){
 const [user,set]=useState<User|null>(),[rev,bump]=useState(0),[open,toggle]=useState(false),[count,bell]=useState(0)
 const {pathname}=useLocation(),nav=useNavigate()
 useEffect(()=>{
  const expire=()=>set(null)
  window.addEventListener('expired',expire)
  api<User>('/auth/me').then(r=>set(r.data)).catch(expire)
  return ()=>window.removeEventListener('expired',expire)
 },[])
 useEffect(()=>{
  toggle(false)
  if(!user)return
  const load=()=>api('/notifications?page_size=1').then(r=>bell(r.unread)).catch(()=>{})
  load()
  const timer=setInterval(load,60000)
  return ()=>clearInterval(timer)
 },[user,rev,pathname])
 if(user===undefined)return <p>Restoring session…</p>
 if(!user)return pathname!='/login'?<Navigate replace to="/login"/>:<Login onSuccess={account=>{set(account);nav("/dashboard")}}/>
 const admin=user.role==='admin',engineer=user.role==='engineer'
 const p={user,rev,reload:()=>bump(x=>x+1)}
 const links=[['/dashboard','Dashboard'],['/tickets','My tickets'],...(engineer?[['/assigned','Assigned to me']]:[]),...(admin?[['/admin/tickets','All tickets'],['/admin/users','Users'],['/admin/categories','Categories'],['/admin/reports','Reports'],['/admin/audit-logs','Audit logs']]:[]),['/notifications','Notifications'],['/profile','Profile']]
 const denied=<Navigate to="/403" replace/>
 return <div className="shell"><aside className={open?'show':''}>{brand}<small>{user.role} workspace</small>{links.map(([path,title])=><NavLink end to={path} key={path}>{title}</NavLink>)}</aside>
 <main><header><button className="menu" aria-expanded={open} onClick={()=>toggle(!open)}>Menu</button><h1>{links.find(l=>l[0]===pathname)?.[1]||(pathname==='/tickets/new'?'New ticket':'OpsDesk')}</h1>
 <Link to="/notifications" aria-label={count+' unread notifications'}>🔔 {count}</Link>
 <details><summary>{user.name}</summary><section><Link to="/profile">Profile</Link><Form submit={async()=>{await api('/auth/logout','POST');set(null)}}><button>Sign out</button></Form></section></details></header>
 <div className="content" key={pathname}><div className="row justify-between"><small>{user.email}</small><Link className="button" to="/tickets/new">＋ New ticket</Link></div>
 <Routes>
 <Route path="/" element={<Navigate to="/dashboard"/>}/><Route path="/login" element={<Navigate replace to="/dashboard"/>}/>
 <Route path="/dashboard" element={<Dashboard {...p}/>}/>
 <Route path="/tickets" element={<Queue scope="mine" rev={rev}/>}/>
 <Route path="/assigned" element={engineer?<Queue scope="assigned" rev={rev}/>:denied}/>
 <Route path="/admin/tickets" element={admin?<Queue scope="all" rev={rev}/>:denied}/>
 <Route path="/tickets/new" element={<Create/>}/><Route path="/tickets/:id" element={<Detail {...p}/>}/>
 <Route path="/admin/users" element={admin?<Manage {...p}/>:denied}/>
 <Route path="/admin/categories" element={admin?<Manage categories {...p}/>:denied}/>
 <Route path="/admin/reports" element={admin?<Dashboard report {...p}/>:denied}/>
 <Route path="/admin/audit-logs" element={admin?<Activity audit {...p}/>:denied}/>
 <Route path="/notifications" element={<Activity {...p}/>}/>
 <Route path="/profile" element={<section><h2>{user.name} · {user.role}</h2>{user.email}<Form submit={async f=>{await api('/auth/password','PATCH',Object.fromEntries(f));set(null)}}>
 <Input name="current_password" type="password" max={256}/><Input name="password" title="New password" type="password" min={12} max={256}/><button>Change password</button></Form></section>}/>
 <Route path="*" element={<section>{pathname==='/403'?'Access denied':'Page not found'} · <Link to="/dashboard">Back to dashboard</Link></section>}/>
 </Routes></div></main></div>
}
createRoot(document.getElementById('root')!).render(<BrowserRouter><App/></BrowserRouter>)
