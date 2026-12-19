
const D=document, panels=[D.getElementById('main_N15_t043'),D.getElementById('main_N15_knn10')];
let panel=panels[0];
const focusPick=D.getElementById('focus'), brief=D.getElementById('brief');
const q=(p,sel)=>Array.from(p.querySelectorAll(sel));
function render(){
  const word=focusPick.value;
  panels.forEach(p=>{
    p.classList.toggle('visible',p===panel);
    if(p!==panel) q(p,'.active,.faint,.chosen').forEach(x=>x.classList.remove('active','faint','chosen'));
  });
  q(D,'button[data-net]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.net===panel.id)));
  const selected=q(panel,'g').find(x=>x.dataset.word===word), near=new Set([word]), links=[];
  q(panel,'line').forEach(l=>{
    const a=l.dataset.a,b=l.dataset.b,hit=(word===a||word===b);
    if(hit){let other=word===a?b:a;near.add(other);links.push([other,+l.dataset.w]);}
    l.classList.toggle('faint',!!word&&!hit);l.classList.toggle('chosen',hit);
  });
  const nodes=q(panel,'g');
  nodes.forEach(x=>{
    x.classList.toggle('active',x===selected);
    x.classList.toggle('faint',!!word&&!near.has(x.dataset.word));
  });
  if(!selected){
    brief.textContent='Выберите слово на схеме или в списке. Подсветятся его прямые связи, в том числе с другими группами.';
    return;
  }
  links.sort((a,b)=>b[1]-a[1]);
  const inGroup=nodes.filter(x=>x.dataset.gr===selected.dataset.gr);
  const related=inGroup.filter(x=>x.hasAttribute('tabindex')).map(x=>x.dataset.word).join(', ');
  const strongest=links.slice(0,6).map(([v,w])=>v+' ('+w.toFixed(3).replace('.',',')+')').join(', ');
  brief.textContent=word+'  ·  Частота в модели '+selected.dataset.n+'  ·  Связей '+links.length+'  ·  Группа '+selected.dataset.gr+' ('+inGroup.length+'). Целевые слова группы — '+related+'. Ближайшие в этой сети — '+strongest+'.';
}
q(D,'button[data-net]').forEach(x=>x.addEventListener('click',()=>{panel=D.getElementById(x.dataset.net);render()}));
focusPick.addEventListener('change',render);
q(D,'.graph g').forEach(x=>{
  function choose(){focusPick.value=focusPick.value===x.dataset.word?'':x.dataset.word;render()}
  x.addEventListener('click',choose);
  x.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();choose()}});
});
D.getElementById('reset').addEventListener('click',()=>{focusPick.value='';render()});
render();D.documentElement.classList.add('js');

const left=D.getElementById('left'),right=D.getElementById('right');
function compare(){
 const a=left.value,b=right.value;
 const r=values.find(p=>(p.a===a&&p.b===b)||(p.a===b&&p.b===a));
 const score=D.getElementById('pairText'),six=D.getElementById('six'),full=D.getElementById('controlBody');
 six.replaceChildren(); full.replaceChildren(); D.getElementById("loo").replaceChildren(); D.getElementById("inText").textContent="";
 if(!r){score.textContent='Выберите два разных ключа.';return;}
 const ra=a===r.a?r.rank_b_in_a:r.rank_a_in_b, rb=a===r.a?r.rank_a_in_b:r.rank_b_in_a;
 score.textContent='Косинус '+Number(r.cosine).toFixed(4).replace('.',',')+'. В списке '+a+' слово '+b+' занимает место '+ra+'. В списке '+b+' слово '+a+' занимает место '+rb+'.';
 Object.keys(titles).forEach((key,i)=>{
   const val=r[key];
   if(i<6){
     const x=D.createElement('div'),s=D.createElement('b');
     x.style.backgroundColor='hsl(177,41%,'+(96-val*1.50)+'%)'; x.style.color=val>28?'white':'#183847';
     x.textContent=['Порог · N = 10','Порог · N = 15','Порог · N = 20','k-NN · N = 10','k-NN · N = 15','k-NN · N = 20'][i];
     s.textContent=val;x.append(s);six.append(x);
   }
   const tr=full.insertRow();tr.insertCell().textContent=titles[key];tr.insertCell().textContent=val===''?'—':val;
 });

 textComparison(a,b);
 exclusions(a,b);
}
left.addEventListener("change",compare);right.addEventListener("change",compare);
function textComparison(a,b){
  const first=lexicon[a].lemma, second=lexicon[b].lemma;
  const r=joint.find(t=>t.a===first&&t.b===second||t.a===second&&t.b===first);
  let line="В указателе XIX книги это два написания одной леммы. Для них общий подсчёт употреблений.";
  if(r){
    const fromA=first===r.a?r.sections_a:r.sections_b, fromB=second===r.b?r.sections_b:r.sections_a;
    line="В XIX книге число разделов с "+first+" — "+fromA+", с "+second+" — "+fromB+
      ". Общих разделов — "+r.both+" из 43.";
    if(r.loci) line+=" "+r.loci.split(" | ").join(" · ")+".";
  }
  D.getElementById("inText").textContent=line;
}
function exclusions(a,b){
  const data=omitCounts[a+"|"+b]||omitCounts[b+"|"+a];
  const body=D.getElementById("loo");
  for(let i=0;i<variants.length;i+=2){
    let tr=body.insertRow();
    [variants[i].omitted||"Полный состав",data[i][0],data[i+1][0],data[i][1],data[i+1][1]].forEach(
      x=>tr.insertCell().textContent=x===""?"—":x
    );
  }
}
function tag(name,txt){
  const item=D.createElement(name);
  item.textContent=txt;
  return item;
}
const profile=D.getElementById("profile"), lemmas=q(D,"button[data-lemma]");
function showWord(key){
  const term=lexicon[key], lemma=term.lemma;
  profile.hidden=false;
  lemmas.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.lemma===lemma)));
  D.getElementById("lemmaName").textContent=lemma;
  const spell=D.getElementById("spell");
  spell.replaceChildren();
  const keys=Object.keys(lexicon).filter(k=>lexicon[k].lemma===lemma);
  if(keys.length>1){
    keys.forEach(k=>{
      const b=tag("button",k);
      b.setAttribute("aria-pressed",String(k===key));
      b.onclick=()=>showWord(k);
      spell.append(b);
    });
  }else if(key!==lemma){spell.textContent="Ключ модели — "+key}
  const items=occurrences.filter(v=>v.lemma===lemma);
  const metrics=D.getElementById("metrics");
  const stats=[["Частота ключа",term.count],["Связи при пороге 0,43",q(panels[0],"line").filter(l=>l.dataset.a===key||l.dataset.b===key).length],
    ["Употребления в XIX книге",items.length],["Разделы в XIX книге",new Set(items.map(v=>v.locus)).size]];
  metrics.replaceChildren(...stats.map(([caption,value])=>{
    const item=tag("div",caption);item.append(tag("strong",value));return item;
  }));
  const ref=tag("a",term.locus);ref.href=term.source;ref.target="_blank";ref.rel="noopener";
  D.getElementById("reason").replaceChildren(term.reason+" ",ref);
  const ranks=D.getElementById("ranks");
  ranks.replaceChildren(...neighbours.filter(row=>row.target===key).map(row=>{
    let li=tag("li","");
    li.append(tag("span",row.rank),tag("i",row.neighbor),tag("span",Number(row.cosine).toFixed(4).replace(".",",")));
    return li;
  }));
  D.getElementById("passageTitle").textContent="Формы и места в XIX книге · "+items.length;
  D.getElementById("passages").open=false;
  let examples=D.getElementById("examples");
  examples.replaceChildren(...items.map(r=>{
    const p=tag("p",r.locus+" · ");
    p.append(tag("i",r.form)," · "+r.morphology+". "+r.note);return p;
  }));
  if(!items.length)examples.textContent="В тексте XIX книги употреблений этой леммы не обнаружено.";
  D.getElementById("goGraph").onclick=()=>{focusPick.value=key;render()};
  D.getElementById("goPair").onclick=()=>{
    if(right.value===key)right.value=left.value!==key?left.value:Object.keys(lexicon).find(k=>k!==key);
    left.value=key;compare();
  };
}
lemmas.forEach(b=>b.onclick=()=>{
  const keys=Object.keys(lexicon).filter(k=>lexicon[k].lemma===b.dataset.lemma);
  showWord(keys[0]);
  if(profile.getBoundingClientRect().bottom>window.innerHeight)profile.scrollIntoView({block:"start"});
});
D.getElementById("closeProfile").onclick=()=>{
  profile.hidden=true;
  const b=lemmas.find(x=>x.getAttribute("aria-pressed")==="true");
  if(b){b.setAttribute("aria-pressed","false");b.focus()}
};
compare();
