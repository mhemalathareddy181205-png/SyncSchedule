import React, {useEffect,useMemo,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {io} from 'socket.io-client';
import {CalendarDays, Clock3, Users, LogOut, Plus, Pencil, Trash2, Download, RefreshCw, X, CheckCircle2, CalendarCheck, Eye} from 'lucide-react';
import './style.css';

const API='';
async function api(path, options={}) {
  const res=await fetch(API+path,{credentials:'include',headers:{'Content-Type':'application/json',...(options.headers||{})},...options});
  const data=await res.json().catch(()=>({}));
  if(!res.ok) throw new Error(data.error||'Something went wrong');
  return data;
}
function App(){
 const [user,setUser]=useState(null),[email,setEmail]=useState('employee@syncschedule.demo'),[password,setPassword]=useState('Employee@123');
 const [tab,setTab]=useState('mine'),[mine,setMine]=useState([]),[other,setOther]=useState([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const [modal,setModal]=useState(false),[editing,setEditing]=useState(null),[form,setForm]=useState({title:'',description:'',event_date:new Date().toISOString().slice(0,10),start_time:'09:00',end_time:'10:00',status:'Busy',notes:''});
 const [markdown,setMarkdown]=useState(false);
 const isEmployee=user?.role==='employee';
 const otherName=isEmployee?'Manager':'Employee';
 async function load(){
   if(!user)return;
   setBusy(true);
   try { const [a,b]=await Promise.all([api('/api/schedules?owner=me'),api('/api/schedules?owner=other')]);setMine(a.schedules);setOther(b.schedules); }
   catch(e){setError(e.message)} finally{setBusy(false)}
 }
 useEffect(()=>{api('/api/me').then(d=>setUser(d.user)).catch(()=>{});},[]);
 useEffect(()=>{if(user)load()},[user]);
 useEffect(()=>{
   if(!user)return;
   const socket=io({withCredentials:true});
   socket.on('schedule_changed',e=>{load(); if(e.owner_id!==user.id)setNotice('The other person updated their schedule.');});
   return()=>socket.disconnect();
 },[user]);
 async function login(e){e.preventDefault();setError('');try{const d=await api('/api/login',{method:'POST',body:JSON.stringify({email,password})});setUser(d.user)}catch(e){setError(e.message)}}
 async function logout(){await api('/api/logout',{method:'POST'});setUser(null);setMine([]);setOther([])}
 function openNew(){setEditing(null);setForm({title:'',description:'',event_date:new Date().toISOString().slice(0,10),start_time:'09:00',end_time:'10:00',status:'Busy',notes:''});setModal(true)}
 function openEdit(item){setEditing(item.id);setForm({title:item.title,description:item.description||'',event_date:item.event_date,start_time:item.start_time,end_time:item.end_time,status:item.status,notes:item.notes||''});setModal(true)}
 async function save(e){e.preventDefault();setError('');try{await api(editing?`/api/schedules/${editing}`:'/api/schedules',{method:editing?'PUT':'POST',body:JSON.stringify(form)});setModal(false);setNotice(editing?'Schedule updated.':'Schedule added.');await load()}catch(e){setError(e.message)}}
 async function remove(id){if(!confirm('Delete this schedule item?'))return;try{await api(`/api/schedules/${id}`,{method:'DELETE'});setNotice('Schedule deleted.');load()}catch(e){setError(e.message)}}
 const list=tab==='mine'?mine:other;
 const sorted=[...list].sort((a,b)=>(a.event_date+a.start_time).localeCompare(b.event_date+b.start_time));
 const grouped=useMemo(()=>sorted.reduce((acc,x)=>{(acc[x.event_date]??=[]).push(x);return acc},{}),[sorted]);
 function exportMd(){const content=sorted.map(x=>`## ${x.title}\n- Date: ${x.event_date}\n- Time: ${x.start_time}–${x.end_time}\n- Status: ${x.status}\n- Details: ${x.description||'—'}\n- Notes: ${x.notes||'—'}`).join('\n\n');const blob=new Blob([`# ${tab==='mine'?'My':'Other person'} schedule\n\n${content}`],{type:'text/markdown'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='syncschedule.md';a.click();URL.revokeObjectURL(a.href)}
 if(!user)return <div className="login-wrap"><div className="login-card"><div className="brand-mark"><CalendarCheck size={26}/></div><p className="eyebrow">WORKPLACE CALENDAR</p><h1>Welcome to <span>SyncSchedule</span></h1><p className="muted">One shared view of availability. Two independent schedules.</p><form onSubmit={login}><label>Email address</label><input type="email" value={email} onChange={e=>setEmail(e.target.value)} required/><label>Password</label><input type="password" value={password} onChange={e=>setPassword(e.target.value)} required/><button className="primary full">Sign in</button></form>{error&&<p className="error">{error}</p>}<div className="demo"><b>Demo accounts</b><button onClick={()=>{setEmail('employee@syncschedule.demo');setPassword('Employee@123')}}>Use Employee</button><button onClick={()=>{setEmail('manager@syncschedule.demo');setPassword('Manager@123')}}>Use Manager</button></div></div></div>;
 return <div className="app-shell"><aside className="sidebar"><div className="brand"><div className="brand-mark"><CalendarCheck/></div><b>SyncSchedule</b></div><div className="profile"><div className="avatar">{user.name[0]}</div><div><b>{user.name}</b><small>{user.role}</small></div></div><p className="nav-label">WORKSPACE</p><button className={tab==='mine'?'nav active':'nav'} onClick={()=>setTab('mine')}><CalendarDays size={18}/> My schedule</button><button className={tab==='other'?'nav active':'nav'} onClick={()=>setTab('other')}><Eye size={18}/> {otherName}'s schedule</button><div className="sidebar-bottom"><div className="live-pill"><span/> Live sync enabled</div><button className="nav" onClick={logout}><LogOut size={18}/> Sign out</button></div></aside>
 <main className="main"><header><div><p className="eyebrow">YOUR WORKSPACE / {tab==='mine'?'PERSONAL CALENDAR':`${otherName.toUpperCase()} CALENDAR`}</p><h1>{tab==='mine'?'My schedule':`${otherName}'s schedule`}</h1><p className="muted">{tab==='mine'?'Manage your availability and meetings.':'View availability before requesting a meeting.'}</p></div><div className="header-actions"><button className="outline" onClick={load}><RefreshCw size={16}/> Refresh</button>{tab==='mine'&&<button className="primary" onClick={openNew}><Plus size={17}/> Add schedule</button>}</div></header>
 <div className="stats"><div className="stat"><CalendarDays/><div><small>Schedule items</small><b>{list.length}</b></div></div><div className="stat"><Clock3/><div><small>Available blocks</small><b>{list.filter(x=>x.status==='Available').length}</b></div></div><div className="stat"><Users/><div><small>Shared with</small><b>{otherName}</b></div></div></div>
 {notice&&<div className="notice"><CheckCircle2 size={16}/>{notice}<button onClick={()=>setNotice('')}><X size={14}/></button></div>}{error&&<div className="error-banner">{error}<button onClick={()=>setError('')}>×</button></div>}
 <div className="toolbar"><div><b>{tab==='mine'?'Your calendar':`${otherName}'s calendar`}</b><small>{tab==='mine'?'Only you can edit these entries.':'View-only shared schedule.'}</small></div><div className="tools"><button className="outline small" onClick={exportMd}><Download size={15}/> Export Markdown</button><button className="outline small" onClick={()=>setMarkdown(!markdown)}> {markdown?'Hide':'Preview'} notes</button></div></div>
 {markdown&&<div className="markdown"><b>Markdown preview</b><pre>{sorted.map(x=>`## ${x.title}\n${x.event_date} · ${x.start_time}–${x.end_time} · ${x.status}\n${x.notes||x.description||''}`).join('\n\n')||'No schedule entries yet.'}</pre></div>}
 {busy?<div className="empty">Loading schedules…</div>:Object.keys(grouped).length===0?<div className="empty"><CalendarDays size={30}/><h3>No schedule entries yet</h3><p>{tab==='mine'?'Add your first schedule item.':'The other person has not added any schedule items.'}</p>{tab==='mine'&&<button className="primary" onClick={openNew}><Plus size={16}/> Add schedule</button>}</div>:Object.entries(grouped).map(([date,items])=><section className="day" key={date}><div className="day-title"><span>{new Date(date+'T12:00:00').toLocaleDateString(undefined,{weekday:'long',month:'long',day:'numeric',year:'numeric'})}</span><small>{items.length} item{items.length!==1?'s':''}</small></div>{items.map(item=><article className="event" key={item.id}><div className="event-time">{item.start_time}<span>{item.end_time}</span></div><div className="event-bar" data-status={item.status}></div><div className="event-info"><div className="event-head"><h3>{item.title}</h3><span className={'status '+item.status.toLowerCase()}>{item.status}</span></div><p>{item.description||'No description provided.'}</p>{item.notes&&<small className="notes">{item.notes}</small>}</div>{tab==='mine'&&<div className="event-actions"><button title="Edit" onClick={()=>openEdit(item)}><Pencil size={16}/></button><button title="Delete" onClick={()=>remove(item.id)}><Trash2 size={16}/></button></div>}</article>)}</section>)}
 <footer>SyncSchedule · Changes sync automatically across both signed-in desktops.</footer></main>
 {modal&&<div className="modal-backdrop" onClick={()=>setModal(false)}><div className="modal" onClick={e=>e.stopPropagation()}><div className="modal-head"><div><p className="eyebrow">PERSONAL CALENDAR</p><h2>{editing?'Edit schedule':'Add schedule'}</h2></div><button onClick={()=>setModal(false)}><X/></button></div><form onSubmit={save}><label>Title *</label><input value={form.title} onChange={e=>setForm({...form,title:e.target.value})} required placeholder="e.g. Project review"/><label>Description</label><input value={form.description} onChange={e=>setForm({...form,description:e.target.value})} placeholder="What is this time for?"/><div className="two"><div><label>Date *</label><input type="date" value={form.event_date} onChange={e=>setForm({...form,event_date:e.target.value})} required/></div><div><label>Status</label><select value={form.status} onChange={e=>setForm({...form,status:e.target.value})}><option>Busy</option><option>Available</option><option>Meeting</option></select></div></div><div className="two"><div><label>Start time *</label><input type="time" value={form.start_time} onChange={e=>setForm({...form,start_time:e.target.value})} required/></div><div><label>End time *</label><input type="time" value={form.end_time} onChange={e=>setForm({...form,end_time:e.target.value})} required/></div></div><label>Notes (Markdown supported)</label><textarea rows="3" value={form.notes} onChange={e=>setForm({...form,notes:e.target.value})} placeholder="Add agenda or context…"/><div className="modal-actions"><button type="button" className="outline" onClick={()=>setModal(false)}>Cancel</button><button className="primary">{editing?'Save changes':'Create schedule'}</button></div></form></div></div>}
 </div>
}
createRoot(document.getElementById('root')).render(<App/>);
