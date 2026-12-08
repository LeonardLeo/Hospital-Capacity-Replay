"use strict";
const $=id=>document.getElementById(id), el=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=String(value);return n;};
const fmt=(v,n=0)=>v==null?"—":Number(v).toLocaleString("en-GB",{minimumFractionDigits:n,maximumFractionDigits:n});
const pct=v=>v==null?"—":fmt(v,1)+"%";
const pp=v=>v==null?"—":(v>0?"+":"")+fmt(v,2)+" pp";
const names={persistence:"Previous day",weekday:"Same weekday",mean7:"Seven-day mean"};
const m=DATA.monthly,d=DATA.daily;
const dateMove=(x,n)=>new Date(Date.parse(x)+86400000*n).toISOString().slice(0,10);
const dayLabel=x=>new Date(x+"T00:00:00Z").toLocaleDateString("en-GB",{day:"numeric",month:"short",timeZone:"UTC"});
function options(id,items,selected){$(id).replaceChildren(...items.map(x=>new Option(x[1],x[0])));if(items.some(x=>x[0]===selected))$(id).value=selected;}
function write(id,v){$(id).textContent=v;}
function ledger(id,items){$(id).replaceChildren(...items.map(([label,v])=>{const r=el("div");r.append(el("span",label),el("strong",v));return r;}));}
const liveCharts=new Map();
function chart(id,series,labels,kind="percent"){
    const root=$(id),wasOpen=root.querySelector("details")?.open??false;
    root.replaceChildren();
    liveCharts.set(id,{root,series,labels,kind});
    const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
    const width=Math.max(290,Math.min(1000,root.clientWidth||760)),left=kind==="count"?74:52,right=width-14,top=25,bottom=202;
    const isRate=kind==="percent"||kind==="rate";
    svg.setAttribute("viewBox","0 0 "+width+" 250");svg.setAttribute("role","img");
    const seriesNames=series.map((s,i)=>s.label??("Series "+(i+1)));
    svg.setAttribute("aria-label",seriesNames.join(" and ")+" across "+labels.length+" reporting positions. Plotted values are available below.");root.append(svg);
    const add=(tag,a,t)=>{let n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(a))n.setAttribute(k,v);if(t!==undefined)n.textContent=t;svg.append(n);return n;};
    const values=series.flatMap(s=>s.values.flatMap(v=>[v.value,v.lower,v.upper]).filter(v=>v!=null));
    const low=kind==="percent"?Math.max(0,Math.floor(Math.min(90,...values)/5)*5-2):0;
    const high=isRate?100:Math.max(1,...values)*1.08;
    const x=i=>left+i/Math.max(1,labels.length-1)*(right-left),y=v=>bottom-(v-low)/(high-low)*(bottom-top);
    const valueText=v=>v==null?"Unavailable":isRate?fmt(v,3)+"%":fmt(v,Number.isInteger(v)?0:3);
    for(let i=0;i<5;i++){let v=low+(high-low)*i/4;add("line",{x1:left,x2:right,y1:y(v),y2:y(v),stroke:"#d9d5cc"});add("text",{x:left-8,y:y(v)+4,"text-anchor":"end",fill:"#656571","font-size":12},fmt(v)+(isRate?"%":""));}
    if(kind==="percent"&&low<=95&&!id.startsWith("context-"))add("line",{x1:left,x2:right,y1:y(95),y2:y(95),stroke:"#9b442e","stroke-dasharray":"4 5",opacity:.45});
    const steps=Math.min(width<450?3:5,labels.length-1);
    for(let i=0;i<=steps;i++){const idx=steps?Math.round((labels.length-1)*i/steps):0;add("text",{x:x(idx),y:231,"text-anchor":i===0?"start":i===steps?"end":"middle",fill:"#656571","font-size":12},labels[idx]);}
    for(const s of series){let prev=null;s.values.forEach((v,i)=>{
        if(v.value==null){prev=null;return;}
        if(v.lower!=null&&v.upper!=null)add("line",{x1:x(i),x2:x(i),y1:y(v.lower),y2:y(v.upper),stroke:"#827396","stroke-width":3,opacity:.45});
        if(prev!==null)add("line",{x1:x(i-1),x2:x(i),y1:y(prev),y2:y(v.value),stroke:s.color,"stroke-width":2});
        const marker=add("circle",{cx:x(i),cy:y(v.value),r:s.values.length<=30||prev===null?3:1.5,fill:s.color});
        const title=document.createElementNS(ns,"title");title.textContent=labels[i]+" · "+(s.label??"Value")+": "+valueText(v.value)+(v.lower!=null?" ("+valueText(v.lower)+" to "+valueText(v.upper)+")":"");marker.append(title);
        prev=v.value;
    });}
    if(!values.length)add("text",{x:width/2,y:110,"text-anchor":"middle",fill:"#656571","font-size":14},"No valid observations");
    const details=el("details");details.className="chart-data";details.open=wasOpen;
    const wrap=el("div");wrap.className="table-wrap";wrap.tabIndex=0;wrap.setAttribute("role","region");wrap.setAttribute("aria-label","Plotted values for "+seriesNames.join(" and "));
    const table=el("table"),head=el("thead"),header=el("tr"),body=el("tbody");
    const headings=["Reporting date",...seriesNames];
    header.append(...headings.map(v=>{const h=el("th",v);h.scope="col";return h;}));head.append(header);
    body.append(...labels.map((label,i)=>{const tr=el("tr");const cells=series.map(s=>{const v=s.values[i]??{};return valueText(v.value)+(v.lower!=null&&v.upper!=null?" ("+valueText(v.lower)+" to "+valueText(v.upper)+")":"");});tr.append(...[label,...cells].map(v=>el("td",v)));return tr;}));
    table.append(head,body);wrap.append(table);details.append(el("summary","View plotted data"),wrap);root.append(details);
}
let resizeFrame=0;
window.addEventListener("resize",()=>{cancelAnimationFrame(resizeFrame);resizeFrame=requestAnimationFrame(()=>{for(const [id,c] of liveCharts){if(!c.root.isConnected){liveCharts.delete(id);continue;}if(c.root.getClientRects().length)chart(id,c.series,c.labels,c.kind);}});});
const blank=v=>({value:v??null});
const monthIndex=new Map(m.records.map(r=>[r.level+"|"+r.code+"|"+r.period,r]));
const monthlyRow=(level,code,period)=>monthIndex.get(level+"|"+code+"|"+period);
options("period",m.periods.map(p=>[p,p]),m.periods.at(-1));
function orgs(){
    const level=$("level").value;
    const values=new Map(m.records.filter(r=>r.level===level).map(r=>[r.code,r.name]));
    options("org",[...values].sort((a,b)=>a[1].localeCompare(b[1])),$("org").value);
}
function comparison(){
    const query=$("search").value.toLowerCase(),level=$("level").value,period=$("period").value;
    const records=m.records.filter(r=>r.level===level&&r.period===period&&(r.name+" "+r.code).toLowerCase().includes(query)).sort((a,b)=>(b.occupancy_pct??-1)-(a.occupancy_pct??-1)||a.code.localeCompare(b.code));
    write("table-count",records.length+" organisations · sorted by calculated occupancy (unavailable last)");
    const table=$("m-table");table.replaceChildren();
    for(const r of records){const tr=el("tr"),td=el("td"),btn=el("button",r.name+" ("+r.code+")");btn.onclick=()=>{$("org").value=r.code;monthly();};td.append(btn);tr.append(td,...[pct(r.occupancy_pct),fmt(r.open),fmt(r.occupied),fmt(r.free_beds),r.quality].map(x=>el("td",x)));table.append(tr);}
    return records;
}
function monthly(){
    const level=$("level").value,code=$("org").value,period=$("period").value,r=monthlyRow(level,code,period);
    const prev=monthlyRow(level,code,(Number(period.slice(0,4))-1)+period.slice(4));
    write("m-occ",pct(r?.occupancy_pct));write("m-open",fmt(r?.open));write("m-free",fmt(r?.free_beds));write("m-quality",r?.quality??"Not reported");
    write("m-yoy",r?.occupancy_pct!=null&&prev?.occupancy_pct!=null?pp(r.occupancy_pct-prev.occupancy_pct):"—");
    write("m-series-label",$("org").selectedOptions[0]?.text??"");
    const series=[{label:"Selected organisation",color:"#405f94",values:m.periods.map(p=>blank(monthlyRow(level,code,p)?.occupancy_pct))}];
    if(level!=="National")series.push({label:"England",color:"#9b442e",values:m.periods.map(p=>blank(monthlyRow("National","ENG",p)?.occupancy_pct))});
    chart("m-plot",series,m.periods);
    ledger("m-composition",[["Core available",fmt(r?.core_open)],["Escalation available",fmt(r?.escalation_open)],["Component difference",fmt(r?.component_difference)],["Published occupancy rate",r?.published_rate==null?"—":pct(r.published_rate*100)],["Adult critical care available",fmt(r?.critical_open)],["Adult critical care occupied",fmt(r?.critical_occupied)],["All-age G&A stays 21+ days",fmt(r?.los21_all_ages)]]);
    write("m-source",r?JSON.stringify({file:r.source,rows:r.source_rows,period:r.period,type:r.type},null,2):"No record");
    comparison();
}
$("level").onchange=()=>{orgs();monthly();};$("org").onchange=monthly;$("period").onchange=monthly;$("search").oninput=comparison;
$("download").onclick=()=>{const quote=x=>'"'+String(x??"").replaceAll('"','""')+'"';const safe=x=>typeof x==="string"&&/^[=+@-]/.test(x)?"'"+x:x;
    const records=comparison();const fields=["period","level","code","name","open","occupied","occupancy_pct","free_beds","quality"];
    const csv=[fields.join(","),...records.map(r=>fields.map(k=>quote(safe(r[k]))).join(","))].join("\r\n");
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const a=el("a");a.href=url;a.download="capacity-"+$("period").value+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
function selectedTrust(id="trust"){return [d?.national,...(d?.trusts??[])].find(t=>t?.code===$(id).value);}
function selectedDay(){return selectedTrust()?.records.find(r=>r.date===$("day").value);}
function scenario(){
    const r=selectedDay(),delta=$("bed-change").valueAsNumber,change=$("demand-change").valueAsNumber;
    const o=(r?.open??0)+delta,c=(r?.occupied??0)+change;
    if(r?.quality!=="valid"||!Number.isInteger(delta)||!Number.isInteger(change)||Math.abs(delta)>10000||Math.abs(change)>10000||o<=0||c<0){write("scenario","Unavailable or invalid");ledger("scenario-ledger",[]);return;}
    write("scenario",pct(100*c/o)+" demand / capacity");
    ledger("scenario-ledger",[["Remaining beds",fmt(Math.max(0,o-c))],["Unmet demand",fmt(Math.max(0,c-o))],["Extra beds to 95% or below",fmt(Math.max(0,Math.ceil(c/.95)-o))]]);
}
function context(t,days){
    const root=$("context");root.replaceChildren();
    for(const cfg of [{key:"discharge",title:"Patients remaining who no longer meet criteria to reside",value:r=>r?.discharge?.remaining,kind:"count"},{key:"ambulance",title:"Handovers over 60 minutes / known times",value:r=>r?.ambulance?.known>0&&r?.ambulance?.over60!=null&&r.ambulance.over60<=r.ambulance.known?100*r.ambulance.over60/r.ambulance.known:null,kind:"percent"}]){
        const block=el("section"),id="context-"+cfg.key,plot=el("div");plot.id=id;plot.className="plot";block.append(el("h3",cfg.title),el("p",cfg.kind==="percent"?pct(cfg.value(days.at(-1))):fmt(cfg.value(days.at(-1)))),plot);root.append(block);
        chart(id,[{label:cfg.title,color:"#405f94",values:days.map(r=>blank(cfg.value(r)))}],days.map(r=>dayLabel(r.date)),cfg.kind);
    }
}
function daily(){
    const t=selectedTrust();if(!t)return;
    const cutoff=$("day").value,target=dateMove(cutoff,1),r=selectedDay(),p=t.evaluation.predictions.find(x=>x.date===target)?.models[$("model").value];
    const days=Array.from({length:28},(_,i)=>{const date=dateMove(cutoff,i-27);return t.records.find(r=>r.date===date)??{date,occupancy:null,quality:"outside series"};});
    const known=days.filter(r=>r.occupancy!=null),high=known.filter(r=>r.occupancy>=95);
    write("d-occ",pct(r?.occupancy));write("d-quality",r?.quality??"not reported");write("d-open",fmt(r?.open));write("d-free",r?.quality==="valid"?fmt(r.open-r.occupied):"—");
    write("d-high",high.length+" / "+known.length);write("d-range",dayLabel(days[0].date)+" – "+dayLabel(cutoff));
    chart("d-plot",[{label:"Observed",color:"#405f94",values:[...days.map(r=>blank(r.occupancy)),blank(null)]},{label:"Forecast and interval",color:"#9b442e",values:[...days.map(()=>blank(null)),{value:p?.point,lower:p?.lower,upper:p?.upper}]}],[...days.map(r=>dayLabel(r.date)),dayLabel(target)]);
    $("d-calendar").replaceChildren(...days.map(r=>{const n=el("span",Number(r.date.slice(-2)));n.className="day"+(r.occupancy==null?" unknown":r.occupancy>=95?" high":"");n.title=r.date+" · "+(r.occupancy==null?r.quality:pct(r.occupancy));n.setAttribute("aria-label",n.title);return n;}));
    write("d-calendar-note",known.length+" valid days; "+(28-known.length)+" unavailable or outside series. Rust denotes at least 95% occupancy.");
    write("d-target",target);write("d-forecast",pct(p?.point));write("d-interval",p?.lower==null?"Interval unavailable":pct(p.lower)+" to "+pct(p.upper));
    write("d-cal",names[$("model").value]+" · "+(p?.calibration_n??0)+" earlier residuals · "+(p?.probability==null?"Threshold estimate unavailable":pct(100*p.probability)+" empirical probability of reaching 95%"));
    $("actual").hidden=true;$("actual").textContent="";
    const a=d.audit.beds;write("d-source",JSON.stringify({file:a.file,sha256:a.sha256,sheet:a.sheet,row:a.source_rows[t.code],columns:a.date_columns[cutoff]},null,2));
    $("day-prev").disabled=cutoff===$("day").min;$("day-next").disabled=cutoff===$("day").max;
    scenario();context(t,days);
}
function diagnostics(){
    const a=d.diagnostics;
    const selected=$("diag-scope").value==="selected";
    $("diag-period").disabled=selected;
    const period=$("diag-period").value;
    const item=selected?a?.by_provider[$("eval-trust").value]:period==="all"?a?.overall:a?.by_month[period];
    if(!item){write("diag-summary","No provider diagnostics for this selection. Choose a provider or the full cohort.");$("diag-table").replaceChildren();write("diag-pairs","");return;}
    write("diag-summary",fmt(item.common_n)+" matched scored dates · "+fmt(item.high_occupancy_n)+" high-occupancy observations · "+fmt(item.target_n)+" target dates");
    $("diag-table").replaceChildren(...Object.entries(item.metrics).map(([k,v])=>{const tr=el("tr");tr.append(...[k==="adaptive28"?"Adaptive (28 days)":names[k],fmt(v.issued),fmt(v.mae,3),fmt(v.rmse,3),fmt(v.bias,3),fmt(v.macro_mae,3),fmt(v.high_occupancy_mae,3)].map(x=>el("td",x)));return tr;}));
    const p=item.adaptive_vs_persistence;
    write("diag-pairs","Adaptive versus previous day: "+fmt(p.wins)+" smaller errors, "+fmt(p.losses)+" larger errors, "+fmt(p.ties)+" ties.");
}
function pooledComparison(){
    const p=d.pooled_model, scope=$("ridge-sample").value;
    const item=scope==="overall"?p?.overall:scope==="complete_context"?p?.complete_context:p?.months[scope];
    if(!item){write("ridge-summary","No research results for this selection.");$("ridge-table").replaceChildren();$("ridge-plot").replaceChildren();write("ridge-result","");return;}
    const labels={...names,ridge_beds:"Ridge · beds only",ridge_context:"Ridge · operational context"};
    write("ridge-summary",fmt(item.common_n)+" matched observations · "+fmt(item.providers)+" providers · "+fmt(item.high_n)+" high-occupancy observations. Lagged discharge available on "+fmt(item.context_available.remaining_available)+" dates; ambulance on "+fmt(item.context_available.ambulance_available)+".");
    $("ridge-table").replaceChildren(...Object.entries(item.metrics).map(([k,v])=>{const tr=el("tr");tr.append(...[labels[k],fmt(v.issued),fmt(v.mae,3),fmt(v.rmse,3),fmt(v.bias,3),fmt(v.macro_mae,3),fmt(v.high_mae,3)].map(x=>el("td",x)));return tr;}));
    const values=Object.entries(item.metrics).filter(([k,v])=>v.mae!=null);
    const max=Math.max(0.01,...values.map(([k,v])=>v.mae));
    const plot=$("ridge-plot");plot.replaceChildren();plot.setAttribute("aria-label","Matched MAE bar chart");plot.setAttribute("role","group");
    for(const [k,v] of values.sort((a,b)=>a[1].mae-b[1].mae)){
        const row=el("div");row.style.cssText="margin:12px 0";const label=el("div",labels[k]+" · "+fmt(v.mae,3)+" pp");label.style.cssText="font-size:13px;margin-bottom:4px";
        const track=el("div");track.style.cssText="height:12px;background:#eee9e1;border-radius:2px;overflow:hidden";
        const bar=el("div");bar.style.cssText="height:100%;background:"+(k.startsWith("ridge")?"#b56a4e":"#536c91")+";width:"+(100*v.mae/max)+"%";track.append(bar);row.append(label,track);plot.append(row);
    }
    const base=item.metrics.persistence.mae,beds=item.metrics.ridge_beds.mae,ctx=item.metrics.ridge_context.mae;
    const direction=(a,b)=>a==null||b==null?"unavailable":Math.abs(a-b)<1e-9?"identical":fmt(Math.abs(a-b),3)+" pp "+(a<b?"lower":"higher");
    write("ridge-result","Context ridge MAE versus beds-only ridge: "+direction(ctx,beds)+". Beds-only ridge versus persistence: "+direction(beds,base)+". Lower is better.");
    write("ridge-contract",JSON.stringify({design:p.design,weekly_fits:p.fit_manifest},null,2));
}
function evaluation(){
    const t=selectedTrust("eval-trust");if(!t)return;
    const e=t.evaluation;
    const c=d.cohort;
    diagnostics();
    pooledComparison();
    write("cohort-summary",fmt(c.common_n)+" common scored provider-days across "+c.providers_with_common_dates+" eligible providers; "+fmt(c.common_calibrated_n)+" common calibrated observations. "+fmt(c.target_n)+" total target provider-days.");
    $("cohort-table").replaceChildren(...Object.entries(c.metrics).map(([k,v])=>{const tr=el("tr");tr.append(...[names[k],pct(v.issuance_rate==null?null:100*v.issuance_rate),fmt(v.pooled_mae,2),fmt(v.macro_mae,2),fmt(v.pooled_rmse,2),pct(v.coverage==null?null:100*v.coverage),fmt(v.brier,3),fmt(v.fp),fmt(v.fn)].map(x=>el("td",x)));return tr;}));
    write("e-target",e.target_n);write("e-common",e.common_n);write("e-cal",e.common_calibrated_n);
    const maes=Object.values(e.metrics).map(x=>x.mae).filter(x=>x!=null);write("e-best",maes.length?fmt(Math.min(...maes),2):"—");
    $("e-table").replaceChildren(...Object.entries(e.metrics).map(([k,v])=>{const tr=el("tr");tr.append(...[names[k],v.issued,v.point_n,v.calibrated_n,fmt(v.mae,2),fmt(v.rmse,2),pct(v.coverage==null?null:100*v.coverage),fmt(v.brier,3)].map(x=>el("td",x)));return tr;}));
    const rows=e.predictions.filter(r=>r.date>=e.start&&r.date<=e.end),model=$("e-model").value;
    chart("e-plot",[{label:"Observed",color:"#405f94",values:rows.map(r=>blank(r.actual))},{label:"Forecast and interval",color:"#9b442e",values:rows.map(r=>({value:r.models[model].point,lower:r.models[model].lower,upper:r.models[model].upper}))}],rows.map(r=>dayLabel(r.date)));
}
const researchNames={...names,ridge_beds:"Beds-only ridge",ridge_context:"Operational ridge"};
const providerNames=new Map((d?.trusts??[]).map(t=>[t.code,t.name]));
function svgPlot(id,w,h,label){
    const root=$(id);root.replaceChildren();root.tabIndex=0;root.setAttribute("role","region");root.setAttribute("aria-label",label+" (scroll horizontally if needed)");
    const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
    svg.setAttribute("viewBox","0 0 "+w+" "+h);svg.setAttribute("role","img");svg.setAttribute("aria-label",label);root.append(svg);
    return (tag,attrs,value)=>{const node=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);if(value!=null)node.textContent=value;svg.append(node);return node;};
}
const plotText=(add,x,y,t,anchor="start",fill="#656571",size=12)=>add("text",{x,y,"text-anchor":anchor,fill,"font-size":size},t);
const signed=v=>v==null?"—":(v>0?"+":"")+fmt(v,3);
function robustSelection(){return d?.robustness?.[$("robust-population").value]?.[$("robust-comparison").value];}
function providerResults(){
    const r=robustSelection();if(!r)return [];
    const search=$("robust-search").value.trim().toLowerCase(),filter=$("robust-filter").value,sort=$("robust-sort").value;
    const rows=r.by_provider.filter(p=>(p.provider+" "+(providerNames.get(p.provider)??"")).toLowerCase().includes(search)&&(filter==="all"||(filter==="better"?p.gain_pp>1e-10:p.gain_pp< -1e-10)));
    return rows.sort((a,b)=>sort==="name"?(providerNames.get(a.provider)??a.provider).localeCompare(providerNames.get(b.provider)??b.provider):sort==="gain"?b.gain_pp-a.gain_pp:a.gain_pp-b.gain_pp);
}
function robustProviders(){
    const rows=providerResults(),r=robustSelection();
    write("robust-count",fmt(rows.length)+" of "+fmt(r?.providers??0)+" providers · results describe forecast error, not clinical performance");
    $("robust-table").replaceChildren(...rows.map(p=>{
        const tr=el("tr"),last=el("td",signed(p.gain_pp));last.className=p.gain_pp>0?"gain-positive":"gain-negative";
        tr.append(...[p.provider+" · "+(providerNames.get(p.provider)??p.provider),fmt(p.n),fmt(p.reference_mae,3),fmt(p.candidate_mae,3)].map(v=>el("td",v)),last);return tr;
    }));
}
function robustCharts(){
    const r=robustSelection();if(!r)return;
    write("robust-gain",signed(r.gain_pp)+" pp");
    write("robust-headline",researchNames[r.candidate]+" versus "+researchNames[r.reference]+" · "+fmt(r.n)+" paired observations");
    ledger("robust-ledger",[["Eligible providers",fmt(r.providers)],["Equal-provider gain",signed(r.equal_provider_gain_pp)+" pp"],["Providers with lower error",fmt(r.provider_improved)],["Providers with higher error",fmt(r.provider_worse)],["Leave-one-provider-out range",signed(r.leave_one_provider_out.min)+" to "+signed(r.leave_one_provider_out.max)+" pp"]]);
    const entries=[["Provider clusters",r.provider_cluster],["7-day blocks",r.date_blocks["7"]],["14-day blocks",r.date_blocks["14"]]].filter(x=>x[1]!=null);
    const extent=Math.max(.01,Math.abs(r.gain_pp??0),...entries.flatMap(([k,v])=>[Math.abs(v.lower),Math.abs(v.upper)]))*1.15;
    const x=v=>320+v/extent*165;
    let add=svgPlot("robust-intervals",520,190,"Paired gain and three separate resampling intervals");
    add("line",{x1:x(0),x2:x(0),y1:15,y2:145,stroke:"#9b442e","stroke-dasharray":"4 4"});
    entries.forEach(([label,v],i)=>{const y=30+i*47;plotText(add,4,y+4,label);add("line",{x1:x(v.lower),x2:x(v.upper),y1:y,y2:y,stroke:"#405f94","stroke-width":3});for(const bound of [v.lower,v.upper])add("line",{x1:x(bound),x2:x(bound),y1:y-5,y2:y+5,stroke:"#405f94","stroke-width":2});add("circle",{cx:x(r.gain_pp),cy:y,r:4,fill:"#9b442e"});plotText(add,4,y+19,signed(v.lower)+" to "+signed(v.upper),"start","#656571",10);});
    plotText(add,x(-extent),170,fmt(-extent,2),"start");plotText(add,x(0),170,"0","middle");plotText(add,x(extent),170,fmt(extent,2),"end");
    const gains=r.by_provider.map(p=>p.gain_pp).sort((a,b)=>a-b),max=Math.max(.001,...gains.map(Math.abs))*1.05;
    add=svgPlot("robust-distribution",520,190,"Sorted provider gains with zero reference");
    const py=v=>88-v/max*66;
    add("line",{x1:42,x2:506,y1:py(0),y2:py(0),stroke:"#8c8990","stroke-dasharray":"4 3"});
    gains.forEach((v,i)=>{const xx=42+i/Math.max(1,gains.length-1)*464;add("line",{x1:xx,x2:xx,y1:py(0),y2:py(v),stroke:v>=0?"#405f94":"#9b442e","stroke-width":2});});
    plotText(add,35,py(max)+4,fmt(max,2),"end");plotText(add,35,py(0)+4,"0","end");plotText(add,35,py(-max)+4,fmt(-max,2),"end");plotText(add,42,173,"Largest loss");plotText(add,506,173,"Largest gain","end");
    write("robust-provider-caption",fmt(r.provider_improved)+" improved · "+fmt(r.provider_worse)+" worsened · "+fmt(r.provider_tied)+" tied");
    const days=r.by_date,dy=Math.max(.001,...days.map(p=>Math.abs(p.gain_pp)))*1.1;
    add=svgPlot("robust-days",900,220,"Daily mean paired absolute error gain");
    const yy=v=>102-v/dy*76;
    add("line",{x1:52,x2:880,y1:yy(0),y2:yy(0),stroke:"#8c8990","stroke-dasharray":"4 3"});
    days.forEach((p,i)=>{let xx=52+i/Math.max(1,days.length-1)*828;const node=add("line",{x1:xx,x2:xx,y1:yy(0),y2:yy(p.gain_pp),stroke:p.gain_pp>=0?"#405f94":"#9b442e","stroke-width":5});const t=document.createElementNS("http://www.w3.org/2000/svg","title");t.textContent=p.date+" · "+signed(p.gain_pp)+" pp · n="+p.n;node.append(t);});
    for(const v of [-dy,0,dy])plotText(add,44,yy(v)+4,fmt(v,2),"end");
    [0,Math.floor((days.length-1)/2),days.length-1].filter(i=>i>=0).forEach(i=>plotText(add,52+i/Math.max(1,days.length-1)*828,205,dayLabel(days[i].date),i===0?"start":i===days.length-1?"end":"middle"));
    robustProviders();
}
function uncertaintyCharts(){
    const u=d?.uncertainty,period=$("unc-period").value,model=$("unc-model").value,r=period==="overall"?u?.overall:u?.months[period];
    if(!r)return;
    const stats=[["Common calibrated dates",fmt(r.common_n)],["Providers",fmt(r.providers)],["Provider residuals",fmt(r.provider_calibrated)],["Pooled fallback",fmt(r.pooled_calibrated)]];
    $("unc-summary").replaceChildren(...stats.map(([k,v])=>{const b=el("div");b.className="stat";b.append(el("small",k),el("strong",v));return b;}));
    const rank=$("unc-interval").value==="rank";
    const coverage=v=>rank?v.rank_coverage:v.coverage, width=v=>rank?v.rank_mean_width_pp:v.mean_width_pp, intervalScore=v=>rank?v.rank_interval_score:v.interval_score;
    const sel=r.metrics[model],bins=sel.reliability.filter(b=>b.n>0),max=Math.max(1,...bins.map(b=>b.n));
    let add=svgPlot("unc-reliability",440,340,"Probability reliability for "+researchNames[model]);
    const x=v=>52+v*340,y=v=>280-v*250;
    for(let i=0;i<=4;i++){const v=i/4;add("line",{x1:x(0),x2:x(1),y1:y(v),y2:y(v),stroke:"#d9d5cc"});plotText(add,43,y(v)+4,fmt(v*100)+"%","end");plotText(add,x(v),300,fmt(v*100)+"%","middle");}
    add("line",{x1:x(0),x2:x(1),y1:y(0),y2:y(1),stroke:"#8c8990","stroke-dasharray":"5 4"});
    for(const b of bins){const node=add("circle",{cx:x(b.mean_probability),cy:y(b.observed_frequency),r:3+10*Math.sqrt(b.n/max),fill:"#405f94","fill-opacity":.75,stroke:"white"});const t=document.createElementNS("http://www.w3.org/2000/svg","title");t.textContent="Mean predicted "+pct(100*b.mean_probability)+", observed "+pct(100*b.observed_frequency)+", n="+b.n;node.append(t);}
    plotText(add,222,326,"Mean predicted probability","middle");plotText(add,52,16,"Observed frequency");
    add=svgPlot("unc-coverage",440,340,"Observed coverage compared with nominal 80 percent");
    const cx=v=>150+v*240;
    add("line",{x1:cx(.8),x2:cx(.8),y1:22,y2:264,stroke:"#9b442e","stroke-dasharray":"4 4"});
    Object.entries(r.metrics).forEach(([k,v],i)=>{const yy=38+i*49;plotText(add,4,yy+12,researchNames[k]);if(coverage(v)!=null){add("rect",{x:cx(0),y:yy,width:240*coverage(v),height:16,fill:k.startsWith("ridge")?"#9b442e":"#405f94"});plotText(add,430,yy+12,pct(100*coverage(v)),"end");}});
    plotText(add,cx(.8),285,"80% nominal","middle");plotText(add,cx(0),310,"0%","start");plotText(add,cx(1),310,"100%","end");
    $("unc-table").replaceChildren(...Object.entries(r.metrics).map(([k,v])=>{const tr=el("tr");tr.append(...[researchNames[k],coverage(v)==null?"—":pct(100*coverage(v)),fmt(width(v),3),fmt(intervalScore(v),3),fmt(v.brier,4),fmt(v.fn),fmt(v.fp)].map(v=>el("td",v)));return tr;}));
    write("unc-note",r.common_n?("Scored "+r.first_scored+" to "+r.last_scored+" · "+fmt(r.events)+" observed threshold events · alert probability 50%. Point forecasts without sufficient prior residuals are excluded for every method."):"No calibrated observations for this period. Warm-up dates are not assigned a probability.");
}
function research(){robustCharts();uncertaintyCharts();}
function transferBars(id,entries){
    const items=entries.map(([label,r])=>({label,n:r.n,gain:r.mae.persistence-r.mae.heldout}));
    const extent=Math.max(.001,...items.map(r=>Math.abs(r.gain)))*1.15;
    const add=svgPlot(id,520,items.length*48+52,"Held-out model gain in mean absolute error");
    const x=v=>280+v/extent*152;
    add("line",{x1:x(0),x2:x(0),y1:10,y2:items.length*48+7,stroke:"#8c8990","stroke-dasharray":"4 3"});
    items.forEach((r,i)=>{const y=17+i*48;plotText(add,4,y+9,r.label);plotText(add,4,y+25,"n="+fmt(r.n),"start","#656571",10);
        add("rect",{x:Math.min(x(0),x(r.gain)),y,width:Math.abs(x(r.gain)-x(0)),height:15,fill:r.gain>=0?"#405f94":"#9b442e"});
        plotText(add,510,y+11,signed(r.gain)+" pp","end");});
    plotText(add,x(-extent),items.length*48+25,fmt(-extent,2),"start");plotText(add,x(0),items.length*48+25,"0","middle");plotText(add,x(extent),items.length*48+25,fmt(extent,2),"end");
}
function failureDetails(){
    const a=d?.failure_analysis,p=a?.providers.find(r=>r.provider===$("failure-provider").value);
    if(!p)return;
    ledger("failure-ledger",[["Matched dates",fmt(p.n)],["Original ridge gain",signed(p.pooled_gain)+" pp"],["Held-out ridge gain",signed(p.heldout_gain)+" pp"],["Pre-holdout occupancy",pct(p.pre_occupancy)],["Pre-holdout mean daily change",fmt(p.pre_volatility,2)+" pp"],["Holdout unchanged days",fmt(p.holdout_flat_days)],["Holdout changes ≥20 pp",fmt(p.holdout_large_changes)]]);
    const rows=p.largest_extra_errors;
    $("failure-table").replaceChildren(...rows.map(r=>{const tr=el("tr");tr.append(...[r.date,pct(r.actual),fmt(r.open),fmt(r.occupied),fmt(r.extra_error_pp,2),r.open_cell+" / "+r.occupied_cell].map(v=>el("td",v)));return tr;}));
    const add=svgPlot("failure-chart",520,rows.length*43+64,"Observed occupancy and point forecasts on largest additional error dates");
    const x=v=>112+v*3.86;
    rows.forEach((r,i)=>{const y=20+i*43;plotText(add,4,y+4,r.date);add("line",{x1:x(0),x2:x(100),y1:y,y2:y,stroke:"#d9d5cc"});
        add("line",{x1:x(r.actual),x2:x(r.pooled),y1:y,y2:y,stroke:"#9b442e","stroke-width":2});
        add("circle",{cx:x(r.actual),cy:y,r:5,fill:"#252e40"});add("rect",{x:x(r.persistence)-3,y:y-3,width:6,height:6,fill:"#405f94",stroke:"white","stroke-width":1});add("circle",{cx:x(r.pooled),cy:y,r:4,fill:"#9b442e"});
    });
    const y=rows.length*43+4;for(const v of [0,25,50,75,100])plotText(add,x(v),y,String(v)+"%","middle");
    plotText(add,4,y+22,"● Actual","start","#252e40",11);plotText(add,123,y+22,"■ Previous day","start","#405f94",11);plotText(add,293,y+22,"● Pooled ridge","start","#9b442e",11);
    if(!rows.length)plotText(add,4,16,"No additional pooled error dates.");
    write("failure-source","Source: "+a.source_file.split(/[\\/]/).pop()+" · "+a.source_sheet+" · cells reference the published counts.");
}
function transferView(){
    const t=d?.transfer;if(!t)return;
    const r=t.overall,gain=100*(1-r.mae.heldout/r.mae.persistence);
    write("transfer-gain",fmt(gain,2)+"%");
    write("transfer-caption",fmt(r.n)+" matched dates · "+fmt(r.providers)+" evaluated providers · same winter");
    ledger("transfer-ledger",[["Previous day MAE",fmt(r.mae.persistence,4)+" pp"],["Original pooled MAE",fmt(r.mae.pooled,4)+" pp"],["Held-out MAE",fmt(r.mae.heldout,4)+" pp"],["Providers improved / worsened",fmt(t.improved)+" / "+fmt(t.worse)],["Held-out RMSE",fmt(r.rmse.heldout,4)+" pp"]]);
    transferBars("transfer-folds",Object.entries(t.folds).map(([k,v])=>["Group "+(Number(k)+1),v]));
    transferBars("transfer-months",Object.entries(t.months).map(([k,v])=>[k,v]));
    $("transfer-profiles").replaceChildren(...Object.entries(t.profiles).map(([k,v])=>{const tr=el("tr"),m=v.medians;tr.append(...[k==="pooled_improved"?"Pooled improved":"Pooled worsened",fmt(v.providers),fmt(m.pre_open,1),pct(m.pre_occupancy),fmt(m.pre_volatility,3)+" pp",fmt(m.persistence,3)+" pp"].map(x=>el("td",x)));return tr;}));
    const selected=$("failure-provider").value||"RBV";
    options("failure-provider",d.failure_analysis.providers.map(p=>[p.provider,p.name+" ("+p.provider+")"]),selected);
    failureDetails();
}
const iucLabels={received:"Received",answered:"Answered",within60:"Answered within 60 seconds",abandoned:"Abandoned"};
const completeSum=values=>values.length&&values.every(v=>Number.isFinite(v))?values.reduce((a,b)=>a+b,0):null;
const ratio=(n,d)=>n!=null&&d!=null&&d>0?100*n/d:null;
function statEntries(id,entries){$(id).replaceChildren(...entries.map(([k,v,note])=>{const b=el("div");b.className="stat";b.append(el("small",k),el("strong",v));if(note)b.append(el("small",note));return b;}));}
function covidView(){
    const c=d.additional_sources.covid,s=c.series[$("covid-provider").value];if(!s)return;
    const vals=s.values,valid=vals.filter(v=>v!=null),peak=valid.length?Math.max(...valid):null,idx=peak==null?-1:vals.indexOf(peak);
    statEntries("covid-stats",[["First reported day",fmt(vals[0]),c.dates[0]],["Last reported day",fmt(vals.at(-1)),c.dates.at(-1)],["Peak daily count",fmt(peak),idx>=0?c.dates[idx]:"Unavailable"],["Valid reporting days",fmt(valid.length)+" / "+fmt(c.dates.length),"No imputation"]]);
    chart("covid-trend",[{label:"Occupied beds",color:"#405f94",values:vals.map(blank)}],c.dates.map(dayLabel),"count");
    write("covid-note",s.name+" · "+c.metric+" · original worksheet row "+s.row+". Counts are not divided by the general and acute bed denominator because the populations need not match.");
}
function weekTotals(metrics,index){
    const sum=k=>completeSum(metrics[k].slice(index,index+7));
    const received=sum("received"),answered=sum("answered"),within60=sum("within60"),abandoned=sum("abandoned");
    return {received,answered,within60,abandoned,within_rate:within60!=null&&answered!=null&&within60<=answered?ratio(within60,answered):null,
            abandon_rate:answered!=null&&abandoned!=null?ratio(abandoned,answered+abandoned):null};
}
function iucView(){
    const a=d.additional_sources.iuc,s=a.areas[$("iuc-area").value];if(!s)return;
    const start=Number($("iuc-week").value),tot=weekTotals(s.metrics,start),metric=$("iuc-metric").value;
    statEntries("iuc-stats",[["Calls received",fmt(tot.received),"Selected week"],["Calls answered",fmt(tot.answered),"Selected week"],["Answered within 60s",pct(tot.within_rate),fmt(tot.within60)+" calls"],["Abandonment rate",pct(tot.abandon_rate),fmt(tot.abandoned)+" abandoned"]]);
    chart("iuc-trend",[{label:iucLabels[metric],color:"#405f94",values:s.metrics[metric].slice(start,start+7).map(blank)}],a.dates.slice(start,start+7).map(dayLabel),"count");
    const weekly=Array.from({length:a.dates.length/7},(_,i)=>weekTotals(s.metrics,i*7));
    chart("iuc-rates",[{label:"Answered within 60 seconds",color:"#405f94",values:weekly.map(v=>blank(v.within_rate))},{label:"Abandonment",color:"#9b442e",values:weekly.map(v=>blank(v.abandon_rate))}],weekly.map((_,i)=>dayLabel(a.dates[i*7+6])),"rate");
    $("iuc-table").replaceChildren(...a.dates.slice(start,start+7).map((day,i)=>{const tr=el("tr");tr.append(...[day,...Object.keys(iucLabels).map(k=>fmt(s.metrics[k][start+i]))].map(v=>el("td",v)));return tr;}));
    write("iuc-note",s.name+" · "+iucLabels[metric]+" · "+a.dates[start]+" to "+a.dates[start+6]+" · published source rows "+Object.entries(s.rows).map(([k,v])=>k+": "+v).join("; ")+".");
}
function contextView(){
    const a=d?.additional_sources;if(!a)return;
    const cv=$("covid-provider").value||"ENG",area=$("iuc-area").value||"ENG",week=$("iuc-week").value||"119";
    const codes=series=>Object.values(series).sort((a,b)=>a.code==="ENG"?-1:b.code==="ENG"?1:a.name.localeCompare(b.name)).map(s=>[s.code,s.name+" ("+s.code+")"]);
    options("covid-provider",codes(a.covid.series),cv);
    options("iuc-area",codes(a.iuc.areas),area);
    options("iuc-week",Array.from({length:18},(_,i)=>[String(i*7),"Week ending "+a.iuc.dates[i*7+6]]),week);
    covidView();iucView();
    write("staff-conflicts",Object.entries(a.covid.staffing).map(([name,r])=>name+": "+r.count+" conflicting date headings").join(" · "));
}
function source(){
    const extra=d?.additional_sources;
    $("additional-register").hidden=!extra;
    if(extra){
        ledger("additional-ledger",[["COVID patient series",fmt(extra.covid.matched_providers)+" providers + England"],["NHS 111 series",fmt(extra.iuc.area_count)+" service areas + England"],["Verified supplementary cells",fmt(extra.covid.verified_cells+extra.iuc.verified_cells)],["Conflicting staffing date headings",fmt(Object.values(extra.covid.staffing).reduce((n,r)=>n+r.count,0))]]);
        const entries=[["COVID patient workbook",{file:extra.covid.file,sheet:extra.covid.sheet,sha256:extra.covid.sha256,metric:extra.covid.metric,first_column:extra.covid.first_column,date_row:extra.covid.date_row,excluded_rows:extra.covid.excluded_rows}],["NHS 111 workbook",{file:extra.iuc.file,sha256:extra.iuc.sha256,geography:extra.iuc.geography,rate_definitions:extra.iuc.rate_definitions,quality:extra.iuc.quality,sheets:Object.keys(extra.iuc.audit)}],...Object.entries(extra.covid.staffing)];
        $("additional-details").replaceChildren(...entries.map(([label,info])=>{const item=el("details");item.className="data-details";item.append(el("summary",label),el("pre",JSON.stringify(info,null,2)));return item;}));
    }
    ledger("source-summary",[["Monthly CSVs",m.summary.files],["Monthly source rows",fmt(m.summary.source_rows)],["Provider-month observations",fmt(m.summary.provider_periods)],["Valid provider-month observations",fmt(m.summary.provider_quality.valid)],["Daily providers",fmt(d?.summary.providers)],["Consolidated publication",d?.audit?.beds?.consolidated_published_on??"—"],["Daily calendar dates",fmt(d?.summary.dates)],["Publication vintage","Unverified"]]);
    $("manifest").replaceChildren(...m.manifest.sort((a,b)=>a.period.localeCompare(b.period)).map(r=>{const tr=el("tr");tr.append(...[r.period,fmt(r.source_rows),r.provider_records,r.sha256].map(v=>el("td",v)));return tr;}));
    $("daily-audit").replaceChildren(...Object.entries(d?.audit??{}).map(([k,v])=>{const detail=el("details");detail.className="data-details";detail.append(el("summary",k+" · "+(v.sheet??v.status)),el("pre",JSON.stringify(Object.fromEntries(Object.entries(v).filter(([k])=>!["date_columns","source_rows"].includes(k))),null,2)));return detail;}));
}
for(const view of ["monthly","daily","eval","research","transfer","winter-context","source"]){$("nav-"+view).onclick=()=>{for(const other of ["monthly","daily","eval","research","transfer","winter-context","source"]){$(other).hidden=other!==view;$("nav-"+other).setAttribute("aria-pressed",String(other===view));}if(view==="daily")daily();if(view==="eval")evaluation();if(view==="research")research();if(view==="transfer")transferView();if(view==="winter-context")contextView();if(view==="source")source();};}
if(d){
    const trusts=[[d.national.code,d.national.name],...d.trusts.map(t=>[t.code,t.name+" ("+t.code+")"]).sort((a,b)=>a[1].localeCompare(b[1]))];
    options("trust",trusts,"RHM");options("eval-trust",trusts,"RHM");$("day").value="2026-01-12";
    $("trust").onchange=daily;$("model").onchange=daily;
    $("day").onchange=()=>{if(!$("day").value||$("day").value<$("day").min||$("day").value>$("day").max)$("day").value="2026-01-12";daily();};
    for(const [id,n] of [["day-prev",-1],["day-next",1]])$(id).onclick=()=>{$("day").value=dateMove($("day").value,n);daily();};
    $("reveal").onclick=()=>{const t=selectedTrust(),target=dateMove($("day").value,1),r=t.records.find(r=>r.date===target);write("actual","Consolidated observed outcome: "+pct(r?.occupancy)+" on "+target);$("actual").hidden=false;};
    $("bed-change").oninput=scenario;$("demand-change").oninput=scenario;
    $("eval-trust").onchange=evaluation;$("e-model").onchange=evaluation;
    $("diag-scope").onchange=diagnostics;$("diag-period").onchange=diagnostics;
    $("ridge-sample").onchange=pooledComparison;
    $("failure-provider").onchange=failureDetails;
    $("covid-provider").onchange=covidView;
    for(const id of ["iuc-area","iuc-week","iuc-metric"])$(id).onchange=iucView;
    for(const id of ["robust-comparison","robust-population"])$(id).onchange=robustCharts;
    for(const id of ["robust-sort","robust-filter"])$(id).onchange=robustProviders;
    $("robust-search").oninput=robustProviders;
    for(const id of ["unc-period","unc-model","unc-interval"])$(id).onchange=uncertaintyCharts;
    $("robust-export").onclick=()=>{const quote=x=>'"'+String(x??"").replaceAll('"','""')+'"';const safe=x=>typeof x==="string"&&/^[=+@-]/.test(x)?"\'"+x:x;const rows=providerResults();const lines=["provider,name,n,reference_mae,candidate_mae,gain_pp",...rows.map(p=>[p.provider,providerNames.get(p.provider),p.n,p.reference_mae,p.candidate_mae,p.gain_pp].map(v=>quote(safe(v))).join(","))];const url=URL.createObjectURL(new Blob([lines.join("\\r\\n").replaceAll("\\r\\n","\r\n")],{type:"text/csv;charset=utf-8"}));const a=el("a");a.href=url;a.download="paired-provider-results.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
}else{$("nav-daily").disabled=true;$("nav-eval").disabled=true;$("nav-research").disabled=true;$("nav-transfer").disabled=true;$("nav-winter-context").disabled=true;}
orgs();monthly();source();
