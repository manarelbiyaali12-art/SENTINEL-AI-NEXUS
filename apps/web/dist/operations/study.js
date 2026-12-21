"use strict";
const lang=localStorage.getItem('sentinel-lang');
const tr=(fr,en,es)=>lang==='en'?en:lang==='es'?es:fr;
const el = id => document.getElementById(id);
const num = (x,n=0) => x.toLocaleString("fr-FR",{minimumFractionDigits:n,maximumFractionDigits:n});
const pct = x => num(100*x,2)+" %";
function add(parent,tag,content="",cls=""){
  const item=document.createElement(tag);
  item.textContent=content;
  item.className=cls;
  parent.append(item);
  return item;
}
function metric(parent,label,value){add(add(parent,"span",label),"b",value)}
function display({study,audit,curve}){
  const title=tr("Optimisation de la détection","Detection tuning","Optimización de la detección");
  document.title=title+" · Sentinel AI";
  document.querySelector("h1").textContent=title;
  document.querySelector("#seuil h2").textContent=tr("Simulation du seuil","Threshold simulation","Simulación del umbral");
  document.querySelector("#shap h2").textContent=tr("Analyse des contributions","Feature contributions","Contribuciones de las variables");
  document.querySelector('a[href="#shap"]').textContent=tr("Explorer un cas","Explore a case","Explorar un caso");
  document.querySelector('header a').textContent=tr("← Comparaison","← Comparison","← Comparación");
  document.querySelector('#models small').textContent=tr("TEST DISTINCT · DONNÉES DÉDOUBLONNÉES","SEPARATE TEST · DEDUPLICATED DATA","PRUEBA INDEPENDIENTE · DATOS SIN DUPLICADOS");
  const total=audit.tp+audit.cases.length;
  el("status").textContent=num(audit.n)+tr(" opérations · "," transactions · "," operaciones · ")+total+tr(" fraudes confirmées"," confirmed frauds"," fraudes confirmados");
  function simulate(){
    const index=Number(el("threshold").value);
    const [tp,fp]=curve[index];
    el("value").textContent=num(index/1000,3);
    const counts=el("counts");
    counts.replaceChildren();
    metric(counts,"Fraudes détectées",tp+" / "+total);
    metric(counts,tr("Fraudes manquées","Missed frauds","Fraudes no detectados"),num(total-tp));
    el("mix").firstElementChild.style.width=100*tp/total+"%";
    metric(counts,"Fausses alertes",num(fp));
    metric(counts,"Rappel",pct(tp/total));
    metric(counts,"Précision",tp+fp?pct(tp/(tp+fp)):"—");
    const delta=(v)=> (v>0?"+":"")+num(v);
    el("impact").hidden=index===350;
    el("impact").textContent=tr("Écart à 0,35","Change from 0.35","Variación frente a 0,35")+"  ·  "+delta(tp-audit.tp)+tr(" détections"," detections"," detecciones")+"  ·  "+delta(fp-audit.fp)+tr(" fausses alertes"," false alerts"," falsas alertas");
  }
  el("threshold").oninput=simulate;
  el("reset").onclick=()=>{el("threshold").value=350;simulate()};
  audit.cases.forEach((r,i)=>add(el("case"),"option","Cas "+(i+1)+" · score "+num(r.score,6)).value=i);
  function explain(){
    const row=audit.cases[Number(el("case").value)];
    const entries=Object.entries(row.contributions).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
    const scale=Math.max(...entries.map(x=>Math.abs(x[1])),.00001);
    const bars=el("bars");
    bars.replaceChildren();
    el("explanation").textContent=tr("Score initial","Base score","Valor base")+" "+num(audit.base,4)+"   →   "+tr("Score final","Final score","Puntuación final")+" "+num(row.score,4);
    for(const [key,x] of entries.slice(0,6)){
      const bar=add(bars,"div","","bar");
      add(bar,"b",key);
      const fill=add(add(bar,"div","","axis"),"i","",x<0?"negative":"");
      fill.style.width=Math.abs(x)/scale*50+"%";
      fill.style.marginLeft=50+Math.min(x,0)/scale*50+"%";
      add(bar,"span",(x>0?"+":"")+num(x,4));
    }
  }
  el("case").onchange=explain;
  const ref=study.models["Forêt active"].test;
  el("method").textContent=`${num(study.rows[3])} opérations · Référence Random Forest`;
  for(const [name,m] of Object.entries(study.models).sort((a,b)=>b[1].test.recall-a[1].test.recall)){
    const row=add(el("modelsList"),"div","","row");
    const heading=add(row,"div");
    add(heading,"strong",name);
    add(heading,"div","Seuil "+num(m.threshold,m.threshold>.9999?9:4));
    if(name===study.selected)add(heading,"small","Sélectionné sur le jeu de validation");
    const stats=add(row,"div","","metrics");
    metric(stats,"Rappel",pct(m.test.recall));
    metric(stats,"Précision",pct(m.test.precision));
    metric(stats,"Fausses alertes",m.test.fp);
    metric(stats,"Récupérées",m.recovered);
    metric(stats,"Perdues",m.lost);
  }
  simulate();explain();el("results").hidden=false;
}
fetch("study.json",{cache:"no-store"}).then(r=>r.json()).then(display).catch(()=>{el("status").textContent="Audit indisponible. Vérifiez votre session."});
