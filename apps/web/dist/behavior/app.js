"use strict";
const $ = id => document.getElementById(id);
const number = (x,n=0) => x.toLocaleString("fr-FR",{minimumFractionDigits:n,maximumFractionDigits:n});
const percent = x => x==null ? "—" : number(x*100,2)+" %";
const date = t => new Date(t*1000).toLocaleString("fr-FR",{timeZone:"UTC",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"});
const size=10;
let session, report, mode="alerts", offset=0, profile="", data, current, timer;
let pageVersion=0, detailVersion=0, scoreVersion=0;
function add(parent,tag,text="",cls=""){
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=cls;
  parent.append(node);
  return node;
}
function stat(parent,label,value,cls=""){
  const item=add(parent,"div");
  add(item,"span",label,"muted");
  add(item,"strong",value,cls);
}
function notice(message=""){
  $("status").textContent=message;
  $("status").hidden=!message;
}
async function request(path,body){
  const options={cache:"no-store",credentials:"same-origin"};
  if(body)Object.assign(options,{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":session.csrf},body:JSON.stringify(body)});
  const result=await fetch("/api/v1/"+path,options);
  if(result.status===401){location.replace("/login");throw Error("Session expirée.");}
  if(!result.ok)throw Error(result.status===429?"Limite de requêtes atteinte. Réessayez dans une minute.":"Requête refusée ou service indisponible.");
  return result.status===204 ? null : result.json();
}
function stop(){
  clearTimeout(timer);timer=null;
  $("play").textContent="▶ Rejouer";
}
function failure(e){
  stop();
  notice(e.message);
}
function buildMonitor(){
  const m=$("metrics");
  stat(m,"Transactions",number(report.n));
  stat(m,"Profils",number(report.profiles));
  stat(m,"Fraudes détectées",report.tp+" / "+(report.tp+report.fn));
  stat(m,"Rappel",percent(report.recall),"positive");
  stat(m,"Précision",percent(report.precision),"positive");
  m.hidden=false;
  const max=Math.max(...report.daily.map(d=>d.tp+d.fn));
  for(const d of report.daily){
    const row=add($("daily"),"div","","day");
    add(row,"span",new Date(d.at*1000).getUTCDate());
    const chart=add(row,"div","","bar");
    add(chart,"i").style.width=d.tp/max*100+"%";
    add(chart,"i","","miss").style.width=d.fn/max*100+"%";
    add(row,"span",d.tp+" / "+(d.tp+d.fn));
    add(row,"span",d.fp);
  }
  [...report.windows,report].forEach((period,i)=>{
    const row=add($("periods"),"div","","window");
    add(row,"span",["55 à 70 %","70 à 85 %","85 à 100 %"][i]);
    add(row,"strong",percent(period.recall),period.recall>=.9?"positive":"negative");
    add(row,"span",percent(period.precision));
  });
  const fields={Value:"Montant",count_300:"Opérations sur 5 minutes",past_count:"Taille de l’historique"};
  for(const [key,value] of Object.entries(report.drift)){
    const row=add($("drift"),"div","","item");
    add(row,"span",fields[key]);
    add(row,"b",(value>.25?"À examiner  ":"")+number(value,3),value>.25?"negative":"positive");
  }
}
const names={Amount:"Montant signé",Value:"Valeur absolue",ProviderId:"Fournisseur",ProductId:"Produit",ProductCategory:"Catégorie",ChannelId:"Canal",PricingStrategy:"Tarification",hour_bin:"Heure UTC",past_count:"Activité passée",first_seen:"Premier paiement",past_mean:"Montant moyen",relative_amount:"Écart au montant habituel",gap_seconds:"Délai",new_ProductId:"Nouveau produit",new_ChannelId:"Nouveau canal",new_ProviderId:"Nouveau fournisseur"};
for(const [w,label] of [[300,"5 min"],[3600,"1 h"],[86400,"24 h"]]){
  names["count_"+w]="Nombre sur "+label;
  names["sum_"+w]="Total sur "+label;
}
async function score(amount=null){
  const token=++scoreVersion, id=current;
  $("what").textContent="Calcul…";
  const result=await request("behavior/events/"+id+"/score",{amount});
  if(token!==scoreVersion||id!==current)return;
  $("what").textContent=amount==null?"Score original vérifié.":"Simulation à "+number(amount)+" UGX • "+percent(result.score)+(result.alert?" — Alerte":" — Sous le seuil");
  $("effects").replaceChildren();
  for(const e of result.effects){
    const item=add($("effects"),"div","","item");
    add(item,"span",names[e.name]||e.name);
    add(item,"b",(e.value>0?"+":"")+number(e.value,3),e.value>0?"negative":"positive");
  }
  $("explain").hidden=false;
}
async function select(id,manual=false){
  if(manual)stop();
  const token=++detailVersion;
  ++scoreVersion;
  current=id;
  $("simulate").hidden=$("explain").hidden=true;
  $("detail").setAttribute("aria-busy","true");
  document.querySelectorAll("#rows button").forEach(row=>row.setAttribute("aria-pressed",String(Number(row.dataset.id)===id)));
  const r=await request("behavior/events/"+id);
  if(token!==detailVersion)return;
  $("who").textContent="Profil "+r.profile;
  $("ref").textContent="N° "+r.id+"  /  "+date(r.at);
  $("risk").textContent=percent(r.score);
  $("decision").textContent=r.alert?"Alerte":"Sous le seuil";
  $("decision").className=r.alert?"negative":"positive";
  $("fill").style.background=r.alert?"var(--orange)":"var(--mint)";
  $("fill").style.width=r.score*100+"%";
  $("mark").style.left=report.threshold*100+"%";
  $("threshold").textContent="Seuil "+percent(report.threshold);
  $("truth").textContent=r.truth?"Fraude confirmée":"Opération légitime";
  const fields=$("features");
  fields.replaceChildren();
  for(const [label,value] of [["Montant",number(r.value)+" UGX"],["Moyenne antérieure",r.count?number(r.avg)+" UGX":"Sans historique"],["Opérations antérieures",number(r.count)],["Sur 5 min, 1 h et 24 h",[r.count5,r.count60,r.count24].join(" / ")],["Produit",({financial_services:"Services financiers",airtime:"Crédit téléphonique",utility_bill:"Factures",data_bundles:"Forfait internet",ticket:"Billetterie",movies:"Cinéma",other:"Autre"})[r.product]||r.product],["Canal",["Sans historique","Déjà utilisé","Nouveau"][r.new_channel+1]]]){
    add(add(fields,"div",label,"muted"),"b",value);
  }
  $("past").replaceChildren();
  for(const prev of r.previous){
    const row=add($("past"),"button");
    add(row,"span",date(prev.at));
    add(row,"span",number(prev.value)+" UGX");
    add(row,"span",percent(prev.score),prev.alert?"negative":"positive");
    row.onclick=()=>select(prev.id,true).catch(failure);
  }
  if(!r.previous.length)add($("past"),"p","Aucune opération antérieure dans cette période.");
  $("detail").removeAttribute("aria-busy");
  if(manual&&innerWidth<=1060)$("detail").scrollIntoView({block:"start"});
  if(session.user.permissions.includes("predict")){
    $("simulate").hidden=false;
    $("amount").value=Math.round(r.value);
    if(!timer)await score();
    else $("what").textContent="Arrêtez le rejeu pour expliquer le score.";
  }
}
async function load(start=0){
  const token=++pageVersion;
  ++detailVersion;
  ++scoreVersion;
  notice();
  const params=new URLSearchParams({mode,offset:start,size});
  if(profile)params.set("profile",profile);
  const result=await request("behavior/events?"+params);
  if(token!==pageVersion)return;
  data=result;
  offset=start;
  $("rows").replaceChildren();
  $("total").textContent=number(data.total)+" résultats";
  $("position").textContent=data.total?(start+1)+"–"+(start+data.rows.length):"0";
  $("prev").disabled=!start;
  $("next").disabled=start+size>=data.total;
  $("detail").hidden=$("play").disabled=!data.total;
  if(!data.total){stop();add($("rows"),"p","Aucun résultat. Effacez le numéro de profil ou sélectionnez Tout.");return;}
  for(const r of data.rows){
    const button=add($("rows"),"button","","grid");
    button.dataset.id=r.id;
    add(button,"span",date(r.at));
    add(button,"span","N° "+r.profile);
    add(button,"span",number(r.value));
    add(button,"span",percent(r.score),r.alert?"negative":"");
    add(button,"span",r.truth?(r.alert?"Détectée":"Manquée"):(r.alert?"Faux positif":"Légitime"),r.alert===r.truth?"positive":"negative");
    button.onclick=()=>select(r.id,true).catch(failure);
  }
  await select(data.rows[0].id);
}
function filter(next){
  stop();mode=next;
  document.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));
  load().catch(failure);
}
async function tick(){
  if(!timer)return;
  const index=data.rows.findIndex(r=>r.id===current);
  if(index+1<data.rows.length)await select(data.rows[index+1].id);
  else if(offset+size<data.total)await load(offset+size);
  else {stop();await select(current);return;}
  if(timer)timer=setTimeout(()=>tick().catch(failure),1800);
}
function navigate(){
  stop();
  const monitor=location.hash==="#monitor";
  $("monitor").hidden=!monitor;
  $("replay").hidden=monitor;
  $("title").textContent=monitor?"Suivi du modèle":"Comportement des clients";
  $("navMonitor").toggleAttribute("aria-current",monitor);
  $("navReplay").toggleAttribute("aria-current",!monitor);
  if(!monitor&&data?.rows.length)select(current).catch(failure);
  window.scrollTo(0,0);
}
async function init(){
  session=await request("auth/me");
  $("logout").onclick=()=>request("auth/logout",{}).then(()=>location.replace("/login")).catch(failure);
  report=await request("behavior/overview");
  buildMonitor();
  navigate();
  window.addEventListener("hashchange",navigate);
  document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>filter(b.dataset.mode));
  $("find").onsubmit=e=>{e.preventDefault();profile=$("profile").value;filter(profile?"all":mode)};
  $("prev").onclick=()=>{stop();load(Math.max(0,offset-size)).catch(failure)};
  $("next").onclick=()=>{stop();load(offset+size).catch(failure)};
  $("simulate").onsubmit=e=>{e.preventDefault();stop();score($("amount").valueAsNumber).catch(failure)};
  $("restore").onclick=()=>{stop();select(current).catch(failure)};
  $("play").onclick=()=>{
    if(timer){stop();select(current).catch(failure);return;}
    $("play").textContent="Ⅱ Pause";
    timer=setTimeout(()=>tick().catch(failure),450);
  };
  filter("alerts");
}
init().catch(failure);
