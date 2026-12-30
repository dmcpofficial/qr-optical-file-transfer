<div align="center">

<img src="docs/images/banner.svg" alt="QR Optical File Transfer Banner" width="100%" />

<br/><br/>

[![CI](https://github.com/dmcpofficial/qr-optical-file-transfer/actions/workflows/ci.yml/badge.svg)](https://github.com/dmcpofficial/qr-optical-file-transfer/actions/workflows/ci.yml)
![Status](https://img.shields.io/badge/Status-v0.1.0_WIP-F59E0B?style=flat-square)
[![Author](https://img.shields.io/badge/Created_by-Pasindu_Dissanayaka_(@dmcpofficial)-18181B?style=flat-square&logo=github&logoColor=white)](https://github.com/dmcpofficial)
![License](https://img.shields.io/badge/License-MIT-10B981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FEC](https://img.shields.io/badge/FEC-LT_Fountain_XOR-38BDF8?style=flat-square)
![Transport](https://img.shields.io/badge/Transport-Air--Gap_Optical-8B5CF6?style=flat-square)

<p>
  <strong>Air-gapped optical file transfer over animated QR streams</strong> combining <code>zlib</code> compression, Base64 chunking, and <strong>order-independent Fountain XOR erasure coding</strong> across a Web Sender, Python Desktop Receiver, and HTML5 Mobile Receiver.
</p>

<p>
  <a href="#system-architecture">Architecture</a> &bull;
  <a href="#recent-optimizations--fixes">Optimizations</a> &bull;
  <a href="#quick-start-installation">Quick Start</a> &bull;
  <a href="PROJECT_TECHNICAL_DETAILS.md">Technical Spec</a> &bull;
  <a href="CHANGELOG.md">Changelog</a> &bull;
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

</div>

---

## Table of Contents

1. [System Architecture](#system-architecture)
2. [Recent Optimizations & Fixes](#recent-optimizations--fixes)
3. [Quick Start Installation](#quick-start-installation)
4. [Project Structure](#project-structure)
5. [Next Session Roadmap (WIP)](#next-session-roadmap-wip)
6. [About Me & Credits](#about-me--credits)

---

## System Architecture

```mermaid
flowchart LR
    File["Source File"] --> Comp["zlib + Base64 Chunking<br/>(550 chars/chunk)"]
    Comp --> Fountain["Fountain Encoder<br/>(25% Deg-1 / 55% Deg-2 / 20% Deg-3)"]
    Fountain --> Sender["Web QR Sender<br/>(index.html)"]
    Sender -- "Screen -> Webcam" --> PyRx["Python Desktop Receiver<br/>(receiver.py — OpenCV + pyzbar)"]
    Sender -- "Screen -> Phone Cam" --> WebRx["HTML5 Phone Receiver<br/>(receiver.html — jsQR + fflate)"]
    PyRx --> Solver["BFS Ripple-Peeling FountainSolver"]
    WebRx --> Solver
    Solver --> Out["Reassembled Original File"]
```

---

## Recent Optimizations & Fixes

| Component | Improvement | Impact |
| :--- | :--- | :--- |
| **Desktop Receiver (`receiver.py`)** | Fixed `NameError: name 'pyzbar' is not defined` (`from pyzbar.pyzbar import ZBarSymbol, decode`) & fixed HUD size display | Restored QR decoding on every frame + accurate byte count |
| **Fountain Solver (`receiver.py`, `receiver.html`)** | Rewrote `register_solved` / `registerSolved` with BFS queue ripple peeling | Cascading multi-equation solves no longer drop pending chunks |
| **Web Sender (`index.html`)** | Reused single persistent `QRCode` instance, snapped pixel edges (`imageSmoothingEnabled = false`), chunked Base64 encoding | Eliminated 25×/s DOM GC churn & blurry QR anti-aliasing |
| **Phone Receiver (`receiver.html`)** | Fixed `stream` shadowing (properly stops camera), aligned XOR to `Math.min`, removed HUD strokes from decode canvas, fast 1-pass B/W `jsQR` | Higher mobile FPS, clean camera release, zero null-padding corruption |
| **Privacy & Tests** | Added `tests/test_fountain.py`, `.gitignore` (`airgap_*`), and GitHub Actions CI | Verified cascading fountain recovery + clean public repo |

---

## Quick Start Installation

### 1. Launch Web Sender
Open [index.html](index.html) in any modern browser, pick a file, choose a speed (`Slow` / `Medium` / `Fast` / `Turbo`), and click **Start Transfer**.

### 2. Receive on Desktop (Python)
```bash
git clone https://github.com/dmcpofficial/qr-optical-file-transfer.git
cd qr-optical-file-transfer
pip install -r requirements.txt
python receiver.py
```

### 3. Receive on Phone (HTML5)
Serve [receiver.html](receiver.html) over HTTPS or `localhost`, tap **Start Scanner**, and point the rear camera at the QR stream.

### 4. Run Tests
```bash
python -m unittest discover -s tests -v
```

For full protocol specifications and Android CameraX architecture notes, see [PROJECT_TECHNICAL_DETAILS.md](PROJECT_TECHNICAL_DETAILS.md).

---

## Project Structure

```text
qr-optical-file-transfer/
├── index.html                     # Web QR Fountain Sender (fflate + qrcodejs)
├── receiver.py                    # Python OpenCV + pyzbar Desktop Receiver
├── receiver.html                  # HTML5 Mobile Browser Receiver (jsQR + fflate)
├── PROJECT_TECHNICAL_DETAILS.md   # Deep protocol, RGB mode & Android CameraX spec
├── requirements.txt               # Python desktop dependencies
├── tests/test_fountain.py         # Cascading BFS FountainSolver & XOR unit tests
└── .github/workflows/ci.yml       # Python 3.11–3.12 CI with libzbar0
```

---

## Next Session Roadmap (WIP)

> Saved as a clean, tested WIP checkpoint to continue in the next session.

- [ ] Add opt-in RGB 3-channel UI toggle to `index.html` and `receiver.html`
- [ ] Add per-file SHA-256 checksum header for end-to-end integrity verification
- [ ] Pad final short chunk cleanly so degree-2/3 XOR packets can include the last chunk safely
- [ ] Integrate & verify the Android CameraX native receiver module

---

## About Me & Credits

> **Pasindu Dissanayaka** ([`@dmcpofficial`](https://github.com/dmcpofficial)) — Creator & Lead Developer of **QR Optical File Transfer**.

| Role | Creator | Profile |
| :--- | :--- | :--- |
| **Creator & Developer** | **Pasindu Dissanayaka** | [![GitHub](https://img.shields.io/badge/GitHub-@dmcpofficial-18181B?style=flat-square&logo=github&logoColor=white)](https://github.com/dmcpofficial) |

---

## License

Released under the [MIT License](LICENSE) &copy; 2026 **Pasindu Dissanayaka (`@dmcpofficial`)**. See [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

<div align="center">
Designed &amp; built with care by <a href="https://github.com/dmcpofficial"><strong>Pasindu Dissanayaka (@dmcpofficial)</strong></a> &bull; Air-gapped optical data transfer.
</div>
