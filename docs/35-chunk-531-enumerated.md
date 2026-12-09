# Chunk 531 — enumerated: it *was* statically enumerable, and it's not NVIDIA code

Date: 2026-12-10. Closes doc 29 §3's "chunk 531's runtime require-factory map is not statically
enumerable".

## 1. The map is in the file

Chunk 531's outer module is a factory, but the factory is **invoked inline** with its module array
as the argument:

```js
function(he){ he.exports = function(p){ /* webpack require() polyfill */
    function r(t){ if(e[t]) return e[t].exports; … p[t].call(o.exports,o,o.exports,r) … }
    var e = {};
    return r.m = p, r.c = e, r.i = …, r.d = …, r.n = …, r.o = …, r.p = "",
           r(r.s = 214)          // entry module index
  }([ function(p,r,e){…}, function(p,r,e){…}, … ]) }
```

So `p` is a literal array in the source, not a runtime argument. Extracting it (`new Function
("return " + arrayLiteral)()`, which builds the array of functions without executing any module):

| measure | value |
|---|---|
| **modules** | **215** |
| total module source bytes | 240,186 (of a 258,667-byte file) |
| string literals | 1,734 |
| entry module | index 214 → `p.exports = e(116)` (a re-export) |

Doc 29's "1,369 modules" and "runtime-supplied map" were both wrong.

## 2. It's the Red5 Pro WebRTC/RTMP SDK — not NVIDIA code

Module strings identify the bundle by name: the logger is created with
`{level:…, name:"red5pro-sdk", streams:[{level,stream:new o.RawStream,type:"raw"}]}`, and its
event/enum vocabulary is WebRTC streaming:

```
WebRTC.MediaStream.Available · WebRTC.Add.Stream · Subscribe.StreamingMode.Change
SharedObjectEventTypes · SharedObject.PropertyUpdate / PropertyRemove / MethodUpdate /
                         SharedObject.Connection.Closed · [sharedobject:event]
attachStream · detachStream · R5ProRTMPSharedObjectHandler · assignSharedObjectResponder
PlaybackAudioEncoder = {OPUS} · PlaybackVideoEncoder = {VP8}
```

Tag distribution over the 215 modules: **webrtc/streaming 59**, vendored core-js/babel helpers 20,
fs/config 16, nvidia-keyword 25 (all substring false positives — e.g. `"sharedobject"` matching
`share…`), logging 2, net 6.

The only URL in the whole chunk is a documentation link:
`https://www.red5pro.com/docs/streaming/migrationguide.html`. No NVIDIA endpoints, no hardcoded
hosts, no driver/GPU/driver-version code.

## 3. Where it sits in the app

This is the **broadcast/streaming half** of the app's own JS (the counterpart of the GFN client
strings in doc 28): NvApp bundles Red5 Pro to publish live streams. It has no interaction with the
driver stack that docs 10/11/26 walk — different chunk, different subsystem.

## 4. Limits

- Module string literals only (the array is built but no module is executed), so roles are
  string-derived, as in doc 28.
- The entry re-export chain (214 → 116) was not followed to a concrete entry symbol.