'use strict';
const language=['fr','en','es'].find(l=>l===localStorage.getItem('sentinel-lang'))||'fr';
document.documentElement.lang=language;
const phrases={"Analyser des transactions": ["Analyze transactions", "Analizar transacciones"], "\u2190 Tableau de bord": ["\u2190 Dashboard", "\u2190 Panel"], "CARTES ULB   /   ANALYSE PAR LOT": ["ULB CARDS / BATCH ANALYSIS", "TARJETAS ULB / AN\u00c1LISIS POR LOTES"], "D\u00e9poser un fichier CSV": ["Drop a CSV file", "Soltar un archivo CSV"], "UTF-8 \u00b7 2 Mo \u00b7 5 000 transactions max.": ["UTF-8 \u00b7 2 MB \u00b7 Up to 5,000 transactions", "UTF-8 \u00b7 2 MB \u00b7 M\u00e1ximo 5000 transacciones"], "Mode d\u2019analyse": ["Analysis mode", "Modo de an\u00e1lisis"], "Mod\u00e8le actif": ["Active model", "Modelo activo"], "Toutes les lignes du fichier": ["All rows", "Todas las filas"], "Entra\u00eenement temporaire": ["Temporary training", "Entrenamiento temporal"], "Class requise \u00b7 50 lignes min. \u00b7 Test sur les 20 % finaux": ["Class required \u00b7 50 rows minimum \u00b7 Test on final 20%", "Class obligatoria \u00b7 M\u00ednimo 50 filas \u00b7 Prueba en el \u00faltimo 20 %"], "Analyser le fichier \u2192": ["Analyze file \u2192", "Analizar archivo \u2192"], "V1 \u00e0 V28 et Amount \u00b7 Class (0 ou 1) et Time facultatives \u00b7 S\u00e9parateur virgule": ["V1 to V28 and Amount \u00b7 Optional Class (0 or 1) and Time \u00b7 Comma separated", "V1 a V28 y Amount \u00b7 Class (0 o 1) y Time opcionales \u00b7 Separador de coma"], "Utilisez uniquement des donn\u00e9es ULB anonymis\u00e9es. Le fichier est transmis au serveur pour le calcul.": ["Use anonymized ULB data only. The file is sent to the server for analysis.", "Use solo datos ULB anonimizados. El archivo se env\u00eda al servidor para su an\u00e1lisis."], "Effacer les r\u00e9sultats": ["Clear results", "Borrar resultados"], "Toutes les transactions": ["All transactions", "Todas las transacciones"], "Alertes": ["Alerts", "Alertas"], "Fraudes manqu\u00e9es": ["Missed frauds", "Fraudes no detectados"], "Fausses alertes": ["False positives", "Falsas alertas"], "Exporter le CSV \u2193": ["Export CSV \u2193", "Exportar CSV \u2193"], "Ligne": ["Row", "Fila"], "D\u00e9cision": ["Decision", "Decisi\u00f3n"], "\u2190 Pr\u00e9c\u00e9dent": ["\u2190 Previous", "\u2190 Anterior"], "Suivant \u2192": ["Next \u2192", "Siguiente \u2192"], "Alerte": ["Alert", "Alerta"], "Sous le seuil": ["Below threshold", "Por debajo del umbral"], "\u00c9valu\u00e9es": ["Evaluated", "Evaluadas"], "Fraudes d\u00e9tect\u00e9es": ["Frauds detected", "Fraudes detectados"], "Random Forest temporaire \u00b7 Test uniquement": ["Temporary Random Forest \u00b7 Test only", "Random Forest temporal \u00b7 Solo prueba"], "Random Forest actif \u00b7 Fichier complet": ["Active Random Forest \u00b7 Full file", "Random Forest activo \u00b7 Archivo completo"], " lignes \u00b7 ": [" rows \u00b7 ", " filas \u00b7 "], " transactions \u00b7 ": [" transactions \u00b7 ", " transacciones \u00b7 "], " fraudes selon Class": [" frauds according to Class", " fraudes seg\u00fan Class"], "Class absente": ["No Class column", "Sin columna Class"], " lignes d\u2019entra\u00eenement \u00b7 ": [" training rows \u00b7 ", " filas de entrenamiento \u00b7 "], "Tri par Time": ["Sorted by Time", "Orden por Time"], "Ordre du fichier": ["File order", "Orden del archivo"], " \u00b7 Seuil ": [" \u00b7 Threshold ", " \u00b7 Umbral "], "Rappel ": ["Recall ", "Sensibilidad "], " \u00b7 Pr\u00e9cision ": [" \u00b7 Precision ", " \u00b7 Precisi\u00f3n "], "Sans Class, le nombre de fraudes r\u00e9elles reste inconnu.": ["Without Class, actual fraud counts are unknown.", "Sin Class, se desconoce el n\u00famero real de fraudes."], "Entra\u00eenement en cours\u2026": ["Training\u2026", "Entrenando\u2026"], "Analyse en cours\u2026": ["Analyzing\u2026", "Analizando\u2026"], "Fichier trop volumineux (2 Mo maximum).": ["File too large (2 MB maximum).", "Archivo demasiado grande (m\u00e1ximo 2 MB)."], "L\u2019analyse n\u00e9cessite un compte habilit\u00e9 \u00e0 lancer des pr\u00e9dictions, par exemple un analyste fraude.": ["Prediction permission required.", "Se requiere permiso para realizar predicciones."], "Session indisponible. Reconnectez-vous.": ["Sign in again.", "Vuelva a iniciar sesi\u00f3n."], "V\u00e9rification de l\u2019acc\u00e8s\u2026": ["Checking access\u2026", "Verificando acceso\u2026"]};
phrases['Colonnes requises : V1 à V28 et Amount. Class et Time sont facultatives.']=['Required columns are V1 through V28 and Amount. Class and Time are optional.','Se requieren las columnas V1 a V28 y Amount. Class y Time son opcionales.'];
function localText(s){return phrases[s.replaceAll(' ',' ')]?.[['en','es'].indexOf(language)]||s}
document.title=({fr:'Analyse CSV',en:'CSV analysis',es:'Análisis CSV'})[language]+' · Sentinel AI';
document.getElementById('filter').setAttribute('aria-label',({fr:'Filtrer les résultats',en:'Filter results',es:'Filtrar resultados'})[language]);
const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
while(walker.nextNode()){
 const n=walker.currentNode,t=n.data.trim();
 if(t)n.data=n.data.replace(t,localText(t));
}
'use strict';
const $=id=>document.getElementById(id);
let token,rows=[],view=[],page=0;
const num=n=>n.toLocaleString(language);
function node(parent,tag,text){const el=document.createElement(tag);el.textContent=text;parent.append(el);return el}
function render(){
 const body=document.querySelector('tbody');body.replaceChildren();
 const pages=Math.max(1,Math.ceil(view.length/10));
 $('page').textContent=num(view.length)+localText(' lignes · ')+(page+1)+' / '+pages;
 $('prev').disabled=page===0;$('next').disabled=page>=pages-1;$('export').disabled=!view.length;
 for(const r of view.slice(page*10,page*10+10)){
  const tr=node(body,'tr','');
  node(tr,'td',r.line);node(tr,'td',(100*r.score).toLocaleString(language,{maximumFractionDigits:3})+' %');
  node(tr,'td',r.flag?localText('Alerte'):localText('Sous le seuil')).className=r.flag?'alert':'';
  node(tr,'td',r.label??'—');
 }
}
function filter(){
 const fn={all:()=>true,alerts:r=>r.flag,missed:r=>!r.flag&&r.label===1,false:r=>r.flag&&r.label===0};
 view=rows.filter(fn[$('filter').value]);page=0;render();
}
function reset(){
 rows=[];view=[];$('output').hidden=true;$('status').textContent='';
 $('cards').replaceChildren();document.querySelector('tbody').replaceChildren();
 const f=$('file').files[0];$('filename').textContent=f?.name||localText('Déposer un fichier CSV');
 $('run').disabled=!f||f.size>2000000;
 if(f&&f.size>2000000)$('status').textContent=localText('Fichier trop volumineux (2 Mo maximum).');
}
function results(d){
 rows=d.results;const labelled=d.known!==null;
 const flags=rows.filter(r=>r.flag).length,truth=rows.filter(r=>r.label===1).length,tp=rows.filter(r=>r.flag&&r.label===1).length;
 $('heading').textContent=d.training?localText('Random Forest temporaire · Test uniquement'):localText('Random Forest actif · Fichier complet');
 $('context').textContent=num(d.total)+localText(' transactions · ')+(labelled?num(d.known)+localText(' fraudes selon Class'):localText('Class absente'))+(d.training?' · '+num(d.training)+localText(' lignes d’entraînement · ')+(d.timed?localText('Tri par Time'):localText('Ordre du fichier')):'')+localText(' · Seuil ')+num(d.threshold);
 const cards=$('cards');cards.replaceChildren();
 function card(title,n){const el=node(cards,'div','');node(el,'span',title);node(el,'b',num(n))}
 card(localText('Évaluées'),rows.length);card(localText('Alertes'),flags);
 if(labelled){card(localText('Fraudes détectées'),tp);card(localText('Fraudes manquées'),truth-tp);card(localText('Fausses alertes'),flags-tp)}
 else card(localText('Sous le seuil'),rows.length-flags);
 const pct=(a,b)=>b?num(Math.round(a/b*10000)/100)+' %':'—';
 $('detail').textContent=labelled?localText('Rappel ')+pct(tp,truth)+localText(' · Précision ')+pct(tp,flags):localText('Sans Class, le nombre de fraudes réelles reste inconnu.');
 for(const opt of [...$('filter').options].slice(2))opt.disabled=!labelled;
 $('filter').value='all';filter();$('output').hidden=false;$('output').scrollIntoView({block:'start'});
}
$('filter').onchange=filter;
$('prev').onclick=()=>{page--;render()};$('next').onclick=()=>{page++;render()};
$('clear').onclick=()=>{$('upload').reset();reset()};
$('upload').onchange=reset;
$('zone').ondragover=e=>{e.preventDefault();$('zone').classList.add('drag')};
$('zone').ondragleave=()=>$('zone').classList.remove('drag');
$('zone').ondrop=e=>{e.preventDefault();$('zone').classList.remove('drag');if(!$('file').disabled&&e.dataTransfer.files.length===1){$('file').files=e.dataTransfer.files;reset()}};
$('export').onclick=()=>{
 const csv=['ligne,score,alerte,Class',...view.map(r=>[r.line,r.score,Number(r.flag),r.label??''].join(','))].join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='sentinel-resultats.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
};
$('upload').onsubmit=async e=>{
 e.preventDefault();reset();
 const body=new FormData();body.append('file',$('file').files[0]);
 const train=$('upload').elements.mode.value==='train';
 for(const input of $('upload').elements)input.disabled=true;
 $('status').textContent=train?localText('Entraînement en cours…'):localText('Analyse en cours…');
 try{
  const r=await fetch('/api/v1/predict/file?train='+train,{method:'POST',headers:{'X-CSRF-Token':token},body});
  if(r.status===401){location.replace('/login');return}
  const data=await r.json();
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Fichier non valide.');
  $('status').textContent='';results(data);
 }catch(e){$('status').textContent=localText(e.message)}
 finally{for(const input of $('upload').elements)input.disabled=false}
};
fetch('/api/v1/auth/me',{cache:'no-store'}).then(r=>r.json()).then(auth=>{
 if(!auth.user?.permissions.includes('predict')){
  $('status').textContent=localText("L’analyse nécessite un compte habilité à lancer des prédictions, par exemple un analyste fraude.");return;
 }
 token=auth.csrf;$('upload').hidden=false;reset();
}).catch(()=>{$('status').textContent=localText('Session indisponible. Reconnectez-vous.')});
