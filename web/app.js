const $ = id => document.getElementById(id);
const endpoint = "/api/debriefs";
const sample = [[24,24.6],[50,50.9],[35,34.8]];
const time = ms => (ms>0?"+":"")+(ms/1000).toFixed(3)+" s";
let current;
function node(tag,text,cls) {
  const el=document.createElement(tag);
  el.textContent=text;
  if(cls) el.className=cls;
  return el;
}
function loadSample() {
  $("entry").reset();
  $("times").replaceChildren();
  const labels=node("div","","fields");
  labels.append(node("span",""),node("span","Reference"),node("span","Driver"));
  $("times").append(labels);
  sample.forEach((pair,i)=>{
    const line=node("div","","fields");
    line.append(node("span","S"+(i+1)));
    pair.forEach((v,j)=>{
      const input=node("input","");
      Object.assign(input,{type:"number",value:v.toFixed(3),required:true,min:0.001,max:3600,step:0.001});
      input.setAttribute("aria-label",(j?"Driver":"Reference")+" sector "+(i+1));
      input.name=j?"driver":"reference";
      line.append(input);
    });
    $("times").append(line);
  });
  setCSV(false);
  $("error").textContent="";
}
function setCSV(on) {
  $("csv").hidden=!on;
  $("times").hidden=on;
  $("times").querySelectorAll("input").forEach(x=>x.disabled=on);
  $("toggle").textContent=on?"Enter splits":"Paste CSV";
}
async function request(url,method="GET",body) {
  const r=await fetch(url,{method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const data=await r.json();
  if(!r.ok) throw Error(typeof data.detail==="string"?data.detail:"Check the track name and each sector time.");
  return data;
}
function show(item) {
  current=item;
  $("empty").hidden=true;
  $("report").hidden=false;
  $("reportTitle").textContent="#"+item.id+" / "+item.track;
  $("status").textContent=item.status;
  $("net").textContent=time(item.total_ms);
  $("focus").textContent=item.focus?"S"+item.focus:"None";
  const s=item.sectors.find(x=>x.number===item.focus);
  $("reason").textContent=!s?"No sector was slower than the reference.":item.mode==="seconds"?
   "Largest time loss in seconds. S"+s.number+" costs "+time(s.delta_ms)+".":
   "Largest relative loss. S"+s.number+" is "+s.percent.toFixed(2)+"% slower than its reference.";
  $("bars").replaceChildren();
  const max=Math.max(1,...item.sectors.map(x=>Math.abs(x.delta_ms)));
  for(const row of item.sectors){
    const line=node("div","","bar"), track=node("div",""), fill=node("span","");
    const w=50*Math.abs(row.delta_ms)/max;
    fill.style.width=w+"%";
    fill.style.left=(row.delta_ms<0?50-w:50)+"%";
    if(row.delta_ms<0) fill.className="gain";
    track.append(fill);
    line.append(node("b","S"+row.number),track,node("em",time(row.delta_ms)));
    $("bars").append(line);
  }
  $("timeline").textContent=item.history.map(e=>e.action).join(" → ");
  $("review").textContent=item.status==="open"?"Mark reviewed":"Reopen";
  for(const kind of ["txt","md"]) $(kind).href=endpoint+"/"+item.id+"/export?kind="+kind;
}
async function recent() {
  const items=await request(endpoint);
  $("list").replaceChildren();
  if(!items.length) $("list").textContent="Your saved comparisons will appear here.";
  for(const item of items) {
    const btn=node("button","","recent");
    for(const s of ["#"+item.id+"  "+item.track,item.mode,time(item.total_ms),item.status+" →"]) btn.append(node("span",s));
    btn.onclick=()=>act(async()=>show(await request(endpoint+"/"+item.id)));
    $("list").append(btn);
  }
  return items;
}
async function act(fn) {
  $("error").textContent="";
  try {await fn();} catch(e) {$("error").textContent=e.message;}
}
async function save(url,method,data) {
  $("review").disabled=$("submit").disabled=true;
  try {
    show(await request(url,method,data));
    await recent();
  } finally {$("review").disabled=$("submit").disabled=false;}
}
$("entry").onsubmit=e=>{
  e.preventDefault();
  const fd=new FormData(e.target), base={track:$("track").value,mode:fd.get("mode")};
  act(()=>$("csv").hidden?
    save(endpoint,"POST",{...base,reference:fd.getAll("reference"),driver:fd.getAll("driver")}):
    save("/api/import","POST",{...base,text:$("csv").value}));
};
$("review").onclick=()=>act(()=>save(endpoint+"/"+current.id,"PATCH",
  {action:current.status==="open"?"review":"reopen"}));
$("sample").onclick=loadSample;
$("toggle").onclick=()=>setCSV($("csv").hidden);
loadSample();
act(async()=>{const items=await recent(); if(items.length) show(await request(endpoint+"/"+items[0].id));});
