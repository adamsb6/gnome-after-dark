/* Shared audio boundary for future module soundtracks and timed effects.
 * No audio ships today. Modules can later register cues and call play/stop
 * without knowing whether they run in a preview or on the audio-owning monitor.
 */
(function (root) {
  'use strict';
  let enabled = false, muted = true, volume = 0.7;
  const cues = new Map(), voices = new Map();
  function stop(id) {
    const voice = voices.get(id);
    if (voice) { voice.pause(); voice.currentTime = 0; voices.delete(id); }
  }
  function stopAll() { Array.from(voices.keys()).forEach(stop); }
  root.AfterDarkAudio = Object.freeze({
    version: 1,
    configure(settings = {}) {
      enabled = settings.enabled === true;
      muted = settings.muted !== false;
      volume = Math.max(0, Math.min(1, Number(settings.volume) || 0));
      voices.forEach(voice => { voice.muted = muted; voice.volume = volume; });
      if (!enabled) stopAll();
    },
    register(manifest) {
      stopAll(); cues.clear();
      Object.entries(manifest.cues || {}).forEach(([id, cue]) => {
        const url = new URL(cue.src, document.baseURI);
        if (url.origin !== location.origin || !['afterdark:', 'http:', 'https:'].includes(url.protocol))
          throw Error('Audio cues must be local to the content bundle');
        cues.set(id, {...cue, src: url.href});
      });
    },
    async play(id, options = {}) {
      if (!enabled || muted || !cues.has(id)) return false;
      stop(id);
      const cue = cues.get(id), voice = new Audio(cue.src);
      voice.loop = options.loop ?? cue.loop ?? false;
      voice.volume = volume; voice.muted = muted;
      voices.set(id, voice);
      voice.onended = () => voices.delete(id);
      try { await voice.play(); return true; }
      catch (_) { voices.delete(id); return false; }
    },
    stop, stopAll
  });
  root.addEventListener('pagehide', stopAll);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopAll(); });
})(window);
