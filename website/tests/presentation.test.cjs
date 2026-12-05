'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'presentation.html'), 'utf8');
const code = fs.readFileSync(path.join(root, 'presentation.js'), 'utf8');
const elements = new Map();
let time = 0;
class Element {
  constructor(tagName = 'DIV') { this.tagName = tagName; this.listeners = {}; this.hidden = false; this.open = false; this.attributes = {}; this.firstElementChild = {style:{}}; }
  addEventListener(name, handler) { this.listeners[name] = handler; }
  fire(name, extras = {}) { this.listeners[name]?.({preventDefault(){},...extras}); }
  setAttribute(key, value) { this.attributes[key] = value; }
  removeAttribute(key){ delete this.attributes[key]; if(key==="href")delete this.href; }
  showModal(){ this.open = true; }
  close(){ this.open = false; }
  focus(){ this.focused = true; }
  querySelector(){ return this.heading ||= new Element('H2'); }
  closest(){ return elements.get('settings'); }
}
for(const [, id] of html.matchAll(/id="([^"]+)"/g)){assert.ok(!elements.has(id), 'Unique ID: ' + id); elements.set(id, new Element());}
const slides = [1,2,3,4,5].map(n => elements.get('slide-'+n));
const doc = new Element();
doc.getElementById = x => elements.get(x);
doc.querySelectorAll = selector => selector === '.slide' ? slides : [];
doc.querySelector = selector => selector === 'dialog[open]' ? [...elements.values()].find(x => x.open) : null;
doc.documentElement = {requestFullscreen(){}};
const sandbox = {document:doc, location:{search:''}, window:{scrollTo(){},CONTINUUM_CONFIG:{mode:'local',url:'http://127.0.0.1:8000/'}}, URL, URLSearchParams, Date:{now:()=>time}, setInterval(){return 1},clearInterval(){}};
vm.createContext(sandbox);
vm.runInContext(code, sandbox);
const get = id => elements.get(id);
const click = id => get(id).fire('click');
assert.equal(slides.filter(x=>!x.hidden).length,1);
assert.equal(get('prev').disabled,true);
click('next');
assert.equal(slides[1].hidden,false);
doc.fire('keydown', {target:{tagName:'DIV'},key:'End'});
assert.equal(slides[4].hidden,false);
assert.equal(get('next').disabled,true);
doc.fire('keydown',{target:{tagName:'DIV'},key:'Home'});
assert.equal(slides[0].hidden,false);
click('show-qa');assert.equal(get('deck').hidden,true);assert.equal(get('qa').hidden,false);
click('back-deck');assert.equal(get('deck').hidden,false);
click('show-settings');assert.equal(get('settings').open,true);
assert.equal(get('app-link').href,'http://127.0.0.1:8000/');
get('app-url').value='https://unapproved.example.com/';
get('settings-form').fire('submit');
assert.equal(get('app-link').href,'http://127.0.0.1:8000/');
assert.equal(get('settings').open,false);
click('default-url');assert.equal(get('app-url').value,'http://127.0.0.1:8000/');
click('timer-toggle');
time=45_000; doc.fire('visibilitychange');
assert.equal(get('timer-clock').textContent,'0:45 / 3:00');
assert.equal(get('progress').attributes['aria-valuenow'],45);
click('timer-toggle');time=60_000;doc.fire('visibilitychange');assert.equal(get('timer-clock').textContent,'0:45 / 3:00');
click('timer-toggle');time=195_000;doc.fire('visibilitychange');assert.equal(get('timer-clock').textContent,'3:00 / 3:00');
click('timer-reset');assert.equal(get('timer-clock').textContent,'0:00 / 3:00');
assert.equal((html.match(/<details>/g)||[]).length,15);
assert.equal((html.match(/class="slide slide-/g)||[]).length,5);
assert.match(html,/id="app-link"[^>]*target="_blank"[^>]*rel="noopener noreferrer"/);
assert.deepEqual([...html.matchAll(/data-start="(\d+)" data-end="(\d+)"/g)].map(x=>[Number(x[1]),Number(x[2])]),[[0,25],[25,45],[45,135],[135,160],[160,180]]);
console.log('PASS: navigation/clamping/keyboard, Q&A, dialog/shared Workspace routing, timer pause/resume/reset, pitch timings, 15 Q&A and new-tab link (VM simulation; not browser QA).');
