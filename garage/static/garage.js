'use strict';
const $ = id => document.getElementById(id);
const categories = {rc:'Registration certificate',insurance:'Insurance',puc:'PUC',fitness:'Fitness certificate',permit:'Permit',road_tax:'Road tax',warranty:'Warranty',purchase:'Purchase invoice',finance:'Finance / loan',hypothecation:'Hypothecation',noc:'NOC',service:'Service',repair:'Repair',claim:'Insurance claim',other:'Other record'};
const display = value => String(value || '').replaceAll('_',' ').replace(/^./, c=>c.toUpperCase());
const rupees = n => Number(n).toLocaleString('en-IN',{style:'currency',currency:'INR'});
let vehicles = [], selectedId = null, detail = null, editId = null, generation = 0;
function element(tag, text, cls) {const node = document.createElement(tag); if(text !== undefined && text !== null) node.textContent = text; if(cls) node.className=cls; return node;}
function tag(text, status) {return element('span',text,'tag '+status);}
function notice(message, error=false) {const node=$('notice');node.textContent=message;node.className=message?'notice'+(error?' error':''):'';}
function empty(container, text) {container.replaceChildren(element('p',text,'empty'));}
function route(id) {return 'api/vehicles/'+encodeURIComponent(id);}
async function api(path, method='GET', body) {
  const options={method,credentials:'same-origin',cache:'no-store',headers:{}};
  if (body!==undefined){options.headers={'Content-Type':'application/json','X-Garage-Request':'1'};options.body=JSON.stringify(body);}
  const result=await fetch(path,options);
  if(!result.ok){const json=await result.json().catch(()=>({}));throw new Error(typeof json.detail==='string'?json.detail:'Unable to complete request ('+result.status+')');}
  return result.json();
}
function metrics() {
  const operating=vehicles.filter(v=>['active','under_repair'].includes(v.status));
  const compliance=operating.flatMap(v=>v.compliance);
  $('total').textContent=vehicles.length;
  $('activeCount').textContent=vehicles.filter(v=>v.status==='active').length+' active';
  $('repairCount').textContent=vehicles.filter(v=>v.status==='under_repair').length;
  $('dueCount').textContent=compliance.filter(c=>c.state==='due').length;
  $('expiredCount').textContent=compliance.filter(c=>c.state==='expired').length;
  $('missingCount').textContent=compliance.filter(c=>['missing','unknown','not_yet_valid'].includes(c.state)).length;
  const totals=vehicles.reduce((t,v)=>[t[0]+Number(v.logged_amounts.insurance),t[1]+Number(v.logged_amounts.maintenance)],[0,0]);
  $('insuranceTotal').textContent=rupees(totals[0]);$('maintenanceTotal').textContent=rupees(totals[1]);
  const distribution=$('distribution');distribution.replaceChildren();
  const counts=new Map();
  for(const v of vehicles)counts.set(v.showroom,(counts.get(v.showroom)||0)+1);
  [...counts].sort(([a],[b])=>a.localeCompare(b)).forEach(([site,count])=>{
    const b=element('button',site+' · '+count);b.type='button';b.addEventListener('click',()=>{$('siteFilter').value=site;renderVehicles();});distribution.append(b);
  });
  if(!counts.size)distribution.append(element('span','No vehicles yet.','muted'));
}
function filterSites() {
  const old=$('siteFilter').value;
  $('siteFilter').replaceChildren(new Option('All showrooms',''));
  [...new Set(vehicles.map(v=>v.showroom))].sort().forEach(site=>$('siteFilter').append(new Option(site,site)));
  if([...$('siteFilter').options].some(o=>o.value===old)) $('siteFilter').value=old;
}
function renderVehicles(){
  const q=$('search').value.toLowerCase().trim(), site=$('siteFilter').value,status=$('statusFilter').value;
  const shown=vehicles.filter(v=>(!site||v.showroom===site)&&(!status||v.status===status)&&(!q||[v.registration,v.make,v.model,v.custodian,v.showroom].join(' ').toLowerCase().includes(q)||v.registration.toLowerCase().includes(q.replace(/[- ]/g,''))));
  $('vehicleCount').textContent=shown.length+' of '+vehicles.length;
  const list=$('vehicleList');list.replaceChildren();
  if (!shown.length){empty(list,vehicles.length?'No vehicles match the filters.':'No vehicles yet. Add your first vehicle.');return;}
  shown.forEach(v=>{
    const b=element('button',null,'vehicle-item');b.type='button';b.setAttribute('aria-pressed',v.id===selectedId?'true':'false');
    const text=element('div');
    text.append(element('strong',v.registration),element('small',[v.make+' '+v.model,v.showroom].join(' · ')));
    b.append(text,tag(display(v.status),v.status));b.addEventListener('click',()=>selectVehicle(v.id,true));list.append(b);
  });
}
async function refreshList() {
  vehicles=await api('api/vehicles');metrics();filterSites();renderVehicles();
}
function resetDetail(){
  selectedId=null;detail=null;$('emptyDetail').hidden=false;$('profile').hidden=true;renderVehicles();
}
async function selectVehicle(id,scroll=false) {
  selectedId=id;detail=null;const token=++generation;renderVehicles();$('profile').hidden=true;$('emptyDetail').hidden=false;
  $('vehicleTitle').textContent='Loading vehicle…';
  try {
    const data=await api(route(id));
    if(generation!==token)return;
    detail=data;renderDetail();
    if(scroll && window.matchMedia('(max-width:760px)').matches) $('detail').scrollIntoView({block:'start',behavior:'smooth'});
  } catch(error){if(generation===token){resetDetail();$('vehicleTitle').textContent='Select a vehicle';notice(error.message,true);}}
}
function renderDetail(){
  const v=detail.vehicle;
  $('emptyDetail').hidden=true;$('profile').hidden=false;
  $('regTitle').textContent=v.registration;$('modelTitle').textContent=[v.make+' '+v.model,v.year,v.showroom].filter(Boolean).join(' · ');
  const fields={Status:display(v.status),Type:display(v.vehicle_type),Fuel:display(v.fuel),Ownership:display(v.ownership),'Registered owner':v.owner,Custodian:v.custodian,'Chassis / VIN':v.chassis_number,'Engine / motor number':v.engine_number,Notes:v.notes};
  $('profileFields').replaceChildren();
  for(const [key,value] of Object.entries(fields)){
    const div=element('div');div.append(element('dt',key),element('dd',value||'—'));$('profileFields').append(div);
  }
  const renew=$('renewalList');renew.replaceChildren();
  detail.compliance.forEach(c=>{
    const row=element('div',null,'renewal-row');const left=element('div');
    let desc=c.expires_on?'Expires '+c.expires_on:'No expiry date';
    if(c.days!==null)desc+=' · '+(c.days<0?Math.abs(c.days)+' days overdue':c.days+' days left');
    left.append(element('strong',categories[c.category]),element('small',desc));row.append(left,tag(display(c.state),c.state));renew.append(row);
  });
  const recordList=$('recordList');recordList.replaceChildren();const current=new Set(detail.compliance.map(c=>c.record_id));
  if(!detail.records.length)empty(recordList,'No records uploaded.');
  detail.records.forEach(r=>{
    const card=element('article',null,'record'),head=element('div',null,'panel-heading'),title=element('div');
    title.append(element('strong',r.title),element('small',[categories[r.category],r.number,r.provider].filter(Boolean).join(' · ')));
    head.append(title);if(current.has(r.id))head.append(tag('Current','valid'));
    card.append(head);
    const facts=[r.valid_from?'From '+r.valid_from:'',r.expires_on?'Expires '+r.expires_on:'',r.amount!==null?'Amount '+rupees(r.amount):'',r.idv!==null?'IDV '+rupees(r.idv):''].filter(Boolean);
    if(facts.length)card.append(element('small',facts.join(' · ')));
    if(r.notes)card.append(element('p',r.notes));
    if(r.filename){const link=element('a','Download '+r.filename);link.href=route(v.id)+'/records/'+r.id+'/file';card.append(link);}
    recordList.append(card);
  });
  const history=$('historyList');history.replaceChildren();
  detail.history.forEach(h=>{
    const row=element('div',null,'activity'),stamp=new Date(h.created_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'});
    row.append(element('strong',h.action==='record_added'?'Record added: '+h.title:display(h.action)),element('small',stamp+' · '+h.actor));
    if(h.changes && Object.keys(h.changes).length){
      const more=element('details');more.append(element('summary','View changes'));
      Object.entries(h.changes).forEach(([key,x])=>more.append(element('div',display(key)+': '+String(x.before??'—')+' → '+String(x.after??'—'))));row.append(more);
    }
    history.append(row);
  });
}
function openVehicle(edit){
  const form=$('vehicleForm');form.reset();$('vehicleError').textContent='';editId=edit?detail.vehicle.id:null;
  $('vehicleDialogTitle').textContent=edit?'Edit vehicle':'Add vehicle';
  if(edit){for(const [key,value] of Object.entries(detail.vehicle)){const field=form.elements.namedItem(key);if(field){if(field.type==='checkbox')field.checked=Boolean(value);else field.value=value??'';}}}
  $('vehicleDialog').showModal();
}
async function submit(form, errorNode, task) {
  const button=form.querySelector('button[type=submit]');button.disabled=true;errorNode.textContent='';
  try{await task();}catch(error){errorNode.textContent=error.message;}finally{button.disabled=false;}
}
$('newVehicle').addEventListener('click',()=>openVehicle(false));
$('editVehicle').addEventListener('click',()=>openVehicle(true));
$('vehicleForm').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;
  submit(form,$('vehicleError'),async()=>{
    const data=Object.fromEntries(new FormData(form));data.year=data.year?Number(data.year):null;
    ['puc_required','fitness_required','permit_required','road_tax_required'].forEach(k=>data[k]=form.elements.namedItem(k).checked);
    if(editId!==null)data.revision=detail.vehicle.revision;
    const saved=await api(editId===null?'api/vehicles':route(editId),editId===null?'POST':'PUT',data);
    $('vehicleDialog').close();notice('Vehicle saved.');
    try{await refreshList();await selectVehicle(saved.id);}catch(error){notice('Vehicle saved, but refresh failed: '+error.message,true);}
  });
});
Object.entries(categories).forEach(([key,val])=>$('category').append(new Option(val,key)));
$('addRecord').addEventListener('click',()=>{$('recordForm').reset();$('recordError').textContent='';$('recordDialog').showModal();});
function fileBase64(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=()=>reject(new Error('Unable to read file'));reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.readAsDataURL(file);});}
$('recordForm').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;
  submit(form,$('recordError'),async()=>{
    const id=selectedId,data=Object.fromEntries(new FormData(form)),file=data.attachment;delete data.attachment;
    ['valid_from','expires_on','amount','idv'].forEach(k=>{if(data[k]==='')data[k]=null;});
    if(file && file.size){if(file.size>8*1024*1024)throw new Error('Attachment cannot exceed 8 MiB.');data.filename=file.name;data.file_base64=await fileBase64(file);}
    await api(route(id)+'/records','POST',data);$('recordDialog').close();notice('Record saved.');
    try{await refreshList();await selectVehicle(id);}catch(error){notice('Record saved, but refresh failed: '+error.message,true);}
  });
});
document.querySelectorAll('[data-close]').forEach(button=>button.addEventListener('click',()=>$(button.dataset.close).close()));
$('search').addEventListener('input',renderVehicles);
['siteFilter','statusFilter'].forEach(id=>$(id).addEventListener('change',renderVehicles));
refreshList().catch(error=>notice(error.message,true));
