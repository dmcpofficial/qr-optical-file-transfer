# Optical Air-Gap QR File Transfer — Full Technical Reference

## 1. Project Goal
Build a high-speed, camera-based file transfer system that moves data between two devices via animated QR codes, with no network dependency beyond the local sender UI. Target throughput is maximized through fountain erasure coding, dense payloads, frame-transition sync, and parallel decoding.

## 2. Core Protocol: Base64 + zlib over QR
- **Transport:** Animated sequence of QR codes on a sender screen, captured by a camera on the receiver.
- **Encoding:** Raw file bytes → zlib compression → Base64 ASCII string.
- **Chunking:** The Base64 string is split into fixed-size chunks; each chunk becomes one QR payload.
- **Fountain layer:** Instead of sending chunks in order, the sender emits coded packets: Degree-1 original chunks, Degree-2 XOR pairs, Degree-3 XOR triples, etc., using a 25/55/20 degree distribution (25% degree-1, 55% degree-2, 20% degree-3+). This makes decoding order-independent and robust to dropped frames.
- **Packet format:** `F|<filename>|<total_k>|<degree>|<comma-separated indices>|<base64_data>`
  - `F` — fixed magic prefix identifying an optical packet
  - `filename` — original filename
  - `total_k` — total number of original chunks
  - `degree` — number of source indices XORed into this packet
  - `indices` — 0-based indices of contributing chunks
  - `base64_data` — zlib-compressed XOR result, Base64-encoded
- **Receiver decoder (FountainSolver):** Maintains an equation system. Degree-1 packets immediately solve one chunk. Degree-2/3 packets add equations. When a chunk is solved, it is XORed back into all dependent equations (peeling). Progress is tracked and assembly starts once enough chunks are recovered.

## 3. Implementations

### 3.1 Web Sender (`index.html`)
- **Stack:** Pure HTML/JS, no build step. Uses `qrcode-generator@1.4.4` from CDN.
- **UI:** File picker, speed mode selector, start/stop controls, live status.
- **Speed modes:**
  - Slow: 200-byte chunks, 150 ms interval
  - Medium: 400-byte chunks, 100 ms interval
  - Fast: 600-byte chunks, 50 ms interval
  - Turbo: 550-byte chunks, 50 ms interval (project default “Ultimate Speed”)
- **QR rendering:** A `<canvas>` element is redrawn each interval with the next packet. Frame transition is used as a visual sync cue.
- **RGB Advanced Mode:** Opt-in only. Three hidden persistent `qrcode` instances (Red, Green, Blue) each render a different packetId on the same canvas by:
  - Rendering each QR module with a specific color channel intensity
  - Composing channels into a single `ImageData` frame
  - Using distinct `packetId` per channel so ZXing can decode any single channel independently
- **Default mode:** Black/white. Good lighting is assumed unless user enables RGB.

### 3.2 Python Desktop Receiver (`receiver.py`)
- **Stack:** Python 3.11, OpenCV, Tkinter, pyzbar, numpy.
- **Camera:** OpenCV `VideoCapture` with `cv2.CAP_DSHOW` on Windows to avoid MSMF `grabFrame` errors.
- **Decoding:** `pyzbar` in a `ThreadPoolExecutor(max_workers=6)` for parallel frame decoding.
- **ROI tracking:** Detects QR code center from the previous frame and crops an 80%-size square around it with 20% padding. Full-frame fallback if ROI tracking fails.
- **RGB Advanced Mode:** Splits frame into R/G/B channels, applies Otsu threshold per channel, decodes each independently.
- **Save dialog:** Tkinter `asksaveasfilename` with cancel handling and auto-reset.
- **HUD:** Live counters: frames analyzed, packets accepted, chunks solved, total k.

### 3.3 HTML5 Phone Receiver (`receiver.html`)
- **Stack:** Pure HTML/JS, no build step. Uses `jsQR` and `fflate` from CDN.
- **Camera:** `getUserMedia` with advanced constraints:
  - `width: { min: 1280, ideal: 1920 }, height: { min: 720, ideal: 1080 }, frameRate: { ideal: 30, min: 15 }`
  - `focusMode: 'continuous'`, `zoom: 2.0` where supported
  - Graceful fallback to basic rear camera if advanced constraints fail
- **Canvas:** Dynamically sized to `video.videoWidth` × `video.videoHeight` on `loadedmetadata`. `imageSmoothingEnabled = false`.
- **Center ROI:** Crops to 80% of min(width, height), centered, with a visual alignment guide.
- **RGB splitting:** `Uint32Array` view over RGBA buffer; thresholds each channel separately into three `ImageData` objects; runs `jsQR` on each plus a raw fallback.
- **Decompression:** `fflate.unzlibSync` for compressed payloads.
- **Download:** `URL.createObjectURL` + `<a download>` trigger.

### 3.4 Android Native Receiver (APK, `com.example.opticalreceiver`)
This is the highest-performance target and the current focus of debugging.

#### 3.4.1 Build System & Dependencies
- **AGP:** 8.1.0
- **Kotlin:** 1.9.0
- **Gradle:** 8.2
- **Java:** 17 (`sourceCompatibility`/`targetCompatibility` = 17, `jvmTarget = '17'`)
- **compileSdk:** 34
- **minSdk:** 24
- **AndroidX:** enabled (`android.useAndroidX=true`, `android.enableJetifier=true`)
- **CameraX:** 1.3.0 (`androidx.camera:camera-core`, `camera-camera2`, `camera-lifecycle`, `camera-view`)
- **ZXing:** 3.5.2 (`com.google.zxing:core`)
- **Coroutines:** `org.jetbrains.kotlinx:kotlinx-coroutines-android`

#### 3.4.2 Camera Pipeline
- **Preview:** `PreviewView` in layout, bound to back camera.
- **Analysis:** `ImageAnalysis` with `STRATEGY_KEEP_ONLY_LATEST` and target resolution `1280×720`.
- **Executor:** Single-thread `Executors.newSingleThreadExecutor()` for analyzer callbacks.
- **Analyzer callback:** Receives `ImageProxy`, increments `frameCounter`, calls `analyzeFrame(imageProxy, frameId)`. **Does not close `imageProxy`** — lifecycle is now managed inside the coroutine.

#### 3.4.3 Frame Processing (`analyzeFrame`)
1. Read `mediaImage` from `imageProxy`. If null or wrong format (`!= YUV_420_888`), close proxy and return.
2. Extract YUV planes and row/pixel strides.
3. Crop center 80% ROI (`roiSize = min(width, height) * 0.8`).
4. Convert YUV → ARGB via standard BT.601 coefficients:
   - `R = Y + 1.13983 * V`
   - `G = Y - 0.39465 * U - 0.58060 * V`
   - `B = Y + 2.03211 * U`
   - Clamp to `[0, 255]`, pack as `(0xFF shl 24) or (R shl 16) or (G shl 8) or B`.
5. Branch to B/W or RGB path.

#### 3.4.4 B/W Decode (`decodeBw`)
- Launched in `CoroutineScope(Dispatchers.Default)`.
- Converts ARGB to luminance `(R+G+B)/3`.
- Builds `RGBLuminanceSource(width, height, luminances)`.
- Binarizes with `HybridBinarizer`.
- Calls `reader.decode(bitmap)` (ZXing `MultiFormatReader`).
- On success, trims text, checks `startsWith("F|")`, calls `handlePacket("BW", frameId, payload)`.
- `finally` block calls `updateHud()` then `imageProxy.close()`.

#### 3.4.5 RGB Decode (`decodeRgbParallel`)
- Launched in `CoroutineScope(Dispatchers.Default)`.
- Creates three `ChannelData` objects with shifts 16, 8, 0 (R, G, B).
- Spawns three child `launch(Dispatchers.Default)` jobs, each running `decodeChannel`.
- `jobs.forEach { it.join() }`.
- Iterates channels; first non-null payload triggers `handlePacket("RGB", frameId, payload)` and `break`.
- `finally` block calls `updateHud()` then `imageProxy.close()`.

#### 3.4.6 Channel Decode (`decodeChannel`)
- Extracts channel via bit shift: `(p shr channel.shift) and 0xFF`.
- Thresholds to 0 or 255 (`value < 127 ? 0 : 255`).
- Builds `RGBLuminanceSource` + `BinaryBitmap(HybridBinarizer)`.
- Calls `reader.decode(bitmap)`.
- On success and `payload.startsWith("F|")`, stores `channel.payload = payload`.

#### 3.4.7 Packet Handling (`handlePacket`)
- Logs raw packet text via `Log.d("QR_DEBUG", ...)`.
- Splits on `|`. Validates `parts.size >= 6`, `parts[0] == "F"`.
- Parses `filename`, `totalK`, `degree`, `indices`, `base64` with `toIntOrNull()` and try/catch.
- Resets `FountainSolver` if file changed or `k` changed.
- Decodes Base64, optionally inflates zlib.
- Launches solver coroutine: `solver.addPacket(indices, data)` → `updateHud()` → `completeTransfer()` if done.

#### 3.4.8 Fountain Solver (`FountainSolver.kt`)
- **Data class `Equation`:** `indices: MutableSet<Int>`, `data: ByteArray`.
- **Internal state:** `MutableList<Equation>`, `ByteArray` for solved chunks, `Mutex` for thread safety.
- **`reset(k)`:** Clears equations and solved array of size `k`.
- **`addPacket(indices, data)`:** Called under `withLock(mutex)`. Appends equation. Runs `peel()` until no more degree-1 equations remain.
- **`peel()`:** Finds equations with `indices.size == 1`, solves that chunk, XORs its bytes into all other equations containing that index, removes it. Repeat.
- **`isInitialized()` / `isComplete()` / `progress()`:** State queries.
- **`getChunk(i)`:** Returns solved chunk or null.

#### 3.4.9 Completion & Save (`completeTransfer`)
- Assembles full Base64 from solved chunks: `chunks.joinToString("") { String(it) }`.
- Base64-decodes the concatenated string.
- Inflates zlib to get original bytes.
- Saves via `MediaStore` (Downloads collection) with original filename.

#### 3.4.10 UI & Threading
- **Layout:** `PreviewView` (full screen), centered alignment `View` (280dp), `hudText` (HUD overlay), `statusText` (status messages).
- **Thread safety:** All `TextView` updates wrapped in `runOnUiThread { ... }`.
- **HUD update:** `updateHud()` called in `finally` of decode coroutines; also called after `solver.addPacket`.
- **Permission:** `CAMERA` requested via `registerForActivityResult`.

#### 3.4.11 Current Known Issues & Fixes Applied
| Issue | Status |
|---|---|
| Gradle sync: `HasConvention` | Fixed (AGP 8.1.0 + Kotlin 1.9.0 + Gradle 8.2) |
| AndroidX not enabled | Fixed (`gradle.properties`) |
| Missing `@mipmap/ic_launcher` | Fixed (removed icon attrs from manifest, cleared build cache) |
| Duplicate `com.example.qrfiles` package | Fixed (deleted legacy dir) |
| 21 compilation errors in `FountainSolver.kt` | Fixed (rewrote with data classes, type-safe `Equation`) |
| `CalledFromWrongThreadException` | Fixed (`runOnUiThread` around all UI updates) |
| Camera stall at 1/146 (`imageProxy` never closed) | Fixed (try/finally in analyzer) |
| App stuck at 0/0 (proxy closed before async decode) | Fixed (moved `imageProxy.close()` into decode coroutine `finally`) |
| Silent packet parsing failures | In progress (added `QR_DEBUG` logging, validation, and logging of drop reasons) |

## 4. File Tree

```
C:\Users\dmcpc\Desktop\QR file transfer 2\
├── index.html                     # Web sender (CDN qrcode-generator, Base64+zlib, fountain)
├── receiver.py                    # Python desktop receiver (OpenCV, pyzbar, Tkinter)
├── receiver.html                  # HTML5 phone receiver (jsQR, fflate, getUserMedia 1080p)
└── android\
    ├── build.gradle               # Root buildscript (AGP 8.1.0, Kotlin 1.9.0)
    ├── settings.gradle            # Root project "QR Files", include ':app'
    ├── gradle.properties          # AndroidX + Jetifier flags
    ├── gradle\wrapper\gradle-wrapper.properties  # Gradle 8.2
    └── app\
        ├── build.gradle           # App module config (compileSdk 34, minSdk 24, deps)
        ├── src\main\
        │   ├── AndroidManifest.xml
        │   ├── res\layout\activity_main.xml
        │   └── java\com\example\opticalreceiver\
        │       ├── MainActivity.kt
        │       └── FountainSolver.kt
```

## 5. Key Technical Decisions
1. **Base64 + zlib** instead of raw binary: eliminates UTF-8 corruption and QR byte-mode issues.
2. **CHUNK_SIZE = 550** (Turbo mode): determined as the sweet spot for 1080p QR readability.
3. **25/55/20 fountain distribution:** 25% degree-1 for fast start, 55% degree-2 for throughput, 20% degree-3+ for recovery.
4. **STRATEGY_KEEP_ONLY_LATEST:** Drops stale frames to keep pipeline moving when decode is slower than capture.
5. **`imageProxy` lifecycle in coroutine:** Critical fix to prevent camera stall.
6. **RGB Advanced Mode as opt-in:** Default B/W for compatibility; RGB enabled only when lighting and camera quality support it.
7. **Three persistent hidden QR objects in RGB sender:** Prevents payload overwriting and ensures each channel has a distinct `packetId`.
8. **Android coroutine concurrency:** 3 parallel channel decoders on `Dispatchers.Default` plus solver on separate coroutine.
9. **`Mutex` in FountainSolver:** Ensures thread-safe equation manipulation when multiple packets arrive concurrently.

## 6. Debug Instrumentation
- **Tag:** `QR_DEBUG` via `Log.d`.
- **Coverage:**
  - Raw B&W text scanned per frame
  - Raw RGB text scanned per channel per frame
  - Prefix mismatch drops
  - `handlePacket` entry with source, frameId, and first 140 chars of raw payload
  - Packet drop reasons: wrong part count, bad prefix, bad k/degree, bad indices, Base64/decode errors
  - Packet acceptance with filename, k, degree, index count

## 7. How to Reproduce / Test
1. **Sender:** Open `index.html` in a browser on the sender device. Select a file, choose speed mode, click Start.
2. **Receiver (Python):** Run `receiver.py`, point webcam at sender screen.
3. **Receiver (HTML5):** Open `receiver.html` on a phone browser, point at sender screen.
4. **Receiver (Android):**
   - Build APK in Android Studio (`Build > Build Bundle(s) / APK(s) > Build APK`).
   - Install on device.
   - Open Logcat filtered to `QR_DEBUG`.
   - Point rear camera at sender screen.
   - Observe raw QR text and packet parse logs.

## 8. Environment
- **OS:** Windows 10 (build 10.0.19045.6466)
- **User:** `C:\Users\dmcpc`
- **Python:** 3.11.15
- **Web:** Chrome/Edge/Firefox with getUserMedia support
- **Android:** Device or emulator with rear camera, API 24+
