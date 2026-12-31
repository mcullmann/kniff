/* „Mein Zuhause“ zum Anfassen und die nachgemachte E-Mail aus dem Internetkurs. Alles nur in dieser Seite, nichts geht ins Netz. */
{const $=q=>document.querySelector(q),H=$('#hb'),G={
 robbi:['Robbi','#35b5c9','<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><path d="M5 8h14"/>'],
 steh:['Stehlampe','#ffb35c','<path d="M8 3h8l3 8H5zM12 11v10M8 21h8"/>'],
 kueche:['Küchenlampe','#ffb35c','<path d="M12 2v6M4 16a8 8 0 0116 0zM10 19h4"/>'],
 nacht:['Nachttisch','#ffb35c','<path d="M9 18h6M10 21h4M8 14a6 6 0 118 0c-1 1-1 2-1 4H9c0-2 0-3-1-4z"/>'],
 rollo:['Rollo','#a48bf0','<path d="M4 4h16v16H4zM4 8h16M4 12h16"/>'],
 musik:['Musik','#5fcf86','<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>']};
const z={robbi:0,steh:1,kueche:0,nacht:0,rollo:0,musik:0,hell:60,grad:21.5,wo:'In der Station',weg:[]};
let uhr;
$('.hk').innerHTML=Object.entries(G).map(([k,g])=>`<button data-h="${k}" style="--f:${g[1]}"><i><svg viewBox="0 0 24 24" aria-hidden="true">${g[2]}</svg></i><span><b>${g[0]}</b><span></span></span></button>`).join('');
const male=()=>{const T={robbi:z.wo,steh:z.steh?z.hell+' %':'Aus',kueche:z.kueche?'Ein':'Aus',nacht:z.nacht?'Ein':'Aus',rollo:z.rollo?'Unten':'Oben',musik:z.musik?'Spielt':'Aus'};
 for(const k in T){const b=$(`[data-h=${k}]`);b.setAttribute('aria-pressed',!!z[k]);b.style.setProperty('--v',k==='steh'?z.hell+'%':'0%');b.querySelector('span span').textContent=T[k]}
 H.querySelector('.steh').style.opacity=z.steh?.25+z.hell/134:0;H.querySelector('.kue').style.opacity=z.kueche?1:0;H.querySelector('.nac').style.opacity=z.nacht?1:0;
 H.querySelector('.rollo').style.transform=`translateY(${z.rollo?0:-88}px)`;H.classList.toggle('musik',!!z.musik);
 const w=(z.grad-16)/9;H.querySelector('.hzg').style.fill=`color-mix(in srgb,#ea6a3e ${Math.round(w*100)}%,#86a3cc)`;
 const g=z.grad.toFixed(1).replace('.',',')+'°';$('#hgrad').textContent=g;H.querySelector('.gr').textContent=g;$('#hhell').value=z.hell};
const fahr=x=>$('#robbi').style.transform=`translateX(${x}px)`;
const los=raeume=>{clearTimeout(uhr);const plan=[];for(const r of raeume){const [a,b]=r==='wohn'?[95,375]:[430,590],n=r==='wohn'?'Wohnzimmer':'Küche';plan.push([b,n],[a,n,r],[(a+b)/2,n])}
 document.querySelectorAll('#hb .krm').forEach(k=>raeume.includes(k.dataset.r)&&(k.style.opacity=1));z.robbi=1;z.weg=plan;weiter()};
const weiter=()=>{const s=z.weg.shift();if(!s)return heim('Fertig, in der Station');z.wo='Saugt: '+s[1];fahr(s[0]);male();uhr=setTimeout(()=>{if(s[2])H.querySelector(`.krm[data-r=${s[2]}]`).style.opacity=0;weiter()},2250)};
const heim=t=>{clearTimeout(uhr);z.weg=[];z.robbi=0;z.wo=t;fahr(626);male()};
$('.hw').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const h=b.dataset.h,d=b.dataset;
 if(h==='robbi')z.robbi?heim('In der Station'):los(['wohn','kueche']);else if(h)z[h]=z[h]?0:1;
 if(d.r)los([d.r]);if(d.g)z.grad=Math.min(25,Math.max(16,z.grad+ +d.g));
 if(d.nacht){Object.assign(z,{steh:0,kueche:0,nacht:0,musik:0,rollo:1,grad:18});heim('In der Station')}
 if(d.tag)Object.assign(z,{steh:1,kueche:1,rollo:0,grad:21.5});
 male()});
$('#hhell').addEventListener('input',e=>{z.hell=+e.target.value;z.steh=z.hell>0?1:0;male()});
fahr(626);male();
/* E-Mail zum Üben */
const L=[['Von: Blockwelt Team &lt;hilfe@blockwelt.sicher-konto.beispiel&gt;',1,'Richtig. Die Seite heißt hier „sicher-konto“, nicht „blockwelt“. Schau immer auf das Stück vor der Endung.'],
['<b>Betreff: LETZTE WARNUNG!!! Dein Konto wird gelöscht</b>',1,'Richtig. Große Buchstaben, Ausrufezeichen, Drohung: Du sollst Angst bekommen.'],
['wir haben ein Problem mit deinem Konto bemerkt.',0,'Dieser Satz allein ist noch nicht verdächtig. So könnte auch eine echte Firma schreiben.'],
['Wenn du nicht in 10 Minuten antwortest, ist alles weg.',1,'Richtig. Wer dich hetzt, will nicht, dass du nachdenkst.'],
['Klick auf den Knopf und gib dein Passwort ein.',1,'Richtig. Nach deinem Passwort fragt keine echte Firma per E-Mail.']],da=new Set;
$('#mailz').innerHTML=L.map((l,i)=>`<button data-l="${i}">${l[0]}</button>`).join('');
$('#mailz').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const i=+b.dataset.l,l=L[i];b.className=l[1]?'falsch':'ok';l[1]&&da.add(i);
 $('#mailsatz').innerHTML=`<b>${da.size} von 4 gefunden.</b> ${l[2]}${da.size===4?' <b>Geschafft! Dir macht so schnell keiner etwas vor.</b>':''}`})}
