// Register the screensavers only after the in-memory frame has decoded, so
// their synchronous desktop() calls can immediately paint the captured pixels.
(function () {
  const queued = [], define = customElements.define.bind(customElements);
  customElements.define = function (...args) { queued.push(args); };
  const image = new Image();
  image.onload = function () {
    window.AfterDarkDesktopImage = image;
    customElements.define = define;
    queued.forEach(args => define(...args));
  };
  image.onerror = function () {
    console.error('The captured desktop could not be decoded.');
    document.documentElement.style.background = '#000';
  };
  image.src = 'afterdark://bundle/runtime/desktop.png';
})();
