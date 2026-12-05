(function(){
'use strict';
const model=window.ContinuumBusiness;
if(!model)return;
const $=id=>document.getElementById(id);
const money=(n, decimals=0)=> (n<0?'−':'')+'A$'+Math.abs(n).toLocaleString('en-AU',{minimumFractionDigits:decimals,maximumFractionDigits:decimals});
const kMoney=n=>(n<0?'−':'')+'A$'+Math.abs(n).toLocaleString('en-AU')+'k';
const hours=n=>n.toLocaleString('en-AU',{maximumFractionDigits:1})+' h';
const text=(id,content)=>{$(id).textContent=content};
const setResultClass=(el,n)=>{el.classList.toggle('negative',n<0);el.classList.toggle('positive',n>0)};
let isInitialised=false;
function renderCalc(){
 const values={};
 Object.keys(model.defaults).forEach(k=>{values[k]=$ (k).valueAsNumber});
 const c=model.calculate(values);
 for(const k of ['doctorHours','coordinatorHours','netHours'])text(k,hours(c[k]));
 for(const k of ['perTransfer','monthlyValue','monthlyCost','afterSubscription','annualNet','monthlyNet']){
  const precision=Math.abs(c[k]-Math.round(c[k]))>1e-7?2:0;
  text(k,money(c[k],precision));
 }
 setResultClass($('monthlyNet'),c.monthlyNet);
 setResultClass($('afterSubscription'),c.afterSubscription);
 text('breakEvenWithSetup',c.breakEvenWithSetup===null?'No positive per-transfer time value':c.breakEvenWithSetup.toLocaleString('en-AU')+' transfers / month');
 text('breakEvenSubscription',c.breakEvenSubscription===null?'Break-even not reached under these assumptions':c.breakEvenSubscription.toLocaleString('en-AU')+' transfers / month ignoring setup');
}
function renderSensitivity(){
 $('sensitivity-rows').replaceChildren();
 for(const entry of model.sensitivity){
   const row=document.createElement('tr'),c=model.calculate({...model.defaults,...entry});
   for(const value of [entry.name,entry.volume,entry.doctorMinutes+' / '+entry.coordinatorMinutes,money(c.monthlyValue),money(c.afterSubscription)]){
     const td=document.createElement(row.children.length?'td':'th');if(!row.children.length)td.scope='row';td.textContent=value;
     if(row.children.length===4)setResultClass(td,c.afterSubscription);
     row.append(td);
   }
   const cell=document.createElement('td'),button=document.createElement('button');button.type='button';button.className='sensitivity-btn';button.textContent='Use '+entry.name;
   button.addEventListener('click',()=>{for(const [k,v] of Object.entries({...model.defaults,...entry}))if($(k)&&k in model.defaults)$(k).value=v;renderCalc();$('economics-form').scrollIntoView({block:'start'});$('volume').focus({preventScroll:true});});
   cell.append(button);row.append(cell);$('sensitivity-rows').append(row);
 }
}
const canvasContent={
 value:['01 / VALUE PROPOSITION','Continuity, not another point solution.','Recipient-specific information, traceable corrections and versioned accountability. Prove net staff value before asking institutions to fund a service.'],
 users:['02 / USERS & BUYERS','Access for clinicians. Funding from institutions.','Clinicians and coordinators use the service. A health-service executive or delegated network buyer holds the budget; a medical director champions evaluation. Patients pay nothing.'],
 channels:['03 / CHANNELS','Start with a design partner.','A scoped institutional evaluation and procurement discovery establish workflow fit. Partner-hosted or incumbent-vendor integration is a possible route, not an established relationship.'],
 resources:['04 / KEY RESOURCES','An accountable core needs accountable support.','Tested information compiler, approved local templates, integration, onboarding, monitoring, backup, incident response and operational maintenance.'],
 partners:['05 / GOVERNANCE PARTNERS','Trust is a condition of supply.','Clinical governance, IT/security and procurement are gatekeepers. Define data ownership, approved roles, interoperability, safety case, support and exit/export rights before real workflows.'],
 revenue:['06 / REVENUE & COSTS','Share the fee. Sustain the service.','Proposed A$24k annual corridor licence and A$10k implementation fee. Clinical assurance, engineering, security and support must be funded. Prices and costs have not been validated.']
};
function renderCanvas(key){
 const content=canvasContent[key];if(!content)return;
 document.querySelectorAll('[data-canvas]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.canvas===key)));
 let eyebrow=document.createElement('p');eyebrow.className='eyebrow';eyebrow.textContent=content[0];
 let h=document.createElement('h3');h.textContent=content[1];let p=document.createElement('p');p.textContent=content[2];
 $('canvas-panel').replaceChildren(eyebrow,h,p);
}
const rows=[
 ['New contracts','newContracts',false],['Closing corridors','closing',false],['Average active corridors','average',false],
 ['Recurring revenue','recurringRevenue',true],['Implementation revenue','setupRevenue',true],
 ['Total revenue','revenue',true],['Recurring delivery cost','directRecurring',true],['Implementation cost','directSetup',true],['Fixed operating costs','fixed',true],['Total operating costs','cost',true],['Operating result','result',true],['Exit ARR','arr',true],['Cumulative operating result','cumulative',true],['Peak cumulative shortfall','peakFunding',true]
];
function renderForecast(key){
 const result=model.forecast(key),scenario=model.scenarios[key],last=result.at(-1);
 document.querySelectorAll('[data-scenario]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.scenario===key)));
 text('forecast-arr',kMoney(last.arr));text('forecast-result',kMoney(last.result));text('forecast-funding',kMoney(last.peakFunding));
 setResultClass($('forecast-result'),last.result);
 text('forecast-caption',scenario.label+' scenario • A$ thousands, except corridor counts');
 const max=Math.max(...result.flatMap(r=>[r.cost,r.revenue]),1)*1.18;
 const chart=$('financial-chart');chart.replaceChildren();
 chart.setAttribute('aria-label',scenario.label+' scenario: '+result.map(r=>'Year '+r.year+', revenue '+kMoney(r.revenue)+', costs '+kMoney(r.cost)).join('; '));
 for(const row of result){
  const div=document.createElement('div');div.className='chart-year';const pair=document.createElement('div');pair.className='bar-pair';
  for(const [label,v] of [['revenue',row.revenue],['cost',row.cost]]){
   const bar=document.createElement('div');bar.className='bar '+label;bar.style.height=(v/max*100)+'%';const value=document.createElement('span');value.textContent=v;bar.append(value);pair.append(bar);
  }
  const heading=document.createElement('strong');heading.textContent='Year '+row.year;div.append(pair,heading);chart.append(div);
 }
 $('forecast-table').replaceChildren();
 for(const [label,key,financial] of rows){
  const tr=document.createElement('tr'),th=document.createElement('th');th.scope='row';th.textContent=label;tr.append(th);
  for(const r of result){const td=document.createElement('td');td.textContent=financial?kMoney(r[key]):r[key];if(key==='result'||key==='cumulative')setResultClass(td,r[key]);if(['revenue','cost','result','arr'].includes(key))td.style.fontWeight='600';tr.append(td)}
  $('forecast-table').append(tr);
 }
 text('forecast-note',(key==='optimistic'?'The optimistic scenario turns positive only in Year 3, under the stated assumptions. Earlier losses still require financing. ':'The '+scenario.label.toLowerCase()+' scenario remains loss-making throughout. ')+'Cumulative operating result: '+kMoney(last.cumulative)+'. Operating result is not cash flow or accounting profit; no separate CAC, tax, finance or working capital is included.');
}
function renderComparisons(){
 $('all-scenarios').replaceChildren();
 for(const [k,s] of Object.entries(model.scenarios)){
  const tr=document.createElement('tr'),th=document.createElement('th');th.scope='row';th.textContent=s.label;tr.append(th);
  for(const r of model.forecast(k)){const td=document.createElement('td');td.textContent=kMoney(r.revenue)+' / '+kMoney(r.result);tr.append(td)}
  $('all-scenarios').append(tr);
 }
}
function renderBudget(){
 const colors=['#dec28b','#8fbacb','#b0b5ba','#7d9f9d','#a691c2','#a6a0a1'];
 model.budget.forEach(([label,value],i)=>{
   const segment=document.createElement('span');segment.style.flexBasis=value+'%';segment.style.backgroundColor=colors[i];$('budget-stack').append(segment);
   const row=document.createElement('div');row.className='budget-row';const dot=document.createElement('span');dot.className='budget-dot';dot.style.backgroundColor=colors[i];dot.setAttribute('aria-hidden','true');
   const name=document.createElement('span');name.textContent=label;const amount=document.createElement('strong');amount.textContent=kMoney(value);row.append(dot,name,amount);$('budget-list').append(row);
 });
}
function initialise(){
 if(isInitialised)return;isInitialised=true;
 $('economics-form').addEventListener('input',renderCalc);
 $('economics-form').addEventListener('reset',()=>requestAnimationFrame(renderCalc));
 $('economics-form').addEventListener('submit',e=>e.preventDefault());
 $('market-size').addEventListener('change',()=>text('market-total',money(Number($('market-size').value)*model.defaults.annualFee)+' / yr'));
 document.querySelectorAll('[data-canvas]').forEach(b=>b.addEventListener('click',()=>renderCanvas(b.dataset.canvas)));
 document.querySelectorAll('[data-scenario]').forEach(b=>b.addEventListener('click',()=>renderForecast(b.dataset.scenario)));
 ['print','print-summary'].forEach(id=>$(id).addEventListener('click',()=>window.print()));
 renderCalc();renderSensitivity();renderForecast('base');renderComparisons();renderBudget();
}
initialise();
})();
