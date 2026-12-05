/* Authoritative planning assumptions: CONTINUUM Business Model and Strategy,
   5 December 2026, pp. 6–11. Not observed results or signed contracts. */
(function (root, factory) {
  const model = factory();
  if (typeof module === 'object' && module.exports) module.exports = model;
  else root.ContinuumBusiness = model;
})(typeof globalThis === 'object' ? globalThis : this, function () {
  'use strict';
  const defaults = Object.freeze({volume:100, doctorMinutes:12, coordinatorMinutes:5, doctorRate:150, coordinatorRate:60, annualFee:24000, setupFee:10000});
  const limits = Object.freeze({volume:10000, doctorMinutes:120, coordinatorMinutes:120, doctorRate:1000, coordinatorRate:1000, annualFee:1000000, setupFee:1000000});
  function normalise(inputs) {
    return Object.fromEntries(Object.keys(defaults).map(k => {
      const n = Number(inputs[k] ?? defaults[k]);
      return [k, Number.isFinite(n) ? Math.min(limits[k], Math.max(0, n)) : defaults[k]];
    }));
  }
  function calculate(input = defaults) {
    const v = normalise(input);
    const doctorHours = v.volume*v.doctorMinutes/60;
    const coordinatorHours = v.volume*v.coordinatorMinutes/60;
    const perTransfer = (v.doctorMinutes*v.doctorRate-v.coordinatorMinutes*v.coordinatorRate)/60;
    const monthlyValue = v.volume*perTransfer;
    const recurringMonthly = v.annualFee/12;
    const setupMonthly = v.setupFee/36;
    const monthlyCost = recurringMonthly + setupMonthly;
    const threshold = cost => perTransfer > 0 ? Math.ceil(cost/perTransfer-1e-10) : null;
    return {inputs:v,doctorHours,coordinatorHours,netHours:doctorHours-coordinatorHours,
      perTransfer,monthlyValue,recurringMonthly,setupMonthly,monthlyCost,
      afterSubscription:monthlyValue-recurringMonthly,monthlyNet:monthlyValue-monthlyCost,
      annualNet:12*(monthlyValue-monthlyCost),breakEvenSubscription:threshold(recurringMonthly),
      breakEvenWithSetup:threshold(monthlyCost)};
  }
  const assumptions = Object.freeze({recurring:24,setup:10,directRecurring:6,directSetup:7,fixed:[150,220,300],setupMonths:36});
  const scenarios = Object.freeze({conservative:{label:'Conservative',newContracts:[0,1,2]},base:{label:'Base',newContracts:[1,4,7]},optimistic:{label:'Optimistic',newContracts:[2,8,16]}});
  function forecast(scenario='base') {
    const spec = scenarios[scenario];
    if (!spec) throw new RangeError('Unknown scenario');
    let opening = 0, cumulative = 0, peakFunding = 0;
    return spec.newContracts.map((n,i) => {
      const average = opening + n/2, closing = opening+n;
      const recurringRevenue = average*assumptions.recurring, setupRevenue = n*assumptions.setup;
      const revenue = recurringRevenue+setupRevenue;
      const directRecurring = average*assumptions.directRecurring, directSetup = n*assumptions.directSetup;
      const fixed = assumptions.fixed[i], cost = directRecurring+directSetup+fixed;
      const result = revenue-cost, arr=closing*assumptions.recurring;
      cumulative += result; peakFunding = Math.max(peakFunding,-cumulative);
      const row = {year:i+1,opening,newContracts:n,average,closing,recurringRevenue,setupRevenue,revenue,directRecurring,directSetup,fixed,cost,result,arr,cumulative,peakFunding};
      opening=closing;return row;
    });
  }
  const budget = Object.freeze([
    ['Engineering / product',42.5],['Clinical evaluation',12.5],['Security & legal',10],
    ['Operations / discovery',10],['Pilot direct delivery',7],['Contingency / rounding',18]
  ]);
  const sensitivity = Object.freeze([
    {name:'Low',volume:40,doctorMinutes:8,coordinatorMinutes:5},
    {name:'Base',volume:100,doctorMinutes:12,coordinatorMinutes:5},
    {name:'High',volume:200,doctorMinutes:15,coordinatorMinutes:4}
  ]);
  return Object.freeze({defaults,limits,calculate,assumptions,scenarios,forecast,budget,sensitivity});
});
