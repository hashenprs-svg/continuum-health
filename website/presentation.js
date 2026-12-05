'use strict';
const $ = id => document.getElementById(id);
const slides = [...document.querySelectorAll('.slide')];
const workspace = window.CONTINUUM_CONFIG || {mode:'remote',url:null};
const PITCH_SECONDS = 180;
let current = 0, startTime = null, elapsedMs = 0, timerId = null;

function renderWorkspace() {
  const link=$('app-link');
  if (workspace.url) {
    link.href=workspace.url; link.removeAttribute('aria-disabled');
  } else {
    link.removeAttribute('href'); link.setAttribute('aria-disabled','true');
  }
  $('app-address').textContent=workspace.mode==='local'?'Local private Workspace · this Mac only':
    workspace.url?'Remote guest Workspace · separately authorised address':'Guest Workspace not configured · use the presentation illustration.';
  $('app-url').value=workspace.url||'';
  $('url-error').textContent='';
}
renderWorkspace();
$('settings-form').addEventListener('submit', e => {e.preventDefault();$('settings').close();});
$('default-url').addEventListener('click', renderWorkspace);
function showSlide(index, focus = true) {
  current = Math.max(0, Math.min(slides.length - 1, index));
  slides.forEach((slide, i) => { slide.hidden = i !== current; });
  $('prev').disabled = current === 0;
  $('next').disabled = current === slides.length - 1;
  $('slide-count').textContent = String(current + 1).padStart(2, '0') + ' / ' + String(slides.length).padStart(2, '0');
  if (focus) slides[current].querySelector('h1,h2').focus({preventScroll: true});
}
function timeFormat(seconds) {
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
}
function renderClock() {
  const total = elapsedMs + (startTime === null ? 0 : Date.now() - startTime);
  const seconds = Math.max(0, Math.floor(total / 1000));
  $('timer-clock').textContent = timeFormat(seconds) + ' / 3:00' + (seconds > PITCH_SECONDS ? ' · overtime' : '');
  const progress = Math.min(seconds, PITCH_SECONDS);
  $('progress').setAttribute('aria-valuenow', progress);
  $('progress').firstElementChild.style.width = (progress / PITCH_SECONDS * 100) + '%';
}
function pauseTimer() {
  if (startTime !== null) elapsedMs += Math.max(0, Date.now() - startTime);
  startTime = null;
  clearInterval(timerId);
  timerId = null;
  $('timer-toggle').textContent = elapsedMs ? 'Resume' : 'Start pitch';
  renderClock();
}
$('timer-toggle').addEventListener('click', () => {
  if (startTime !== null) { pauseTimer(); return; }
  startTime = Date.now();
  $('timer-toggle').textContent = 'Pause';
  timerId = setInterval(renderClock, 250);
  renderClock();
});
$('timer-reset').addEventListener('click', () => {
  pauseTimer();
  elapsedMs = 0;
  $('timer-toggle').textContent = 'Start pitch';
  renderClock();
});
document.addEventListener('visibilitychange', renderClock);
$('prev').addEventListener('click', () => showSlide(current - 1));
$('next').addEventListener('click', () => showSlide(current + 1));
function showQA() {
  $('deck').hidden = true;
  $('qa').hidden = false;
  $('qa-heading').focus({preventScroll:true});
  window.scrollTo(0,0);
}
function showDeck() {
  $('qa').hidden = true;
  $('deck').hidden = false;
  showSlide(current);
  window.scrollTo(0,0);
}
$('show-qa').addEventListener('click', showQA);
$('back-deck').addEventListener('click', showDeck);
function openDialog(id) { const dialog = $(id); if (!dialog.open) dialog.showModal(); }
$('show-settings').addEventListener('click', () => openDialog('settings'));
$('open-demo-notes').addEventListener('click', () => openDialog('demo-notes'));
$('setup-demo-notes').addEventListener('click', () => {
  $('settings').close();
  openDialog('demo-notes');
});
document.querySelectorAll('[data-close]').forEach(button => {
  button.addEventListener('click', () => button.closest('dialog').close());
});
async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) await document.documentElement.requestFullscreen();
    else $('fullscreen').textContent = 'Fullscreen unavailable';
  } catch { $('fullscreen').textContent = 'Fullscreen unavailable'; }
}
$('fullscreen').addEventListener('click', toggleFullscreen);
document.addEventListener('fullscreenchange', () => {
  $('fullscreen').textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
});
document.addEventListener('keydown', e => {
  if (e.altKey || e.metaKey || e.ctrlKey || document.querySelector('dialog[open]') ||
    ['INPUT','TEXTAREA','SELECT','SUMMARY'].includes(e.target.tagName)) return;
  if (e.key.toLowerCase() === 'f') { e.preventDefault(); toggleFullscreen(); return; }
  if ($('deck').hidden) return;
  if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); showSlide(current + 1); }
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); showSlide(current - 1); }
  else if (e.key === 'Home') { e.preventDefault(); showSlide(0); }
  else if (e.key === 'End') { e.preventDefault(); showSlide(slides.length - 1); }
});
showSlide(0,false);
renderClock();
