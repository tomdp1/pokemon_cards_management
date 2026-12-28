const $ = selector => document.querySelector(selector);
const esc = x => String(x ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
const money = cents => (cents/100).toLocaleString('en-IE',{style:'currency',currency:'EUR'});
const sum = (rows,key) => rows.reduce((n,r)=>n+r[key],0);
const opts = values => values.map(v=>`<option>${esc(v)}</option>`).join('');
const today = () => new Date().toLocaleDateString('sv-SE');
const modal = $('dialog'), form = $('form'), search = $('#search'), filter = $('#filter'), sort = $('#sort');
let tab=0, lots=[], sales=[], sets=[], byId={}, bySet={}, products=[], pending=[];
const era=$('#era'), series=$('#series');
const unknown={id:'unassigned',name:'Unassigned',era:'Unassigned',date:''};
function seriesNote(product){
  if(!product.setid)return 'No series assigned';
  if(product.setid==='sm75'&&product.lang==='JP')return 'Check language · Dragon Majesty is an international set.';
  if(product.setid==='sv1'&&product.name.includes('Léviator ex'))return 'Likely match · featured Gyarados ex 045';
  return '';
}
function optionsFor(select, title, items){
  const prior=select.value;
  select.innerHTML=`<option value="">${title}</option>`+
    items.map(([id,label])=>`<option value="${esc(id)}">${esc(label)}</option>`).join('');
  if(items.some(([id])=>id===prior))select.value=prior;
}
// Localize each lot without changing the common Cardex ID used by filters.
const frenchEras={'Scarlet & Violet':'Écarlate et Violet','Sword & Shield':'Épée et Bouclier','Mega Evolution':'Méga-Évolution','Sun & Moon':'Soleil et Lune','Black & White':'Noir et Blanc','Diamond & Pearl':'Diamant et Perle'};
const japaneseEras={'Sun & Moon':'サン＆ムーン','Sword & Shield':'ソード＆シールド','Mega Evolution':'MEGA'};
function eraCode(id,fr){
  if(!id||id==='unassigned')return '';
  if(id.startsWith('jp/'))return id.slice(3).replace(/(\d)([AB])$/,(_,n,a)=>n+a.toLowerCase());
  if(['swshp','svp','mep','smp','xyp','bwp','dpp'].includes(id))return 'Promo';
  const special={cel25:'swsh7.5',pgo:'swsh10.5',rsv10pt5:'sv10.5',zsv10pt5:'sv10.5',
    me55:'me5.5',swsh35:'swsh3.5',sm35:'sm3.5',sm75:'sm7.5',sm115:'sm11.5'};
  const m=(special[id]||id).match(/^(me|swsh|sv|sm|xy|bw|ex|dp|hgss|pl)(\d+)(?:pt|\.)?(5)?$/);
  if(!m)return '';
  const prefix=fr?({sv:'EV',swsh:'EB',sm:'SL',bw:'NB'}[m[1]]||m[1].toUpperCase()):m[1].toUpperCase();
  return prefix+m[2]+(m[3]?'.5':'');
}
function localized(lot){
  const s=bySet[lot.setid]||unknown;
  const fr=lot.lang?.toUpperCase()==='FR';
  const jp=s.id.startsWith('jp/');
  return {name:fr&&s.fr||s.name,logo:fr&&s.frLogo||s.logo,code:eraCode(s.id,fr),
    era:(fr?frenchEras[s.era]:jp?japaneseEras[s.era]:null)||s.era};
}
function filterLabel(s,languages){
  if(s===unknown)return s.name;
  const variants=[...languages].map(lang=>{
    const row=localized({setid:s.id,lang});
    return [row.code,row.name].filter(Boolean).join(' · ');
  });
  return [...new Set(variants)].join(' / ');
}
function supplierCell(lot){
  const valid=value=>value&&value!=='/'?value:'';
  const supplier=valid(lot.supplier), platform=valid(lot.source);
  const sub=supplier&&platform&&supplier!==platform?`<small>${esc(platform)}</small>`:'';
  return `<td class="supplier">${esc(supplier||platform||'—')}${sub}</td>`;
}

function seriesFilters(pool,languages){
  const keys=new Set(pool.map(s=>s.id));
  const choices=[...sets,unknown].filter(s=>keys.has(s.id));
  const eras=[...new Set(choices.map(s=>s.era))];
  optionsFor(era,'All eras',eras.map(name=>[name,name]));
  optionsFor(series,'All series',choices.filter(s=>!era.value||s.era===era.value)
    .map(s=>[s.id,filterLabel(s,languages.get(s.id))]));
  return eras;
}
function releaseLabel(s){
  return s.date?'Set released '+new Date(s.date+'T00:00:00Z').toLocaleDateString('en-GB',
    {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}):'Release unknown';
}
function seriesLogo(set){
  const name=esc(set.name);
  return set.logo
    ? `<img loading="lazy" src="${esc(set.logo)}" alt="${name}" title="${name}" onerror="this.replaceWith(this.alt)">`
    : name;
}

function catalogue(rows,isSet,getSet,eras){
  const groups=new Map();
  for(const row of rows){
    const set=getSet(row);
    if(!groups.has(set.era))groups.set(set.era,new Map());
    const series=groups.get(set.era);
    if(!series.has(set.id))series.set(set.id,{set,items:[]});
    series.get(set.id).items.push(row);
  }
  const oldest=sort.selectedIndex===1;
  const order=oldest?eras.filter(e=>e!==unknown.era).reverse().concat(unknown.era):eras;
  const byName=(a,b)=>a.name.localeCompare(b.name,'fr',{numeric:true})||
    (a.lang||'').localeCompare(b.lang||'');
  function renderSeries({set,items}){
    if(isSet){
      return `<article><div class="art">${seriesLogo(set)}</div>
        <b>${esc(eraCode(set.id,false)||set.id)}</b>
        <small>${esc(releaseLabel(set))}</small>
        <button data-new="${sets.indexOf(set)}">+ Purchase</button></article>`;
    }
    items.sort(byName);
    const variants=new Map(items.map(lot=>[lot.lang,localized(lot)]));
    const labels=[...new Map([...variants.values()].map(s=>[s.name,s])).values()];
    return `<section class="seriesGroup" data-series="${esc(set.id)}">
      <h3>${labels.map(s=>`<span>${seriesLogo(s)}</span><strong>${esc(s.code)}</strong>`).join('')}
        <small>${esc(releaseLabel(set))}</small></h3>
      <div class="cards">${items.map(r=>{
        const note=seriesNote(r);
        return `<article>${productArt(r)}<b>${esc(r.name)}</b>
          <small>${esc([r.kind,r.lang].filter(Boolean).join(' · '))}</small>
          ${note?`<small class="hint">${esc(note)}</small>`:''}
          <button data-new="${products.indexOf(r)}">+ Purchase</button></article>`;
      }).join('')}</div></section>`;
  }
  return order.filter(e=>groups.has(e)).map(e=>{
    const series=[...groups.get(e).values()];
    series.sort(({set:a},{set:b})=>{
      const date=a.date.localeCompare(b.date);
      return (sort.selectedIndex===2?0:oldest?date:-date)||byName(a,b);
    });
    const count=series.reduce((total,g)=>total+g.items.length,0);
    const content=series.map(renderSeries).join('');
    return `<section class="collection"><h2>${esc(e)} <small>${count}</small></h2>
      ${isSet?`<div class="cards">${content}</div>`:content}</section>`;
  }).join('');
}
const types=['Display','Display Bundle','ETB','Bundle','Tripack','Duopack','Pokebox','Collection Box','Booster','Blister','Case','Ultra Premium Collection','Other'];
$('#reset').insertAdjacentHTML('beforebegin','<label>Product type<select id="productType"></select></label>');
const productType=$('#productType');
const kindOf=l=>l.kind||'Unspecified';
const typeCell=l=>`<td><span class="typeTag">${esc(kindOf(l))}</span></td><td class="language">${esc(l.lang||'—')}</td>`;
function detail(l){
  const s=localized(l);
  return [l.kind,l.lang,s.era,s.code,s.name].filter(Boolean).join(' · ');
}
const color = n => n<0?'bad':'good';
const art = s => `<div class="art">${s?.logo?`<img loading="lazy" src="${esc(s.logo)}" alt="" onerror="this.replaceWith('TCG')">`:'TCG'}</div>`;
function seriesCell(lot){
  const set=localized(lot);
  return `<td class="seriesCell"><div>${seriesLogo(set)}</div></td><td class="position">${esc(set.code||'—')}</td>`;
}
const isBundle=ref=>String(ref||'').startsWith('Bundle-');
const item = l => `<div class="item">${productArt(l)}<div><b>${esc(l.name)}</b><small>${esc(localized(l).era)}</small>${seriesNote(l)?`<small class="hint">${esc(seriesNote(l))}</small>`:''}</div></div>`;
const viewer=$('#viewer');
let selectedPhoto;
function productArt(product){
  const {photo,photoKey,name,setid}=product;
  return `<button type="button" class="photo" data-photo="${esc(photoKey)}"
    aria-label="View or change photo of ${esc(name)}">
    ${photo?`<img loading="lazy" decoding="async" src="${esc(photo.src)}" alt="${esc(name)}">`:art(bySet[setid])}
    ${!photo?'<span>Add photo</span>':''}
  </button>`;
}
function viewPhoto(key){
  selectedPhoto=products.find(p=>p.photoKey===key)||lots.find(p=>p.photoKey===key);
  if(!selectedPhoto)return;
  const {name,photo,lang,setid}=selectedPhoto;
  $('#photoTitle').textContent=name;
  $('#photoFrame').innerHTML=photo?`<img src="${esc(photo.src)}" alt="${esc(name)}">`:art(bySet[setid]);
  $('#photoInfo').textContent=!photo?'No confirmed product photo. Add your own to replace the set placeholder.':
    photo.custom?'Your photo · saved locally':
    [photo.title,lang==='FR'?'English packaging shown for this French product.':'',photo.note,'TCGplayer #'+photo.id].filter(Boolean).join(' · ');
  $('#photoStatus').textContent='';
  $('#restorePhoto').hidden=!photo?.custom;
  $('#choosePhoto').textContent=photo?.custom?'Replace my photo':'Add my photo';
  if(!viewer.open)viewer.showModal();
}
$('#dismissPhoto').onclick=()=>viewer.close();
$('#choosePhoto').onclick=()=>$('#photoFile').click();
$('#photoFile').onchange=e=>{
  const image=e.target.files[0];
  e.target.value='';
  if(image){
    const body=new FormData();
    body.append('image',image);
    savePhoto('POST',body);
  }
};
$('#restorePhoto').onclick=()=>{
  if(confirm('Remove your local photo and restore the default image?'))savePhoto('DELETE');
};
async function savePhoto(method,body){
  const key=selectedPhoto.photoKey;
  const controls=viewer.querySelectorAll('button');
  controls.forEach(b=>b.disabled=true);
  $('#photoStatus').textContent='Saving…';
  try{
    const res=await fetch('/photos/'+key,{method,body});
    if(!res.ok)throw Error(res.status===400?await res.text():'Could not save this image. Choose a file under 25 MB.');
    await load();
    render();
    if(viewer.open&&selectedPhoto.photoKey===key)viewPhoto(key);
  }catch(e){$('#photoStatus').textContent=e.message}
  finally{controls.forEach(b=>b.disabled=false)}
}
document.addEventListener('error',e=>{
  if(!(e.target instanceof HTMLImageElement))return;
  const button=e.target.closest('.photo');
  if(button){
    const p=products.find(p=>p.photoKey===button.dataset.photo)||lots.find(l=>l.photoKey===button.dataset.photo);
    if(!e.target.closest('.art'))button.innerHTML=art(bySet[p?.setid]);
  }else if(e.target.closest('#photoFrame')){
    e.target.replaceWith('Image unavailable');
  }
},true);

async function load(){
  const data=await (await fetch('/api')).json();
  pending=data.pending; lots=data.lots; sales=data.sales;
  sets=data.sets.sort((a,b)=>String(b.date).localeCompare(String(a.date)));
  byId=Object.fromEntries(lots.map(l=>[l.id,l]));
  bySet=Object.fromEntries(sets.map(s=>[s.id,s]));
  products=[...new Map([...lots.filter(l=>!l.held),...(data.products||[])].map(l=>[JSON.stringify([l.name,l.kind,l.lang,l.setid]),l])).values()];
}
const pages=['purchases','sales','catalogue','stock'];
const productKey=l=>JSON.stringify([l.name,l.kind,l.lang,l.setid].map(v=>
  (v||'').trim().normalize('NFC').toLowerCase()));
function stockByProduct(purchases){
  const grouped=new Map();
  for(const lot of purchases){
    if(lot.held||!lot.left)continue;
    const key=productKey(lot);
    if(!grouped.has(key))grouped.set(key,{...lot,left:0,remaining:0,lotCount:0});
    const product=grouped.get(key);
    product.left+=lot.left;
    product.remaining+=lot.remaining;
    product.lotCount++;
  }
  return [...grouped.values()];
}
function navigate(page){
  if(location.hash!=='#'+page)history.pushState(null,'','#'+page);
  route();
}
function route(){
  const [page,id]=location.hash.slice(1).split('/');
  const index=pages.indexOf(page);
  show(index<0?3:index,index===0?byId[id]:null);
  window.scrollTo(0,0);
}
let selectedProduct=null;
function show(index,product=null){
  tab=index;
  selectedProduct=product;
  document.querySelectorAll('nav button').forEach(b=>{
    b.classList.toggle('active',b.dataset.page===pages[tab]);
    if(b.dataset.page===pages[tab])b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  });
  const title=['Purchases','Sales & profit','Catalogue','Stock'][tab];
  $('h1').textContent=title;
  document.title=title+' · Sealed';
  $('#subtitle').textContent=[
    'Every purchase, including sold-out lots. Available shows the units left out of the quantity bought.',
    'Profit after purchase costs and recorded fees. Imported sales have no separate fee column.',
    'Browse by era and series, or start a purchase from a Cardex set.',
    'Average unit cost is the remaining purchase cost divided by units in stock. Select a lot count to see the purchases.'
  ][tab];
  $('#add').textContent=tab===1?'+ Record sale':'+ Add purchase';
  search.value=era.value=series.value=productType.value='';
  search.placeholder=tab===3?'Search products, series, languages…':'Search products, sets, sources…';
  filter.innerHTML=opts([['All purchases','In stock','Sold out','Needs review'],['All months',...new Set(sales.map(s=>s.day.slice(0,7)))],['Your products','Cardex sets','International','Japanese'],['All stock','Multiple lots']][tab]);
  if(tab===2&&!products.length)filter.selectedIndex=1;
  sort.innerHTML=opts([
    ['Newest first','Oldest first','Highest cost'],
    ['Newest first','Oldest first','Highest profit'],
    ['Latest release','Earliest release','Name A–Z'],
    ['Name A–Z','Most units','Highest stock cost','Highest average cost']
  ][tab]);
  $('#selection').hidden=!product;
  if(product)$('#selection span').textContent=[product.name,product.lang].filter(Boolean).join(' · ');
  render();
}
function render(){
  const f=filter.selectedIndex, q=search.value.trim().toLowerCase();
  const match=(...parts)=>parts.join(' ').toLowerCase().includes(q);
  const isSet=tab===2&&f;
  const getLot=r=>tab===1?byId[r.lot]:r;
  const getSet=r=>isSet?r:bySet[getLot(r).setid]||unknown;
  const pool=tab===3?stockByProduct(lots):
    tab===0?(selectedProduct?lots.filter(l=>productKey(l)===productKey(selectedProduct)):lots):
    tab===1?sales:isSet?sets.filter(s=>f===1||s.id.startsWith('jp/')===(f===3)):products;
  const languages=new Map();
  for(const row of pool){
    const key=getSet(row).id;
    if(!languages.has(key))languages.set(key,new Set());
    languages.get(key).add(getLot(row).lang||'EN');
  }
  const eras=seriesFilters(pool.map(getSet),languages);
  const matchesSet=s=>(!era.value||s.era===era.value)&&(!series.value||s.id===series.value);
  productType.parentElement.hidden=!!isSet;
  const kinds=[...new Set(pool.map(r=>kindOf(getLot(r))))];
  optionsFor(productType,'All product types',isSet?[]:kinds.sort().map(k=>[k,k]));
  const matchesType=l=>!productType.value||kindOf(l)===productType.value;
  const held=lots.filter(l=>l.held&&matchesType(l)&&matchesSet(bySet[l.setid]||unknown));
  const unresolved=!productType.value&&matchesSet(unknown)?pending:[];
  const flagged=sales.filter(s=>s.warning&&matchesType(byId[s.lot])&&matchesSet(bySet[byId[s.lot].setid]||unknown));
  const priority=pending.length+sales.filter(s=>s.warning).length;
  $('[data-page=sales]').textContent='Sales & profit'+(priority?'  ⚠ '+priority:'');
  const priorityRows=[
    ...unresolved.map(p=>`<div class="issue"><div><b>⚠ Sale #${esc(p.ref)} · ${money(p.gross)}</b> · ${esc(p.day)}
      <small>${p.original==='0'?'Purchase key is 0. Product and purchase cost unknown.':'Purchase #'+esc(p.original)+' has more sales than units.'} Excluded from profit.</small></div>
      <div><button data-link="${esc(p.ref)}">Match sale</button> <button data-exclude="${esc(p.ref)}">Exclude</button></div></div>`),
    ...flagged.map(s=>`<div class="issue"><div><b>⚠ Sale #${esc(isBundle(s.ref)?s.id:s.ref||s.id)} · ${money(s.gross)}</b> · ${esc(byId[s.lot].name)} · Purchase #${esc(byId[s.lot].ref||s.lot)}
      <small>${esc(s.warning)}</small></div><div><button data-fix="${s.id}">Edit</button> ${s.note?`<button data-confirm="${esc(s.ref)}">Verified</button>`:''}</div></div>`),
    ...held.map(l=>`<div class="issue"><div><b>⚠ Purchase #${esc(l.ref)}</b> · ${esc(l.name)}<small>Marked sold without a matching sale. On hold.</small></div><button data-hold="${l.id}">Review</button></div>`)
  ];
  $('#review').innerHTML=tab>=2||selectedProduct||!priorityRows.length?'':`
    <details class="notice" ${tab===1&&!era.value&&!series.value?'open':''}><summary>⚠ Priority review · ${unresolved.length} unmatched sales · ${flagged.length} flagged sales · ${held.length} purchases on hold</summary>
    <p>All dates · Matched sales count toward profit. Verify the source details or correct the entry locally.</p>
    <div class="issues">${priorityRows.join('')}</div></details>`;
  const matching=pool.filter(r=>{
    const l=getLot(r), s=getSet(r);
    const attributes=tab===3?[]:[l.ref,l.source,l.supplier,r.source,r.ref,l.id];
    return matchesType(l)&&matchesSet(s)&&match(l.name,detail(l),l.setid,s.name,s.era,s.code,...attributes);
  });
  const rows=tab===0?matching.filter(l=>!f||(f===1?l.left&&!l.held:f===3?l.held:!l.left)):
    tab===3?matching.filter(p=>!f||p.lotCount>1):
    tab===1?matching.filter(s=>!f||s.day.startsWith(filter.value)):matching;
  if(tab===3){
    const nameOrder=(a,b)=>a.name.localeCompare(b.name,'fr',{numeric:true})||(a.lang||'').localeCompare(b.lang||'');
    const compare=[nameOrder,(a,b)=>b.left-a.left,(a,b)=>b.remaining-a.remaining,
      (a,b)=>b.remaining/b.left-a.remaining/a.left][sort.selectedIndex];
    rows.sort((a,b)=>compare(a,b)||nameOrder(a,b));
  }else if(tab!==2){
    if(sort.selectedIndex===1)rows.reverse();
    if(sort.selectedIndex===2)rows.sort((a,b)=>tab?b.profit-a.profit:b.cost-a.cost);
  }
  const stats=tab===3?[['Stock at cost',money(sum(rows,'remaining'))],['Units in stock',sum(rows,'left')],['Distinct products',rows.length],['Products in multiple lots',rows.filter(r=>r.lotCount>1).length]]:
    tab===0?[['Total paid',money(sum(rows,'cost'))],['Purchase lots',rows.length],['Units purchased',sum(rows,'qty')],['Units available',sum(rows.filter(l=>!l.held),'left')]]:
    tab===1?[['Realized profit',money(sum(rows,'profit'))],['Revenue',money(sum(rows,'gross'))],['Cost of goods sold',money(sum(rows,'cost'))],['Fees & shipping',money(sum(rows,'fees'))]]:[];
  $('#stats').innerHTML=stats.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('');
  const months={};
  if(tab===1)for(const s of rows){const m=s.day.slice(0,7);months[m]=(months[m]||0)+s.profit}
  const max=Math.max(1,...Object.values(months).map(Math.abs));
  $('#chart').innerHTML=Object.keys(months).length?`<section><b>Monthly profit</b>${Object.keys(months).sort().reverse().map(m=>`<div class="bar ${color(months[m])}">${esc(m)}<i style="width:${100*Math.abs(months[m])/max}%"></i><b>${money(months[m])}</b></div>`).join('')}</section>`:'';
  const headers=['Product','Series','Era code','Product type','Language',...(
    tab===3?['Lots','In stock','Avg. unit cost','Stock cost','']:
    tab===1?['Date sold','Platform','Units','Revenue','Cost','Fees','Profit','']:
    ['Purchase date','Supplier','Available','Unit cost','Total paid',''])];
  const html=tab===2?catalogue(rows,isSet,getSet,eras):rows.map(r=>{
    if(tab===3)return `<tr><td>${item(r)}</td>${seriesCell(r)}${typeCell(r)}
      <td><a class="lotLink" href="#purchases/${r.id}" aria-label="View purchases for ${esc(r.name)}">${r.lotCount} ${r.lotCount===1?'lot':'lots'}</a></td>
      <td><span class="pill">${r.left}</span></td><td class="average">${money(r.remaining/r.left)}</td>
      <td>${money(r.remaining)}</td><td><button class="sell" data-stock="${r.id}">Sell</button></td></tr>`;
    const when=`<td>${esc(r.day)}</td>${supplierCell(r)}`;
    const edit=`<button class="edit" data-edit="${r.id}">Edit</button>`;
    if(tab===1)return `<tr><td>${r.warning?`<span class="warn">⚠ ${esc(r.warning)}</span>`:''}${item(byId[r.lot])}${r.ref&&!isBundle(r.ref)?`<small>Sale #${esc(r.ref)}</small>`:''}</td>${seriesCell(byId[r.lot])}${typeCell(byId[r.lot])}<td>${esc(r.day)}</td><td>${esc(r.source||'—')}</td><td>${r.qty}</td><td>${money(r.gross)}</td><td>${money(r.cost)}</td><td>${money(r.fees)}</td><td class="${color(r.profit)}"><b>${money(r.profit)}</b></td><td>${edit}</td></tr>`;
    return `<tr><td>${item(r)}</td>${seriesCell(r)}${typeCell(r)}${when}<td>${r.left?`<span class="pill">${r.left} / ${r.qty}</span>`:`0 / ${r.qty}<small>Sold out</small>`}</td><td>${money(r.cost/r.qty)}</td><td>${money(r.cost)}</td><td>${edit}${r.held?"On hold":r.left?`<button class="sell" data-sell="${r.id}">Sell</button>`:''}</td></tr>`;
  }).join('');
  $('#content').innerHTML=!rows.length?`<div class="empty"><h2>${q?'No matches':tab===1?'No sales here':'No products here'}</h2><p>${q?'Try another search.':tab===1?'Choose Sell on a purchase to log a sale.':'Add a purchase or change the filter.'}</p></div>`:tab===2?html:`<div class="scroll"><table><thead><tr>${headers.map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${html}</tbody></table></div>`;
  $('footer').textContent=rows.length+' '+(isSet?'Cardex sets':tab===2||tab===3?'products':tab===1?'sales':'purchase lots')+' · Saved locally';
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>navigate(b.dataset.page));
$('#allPurchases').onclick=()=>navigate('purchases');
for(const el of [filter,search,sort,series,productType])el.oninput=render;
era.oninput=()=>{series.value='';render()};
$('#reset').onclick=()=>navigate(pages[tab]);
$('#review').onclick=e=>{
  const d=e.target.dataset;
  if(d.fix)entry(true,sales.find(s=>s.id===+d.fix));
  if(d.confirm&&confirm('Confirm you checked this sheet entry? This clears its documentation warning locally.'))send('review/'+d.confirm,{});
  if(d.exclude&&confirm('Exclude this unmatched sale from the local review list? The original Google sheet stays unchanged.'))send('pending/'+d.exclude+'/exclude',{});
  if(d.hold)entry(false,byId[d.hold]);
  if(d.link){
    const p=pending.find(x=>x.ref===d.link);
    entry(true,{pending:p.ref,source:p.source,day:p.day,gross:p.gross});
  }
};
$('#close').onclick=()=>modal.close();
$('#add').onclick=()=>entry(tab===1,tab!==1&&bySet[series.value]?{setid:series.value}:{});
$('#content').onclick=e=>{
  const photo=e.target.closest('[data-photo]');
  if(photo)return viewPhoto(photo.dataset.photo);
  const d=e.target.dataset;
  if(d.edit)entry(tab===1,(tab?sales:lots).find(r=>r.id===+d.edit));
  if(d.stock)entry(true,{product:byId[d.stock]});
  if(d.sell)entry(true,{lot:+d.sell});
  if(d.new) {
    const p=filter.selectedIndex?{setid:sets[d.new].id,lang:sets[d.new].id.startsWith('jp/')?'JP':'EN'}:products[d.new];
    entry(false,{name:p.name,kind:p.kind,lang:p.lang,setid:p.setid});
  }
};
async function send(path,payload){
  $('#save').disabled=true;
  try{
    const res=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if(!res.ok)throw Error(await res.text());
    await load();modal.close();navigate(path==='lots'?'purchases':'sales');
  }catch(e){$('#error').textContent=e.message}
  finally{$('#save').disabled=false}
}
function setupPurchaseFields(els,record){
  const name=els.namedItem('name'), language=els.lang, picker=els.setid;
  const query=$('#setSearch'), hint=$('#suggestion');
  const matchingProduct=()=>products.find(p=>p.name===name.value&&p.lang===language.value);
  const regionMatches=s=>{
    if(!language.value||language.value==='KR')return true;
    if(language.value==='FR')return !!s.fr;
    return s.id.startsWith('jp/')===(language.value==='JP');
  };
  function refresh(preferred,auto=false){
    const lang=language.value;
    const terms=query.value.trim().toLowerCase();
    const choices=sets.filter(s=>regionMatches(s)||(s.id===record.setid&&lang===record.lang))
      .map(s=>{
        const local=localized({setid:s.id,lang});
        const label=[local.code,local.name,s.date].filter(Boolean).join(' · ');
        return {id:s.id,label,search:[label,s.name,s.id,s.code].join(' ').toLowerCase()};
      }).filter(s=>s.search.includes(terms));
    const selected=choices.find(c=>c.id===preferred)||(auto&&choices[0]);
    picker.innerHTML='<option value="">No set selected</option>'+choices.map(c=>
      `<option value="${esc(c.id)}">${esc(c.label)}</option>`).join('');
    picker.value=selected?.id||'';
    hint.textContent=choices.length?'':'No matching sets. Try another name or code.';
    if(selected&&auto&&!preferred)hint.textContent='Latest release suggested. Change it or select no set.';
    updateLogo();
  }
  function updateLogo(){
    $('#setLogo').innerHTML=picker.value?seriesLogo(localized({setid:picker.value,lang:language.value})):'';
  }
  language.value=record.lang??(record.setid?.startsWith('jp/')?'JP':'');
  els.kind.value=record.kind||productType.value||'';
  refresh(record.setid);
  language.onchange=()=>{
    query.value='';
    const selected=bySet[picker.value];
    const preferred=matchingProduct()?.setid||(selected&&regionMatches(selected)?selected.id:'');
    refresh(preferred,!!language.value);
  };
  picker.onchange=()=>{hint.textContent='';updateLogo()};
  query.oninput=()=>refresh(picker.value);
  if(!record.id)name.onchange=()=>{
    const p=matchingProduct()||(!language.value&&products.find(p=>p.name===name.value));
    if(!p)return;
    els.kind.value=p.kind||'';
    language.value=p.lang||'';
    query.value='';
    refresh(p.setid);
  };
}

function entry(sale,r={}){
  const price=(key)=>r[key]==null?'':(r[key]/100).toFixed(2);
  const field=(title,key,val='',type='text',extra='')=>`<label>${title}<input name="${key}" type="${type}" value="${esc(val)}" ${extra}></label>`;
  const amount=(title,key)=>field(title+' (€)',key,price(key),'number','required min="0" step="0.01"');
  const available=lots.filter(l=>r.product
    ? l.left&&!l.held&&productKey(l)===productKey(r.product)
    : (l.left&&(!l.held||r.pending||r.note))||l.id===r.lot);
  const chooseLot=r.product&&available.length>1;
  const stock=l=>l.left+(r.id&&r.lot===l.id?r.qty:0);
  $('h2').textContent=(r.id?'Edit ':sale?'Record ':'Add ')+(sale?'sale':'purchase');
  $('#error').textContent='';
  $('#undo').hidden=!(sale&&r.id);
  $('#undo').onclick=()=>{if(confirm('Remove this sale and restore its stock?'))send('sales/'+r.id+'/undo',{})};
  $('#save').disabled=sale&&!available.length;
  $('#fields').innerHTML=(sale?
    `<label class="full">Purchase lot<select required name="lot">${chooseLot?'<option value="">Select the purchase lot sold</option>':r.pending?'<option value="">Choose the correct purchase to release and sell</option>':''}${available.map(l=>`<option value="${l.id}" ${r.lot===l.id?'selected':''}>#${esc(l.ref||('Local '+l.id))} · ${esc(l.name)} · ${esc(l.lang)} · ${esc(l.day)} · ${esc(l.supplier||l.source||"—")} · ${money(l.cost/l.qty)} · ${stock(l)} available</option>`).join('')}</select></label>`:
    `<label class="full">Product name<input name="name" required value="${esc(r.name)}" placeholder="e.g. 151 Ultra-Premium Collection" list="names"></label>
    <datalist id="names">${opts([...new Set(products.map(p=>p.name))])}</datalist>
    <label>Language<select name="lang"><option value="">Choose language</option>${opts([...new Set(['FR','EN','JP','NL','DE','IT','ES','KR',...products.map(p=>p.lang),r.lang].filter(Boolean))])}</select></label>
    <label>Product type<select name="kind"><option value="">Unspecified</option>${opts([...new Set([...types,...products.map(p=>p.kind),r.kind].filter(Boolean))])}</select></label>
    <div class="full picker">
      <div class="pickerTitle"><label for="setid">Cardex set (optional)</label><span id="setLogo"></span></div>
      <input id="setSearch" type="search" placeholder="Search by name or code" aria-label="Search Cardex sets">
      <select name="setid" id="setid" aria-describedby="suggestion"></select>
      <small id="suggestion"></small>
    </div>`)+
    field(sale?'Date sold':'Purchase date','day',r.day||today(),'date','required')+field('Quantity','qty',r.qty||1,'number','required min="1"')+
    (sale?amount('Sale total','gross')+field('Total fees & shipping (€)','fees',price('fees')||0,'number','min="0" required step="0.01"'):amount('Total paid incl. fees','cost'))+
    (sale?field('Platform','source',r.source,'text','list="platforms"')+
      `<datalist id="platforms">${opts([...new Set(['Vinted','Cardmarket','eBay','Facebook Marketplace','In person',...sales.map(s=>s.source).filter(Boolean)])])}</datalist><label>Product type<output id="saleKind"></output></label>`
      :field('Supplier','supplier',r.supplier||'')+field('Purchase platform','source',r.source||''))+'<p class="full" id="preview"></p>';
  if(!sale&&r.id)$('#fields').insertAdjacentHTML('afterbegin',`<small class="full">Purchase #${esc(r.ref||('Local '+r.id))}</small>`);
  if(!sale&&seriesNote(r)&&r.name)$('#fields').insertAdjacentHTML('afterbegin',`<p class="full hint">${esc(seriesNote(r))}</p>`);
  if(r.warning)$('#fields').insertAdjacentHTML('afterbegin',`<p class="full warn">⚠ ${esc(r.warning)}</p>`);
  if(!sale&&r.held)$('#fields').insertAdjacentHTML('beforeend',`<label class="full"><input style="width:auto" type="checkbox" checked name="held"> Hold for review · Marked sold without a matching sale</label>`);
  const els=form.elements;
  if(!sale)setupPurchaseFields(els,r);
  const cents=k=>Math.round(Number(els[k].value)*100);
  form.oninput=()=>{
    const n=Number(els.qty.value);
    if(!sale){$('#preview').textContent=n?money(cents('cost')/n)+' per unit':'';return}
    const l=byId[els.lot.value];
    $('#saleKind').textContent=l?kindOf(l):'—';
    if(!l){$('#preview').textContent=chooseLot?'Select a lot to calculate profit from its actual cost.':r.pending?'Confirm the purchase key before saving.':'Add a purchase first.';return}
    els.qty.max=stock(l);
    $('#preview').textContent='Estimated profit · '+money(cents('gross')-cents('fees')-Math.round(l.cost*n/l.qty));
  };
  form.oninput();
  form.onsubmit=e=>{
    e.preventDefault();
    const data=Object.fromEntries(new FormData(form));
    for(const k of ['qty','lot'])if(k in data)data[k]=Number(data[k]);
    for(const k of ['gross','fees','cost'])if(k in data)data[k]=cents(k);
    send(sale?'sales':'lots',{...data,id:r.id,pending:r.pending,held:!!data.held});
  };
  modal.showModal();
}
load().then(()=>{
  window.addEventListener('hashchange',route);
  route();
}).catch(()=>$('#subtitle').textContent='Could not load the local catalogue. Reload to retry.');
