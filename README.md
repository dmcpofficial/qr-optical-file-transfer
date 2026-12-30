<div align="center">

# QR Optical File Transfer (Fountain Codes)

### Air-Gapped File Transfer over Animated QR Streams (WIP)

[![Python CI](https://img.shields.io/github/actions/workflow/status/dmcpofficial/qr-optical-file-transfer/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=Tests)](https://github.com/dmcpofficial/qr-optical-file-transfer/actions/workflows/ci.yml)
[![Status: WIP](https://img.shields.io/badge/Status-Work%20In%20Progress-F59E0B?style=for-the-badge)](README.md)
[![Fountain Codes](https://img.shields.io/badge/FEC-LT%20Fountain%20XOR-38BDF8?style=for-the-badge)](PROJECT_TECHNICAL_DETAILS.md)
[![Zero-Network](https://img.shields.io/badge/Transport-Air--Gap%20Optical-10B981?style=for-the-badge)](index.html)

<p align="center">
  <strong>Move files across completely air-gapped devices using animated QR codes, zlib compression, and order-independent Fountain erasure coding.</strong>
</p>

[Architecture](#-architecture) •
[Optimizations Applied](#-recent-optimizations--fixes) •
[Quick Start](#-quick-start) •
[Next Session Roadmap](#-next-session-roadmap-wip)

</div>

---

## 🏗️ Architecture

```mermaid
flowchart LR
    File["Source File"] --> Comp["zlib + Base64 Chunking<br/>(550 chars/chunk)"]
    Comp --> Fountain["Fountain Encoder<br/>(25% Deg-1 / 55% Deg-2 / 20% Deg-3)"]
    Fountain --> Sender["Web QR Sender<br/>(index.html)"]
    Sender -- "Screen -> Camera" --> PyRx["Python Desktop Receiver<br/>(receiver.py — OpenCV + pyzbar)"]
    Sender -- "Screen -> Phone Cam" --> WebRx["HTML5 Phone Receiver<br/>(receiver.html — jsQR + fflate)"]
    PyRx --> Solver["BFS Ripple-Peeling FountainSolver"]
    WebRx --> Solver
    Solver --> Out["Reassembled Original File"]
```

---

## ⚡ Recent Optimizations & Fixes

- **Fixed Critical `pyzbar` Crash (`receiver.py`):** Imported `ZBarSymbol` directly (`from pyzbar.pyzbar import ZBarSymbol, decode`) to fix silent `NameError` failures on every decoded frame.
- **Fixed Cascading Fountain Peeling (`receiver.py`, `receiver.html`):** Rewrote `register_solved` / `registerSolved` to use a proper BFS queue so multiple simultaneous degree-1 solves never drop pending equations.
- **Optimized QR Rendering (`index.html`):** Reused a single hidden `QRCode` instance instead of recreating DOM nodes every frame (25 FPS in Turbo mode), snapped pixel edges with `imageSmoothingEnabled = false`, and chunked Base64 encoding to eliminate $O(n^2)$ string concatenation.
- **Optimized Phone Scanner (`receiver.html`):** Fixed camera stream variable shadowing so tracks properly stop on completion, aligned XOR truncation to `Math.min` (preventing null-byte corruption on short final chunks), removed HUD strokes from the decode canvas, and switched to fast 1-pass B/W `jsQR` with reusable RGB buffers.
- **HUD & Shutdown Fixes (`receiver.py`):** Added read timeouts to `FrameGrabber` so quitting never blocks, and fixed completion HUD reporting actual byte size instead of chunk count.

---

## 🚀 Quick Start

### 1. Start the Sender
Open [index.html](index.html) in any modern browser, select a file, choose a speed (`Slow` / `Medium` / `Fast` / `Turbo`), and click **Start Transfer**.

### 2. Receive on Desktop (Python)
```bash
pip install -r requirements.txt
python receiver.py
```

### 3. Receive on Phone (HTML5)
Serve [receiver.html](receiver.html) over HTTPS or `localhost`, tap **Start Scanner**, and point the rear camera at the QR stream.

### 4. Run Tests
```bash
python -m unittest discover -s tests -v
```

For full protocol specifications and Android CameraX notes, see [PROJECT_TECHNICAL_DETAILS.md](PROJECT_TECHNICAL_DETAILS.md).

---

## 🗺️ Next Session Roadmap (WIP)

> Saved as a clean checkpoint — remaining work planned for future sessions:

- [ ] Add optional RGB 3-channel UI toggle to `index.html` and `receiver.html`
- [ ] Add per-file SHA-256 checksum header for end-to-end integrity verification
- [ ] Pad final short chunk cleanly so degree-2/3 XOR packets can include the last chunk safely
- [ ] Integrate / verify Android CameraX receiver module
