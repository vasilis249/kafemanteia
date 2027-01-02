/* The customer page around the scanner: language, navigation, balance, purchases (test mode), past readings. */
{
/* FILL THESE IN before going live. Until then the legal pages say that they are a draft. */
const OWNER={name:'',address:'',country:'',email:''};
const TERMS='2027-01-02'; // the date on the Terms of Use; a new date makes the app ask for consent again
const EMAIL=OWNER.email||'support@coffeefortunereading.example';
// Payments do not exist yet. Only with ?test in the address do the buttons hand out readings, kept apart from the real ones.
const TEST=new URLSearchParams(location.search).has('test');
const KEY=TEST?'cfr1-test':'cfr1',FREE=KEY+'-free',$=i=>document.getElementById(i);
const el=(tag,text,...inside)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;e.append(...inside);return e};
const press=(text,does)=>{const b=el('button',text);b.type='button';b.onclick=()=>does(b);return b};
let S;
const load=()=>{S={freeUsed:false,credits:0,life:false,terms:'',hist:[],bought:[],lang:''};
 try{Object.assign(S,JSON.parse(localStorage.getItem(KEY)||'{}'));if(localStorage.getItem(FREE))S.freeUsed=true}catch{}
 if(!TEST)Object.assign(S,{credits:0,life:false,bought:[]}); // left over from test purchases. Remove this line when payments are real
 S.hist=S.hist.filter(h=>Array.isArray(h.r?.text))};
/** One free reading per device: its mark is kept apart, so that deleting the rest does not bring the free reading back. */
const save=()=>{try{if(S.freeUsed)localStorage.setItem(FREE,'1');localStorage.setItem(KEY,JSON.stringify(S));return true}catch{return false}};
load();save();

/* language: the English in index.html is the key, el.js holds the Greek. t() is for words that change while the page runs */
let lang=['el','en'].includes(S.lang)?S.lang:/^el/i.test(navigator.language)?'el':'en';
const t=(x,v={})=>(lang==='el'&&window.EL?.[x]||x).replace(/\{(\w+)\}/g,(_,k)=>v[k]);
const can=()=>S.life||!S.freeUsed||S.credits>0;
addEventListener('storage',e=>{if([KEY,FREE,null].includes(e.key)){load();balance();past()}}); // the app is open twice

$('hist').innerHTML=[
['Yemen and Arabia','Coffee drinking is recorded among Sufis in Yemen in the 1400s. In Arabic, reading the cup is <i>qira’at al-finjan</i>. Nizar Qabbani’s poem “The Fortune Teller” (Qari’at al-Finjan), sung by Abdel Halim Hafez in 1976, made the cup reader famous across the Arab world.'],
['Ottoman Turkey','Coffeehouses opened in Istanbul in the 1550s. The custom of reading the grounds, <i>kahve falı</i>, grew up around Turkish coffee. A popular story places the first readings among the women of the palace harem, but that is legend, not record.'],
['Greece and Cyprus','Known as <i>kafemanteia</i>. The reader is often an older relative or a friend with a reputation for it, and the coffee is made in a briki.'],
['Armenia and the Balkans','Armenian families read the cup after <i>soorj</i>. In Bosnia, Serbia and their neighbours, looking into the cup is still part of a long coffee visit.'],
['Western Europe','By the mid-1700s, German writers were describing and condemning the practice. German still uses <i>Kaffeesatzlesen</i>, “reading coffee grounds”, for guesswork. In Britain the same idea took root with tea leaves, a favourite Victorian parlour pastime.'],
['Today','In 2013 UNESCO added Turkish coffee culture and tradition to its list of intangible cultural heritage. The listing itself mentions telling fortunes from the grounds left in the cup.']
].map(([a,b])=>`<article><h3>${a}</h3><p>${b}</p></article>`).join('');
$('bad').innerHTML=[['Too dark','Move to a window.','filter:brightness(.22)'],['Out of focus','Tap the grounds, then hold still.','filter:blur(7px)'],['Too far away','Fill the frame with the cup.','transform:scale(.36)" class="far'],['Rim cut off','Show the whole cup.','transform:scale(3.4) translate(-9%,8%)']]
.map(([a,b,c])=>`<figure><div class="shot"><img src="example-cup.jpg" alt="${a}" style="${c}"></div><figcaption><b>${a}.</b> ${b}</figcaption></figure>`).join('');
$('faq').innerHTML=[
['A photo was turned away. Did I lose a reading?','No. A reading is used only when the app names at least one shape. Retake the photo using the photo guide and try again.'],
['Can I get a refund?','Not for a change of mind. When you buy, you ask for access right away and expressly give up the 14-day right to cancel. If something you paid for does not work, write to us. Your legal rights stay in full.'],
['What does lifetime include?','Every reading for as long as we run the app, for a single payment of 99.99 USD instead of 5 USD each.'],
['Is the reading real?','It is an old custom enjoyed for entertainment. It has no scientific basis, and nothing in it is guaranteed to come true.'],
['Who can see my photo?','Nobody but you. The photo stays on your device. A small picture is kept there with your past readings, and you can delete it.'],
['What coffee works?','Any unfiltered, very finely ground coffee served with its sediment.']
].map(([q,a])=>`<details><summary>${q}</summary><p>${a}</p></details>`).join('');
$('mail').textContent=EMAIL;$('mail').href='mailto:'+EMAIL;$('nomail').hidden=!!OWNER.email;

const copy=async(text,b)=>{const o=b.textContent;let m=t('Copied');try{await navigator.clipboard.writeText(text)}catch{m=t('Copy was blocked')}b.textContent=m;setTimeout(()=>b.textContent=o,1800)};
$('cpm').onclick=e=>copy(EMAIL,e.target);
$('cps').onclick=e=>{if(!$('smsg').value.trim()){$('cpst').textContent=t('Describe what happened first.');$('smsg').focus();return}
 copy(`To: ${EMAIL}\nSubject: ${$('stopic').selectedOptions[0].text}\n\n${$('smsg').value.trim()}`,e.target);$('cpst').textContent=t('Paste it into a new email. Nothing is sent from this page.')};

/* navigation */
const views=[...document.querySelectorAll('[data-v]')];
const route=first=>{const h=location.hash.slice(1),v=views.some(s=>s.dataset.v===h)?h:'overview';
 views.forEach(s=>s.hidden=s.dataset.v!==v);document.querySelectorAll('nav a').forEach(a=>a.hash==='#'+v?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));if(first!==true)scrollTo(0,0)};
addEventListener('hashchange',route);

/* balance and purchases (test mode: swap the submit handler for StoreKit / Play Billing) */
const balance=()=>{const b=S.life?t('Lifetime readings are active.'):!S.freeUsed?t('Your first reading is free.'):S.credits>1?t('You have {n} paid readings left.',{n:S.credits}):S.credits?t('You have 1 paid reading left.'):t('You have used the free reading of this device. Each new reading is 5 USD.')+(TEST?'':' '+t('Purchases are not open yet.'));
 $('bal').textContent=$('bal2').textContent=b;$('read').textContent=can()?t('Read my cup'):t('Get a reading for $5');$('lifeb').disabled=S.life;$('lifeb').textContent=S.life?t('Lifetime active'):t('Get lifetime readings');document.querySelector('[data-buy=one]').disabled=S.life;
 $('bought').hidden=!S.bought.length;$('boughtlist').replaceChildren(...S.bought.map(b=>{const d=el('div',null,el('span',`${new Date(b.at).toLocaleDateString(lang)}: ${item(b.kind)}, ${b.price} `),press(t('Save the confirmation'),()=>keep(b)));d.className='row';return d}))};
const item=kind=>kind==='life'?t('Lifetime readings'):t('One reading');
/** The confirmation that the buyer keeps: what was bought, and the exact words that were agreed to. */
const proof=b=>[t('Confirmation of purchase'),t('Test mode: no payment is taken and no card is needed.'),'',`${t('Date')}: ${b.at}`,`${t('Bought')}: ${item(b.kind)}`,`${t('Price')}: ${b.price} USD`,`${t('Seller')}: ${[OWNER.name||t('[not filled in yet]'),OWNER.address,OWNER.country,EMAIL].filter(Boolean).join(', ')}`,'',`${t('You agreed to this:')}`,b.agreed,`${t('Terms of Use')}: ${b.terms}, ${location.href.split('#')[0]}#terms`].join('\n');
const keep=b=>{const a=el('a'),u=URL.createObjectURL(new Blob([proof(b)],{type:'text/plain;charset=utf-8'}));a.href=u;a.download=`confirmation-${b.at.slice(0,10)}.txt`;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
let kind,latest;
const step=id=>{for(const s of['dask','dcheck','dshut','ddone'])$(s).hidden=s!==id};
const ask=k=>{kind=k;const l=k==='life';$('dh').textContent=item(k);$('dp').textContent=l?'$99.99':'$5.00';$('dd').textContent=l?t('USD, paid once. Includes every reading for as long as we run the app.'):t('USD, for one cup reading.');$('dok').checked=$('dnow').checked=false;$('dgo').disabled=true;step('dask');$('dlg').showModal()};
document.querySelectorAll('[data-buy]').forEach(b=>b.onclick=()=>ask(b.dataset.buy));
$('dok').onchange=$('dnow').onchange=()=>$('dgo').disabled=!($('dok').checked&&$('dnow').checked);
document.querySelectorAll('[data-cancel],[data-close],[data-leave]').forEach(b=>b.onclick=()=>$('dlg').close());
$('dlg').onclose=()=>{if($('dask').hidden&&$('dcheck').hidden)return;const m=t('Cancelled. Nothing was bought.');$('bal2').textContent=m;$('aim-problem').textContent=m};
$('dsave').onclick=()=>keep(latest);
/* first the two boxes, then a last look. Nothing is bought before the second button */
$('df').onsubmit=e=>{e.preventDefault();if($('dask').hidden||!$('dok').checked||!$('dnow').checked)return;
 step('dcheck');$('dch').focus();$('dyes').disabled=true;setTimeout(()=>$('dyes').disabled=false,600)}; // a double tap must not confirm
$('dback').onclick=()=>step('dask');
$('dyes').onclick=()=>{if($('dcheck').hidden)return;if(!TEST)return step('dshut');
 latest={at:new Date().toISOString(),kind,price:$('dp').textContent,agreed:[...document.querySelectorAll('#dask .tick span')].map(x=>'- '+x.textContent).join('\n'),terms:TERMS};
 load();if(kind==='life')S.life=true;else S.credits++;S.terms=TERMS;S.bought.unshift(latest);save();consent();balance();$('aim-problem').textContent='';step('ddone')};
$('reset').onclick=()=>{S.freeUsed=false;S.credits=0;S.life=false;S.bought=[];try{localStorage.removeItem(FREE)}catch{}save();balance()};

/* the scanner: what it asks before reading, and what happens with a reading */
const consent=()=>{$('okrow').hidden=S.terms===TERMS};
Reader.may=()=>{load();if(S.terms!==TERMS&&!$('ok').checked)return t('Tick the box to accept the Terms of Use first.');S.terms=TERMS;if(!save())return t('This browser does not let the app remember anything, so it cannot give a free reading. Turn off private browsing and try again.');consent();if(can())return null;ask('one');return ''};
const counted=new Set();
Reader.told=({id,small,text,saw})=>{
 if(!counted.has(id)){$('used').textContent=saw.length?'':t('No reading was used.');if(!saw.length)return;
  counted.add(id);if(!S.life){if(!S.freeUsed)S.freeUsed=true;else S.credits=Math.max(0,S.credits-1)}S.hist=[{d:id,t:small,r:{text,saw}},...S.hist].slice(0,30)}
 const h=S.hist.find(h=>h.d===id);if(h&&saw.length)h.r={text,saw};save();past();balance()};
const past=()=>{$('past').hidden=!S.hist.length;$('list').replaceChildren(...S.hist.map(h=>{const b=el('div');b.className='res told';b.style.padding='8px 0 20px';
 if(/^data:image\/jpeg/.test(h.t)){const m=el('img');m.src=h.t;m.alt=t('Cup photo');m.style.cssText='width:120px;border-radius:10px';b.append(m)}
 b.append(el('div',null,...h.r.text.map(x=>el('p',x))),el('small',h.r.saw.map(s=>`${s.name}: ${s.place}`).join(' · ')),el('small',t('For entertainment only. No scientific basis.')));
 const row=el('div',null,press(t('Copy reading'),b=>copy([...h.r.text,t('For entertainment only. No scientific basis.')].join('\n\n'),b)),press(t('Delete this reading'),()=>{S.hist=S.hist.filter(x=>x!==h);save();past()}));row.className='row';b.append(row);
 return el('details',null,el('summary',`${new Date(h.d).toLocaleDateString(lang,{day:'numeric',month:'long',year:'numeric'})}: ${h.r.saw.map(s=>s.name).join(', ')}`),b)}))};
$('wipe').onclick=()=>{if(!confirm(t('This deletes your past readings, your balance and your purchase records from this device. It does not bring back the free reading. It cannot be undone.')))return;try{localStorage.removeItem(KEY)}catch{}location.hash='';location.reload()};

/* the fixed words: every text and label in the page, remembered in English before anything is translated */
document.querySelectorAll('option').forEach(o=>o.value=o.textContent);
const fixed=[],walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
for(let n;n=walk.nextNode();){const x=n.data.trim();if(x&&!n.parentElement.closest('script,[translate=no]'))fixed.push([v=>n.data=v,n.data,x])}
for(const a of['alt','aria-label'])document.querySelectorAll(`[${a}]`).forEach(e=>fixed.push([v=>e.setAttribute(a,v),e.getAttribute(a),e.getAttribute(a)]));
const words=()=>{document.documentElement.lang=lang;document.title=t('Coffee Fortune Reading');for(const[set,whole,x]of fixed)set(whole.replace(x,()=>t(x)));
 document.querySelectorAll('.sw').forEach(b=>{b.textContent=lang==='el'?'English':'Ελληνικά';b.lang=lang==='el'?'en':'el'});
 document.querySelectorAll('[data-own]').forEach(d=>d.textContent=OWNER[d.dataset.own]||t('[not filled in yet]'));document.querySelectorAll('[data-when]').forEach(d=>d.hidden=(d.dataset.when==='test')!==TEST);document.querySelectorAll('.draft').forEach(d=>d.hidden=Object.values(OWNER).every(Boolean));
 $('cpst').textContent='';balance();past();consent();Reader.speak(lang)};
const speak=l=>{lang=S.lang=l;save();words();if($('lg').open)$('lg').close()};
document.querySelectorAll('.sw').forEach(b=>b.onclick=()=>speak(lang==='el'?'en':'el'));
document.querySelectorAll('[data-lang]').forEach(b=>b.onclick=()=>speak(b.dataset.lang));
$('lg').onclose=()=>{if(!S.lang)speak(lang)}; // closed with Esc: keep the language of the phone

words();route(true);if(!S.lang)$('lg').showModal();
}
