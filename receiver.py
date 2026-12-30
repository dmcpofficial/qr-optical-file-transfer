import base64
import queue
import threading
import time
import zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog
from pyzbar.pyzbar import ZBarSymbol, decode

class FrameGrabber(threading.Thread):
    def __init__(self, src=0):
        super().__init__(daemon=True)
        self.cap = cv2.VideoCapture(src, cv2.CAP_DSHOW)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 800)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 600)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.q = queue.Queue(maxsize=1)
        self.running = True

    def run(self):
        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                continue
            if not self.q.empty():
                try:
                    self.q.get_nowait()
                except queue.Empty:
                    pass
            self.q.put(frame)

    def read(self, timeout=0.5):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None

    def release(self):
        self.running = False
        self.cap.release()

def xor_bytes(b1: bytes, b2: bytes) -> bytes:
    """XOR two byte arrays together using min-length to avoid null-padding corruption."""
    length = min(len(b1), len(b2))
    return bytes(x ^ y for x, y in zip(b1[:length], b2[:length]))

class FountainSolver:
    def __init__(self, total_k):
        self.k = total_k
        self.solved = {}  # index -> raw Base64 string
        self.equations = []  # list of (set(indices), raw_bytes)
        self.lock = threading.Lock()

    def is_complete(self):
        return len(self.solved) == self.k

    def add_packet(self, indices: set, data_bytes: bytes):
        with self.lock:
            if self.is_complete():
                return

            # Simplify incoming packet using already solved chunks
            for idx in list(indices):
                if idx in self.solved:
                    indices.remove(idx)
                    data_bytes = xor_bytes(data_bytes, self.solved[idx].encode('latin1'))

            if not indices:
                return

            if len(indices) == 1:
                idx = indices.pop()
                self.register_solved(idx, data_bytes.decode('latin1'))
            else:
                self.equations.append((indices, data_bytes))

    def register_solved(self, idx: int, value: str):
        if idx in self.solved:
            return

        # BFS ripple peeling so cascading degree-1 equations never overwrite each other
        pending = deque([(idx, value)])
        while pending:
            cur_idx, cur_val = pending.popleft()
            if cur_idx in self.solved:
                continue
            self.solved[cur_idx] = cur_val
            cur_bytes = cur_val.encode('latin1')

            new_equations = []
            for indices, data_bytes in self.equations:
                if cur_idx in indices:
                    indices.remove(cur_idx)
                    data_bytes = xor_bytes(data_bytes, cur_bytes)

                if len(indices) == 1:
                    solved_idx = indices.pop()
                    if solved_idx not in self.solved:
                        pending.append((solved_idx, data_bytes.decode('latin1')))
                elif len(indices) > 1:
                    new_equations.append((indices, data_bytes))
            self.equations = new_equations


def process_frame(roi):
    return decode(roi, symbols=[ZBarSymbol.QRCODE])

def main():
    root = tk.Tk()
    root.withdraw()  # Hide root tkinter window

    grabber = FrameGrabber(0)
    grabber.start()

    executor = ThreadPoolExecutor(max_workers=6)
    pending_futures = []

    solver = None
    total_k = None
    filename = "downloaded_file"
    start_time = None
    bytes_received = 0
    save_complete = False
    tracked_bbox = None
    roi_offset = (0, 0)
    last_transfer_stats = None

    print("[*] High-Speed B/W Receiver active. Point webcam at QR code stream...")

    while True:
        frame = grabber.read()
        if frame is None:
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            continue
        h, w, _ = frame.shape

        # Dynamic ROI Tracking
        submit_target = frame
        current_offset = (0, 0)
        if tracked_bbox is not None:
            x, y, bw, bh = tracked_bbox
            margin_w = int(bw * 0.2)
            margin_h = int(bh * 0.2)
            rx1 = max(0, x - margin_w)
            ry1 = max(0, y - margin_h)
            rx2 = min(w, x + bw + margin_w)
            ry2 = min(h, y + bh + margin_h)
            roi = frame[ry1:ry2, rx1:rx2]
            if roi.size:
                submit_target = roi
                current_offset = (rx1, ry1)

        # Dispatch decode jobs to worker pool if idle
        if not pending_futures:
            pending_futures = [executor.submit(process_frame, submit_target)]

        # Process completed decode jobs
        for future in pending_futures[:]:
            if future.done():
                try:
                    decoded_objs = future.result()
                except Exception:
                    decoded_objs = []
                pending_futures.remove(future)

                if not decoded_objs:
                    tracked_bbox = None

                for obj in decoded_objs:
                    try:
                        payload = obj.data.decode("utf-8", errors="replace")
                        if not isinstance(payload, str):
                            continue
                        if not payload.startswith("F|"):
                            continue

                        parts = payload.split("|")
                        if len(parts) < 6:
                            continue

                        base64_payload = parts[1:-4]
                        if not base64_payload:
                            continue
                        base64_payload = "|".join(base64_payload).replace("\x01", "|")

                        current_filename = parts[-4]
                        current_total_k = parts[-3]
                        degree_raw = parts[-2]
                        indices_raw = parts[-1]

                        try:
                            k = int(current_total_k)
                            degree = int(degree_raw)
                            indices = set(map(int, indices_raw.split(",")))
                        except Exception:
                            continue

                        if solver is None:
                            total_k = k
                            filename = current_filename
                            solver = FountainSolver(total_k)
                            start_time = time.time()

                        # Store all packets as raw base64 bytes; decode once during assembly.
                        data_bytes = base64_payload.encode('latin1')
                        bytes_received += len(data_bytes)
                        solver.add_packet(indices, data_bytes)

                        # Update tracked bbox from detected QR
                        if obj.rect:
                            bx, by, bw, bh = obj.rect
                            tracked_bbox = (bx + current_offset[0], by + current_offset[1], bw, bh)
                        elif obj.polygon:
                            xs = [int(p.x) + current_offset[0] for p in obj.polygon]
                            ys = [int(p.y) + current_offset[1] for p in obj.polygon]
                            tracked_bbox = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

                        # Draw green bounding polygon around detected QR
                        if obj.polygon:
                            pts = np.array([[(int(p.x + current_offset[0]), int(p.y + current_offset[1])) for p in obj.polygon]], dtype=np.int32)
                            cv2.polylines(frame, pts, True, (0, 255, 0), 2)
                    except Exception:
                        pass

        # Progress HUD Overlay
        if solver and not save_complete:
            solved_count = len(solver.solved)
            pct = (solved_count / total_k) * 100
            elapsed = max(0.001, time.time() - start_time)
            speed_kbs = (bytes_received / 1024) / elapsed

            mode_text = "MODE: B/W"
            hud1 = mode_text
            hud2 = f"FOUNTAIN SOLVER: {solved_count}/{total_k} ({pct:.1f}%) | {elapsed:.1f}s | {speed_kbs:.1f} KB/s"
            cv2.putText(frame, hud1, (30, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 0), 2)
            cv2.putText(frame, hud2, (30, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 0), 2)

            # Reconstruct and Prompt File Save
            if solver.is_complete():
                elapsed_transfer = max(0.001, time.time() - start_time)
                save_complete = True
                print("\n[+] All chunks solved via Fountain Decoder! Opening Save Dialog...")

                try:
                    full_b64 = "".join([solver.solved[i] for i in range(total_k)])
                    full_b64 = "".join(c for c in full_b64 if c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=")
                    padding = 4 - len(full_b64) % 4
                    if padding < 4:
                        full_b64_padded = full_b64 + "=" * padding
                    else:
                        full_b64_padded = full_b64
                    compressed_bytes = base64.b64decode(full_b64_padded)
                    raw_data = zlib.decompress(compressed_bytes)

                    last_transfer_stats = (
                        filename,
                        total_k,
                        len(raw_data),
                        elapsed_transfer,
                        bytes_received,
                    )

                    save_path = filedialog.asksaveasfilename(
                        initialfile=filename,
                        title="Save Received File As"
                    )

                    if save_path:
                        with open(save_path, "wb") as f:
                            f.write(raw_data)
                        print(f"[SUCCESS] Saved {len(raw_data)} bytes to {save_path}")
                    else:
                        print("[-] Save cancelled by user.")
                except Exception as e:
                    print(f"[ERROR] Assembly failed: {e}")

        if save_complete:
            cv2.putText(frame, "TRANSFER COMPLETE (Press 'R' to Reset)", 
                        (30, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
            if last_transfer_stats is not None:
                fname, total_k_val, saved_bytes, elapsed_time, rx_bytes = last_transfer_stats
            else:
                fname = filename
                total_k_val = total_k
                saved_bytes = sum(len(solver.solved[i]) for i in solver.solved) if solver else 0
                elapsed_time = max(0.001, time.time() - start_time) if start_time else 0.001
                rx_bytes = bytes_received
            speed_avg_kbps = saved_bytes / max(0.001, elapsed_time) / 1024.0
            stats_text = f"FILE: {fname} | SIZE: {saved_bytes} bytes | CHUNKS: {total_k_val} | TIME: {elapsed_time:.1f}s | AVG: {speed_avg_kbps:.1f} KB/s"
            cv2.putText(frame, stats_text, 
                        (30, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)

        # Center alignment guide
        guide_size = 180
        gx1 = int(w / 2 - guide_size / 2)
        gy1 = int(h / 2 - guide_size / 2)
        gx2 = gx1 + guide_size
        gy2 = gy1 + guide_size
        cv2.rectangle(frame, (gx1, gy1), (gx2, gy2), (255, 255, 255), 1)
        cv2.putText(frame, "ALIGN QR CODE HERE", (gx1, gy1 - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        cv2.imshow("High-Speed Optical Receiver", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('r'):
            solver = None
            total_k = None
            bytes_received = 0
            start_time = None
            save_complete = False
            tracked_bbox = None
            pending_futures = []
            last_transfer_stats = None

    grabber.release()
    executor.shutdown(wait=False)
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
