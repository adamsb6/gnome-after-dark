# Adding audio later

No audio assets are bundled and upstream's animations are silent. Preserve its music,
sound and karaoke option values: those remain per-module controls, distinct from the
global audio output settings. Settings schema version 1 already reserves:

```json
"audio": { "muted": true, "volume": 0.7 }
```

The native host injects `desktop/audio.js` at document creation, configures output,
and registers the selected module's versioned cue manifest. A module never needs
to know whether it is in the settings preview, fullscreen preview, or on one of
several monitors. The small preview has no audio ownership. Fullscreen preview
and the first fullscreen output own audio; other outputs cannot play it. Changing
pages, stopping playback, hiding the document, or disabling ownership stops voices.

To add a soundtrack or effect:

1. Put local assets under `all/art/<module>/audio/`.
2. Add the cue to `desktop/audio-manifests.json`, keyed by stable catalog module ID:

   ```json
   {
     "schemaVersion": 1,
     "modules": {
       "toasters-40": {
         "cues": {
           "anthem": { "src": "art/toasters-40/audio/anthem.ogg", "loop": true }
         }
       }
     }
   }
   ```

3. Run `node desktop/catalog.mjs` to refresh the shared catalog.
4. Call `window.AfterDarkAudio?.play('anthem')` at the appropriate animation event,
   and `.stop('anthem')` when its original Music setting expires. Calls return a
   promise resolving to whether playback started; missing cues and muted output
   return false. `.stopAll()` is available for scene changes. Registering a new
   manifest replaces existing cues and stops old voices.
5. Add the volume/mute UI when actual audio is available, retaining the existing
   schema. Honor each module's original duration, soundtrack and sound-effect
   controls alongside the global output controls.

Cue sources are resolved relative to the module's page. External assets are refused
and the native player blocks external network requests. Qt WebEngine owns decoding
and output, so no separate audio process or desktop-shell audio dependency is needed.
Asset copyright treatment stays separate from the MIT code license, as upstream does.

Future requirements such as overlapping copies of one sound, synchronized music
transitions, and seeking to choreography timestamps can extend this versioned bus
without changing the native window or settings architecture.
