/* Shared, fail-closed Workspace routing. No network probes or clinical actions. */
(function(global){
  'use strict';
  const privateUrl = 'http://127.0.0.1:8000/';
  const settings = global.CONTINUUM_WORKSPACE_SETTINGS || {};
  function localHost(host) { return ['localhost','127.0.0.1','[::1]','::1'].includes(host); }
  function guestURL(value) {
    try {
      const u = new URL(value), host = u.hostname.toLowerCase().replace(/\.$/,'');
      if (u.protocol !== 'https:' || u.username || u.password || u.search || u.hash ||
          u.port || !host.includes('.') || localHost(host) || /^(?:\d+\.){3}\d+$/.test(host) ||
          host.includes(':') || /\.(localhost|local|internal|test|invalid|home|lan|onion)$/.test(host)) return null;
      return u.href;
    } catch { return null; }
  }
  function resolve(settings, loc) {
    const local = loc.protocol === 'file:' || (['http:','https:'].includes(loc.protocol) && localHost(loc.hostname));
    const remote = settings.mode === 'remote' || !local;
    return Object.freeze({ mode:remote?'remote':'local', url:remote?guestURL(settings.guestUrl):privateUrl,
      guestUrl:guestURL(settings.guestUrl) });
  }
  const resolved = resolve(settings, global.location || {});
  global.CONTINUUM_CONFIG = Object.freeze({ ...resolved, appUrl:resolved.url, release:'af14272',
    evidenceCommit:'d531444b87f575d97478df3ab0e38ac36d57f4ac' });
  global.CONTINUUM_WORKSPACE_ROUTING = Object.freeze({resolve,guestURL});
  if (typeof module !== 'undefined' && module.exports) module.exports = {resolve,guestURL};
})(typeof window !== 'undefined' ? window : globalThis);
