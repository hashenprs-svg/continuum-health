'use strict';
const assert=require('node:assert/strict');
const m=require('../data/business.js');
function near(a,b){assert.ok(Math.abs(a-b)<1e-7,`${a} != ${b}`)}
const base=m.calculate();
near(base.doctorHours,20);near(base.coordinatorHours,25/3);near(base.netHours,35/3);
near(base.perTransfer,25);near(base.monthlyValue,2500);near(base.afterSubscription,500);
near(base.monthlyCost,2277.77777777778);near(base.monthlyNet,222.22222222222);near(base.annualNet,2666.6666666667);
assert.equal(base.breakEvenSubscription,80);assert.equal(base.breakEvenWithSetup,92);
const expectations={conservative:[[0,22,68],[-150,-208,-258],[0,24,72],[150,230,326]],base:[[22,112,274],[-138,-154,-126],[24,120,288],[160,266,400]],optimistic:[[44,224,592],[-126,-88,72],[48,240,624],[170,312,520]]};
for(const [scenario,e] of Object.entries(expectations)){
 const f=m.forecast(scenario);
 for(const [i,key] of ['revenue','result','arr','cost'].entries())assert.deepEqual(f.map(r=>r[key]),e[i]);
}
assert.equal(m.forecast('base')[2].peakFunding,418);
assert.equal(m.forecast('optimistic')[2].peakFunding,214);
assert.equal(m.forecast('optimistic')[2].cumulative,-142);
assert.equal(m.forecast('conservative')[2].peakFunding,616);
assert.equal(m.budget.reduce((s,[,v])=>s+v,0),100);
assert.deepEqual(m.sensitivity.map(e=>m.calculate({...m.defaults,...e}).afterSubscription),[-1400,500,4700]);
assert.equal(m.calculate({doctorMinutes:0}).breakEvenWithSetup,null);
assert.equal(m.calculate({volume:-10}).inputs.volume,0);
assert.equal(m.calculate({volume:Infinity}).inputs.volume,100);
assert.equal(m.calculate({volume:0}).doctorHours,0);
assert.equal(m.calculate({volume:1e9}).inputs.volume,10000);
assert.throws(()=>m.forecast('invalid'),RangeError);
console.log('PASS business model, scenario, calculator, break-even, sensitivity, allocation and bounds assertions');
