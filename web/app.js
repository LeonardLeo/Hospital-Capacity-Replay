"use strict";
const $=id=>document.getElementById(id);
const el=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=String(value);return n};
const names={weekday:"Same weekday",latest_available:"Latest available",available_mean7:"Available 7-day mean",persistence:"Previous day",mean7:"Seven-day mean"};
const modes={published:["weekday","latest_available","available_mean7"],retrospective:["weekday","persistence","mean7"]};
const pct=v=>v==null?"—":v.toFixed(1)+"%";
const num=(v,dp=0)=>v==null?"—":v.toLocaleString("en-GB",{minimumFractionDigits:dp,maximumFractionDigits:dp});
const days=(a,b)=>Math.round((Date.parse(a)-Date.parse(b))/86400000);
const move=(d,n)=>new Date(Date.parse(d)+n*86400000).toISOString().slice(0,10);
const dateLabel=d=>d?new Date(d+"T00:00:00Z").toLocaleDateString("en-GB",{day:"numeric",month:"short",timeZone:"UTC"}):"—";
let mode="published", current=null, last=null;
for(const t of DATA.trusts)$("trust").append(new Option(t.name,t.code));
$("date").value=DATA.default_date;
function setModels(){
    const previous=$("model").value;
    $("model").replaceChildren(...modes[mode].map(m=>new Option(names[m],m)));
    $("model").value=modes[mode].includes(previous)?previous:"weekday";
}
function chart(root,series,first,end,threshold=95){
    root.replaceChildren();
    const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
    svg.setAttribute("viewBox","0 0 700 270");svg.setAttribute("role","img");
    svg.setAttribute("aria-label","Occupancy over time with gaps for unavailable dates and forecast intervals");
    root.append(svg);
    function add(tag,attrs,label){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(label!==undefined)n.textContent=label;svg.append(n);return n;}
    const values=series.flatMap(s=>s.points.flatMap(p=>[p.value,p.lower,p.upper]).filter(v=>v!=null));
    const low=Math.max(0,Math.min(80,...values)-2),high=100;
    const span=Math.max(1,days(end,first)),x=d=>58+days(d,first)/span*606,y=v=>220-(v-low)/(high-low)*190;
    for(let i=0;i<5;i++){const v=low+(high-low)*i/4,py=y(v);add("line",{x1:58,x2:664,y1:py,y2:py,stroke:"#d9e3e5"});add("text",{x:48,y:py+4,"text-anchor":"end",fill:"#526773","font-size":13},v.toFixed(0)+"%");}
    if(threshold>=low&&threshold<=high){add("line",{x1:58,x2:664,y1:y(threshold),y2:y(threshold),stroke:"#a75a18","stroke-dasharray":"4 5",opacity:.6});}
    for(let i=0;i<5;i++){const d=move(first,Math.round(span*i/4));add("text",{x:x(d),y:246,"text-anchor":i===0?"start":i===4?"end":"middle",fill:"#526773","font-size":13},dateLabel(d));}
    for(const s of series){let prev=null;for(const p of s.points){
        if(p.date<first||p.date>end||p.value==null){prev=null;continue;}
        if(p.lower!=null&&p.upper!=null)add("line",{x1:x(p.date),x2:x(p.date),y1:y(p.lower),y2:y(p.upper),stroke:"#8a729d","stroke-width":s.points.length>30?1.7:5,opacity:.65});
        if(prev&&days(p.date,prev.date)===1)add("line",{x1:x(prev.date),x2:x(p.date),y1:y(prev.value),y2:y(p.value),stroke:s.color,"stroke-width":1.8});
        if(s.points.length<=32||!prev||days(p.date,prev.date)!==1)add("circle",{cx:x(p.date),cy:y(p.value),r:s.points.length===1?5:2.3,fill:s.color,stroke:s.points.length===1?"white":"none"});
        prev=p;
    }}
    if(!values.length)add("text",{x:350,y:130,"text-anchor":"middle",fill:"#526773","font-size":15},"No valid values in this window");
}
function scenario(){
    for(const id of ["scenario-free","scenario-short","scenario-required","scenario-change"])$(id).textContent="—";
    const out=$("scenario");out.classList.remove("invalid");
    if(!last||last.quality!=="valid"){out.textContent="Unavailable";$("scenario-note").textContent="A valid latest observation is required.";return;}
    const e=$("extra").valueAsNumber,c=$("occupied").valueAsNumber,o=last.beds_open+e,n=last.beds_occupied+c;
    if(!Number.isInteger(e)||!Number.isInteger(c)||Math.abs(e)>10000||Math.abs(c)>10000||o<=0||n<0){
        out.textContent="Invalid scenario";out.classList.add("invalid");$("scenario-note").textContent="Use whole-number changes within the allowed range, positive open beds and nonnegative demand.";return;
    }
    const demand=n/o*100;
    out.textContent=pct(demand)+(n>o?" demand / capacity":" occupancy");
    if(n>o)out.classList.add("invalid");
    $("scenario-note").textContent=num(n)+" beds of demand / "+num(o)+" open beds";
    $("scenario-free").textContent=num(Math.max(0,o-n));
    $("scenario-short").textContent=num(Math.max(0,n-o));
    $("scenario-required").textContent=num(Math.max(0,Math.ceil(n*100/95)-o));
    const change=demand-last.occupancy;$("scenario-change").textContent=(change>0?"+":"")+num(change,1)+" pp";
}
function renderComparison(){
    const body=$("compare");body.replaceChildren();
    for(const t of DATA.trusts){
        const r=t.replays.find(r=>r.date===$("date").value&&r.mode===mode),p=r?.pressure;
        if(!p)continue;
        const tr=el("tr");tr.dataset.selected=String(t.code===$("trust").value);
        const name=el("td"),button=el("button",t.name);button.onclick=()=>{$("trust").value=t.code;render();};name.append(button);tr.append(name);
        const occupancy=el("td",pct(p.latest_occupancy));
        if(p.latest_occupancy!=null){const track=el("div");track.className="bar-track";const bar=el("i");bar.style.width=p.latest_occupancy+"%";if(p.latest_occupancy>=95)bar.className="high";track.append(bar);occupancy.append(track);}
        tr.append(occupancy,...[num(p.free_beds),p.high_days+" / "+p.valid_days,p.latest_date??"—",p.data_age_days==null?"—":p.data_age_days+" d"].map(v=>el("td",v)));body.append(tr);
    }
}
function renderPressure(p){
    $("high-days").textContent=p.high_days+" / "+p.valid_days;
    $("valid-days").textContent=p.valid_days+" / "+p.days;
    $("run").textContent=p.longest_high_run+" d";
    $("calendar").replaceChildren(...p.window.map(r=>{
        const item=el("span",String(Number(r.date.slice(-2))));item.className="day"+(r.occupancy==null?" unknown":r.occupancy>=95?" high":"");
        item.title=r.date+": "+(r.occupancy==null?r.quality:pct(r.occupancy));
        item.setAttribute("aria-label",item.title);return item;
    }));
    $("calendar-note").textContent=dateLabel(p.window[0].date)+" to "+dateLabel(p.window.at(-1).date)+" · "+p.unknown_days+" unavailable or invalid days · peak "+pct(p.peak_occupancy)+" · mean "+pct(p.mean_occupancy);
}
function renderBars(root,items,max,suffix){
    root.replaceChildren();
    for(const [name,v] of items){const row=el("div");row.className="eval-bar-row";const track=el("div");track.className="track";const bar=el("i");bar.style.width=(v==null||!max?0:Math.min(100,v/max*100))+"%";track.append(bar);row.append(el("span",names[name]),track,el("span",v==null?"—":num(v,suffix==="%"?0:2)+suffix));root.append(row);}
}
function renderEval(t){
    const published=mode==="published",e=published?t.published_evaluation:t.evaluation;
    const choice=$("sample").value;
    $("sample").disabled=!published;
    $("eval-title").textContent=published?"Publication-aware evaluation":"Daily availability simulation";
    $("eval-description").textContent=e.start+" to "+e.end+(published?" · scoring vintage "+e.scoring_as_of:" · retrospective daily data");
    const target=published?e.target_n:days(e.end,e.start)+1;
    const targetReplays=t.replays.filter(r=>r.mode===mode&&move(r.date,1)>=e.start&&move(r.date,1)<=e.end);
    $("eval-target").textContent=target;
    $("eval-actual").textContent=published?e.actual_n:targetReplays.filter(r=>r.actual?.occupancy!=null).length;
    $("eval-common").textContent=published?e.common_calibrated_n:e.common_dates;
    const metrics=published?(choice==="individual"?e.metrics:choice==="common_point"?e.common_point_metrics:e.common_calibrated_metrics):e.metrics;
    $("metrics").replaceChildren();
    for(const m of modes[mode]){
        const v=metrics[m]??{};const tr=el("tr");
        for(const val of [names[m],num(v.point_n??v.n),num(v.calibrated_n??v.n),num(v.mae_pp,2),num(v.rmse_pp,2),pct(v.interval_coverage==null?null:v.interval_coverage*100),num(v.brier,3),num(v.fp),num(v.fn)])tr.append(el("td",val));
        $("metrics").append(tr);
    }
    $("eval-note").textContent=published?"Point and calibrated sample counts differ. Common point dates can still have unequal calibration availability. Alert rule: at least 50% probability of reaching 95% occupancy.":"The daily simulation uses common calibrated dates for all three models. Alert rule: at least 50% probability of reaching 95% occupancy.";
    const errors=modes[mode].map(m=>[m,metrics[m]?.mae_pp??null]);
    renderBars($("error-bars"),errors,Math.max(0,...errors.map(x=>x[1]??0))," pp");
    renderBars($("availability-bars"),modes[mode].map(m=>[m,target?100*targetReplays.filter(r=>r.models[m]?.point!=null).length/target:null]),100,"%");
    const m=$("model").value;let rows=e.predictions.filter(r=>r.actual!=null&&r.models[m]?.point!=null);
    if(published&&choice!=="individual")rows=rows.filter(r=>modes[mode].every(k=>r.models[k].point!=null&&(choice!=="common_calibrated"||r.models[k].probability!=null)));
    $("eval-model-label").textContent=names[m];
    chart($("eval-plot"),[{color:"#176c68",points:rows.map(r=>({date:r.date,value:r.actual}))},{color:"#a75a18",points:rows.map(r=>({date:r.date,value:r.models[m].point,lower:r.models[m].lower,upper:r.models[m].upper}))}],e.start,e.end);
}
function render(){
    const t=DATA.trusts.find(t=>t.code===$("trust").value);
    current=t.replays.find(r=>r.date===$("date").value&&r.mode===mode);
    $("actual").hidden=true;$("actual").textContent="";
    $("prev").disabled=$("date").value===$("date").min;$("next").disabled=$("date").value===$("date").max;
    if(!current){$("reveal").disabled=true;return;}
    last=current.history.at(-1);const m=$("model").value,p=current.models[m],pressure=current.pressure;
    $("occupancy").textContent=pct(last?.occupancy);$("open").textContent=last?.beds_open==null?"Open beds unavailable":num(last.beds_open)+" open beds";
    $("last-date").textContent=last?"Observed "+last.observed_on:"No available observation";
    $("free").textContent=num(pressure.free_beds);$("age").textContent=pressure.data_age_days==null?"—":pressure.data_age_days+" d";
    $("risk").textContent=pct(p.probability==null?null:p.probability*100);
    $("target").textContent=move(current.date,1);$("prediction").textContent=pct(p.point);
    $("interval").textContent=p.lower==null?"Interval unavailable":pct(p.lower)+" to "+pct(p.upper)+" empirical interval";
    $("calibration").textContent=names[m]+" · "+p.calibration_n+" calibration outcomes. "+(mode==="published"?"Frozen forecasts; only outcomes published by this cutoff are used.":"Retrospective daily availability is simulated.");
    $("availability").textContent=(pressure.data_age_days==null?"No available history. ":"Latest observation is "+pressure.data_age_days+" day(s) before cutoff. ")+(mode==="published"?"Release dates enforced.":"Retrospective observations only.");
    $("chart-range").textContent=dateLabel(move(current.date,-27))+" – "+dateLabel(current.date)+" cutoff";
    $("source").textContent=last?JSON.stringify(last.sources,null,2):"No source";
    $("reveal").disabled=false;
    chart($("plot"),[{color:"#176c68",points:pressure.window.map(r=>({date:r.date,value:r.occupancy}))},{color:"#a75a18",points:[{date:move(current.date,1),value:p.point,lower:p.lower,upper:p.upper}]}],move(current.date,-27),move(current.date,1));
    renderPressure(pressure);scenario();renderComparison();renderEval(t);
}
for(const m of Object.keys(modes))$(m).onclick=()=>{mode=m;for(const n of Object.keys(modes))$(n).setAttribute("aria-pressed",String(n===m));setModels();render();};
$("trust").onchange=render;$("model").onchange=render;
$("date").onchange=()=>{if(!$("date").value||$("date").value<$("date").min||$("date").value>$("date").max)$("date").value=DATA.default_date;render();};
for(const [id,n] of [["prev",-1],["next",1]])$(id).onclick=()=>{const d=move($("date").value,n);if(d>=$("date").min&&d<=$("date").max){$("date").value=d;render();}};
$("reveal").onclick=()=>{if(!current)return;const p=current.models[$("model").value],a=current.actual?.occupancy;const error=a!=null&&p.point!=null?" · absolute error "+num(Math.abs(a-p.point),2)+" pp":"";$("actual").textContent="Retrospective observed outcome: "+pct(a)+(current.actual?" on "+current.actual.observed_on:"")+error;$("actual").hidden=false;};
$("extra").oninput=scenario;$("occupied").oninput=scenario;$("reset-scenario").onclick=()=>{$("extra").value=20;$("occupied").value=0;scenario();};
$("sample").onchange=()=>renderEval(DATA.trusts.find(t=>t.code===$("trust").value));
for(const [tab,view] of [["replay-tab","replay"],["eval-tab","evaluation"]])$(tab).onclick=()=>{for(const [t,v] of [["replay-tab","replay"],["eval-tab","evaluation"]]){$(t).setAttribute("aria-pressed",String(t===tab));$(v).hidden=v!==view;}};
setModels();render();
