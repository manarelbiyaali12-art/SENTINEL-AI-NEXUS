(()=>{'use strict';let profile='pending';const sync=()=>{const path=location.pathname;document.querySelectorAll('a[href="/demo"],a[href^="/university"]').forEach(a=>a.hidden=true);const links=document.querySelectorAll('a[href="/demo"]');links.forEach(a=>a.hidden=true);if(path==='/login'){const form=document.querySelector('main form');if(form&&profile==='workstation'&&!document.getElementById('sentinel-recovery-link')){const a=document.createElement('a');a.id='sentinel-recovery-link';a.href='/account-recovery/index.html';a.textContent='Code de récupération MFA / Recovery code';a.className='sentinel-recovery-link';form.after(a);}const section=document.getElementById('sentinel-demo-access');if(section){section.id='sentinel-demo-access';section.hidden=true;section.querySelectorAll('button').forEach(b=>{if(/Étudiant|Student|Estudiante|Invité démo|Demo guest|Invitado/i.test(b.textContent))b.hidden=true;});}}};fetch('/api/v1/profile',{credentials:'same-origin'}).then(r=>r.ok?r.json():Promise.reject()).then(p=>{profile=p.environment;document.documentElement.dataset.sentinelProfile=profile;sync();}).catch(()=>{profile='unknown';sync();});let scheduled=false;new MutationObserver(()=>{if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;sync();});}}).observe(document.getElementById('root'),{childList:true,subtree:true});sync();})();
(() => {
  function enhance(){
    const header=document.querySelector("#root header.sticky");
    if(header&&!header.querySelector("#module-nav")){
      const nav=document.createElement("nav");
      nav.id="module-nav";
      nav.setAttribute("aria-label","Modules Sentinel AI");
      const links=[
        ["behavior-link","/behavior/index.html","Paiements Xente"],
        ["sentinel-operations-link","/operations/index.html","Opérations"],
        ["sentinel-pipeline-link","/intelligence/index.html","Pipeline"],
        ["analytics-link","/data","Analytics"],
      ];
      for(const [id,href,text] of links){
        const link=document.createElement("a");
        Object.assign(link,{id,href,textContent:text});
        nav.append(link);
      }
      header.append(nav);
      fetch('/api/v1/auth/me',{cache:'no-store'}).then(r=>r.json()).then(auth=>{
        document.documentElement.toggleAttribute('data-tech-report',auth.user?.role==='administrator'||auth.user?.role==='ml_engineer');
      if(!auth.user?.permissions.includes('security:read')){
        document.querySelectorAll('aside a[href="/governance"]').forEach(a=>a.hidden=true);
      }
      if(auth.user?.permissions.includes('predict')){
          const link=document.createElement('a');
          Object.assign(link,{id:'csv-analysis',href:'/analyse.html',textContent:'Analyser un CSV'});
          nav.append(link);
        }
      }).catch(()=>{});
    }
    const form=document.querySelector("main form:has(input[autocomplete='one-time-code'])");
    if(!header)document.documentElement.removeAttribute('data-tech-report');
    const menu=document.getElementById('module-nav');
    if(menu){
      const labels={en:['Xente payments','Operations','Pipeline','Analytics','Analyze CSV'],es:['Pagos Xente','Operaciones','Pipeline','Análisis','Analizar CSV'],fr:['Paiements Xente','Opérations','Pipeline','Analyse','Analyser un CSV']}[document.documentElement.lang.slice(0,2)]||[];
      [...menu.children].forEach((item,i)=>{if(labels[i] && item.textContent!==labels[i])item.textContent=labels[i]});
    }
    if(form && !form.dataset.enhanced){
      form.dataset.enhanced="true";
      const stage=document.querySelector("main .stage-surface");
      if(stage){
        const title=stage.querySelector(".display");
        if(title && document.documentElement.lang==="fr")title.textContent="Détecter les fraudes et comprendre les alertes.";
      }
      const field=form.querySelector("input[autocomplete='one-time-code']");
      const password=form.querySelector("input[autocomplete='current-password']");
      const hint=document.createElement("span");
      hint.id="otp-hint";
      field.after(hint);
      field.setAttribute("aria-describedby",hint.id);
      field.required=true;
      field.pattern="[0-9]{6}";
      form.noValidate=false;
      const show=document.createElement("button");
      show.type="button";
      show.className="password-visibility";
      show.onclick=()=>{
        password.type=password.type==="password"?"text":"password";
        updateLogin(form);
      };
      password.parentElement.after(show);
    }
    if(form) updateLogin(form);
  }
  function updateLogin(form){
    const lang=(document.documentElement.lang||"fr").slice(0,2);
    const show=form.querySelector(".password-visibility");
    const hint=form.querySelector("#otp-hint");
    const password=form.querySelector("input[autocomplete='current-password']");
    if(!show || !hint || !password) return;
    if(hint.lang!==lang){
      hint.lang=lang;
      hint.textContent=({fr:"Entrez les 6 chiffres de votre application d’authentification. Utilisez un nouveau code après l’inscription.",en:"Enter the 6 digits from your authenticator. Use a fresh code after registration.",es:"Introduzca los 6 dígitos de su aplicación de autenticación. Use un código nuevo después del registro."})[lang]||"Code TOTP · 6 chiffres";
      show.setAttribute("aria-label",({fr:"Afficher ou masquer le mot de passe",es:"Mostrar u ocultar la contraseña",en:"Show or hide password"})[lang]);
    }
      const labels=({fr:["Afficher","Masquer"],en:["Show","Hide"],es:["Mostrar","Ocultar"]})[lang]||["Afficher","Masquer"];
    const visible=password.type==="text";
    const label=labels[Number(visible)];
    if(show.textContent!==label) show.textContent=label;
    show.setAttribute("aria-pressed",String(visible));
  }
  new MutationObserver(enhance).observe(document.documentElement,{attributeFilter:["lang"]});
  new MutationObserver(enhance).observe(document.getElementById("root"),{childList:true,subtree:true});
  enhance();
})();

(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let last = '', frame;
  function enter() {
    const key = location.pathname + location.hash;
    if (last === key) return;
    const main = document.querySelector('main') || document.querySelector('body > .wrap');
    if (!main || (document.getElementById('root') && !main.querySelector('h1'))) return;
    last = key;
    document.documentElement.classList.toggle('signal-lab',location.pathname==='/science');
    if (reduced.matches) return;
    const line = document.createElement('div');
    line.className = 'sentinel-trace';
    line.ariaHidden = 'true';
    document.body.append(line);
    line.animate([{transform:'translateX(-110%)',opacity:0},{opacity:1,offset:.23},{transform:'translateX(260%)',opacity:0}],{duration:620,easing:'cubic-bezier(.28,.6,.35,1)'}).finished.finally(()=>line.remove());
    const blocks = [...main.children].filter(el=>el.offsetHeight && !el.matches('dialog,header,nav,script,style')).slice(0,8);
    (blocks.length ? blocks : [main]).forEach((el,i)=>{
      el.animate([{opacity:.45,translate:'18px 0',clipPath:'inset(0 12% 0 0)'},{opacity:1,translate:'0 0',clipPath:'inset(0)'}],{duration:430,delay:i*24,easing:'cubic-bezier(.2,.8,.25,1)',fill:'backwards'});
    });
  }
  function schedule(){
    if(last===location.pathname+location.hash || frame) return;
    frame=requestAnimationFrame(()=>{frame=0;enter()});
  }
  const root=document.getElementById('root');
  if(root)new MutationObserver(schedule).observe(root,{childList:true,subtree:true});
  addEventListener('hashchange',schedule);
  addEventListener('popstate',schedule);
  schedule();
})();

(() => {
 const copy={
 fr:['Données ULB','Suivi du modèle','Comparer les modèles','Corrélation avec la fraude','Toutes','Négatives','Positives','Séparation chronologique','Transactions','Fraudes','Taux de fraude','Entraînement','Validation','Test','Qualité des données','Doublons retirés','Valeurs manquantes','Échantillon','Variables'],
 en:['ULB data','Model monitoring','Compare models','Correlation with fraud','All','Negative','Positive','Chronological split','Transactions','Frauds','Fraud rate','Training','Validation','Test','Data quality','Duplicates removed','Missing values','Sample','Features'],
 es:['Datos ULB','Seguimiento','Comparar modelos','Correlación con el fraude','Todas','Negativas','Positivas','División cronológica','Transacciones','Fraudes','Tasa de fraude','Entrenamiento','Validación','Prueba','Calidad de datos','Duplicados eliminados','Valores ausentes','Muestra','Variables']
 };
 function add(root,tag,text='',cls=''){
   const node=document.createElement(tag);
   node.className=cls;node.textContent=text;root.append(node);return node;
 }
 function picker(root,labels,change){
   const buttons=add(root,'div','','ax-switch');
   labels.forEach((text,i)=>{
     const b=add(buttons,'button',text);
     b.type='button';b.setAttribute('aria-pressed',String(i===0));
     b.onclick=()=>{for(const el of buttons.children)el.setAttribute('aria-pressed',String(el===b));change(i)};
   });
   change(0);
 }
 class Analytics extends HTMLElement{
   static get observedAttributes(){return ['data-profile']}
   connectedCallback(){
     this.observer=new MutationObserver(()=>this.render());
     this.observer.observe(document.documentElement,{attributeFilter:['lang']});
     this.render();
   }
   disconnectedCallback(){this.observer?.disconnect()}
   attributeChangedCallback(){if(this.isConnected)this.render()}
   render(){
    const lang=document.documentElement.lang.slice(0,2)||'fr',t=copy[lang]||copy.fr;
    this.replaceChildren();
    const num=(x,n=0)=>x.toLocaleString(lang,{minimumFractionDigits:n,maximumFractionDigits:n});
    const nav=add(this,'nav','','ax-tabs');
    nav.ariaLabel='Analytics & Model Monitoring';
    ['/data','/observatory','/arena#comparison'].forEach((url,i)=>{
      const link=add(nav,'a',t[i]);link.href=url;
      if(i===1 && location.pathname!==url){
        link.style.display='none';
        fetch('/api/v1/auth/me',{cache:'no-store'}).then(res=>res.ok?res.json():null).then(auth=>{
          if(auth?.user?.permissions?.includes('monitoring:read'))link.style.removeProperty('display');
        }).catch(()=>{});
      }
      if(location.pathname===url)link.setAttribute('aria-current','page');
    });
    if(!this.dataset.profile)return;
    const data=JSON.parse(this.dataset.profile);
    const grid=add(this,'div','','ax-grid');
    const corr=add(grid,'section','','ax-panel');
    add(corr,'h2',t[3]); const filters=add(corr,'div');
    const chart=add(corr,'div','','ax-chart');
    const record=add(corr,'output','','ax-info');
    const bound=Math.max(...data.correlations.map(c=>Math.abs(c.corr_with_class)),.001);
    picker(filters,t.slice(4,7),choice=>{
      chart.replaceChildren();record.textContent='';
      for(const c of data.correlations){
        const v=c.corr_with_class;
        if(choice===1&&v>=0||choice===2&&v<=0)continue;
        const b=add(chart,'button','','ax-bar');
        b.type='button';add(b,'b',c.feature);
        const rail=add(b,'span','','ax-rail'),bar=add(rail,'i','',v<0?'neg':'pos');
        bar.style.width=(Math.abs(v)/bound*49)+'%';
        add(b,'span',(v>0?'+':'')+num(v,4));
        b.onclick=()=>{
          for(const child of chart.children)child.setAttribute('aria-pressed',String(child===b));
          record.textContent=c.feature+'    ·    ρ = '+num(v,4)+'    ·    |ρ| = '+num(Math.abs(v),4);
        };
      }
      if(chart.firstChild)chart.firstChild.click();
    });
    const right=add(grid,'div','','ax-side');
    const box=add(right,'section','','ax-panel');
    add(box,'h2',t[7]);
    const selection=add(box,'div');
    const tracks=add(box,'div','','ax-tracks');
    const colors=['#35c9df','#9984ff','#55d8af'];
    picker(selection,t.slice(8,11),mode=>{
      tracks.replaceChildren();
      const values=data.splits.map(x=>[x.rows,x.frauds,x.fraud_rate][mode]);
      const max=Math.max(...values,0.0001);
      data.splits.forEach((row,j)=>{
        const label=add(tracks,'div','','ax-line');
        add(label,'span',t[11+j]);
        add(label,'strong',mode===2?num(values[j]*100,3)+' %':num(values[j]));
        const rail=add(tracks,'div','','ax-band');
        const fill=add(rail,'i');fill.style.width=(values[j]/max*100)+'%';fill.style.background=colors[j];
        rail.title=num(row.rows)+' '+t[8]+' · '+num(row.frauds)+' '+t[9];
      });
    });
    const quality=add(right,'section','','ax-panel');
    add(quality,'h2',t[14]);
    for(const [k,v] of [[15,data.duplicates_removed],[16,data.missing_values]]){
      const row=add(quality,'div','','ax-line');add(row,'span',t[k]);add(row,'strong',num(v));
    }
    add(quality,'small',data.license,'muted');
   }
 }
 if(!customElements.get('sentinel-analytics'))customElements.define('sentinel-analytics',Analytics);
})();

(() => {
 const labels={
  fr:['Modèles réentraînés','Rappel','Précision','Détectées','Manquées','Fausses alertes','Seuil','Coût des erreurs','Test','fraudes','Résultats indisponibles'],
  en:['Retrained models','Recall','Precision','Detected','Missed','False alerts','Threshold','Error costs','Test','frauds','Results unavailable'],
  es:['Modelos reentrenados','Exhaustividad','Precisión','Detectadas','Omitidas','Falsas alertas','Umbral','Coste de errores','Prueba','fraudes','Resultados no disponibles']
 };
 function node(parent,tag,value,cls=''){
  const el=document.createElement(tag);el.className=cls;el.textContent=value;parent.append(el);return el;
 }
 class ModelComparison extends HTMLElement{
  connectedCallback(){
   this.language=new MutationObserver(()=>this.show());
   this.language.observe(document.documentElement,{attributeFilter:['lang']});
   this.abort=new AbortController();
   this.metric='recall';
   fetch('/operations/comparison.json',{cache:'no-store',signal:this.abort.signal}).then(r=>{
    if(!r.ok||r.redirected)throw Error();return r.json();
   }).then(data=>{this.data=data;this.show()}).catch(err=>{if(err.name!=='AbortError')this.textContent=this.dict()[10]});
   if(location.hash==='#comparison')requestAnimationFrame(()=>this.scrollIntoView({block:'start'}));
  }
  disconnectedCallback(){this.language.disconnect();this.abort.abort()}
  dict(){return labels[document.documentElement.lang.slice(0,2)]||labels.fr}
  show(){
   if(!this.data)return;
   this.replaceChildren();
   const l=this.dict(),lang=document.documentElement.lang||'fr';
   const fmt=(n,d=0)=>n.toLocaleString(lang,{minimumFractionDigits:d,maximumFractionDigits:d});
   const head=node(this,'div','','mc-head');
   const info=node(head,'div','');
   node(info,'h2',l[0]);
   const models=Object.entries(this.data.results);
   const first=models[0][1].test;
   node(info,'small','ULB · '+l[8]+' · '+fmt(this.data.rows[3])+' transactions · '+(first.tp+first.fn)+' '+l[9],'muted');
   const buttons=node(head,'div','','ax-switch');
   const list=node(this,'div','');list.setAttribute('aria-live','polite');
   const options={recall:l[1],precision:l[2],ap:'AP',f2:'F2'};
   const rank=key=>{
    this.metric=key;list.replaceChildren();
    for(const b of buttons.children)b.setAttribute('aria-pressed',String(b.value===key));
    for(const [name,m] of [...models].sort((a,b)=>b[1].test[key]-a[1].test[key])){
     const row=node(list,'div','','mc-row'),chart=node(row,'div','');
     const line=node(chart,'div','','mc-head');
     node(line,'b',name);node(line,'strong',fmt(m.test[key]*100,2)+' %');
     const bar=node(node(chart,'div','','ax-band'),'i','');
     bar.style.width=(100*m.test[key])+'%';
     for(const [label,value] of [[l[3],m.test.tp],[l[4],m.test.fn],[l[5],m.test.fp],[l[6],fmt(m.threshold,4)]]){
       const item=node(row,'div','');node(item,'small',label,'muted');node(item,'b',value);
     }
    }
   };
   for(const [key,text] of Object.entries(options)){
    const b=node(buttons,'button',text);b.type='button';b.value=key;b.onclick=()=>rank(key);
   }
   rank(this.metric);
   const link=node(this,'a',l[7]+' →','btn');link.href='/operations/comparison.html#costs';
  }
 }
 if(!customElements.get('model-comparison'))customElements.define('model-comparison',ModelComparison);
})();

(()=>{
 const updateLab=()=>{
  const lab=location.pathname==='/science';
  const page=location.pathname.slice(1);
  if(document.documentElement.dataset.consolePage!==page)document.documentElement.dataset.consolePage=page;
  document.documentElement.classList.toggle('signal-lab',lab);
  if(!lab)return;
  for(const h of document.querySelectorAll('main section.region h2')){
    if(/^(Stabilité selon|Stability across|Estabilidad según)/i.test(h.textContent.trim()))
      h.closest('section').hidden=true;
  }
 };
 new MutationObserver(updateLab).observe(document.body,{childList:true,subtree:true});
 updateLab();
})();

(()=>{
 function mark(){
 const a=document.querySelector('#analytics-link');
 if(a){if(location.pathname==='/data')a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')}
 }
 new MutationObserver(mark).observe(document.body,{childList:true,subtree:true});mark();
})();


(()=>{
 const labels=new Map([["Operations Center", "Centre des op\u00e9rations", "Operations Center", "Centro de operaciones"], ["Investigation", "Enqu\u00eates", "Investigation", "Investigaci\u00f3n"], ["Time Machine", "Relecture des op\u00e9rations", "Transaction replay", "Reproducci\u00f3n de operaciones"], ["Forest Explorer", "Explorateur de for\u00eat", "Forest Explorer", "Explorador del bosque"], ["Explainable AI", "Explication des alertes", "Alert explanations", "Explicaci\u00f3n de alertas"], ["ML Arena", "Comparaison des mod\u00e8les", "Model comparison", "Comparaci\u00f3n de modelos"], ["MLOps Observatory", "Suivi des mod\u00e8les", "Model monitoring", "Seguimiento de modelos"], ["Data Intelligence", "Analyse des donn\u00e9es", "Data analytics", "An\u00e1lisis de datos"], ["Neural Intelligence Lab", "Mod\u00e8les neuronaux", "Neural models", "Modelos neuronales"], ["Scenario Lab", "Simulation de sc\u00e9narios", "Scenario simulation", "Simulaci\u00f3n de escenarios"], ["Analytics & Model Monitoring", "Analyse et suivi des mod\u00e8les", "Analytics & Model Monitoring", "An\u00e1lisis y seguimiento de modelos"], ["Analytics", "Analyse", "Analytics", "An\u00e1lisis"], ["Intelligence Pipeline", "Parcours de la transaction", "Transaction pipeline", "Recorrido de la transacci\u00f3n"], ["See the invisible. Stop the suspicious.", "Rep\u00e9rez les signaux de fraude.", "See the invisible. Stop the suspicious.", "Identifique se\u00f1ales de fraude."], ["Financial intelligence.", "Intelligence financi\u00e8re.", "Financial intelligence.", "Inteligencia financiera."], ["Beyond the obvious.", "Au-del\u00e0 des apparences.", "Beyond the obvious.", "M\u00e1s all\u00e1 de lo evidente."], ["Real-time fraud detection powered by explainable machine learning.", "D\u00e9tection de fraude en temps r\u00e9el par apprentissage automatique explicable.", "Real-time fraud detection powered by explainable machine learning.", "Detecci\u00f3n de fraude en tiempo real con aprendizaje autom\u00e1tico explicable."], ["Random Forest (rf-1.0.0, officiel)", "Random Forest \u00b7 actif", "Random Forest \u00b7 active", "Random Forest \u00b7 activo"], ["arbres", "arbres", "trees", "\u00e1rboles"], ["supervis\u00e9", "supervis\u00e9", "supervised", "supervisado"], ["non supervis\u00e9", "non supervis\u00e9", "unsupervised", "no supervisado"], ["Autoencodeur [24, 12, 24]", "Autoencodeur", "Autoencoder", "Autocodificador"], ["MLP [64, 32] alpha=0.01", "MLP", "MLP", "MLP"], ["AP validation", "AP validation", "Validation AP", "AP de validaci\u00f3n"], ["AP test", "AP test", "Test AP", "AP de prueba"], ["ROC-AUC test", "ROC-AUC test", "Test ROC-AUC", "ROC-AUC de prueba"], ["Connexion refus\u00e9e.", "Connexion refus\u00e9e.", "Sign-in denied.", "Inicio de sesi\u00f3n rechazado."], ["Session expir\u00e9e.", "Session expir\u00e9e.", "Session expired.", "Sesi\u00f3n caducada."], ["Requ\u00eate refus\u00e9e ou service indisponible.", "Requ\u00eate refus\u00e9e ou service indisponible.", "Request denied or service unavailable.", "Solicitud rechazada o servicio no disponible."], ["Limite de requ\u00eates atteinte. R\u00e9essayez dans une minute.", "Limite de requ\u00eates atteinte. R\u00e9essayez dans une minute.", "Rate limit reached. Try again in a minute.", "L\u00edmite alcanzado. Int\u00e9ntelo en un minuto."], ["Alerte", "Alerte", "Alert", "Alerta"], ["Sous le seuil", "Sous le seuil", "Below threshold", "Por debajo del umbral"], ["Fraude confirm\u00e9e", "Fraude confirm\u00e9e", "Confirmed fraud", "Fraude confirmado"], ["Op\u00e9ration l\u00e9gitime", "Op\u00e9ration l\u00e9gitime", "Legitimate transaction", "Transacci\u00f3n leg\u00edtima"], ["Calcul\u2026", "Calcul\u2026", "Calculating\u2026", "Calculando\u2026"], ["Score original v\u00e9rifi\u00e9.", "Score original v\u00e9rifi\u00e9.", "Original score verified.", "Puntuaci\u00f3n original verificada."], ["Arr\u00eatez le rejeu pour expliquer le score.", "Arr\u00eatez le rejeu pour expliquer le score.", "Stop replay to explain the score.", "Detenga la reproducci\u00f3n para explicar la puntuaci\u00f3n."], ["Fraudes d\u00e9tect\u00e9es", "Fraudes d\u00e9tect\u00e9es", "Detected frauds", "Fraudes detectados"], ["R\u00e9cup\u00e9r\u00e9es", "R\u00e9cup\u00e9r\u00e9es", "Recovered", "Recuperados"], ["Perdues", "Perdues", "Lost", "Perdidos"], ["S\u00e9lectionn\u00e9 sur le jeu de validation", "S\u00e9lectionn\u00e9 sur le jeu de validation", "Selected on validation data", "Seleccionado en validaci\u00f3n"], ["Audit indisponible. V\u00e9rifiez votre session.", "Audit indisponible. V\u00e9rifiez votre session.", "Audit unavailable. Check your session.", "Auditor\u00eda no disponible. Revise su sesi\u00f3n."], ["Saisissez deux montants entiers de 0 \u00e0 1 000 000 DH.", "Saisissez deux montants entiers de 0 \u00e0 1 000 000 DH.", "Enter two whole amounts from 0 to 1,000,000 DH.", "Introduzca dos importes enteros de 0 a 1 000 000 DH."], ["R\u00e9sultats indisponibles. V\u00e9rifiez votre session et rechargez la page.", "R\u00e9sultats indisponibles. V\u00e9rifiez votre session et rechargez la page.", "Results unavailable. Check your session and reload.", "Resultados no disponibles. Revise su sesi\u00f3n y recargue la p\u00e1gina."], ["CSV UTF-8 avec s\u00e9parateur virgule attendu.", "CSV UTF-8 avec s\u00e9parateur virgule attendu.", "Expected a comma-separated UTF-8 CSV.", "Se requiere un CSV UTF-8 separado por comas."], ["Le fichier ne contient aucune transaction.", "Le fichier ne contient aucune transaction.", "No transactions in the file.", "El archivo no contiene transacciones."], ["Deux analyses en cours. R\u00e9essayez dans un instant.", "Deux analyses en cours. R\u00e9essayez dans un instant.", "Two analyses are running. Try again shortly.", "Hay dos an\u00e1lisis en curso. Int\u00e9ntelo de nuevo."], ["Fichier limit\u00e9 \u00e0 2 Mo.", "Fichier limit\u00e9 \u00e0 2 Mo.", "Maximum file size is 2 MB.", "Tama\u00f1o m\u00e1ximo de 2 MB."], ["Entra\u00eenement : au moins 50 lignes avec Class sont n\u00e9cessaires.", "Entra\u00eenement : au moins 50 lignes avec Class sont n\u00e9cessaires.", "Training requires at least 50 rows with Class.", "El entrenamiento requiere al menos 50 filas con Class."], ["Il faut au moins deux exemples de chaque classe dans la partie entra\u00eenement.", "Il faut au moins deux exemples de chaque classe dans la partie entra\u00eenement.", "Training requires at least two examples of each class.", "El entrenamiento requiere al menos dos ejemplos de cada clase."], ["Doublons entre entra\u00eenement et test. D\u00e9dupliquez les transactions.", "Doublons entre entra\u00eenement et test. D\u00e9dupliquez les transactions.", "Remove duplicate transactions across training and test sets.", "Elimine transacciones duplicadas entre entrenamiento y prueba."], ["Fichier non valide.", "Fichier non valide.", "Invalid file.", "Archivo no v\u00e1lido."], ["Failed to fetch", "Failed to fetch", "Network request failed.", "Error de conexi\u00f3n."], ["Filtrer les r\u00e9sultats", "Filtrer les r\u00e9sultats", "Filter results", "Filtrar resultados"], ["Rotation : ON", "Rotation : ON", "Rotation on", "Rotaci\u00f3n activada"], ["Rotation : OFF", "Rotation : OFF", "Rotation off", "Rotaci\u00f3n desactivada"], ["Co\u00fbt hypoth\u00e9tique selon le nombre d\u2019alertes", "Co\u00fbt hypoth\u00e9tique selon le nombre d\u2019alertes", "Estimated cost by alert volume", "Coste estimado seg\u00fan el n\u00famero de alertas"], ["\u00c9valuation d'un fichier \u00e9tiquet\u00e9", "\u00c9valuation d'un fichier \u00e9tiquet\u00e9", "Evaluate a labeled file", "Evaluar archivo etiquetado"], ["Comparer sur la transaction s\u00e9lectionn\u00e9e", "Comparer sur la transaction s\u00e9lectionn\u00e9e", "Compare on selected transaction", "Comparar con la transacci\u00f3n seleccionada"], ["Strict \u00b7 d\u00e9duplication des vecteurs", "Strict \u00b7 d\u00e9duplication des vecteurs", "Strict \u00b7 Deduplicated vectors", "Estricto \u00b7 Vectores sin duplicados"], ["R\u00e9trospectif \u00b7 historique", "R\u00e9trospectif \u00b7 historique", "Retrospective \u00b7 Historical", "Retrospectivo \u00b7 Hist\u00f3rico"], ["Validation scientifique \u00b7 nouveau r\u00e9entra\u00eenement", "Validation scientifique \u00b7 nouveau r\u00e9entra\u00eenement", "Validation \u00b7 Retraining", "Validaci\u00f3n \u00b7 Reentrenamiento"], ["\u00c9valuation historique ULB \u00b7 Sans validation externe", "\u00c9valuation historique ULB \u00b7 Sans validation externe", "Historical ULB evaluation \u00b7 No external validation", "Evaluaci\u00f3n hist\u00f3rica ULB \u00b7 Sin validaci\u00f3n externa"], ["CATBOOST / MOBILE MONEY / OUGANDA", "CATBOOST / MOBILE MONEY / OUGANDA", "CATBOOST / MOBILE MONEY / UGANDA", "CATBOOST / DINERO M\u00d3VIL / UGANDA"], ["RANDOM FOREST / AUDIT HISTORIQUE", "RANDOM FOREST / AUDIT HISTORIQUE", "RANDOM FOREST / HISTORICAL AUDIT", "RANDOM FOREST / AUDITOR\u00cdA HIST\u00d3RICA"], ["EXP\u00c9RIENCE S\u00c9PAR\u00c9E / DONN\u00c9ES D\u00c9DOUBLONN\u00c9ES", "EXP\u00c9RIENCE S\u00c9PAR\u00c9E / DONN\u00c9ES D\u00c9DOUBLONN\u00c9ES", "SEPARATE EXPERIMENT / DEDUPLICATED DATA", "EXPERIMENTO INDEPENDIENTE / DATOS SIN DUPLICADOS"]].map(([key,...values])=>[key,values]));
 const originals=new WeakMap();
 const language=()=>['fr','en','es'].indexOf(localStorage.getItem('sentinel-lang')||'fr');
 const rules=[
 [/^Ligne (\d+) : Class doit valoir 0 ou 1\.$/,'Row $1 requires Class 0 or 1.','Fila $1. Class debe ser 0 o 1.'],
 [/^Ligne (\d+) : vérifiez les valeurs numériques\.$/,'Check numeric values on row $1.','Revise los valores numéricos en la fila $1.'],
 [/^Ligne (\d+) invalide ou limite de (\d+) lignes dépassée\.$/,'Invalid row $1 or limit of $2 rows exceeded.','Fila $1 no válida o límite de $2 filas superado.'],
 [/^(.+) transactions de test, dont (.+) fraudes confirmées\.$/,'$1 test transactions including $2 confirmed frauds.','$1 transacciones de prueba con $2 fraudes confirmados.'],
 [/^(.+) opérations · (.+) fraudes détectées · Seuil (.+)$/,'$1 transactions · $2 frauds detected · Threshold $3','$1 transacciones · $2 fraudes detectados · Umbral $3'],
 [/^(.+) opérations · Référence Random Forest$/,'$1 transactions · Random Forest baseline','$1 transacciones · Referencia Random Forest'],
 [/^(.+) résultats$/,'$1 results','$1 resultados'],
 [/^Cas (\d+) · score (.+)$/,'Case $1 · score $2','Caso $1 · puntuación $2'],
 [/^Seuil (\d.+)$/,'Threshold $1','Umbral $1'],
 [/^Profil (.+)$/,'Profile $1','Perfil $1'],
 [/^Écart par rapport au seuil actif de 0,35 : (.+) détections et (.+) fausses alertes\.$/,'Change from 0.35 · $1 detections and $2 false positives.','Cambio respecto a 0,35 · $1 detecciones y $2 falsas alertas.'],
 [/^Score de base (.+) · Somme des 29 contributions (.+) · Score final (.+)\. À ce seuil, (.+) fausses alertes\.$/,'Base $1 · 29 contributions $2 · Final score $3 · $4 false positives.','Base $1 · 29 contribuciones $2 · Puntuación final $3 · $4 falsas alertas.']
 ];
 function render(n,i){
 if(n.nodeType===1){if(n.matches('script,style,pre,textarea,code'))return;
 const w=document.createTreeWalker(n,NodeFilter.SHOW_TEXT);while(w.nextNode())render(w.currentNode,i);return}
 if(n.nodeType!==3||!n.parentElement||n.parentElement.closest('script,style,textarea,pre,code,[contenteditable],#filename,#module-nav,.signal-nav'))return;
 const t=n.data.trim();if(!t||t.length>400)return;
 const old=originals.get(n),src=old?.output===t?old.src:t;
 let out=labels.get(src.replace(/\s+/g,' '))?.[i];
 if(!out&&i>0)for(const rule of rules)if(rule[0].test(src)){out=src.replace(rule[0],rule[i]);break}
 if(!out&&old?.output===t)out=src;
 if(out&&out!==t){originals.set(n,{src,output:out});n.data=n.data.replace(t,()=>out)}
 }
 const sync=()=>render(document.body,language());
 new MutationObserver(ms=>{const i=language();for(const m of ms){if(m.type==='characterData')render(m.target,i);else for(const n of m.addedNodes)render(n,i)}}).observe(document.body,{subtree:true,childList:true,characterData:true});
 new MutationObserver(()=>queueMicrotask(sync)).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 sync();
})();
