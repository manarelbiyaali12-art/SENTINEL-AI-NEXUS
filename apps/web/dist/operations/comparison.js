"use strict";
const byId = id => document.getElementById(id);
const number = x => x.toLocaleString("fr-FR", {maximumFractionDigits:2});
const percent = n => number(100*n)+" %";

function element(parent,tag,text="",style=""){
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=style;
  parent.append(node);
  return node;
}
function display(data){
  const models=Object.entries(data.results).map(([name,m])=>({name,...m.test, threshold:m.threshold}));
  const first=models[0];
  byId("cohort").textContent=number(data.rows[3])+" transactions de test, dont "+(first.tp+first.fn)+" fraudes confirmées.";

  function rank(){
    const key=byId("sort").value;
    const list=byId("ranking");
    list.replaceChildren();
    for(const m of [...models].sort((a,b)=>b[key]-a[key])){
      const row=element(list,"div","","row");
      const chart=element(row,"div");
      const title=element(chart,"div","","pair");
      element(title,"strong",m.name);
      element(title,"b",percent(m[key]));
      element(element(chart,"div","","track"),"div","","fill").style.width=m[key]*100+"%";
      const metrics=element(row,"div","","metrics");
      for(const [label,val] of [["Détectées",m.tp],["Manquées",m.fn],["Fausses alertes",m.fp],["Seuil",m.threshold.toLocaleString("fr-FR",{maximumSignificantDigits:4})]]){
        element(element(metrics,"span",label),"b",val);
      }
    }

  }
  function costs(){
    const out=byId("costs");
    out.replaceChildren();
    const fields=[byId("loss"),byId("review")];
    if(fields.some(el=>!el.value||!el.validity.valid)){
      out.textContent="Saisissez deux montants entiers de 0 à 1 000 000 DH.";
      return;
    }
    const [loss,review]=fields.map(el=>el.valueAsNumber);
    const total=m=>m.fn*loss+m.fp*review;
    const minimum=Math.min(...models.map(total));
    for(const m of [...models].sort((a,b)=>total(a)-total(b))){
      const row=element(out,"div","","pair");
      if(total(m)===minimum)row.classList.add("lowest");
      element(row,"span",m.name);
      element(row,"strong",number(total(m))+" DH");
    }
  }
  byId("sort").onchange=rank;
  byId("loss").oninput=byId("review").oninput=costs;
  byId("reference").onchange = event => {
    const forest = data.results["Random Forest"];
    Object.assign(models.find(m=>m.name==="Random Forest"),
      event.target.checked ? {...forest.reference,threshold:.35} : {...forest.test,threshold:forest.threshold});
    rank();
    costs();
  };
  byId("defaults").onclick=()=>{byId("loss").value="500";byId("review").value="20";costs()};
  rank(); costs(); byId("panel").hidden=false;
}
fetch("comparison.json",{cache:"no-store"}).then(r=>{
  if(!r.ok||r.redirected)throw Error();
  return r.json();
}).then(display).catch(()=>{byId("cohort").textContent="Résultats indisponibles. Vérifiez votre session et rechargez la page.";});
