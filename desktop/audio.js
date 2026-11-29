/* Native-host audio. Buffers are shared; short effects may overlap without
 * cutting one another off. All output belongs to one fullscreen monitor. */
(function (root) {
  'use strict';
  let enabled = false, muted = true, volume = 0.7, context, gain, manifest = {};
  let generation = 0, elapsed = 0, clockStart = 0, host, effects = true, musicUntil = Infinity;
  let musicID, musicLimit = Infinity, lastError = '';
  const cues = new Map(), buffers = new Map(), voices = new Set(), last = new Map(), tickets = new Map(), musicCounts = new Map(), stops = new Map();
  const sizes = new Map(); let cachedBytes = 0;
  function stop(id) {
    if (id !== undefined) {
      id = String(id); tickets.delete(id); stops.set(id, (stops.get(id) || 0) + 1);
    }
    for (const voice of Array.from(voices)) {
      if (id === undefined || voice.id === String(id)) {
        voice.source.stop(); voices.delete(voice);
      }
    }
  }
  function stopAll() { generation++; stop(); }
  function engine() {
    if (!context) {
      context = new root.AudioContext(); gain = context.createGain();
      gain.gain.value = volume; gain.connect(context.destination);
    }
    return context;
  }
  async function buffer(id) {
    if (!buffers.has(id)) {
      const pending = fetch(cues.get(id).src).then(response => {
        if (!response.ok) throw Error('Cannot load audio ' + id);
        return response.arrayBuffer();
      }).then(bytes => engine().decodeAudioData(bytes)).then(decoded => {
        if (buffers.get(id) === pending) {
          const bytes = (decoded.length || 0) * (decoded.numberOfChannels || 1) * 4;
          sizes.set(id,bytes);cachedBytes+=bytes;
          for (const old of Array.from(buffers.keys())) {
            if (cachedBytes <= 64*1024*1024) break;
            buffers.delete(old);cachedBytes-=sizes.get(old)||0;sizes.delete(old);
          }
        }
        return decoded;
      });
      buffers.set(id,pending);
    }
    return buffers.get(id);
  }
  async function play(id, options = {}) {
    id = String(id);
    if (!enabled || muted || !cues.has(id) || (options.effect && (!effects || setting('sound', 'yes') === 'no'))) return false;
    const now = elapsed, cooldown = options.cooldown ?? (options.effect ? 0.12 : 0);
    if (last.has(id) && now - last.get(id) < cooldown) return false;
    last.set(id, now);
    const ticket = generation, cueTicket = {};
    if (!options.overlap) { stop(id); tickets.set(id, cueTicket); }
    const stopVersion = stops.get(id) || 0;
    try {
      const ctx = engine(); await ctx.resume();
      const decoded = await buffer(id);
      if (ticket !== generation || !enabled || muted || document.hidden) return false;
      if ((stops.get(id) || 0) !== stopVersion) return false;
      if (!options.overlap && tickets.get(id) !== cueTicket) return false;
      if (voices.size >= 24) { const oldest = voices.values().next().value; oldest.source.stop(); voices.delete(oldest); }
      const source = ctx.createBufferSource(); source.buffer = decoded;
      source.loop = options.loop ?? cues.get(id).loop ?? false;
      source.connect(gain);
      const voice = {id, source, started: ctx.currentTime}; voices.add(voice);
      source.onended = () => { voices.delete(voice); source.disconnect(); };
      source.start(0, options.offset || 0);
      return true;
    } catch (error) {
      lastError = String(error); console.error('After Dark audio:', error); return false;
    }
  }
  function setting(name, fallback) {
    const query = new URL(document.baseURI).searchParams;
    return query.get(name) ?? host?.getAttribute(name) ?? fallback;
  }
  function duration(value) {
    if (value === 'never') return 0;
    const number = Number.parseFloat(value);
    return Number.isFinite(number) ? number * 60 : Infinity;
  }
  function music(id, options = {}) {
    id = String(id);
    if (['ratrace', 'ybyh'].includes(manifest.moduleId)) {
      const limit = {never: 0, once: 1, twice: 2, always: Infinity}[setting('music', manifest.moduleId === 'ratrace' ? 'never' : 'always')];
      const count = musicCounts.get(id) || 0;
      if (count >= limit) { if (musicID !== undefined) stop(musicID); return Promise.resolve(false); }
      musicCounts.set(id, count + 1);
    }
    if (musicID !== String(id) && musicID !== undefined) stop(musicID);
    musicID = String(id);
    musicUntil = options.until ?? duration(setting('music', 'always'));
    musicLimit = options.repeats ? (cues.get(musicID)?.duration || 0) * options.repeats : Infinity;
    if (elapsed < musicUntil && musicLimit > 0) return play(id, {loop: options.loop !== false});
    return Promise.resolve(false);
  }
  root.AfterDarkAudio = Object.freeze({
    version: 2,
    configure(settings = {}) {
      enabled = settings.enabled === true; muted = settings.muted !== false;
      volume = Math.max(0, Math.min(1, Number(settings.volume) || 0));
      if (gain) gain.gain.value = volume;
      if (!enabled || muted) stopAll();
    },
    register(value = {}) {
      stopAll(); cues.clear(); buffers.clear(); sizes.clear(); cachedBytes=0; last.clear(); musicCounts.clear();
      manifest = value; elapsed = 0; musicID = undefined; lastError = '';
      Object.entries(value.cues || {}).forEach(([id, cue]) => {
        const url = new URL(cue.src, document.baseURI);
        // Custom schemes report a null origin, so compare host and protocol too.
        if (url.origin !== location.origin || url.host !== location.host || url.protocol !== location.protocol
            || !['afterdark:', 'http:', 'https:'].includes(url.protocol))
          throw Error('Audio cues must be local to the content bundle');
        cues.set(id, {...cue, src: url.href});
      });
    },
    start(element) {
      musicCounts.clear();
      elapsed = 0; clockStart = root.performance?.now() || 0;
      host = element; effects = setting('sound', 'yes') !== 'no';
      const limit = duration(setting('music', 'always'));
      const id = manifest.moduleId;
      const songs = {points: '3dminor', slowburn: 'firebomb', swirling: 'seapixie', hula: '17000'};
      if (songs[id]) music(songs[id], {until: limit});
      if (id === 'toasters') {
        const repeats = {never: 0, once: 1, twice: 2, thrice: 3, always: Infinity}[setting('music', 'once')];
        if (repeats) music(setting('song', 'anthem') === 'wagner' ? 'valkyrie' : 'omtw', {repeats});
      }
      if (id === 'toasters-40') music(element.world?.baby ? 'baby' : 'toasters', {until: limit});
      if (id === 'ybyh') music('ybyhthem', {loop: false});
      if (id === 'nocturne') play('1', {loop: true, effect: true});
      if (id === 'fishpro') play('8000', {loop: true, effect: true});
      if (id === 'bugs') play('1000', {loop: true, effect: true});
    },
    advance(dt) {
      elapsed = Math.max(elapsed + dt, ((root.performance?.now() || 0) - clockStart) / 1000);
      if (musicID && (elapsed >= musicUntil || root.AfterDarkAudio.time(musicID) >= musicLimit)) stop(musicID);
    },
    time(id) {
      const voice = Array.from(voices).find(v => v.id === String(id));
      return voice && context ? context.currentTime - voice.started : 0;
    },
    effect(id, options = {}) { return play(id, {effect: true, overlap: true, ...options}); },
    music, duration, setting, play, stop, stopAll,
    catalog() { return Array.from(cues, ([id,cue]) => ({id,name:cue.name || id,duration:cue.duration || 0})); },
    isPlaying(id) { return Array.from(voices).some(voice => voice.id === String(id)); },
    status() { return {active: voices.size, decoded: buffers.size, cacheBytes: cachedBytes, error: lastError, enabled, muted}; }
  });
  root.addEventListener('pagehide', stopAll);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopAll(); });
})(window);
