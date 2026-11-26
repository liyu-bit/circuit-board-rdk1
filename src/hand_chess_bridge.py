"""One-page hand chess trial. Camera starts only when requested in the page."""
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import cv2
import numpy as np
from mvp_spatial_hand_test import SpatialCalibration, StrictDiagnosticTracker

ROOT = Path(__file__).resolve().parent
calib = SpatialCalibration(str(ROOT / 'hand_chess_calibration.json'))
# Every new session asks for explicit calibration of the printed/drawn rectangle.
calib.H = calib.H_inv = None
state = {'detected': False, 'status': '等待开启相机', 'camera_name': '未开启'}
last_frame = 0.0
preview = b''
worker = None
lock = threading.Lock()
stopping = threading.Event()
preferred_cam_idx = 1
current_cam_info = {'name': '未开启', 'index': 1}
pinch_closed = False
click_serial = 0
last_click = None
session_id = uuid.uuid4().hex

def open_camera(target_idx=None):
    global current_cam_info
    target = target_idx if target_idx is not None else preferred_cam_idx
    # 优先指定 DirectShow 后端打开设备，设备 1 为 Iriun Webcam，设备 0 为笔记本内置摄像头
    order = [target]  # Honor the selected camera; do not silently use the built-in camera.
    for idx in order:
        desc_name = "Iriun Webcam" if idx == 1 else "内置摄像头"
        for backend, b_str in [(cv2.CAP_DSHOW, "DirectShow"), (None, "Default")]:
            try:
                cap = cv2.VideoCapture(idx, backend) if backend is not None else cv2.VideoCapture(idx)
                if cap.isOpened():
                    # 预读预热几帧，确保从硬件或虚拟驱动拿到有效帧
                    valid = False
                    for _ in range(6):
                        ok, test_frame = cap.read()
                        if ok and test_frame is not None:
                            valid = True
                        time.sleep(0.04)
                    if valid:
                        current_cam_info = {'name': f"{desc_name} ({b_str})", 'index': idx}
                        print(f"[INFO] 成功连接摄像头: {desc_name} (索引 {idx}, 后端 {b_str}, 帧均值 {test_frame.mean():.1f})", flush=True)
                        return cap, current_cam_info['name']
                cap.release()
            except Exception as e:
                print(f"[WARN] 尝试 {desc_name} ({b_str}) 失败: {e}", flush=True)
    return None, None

def stop_camera():
    global worker, pinch_closed
    stopping.set()
    if worker is not None and worker.is_alive():
        worker.join(timeout=2.0)
    if worker is not None and worker.is_alive():
        raise ValueError('摄像头仍在退出，请稍后重试')
    worker = None
    stopping.clear()
    with lock:
        pinch_closed = False

def start_camera(target_idx=None):
    global preferred_cam_idx, worker
    if target_idx is not None:
        preferred_cam_idx = target_idx
    stop_camera()
    worker = threading.Thread(target=camera_loop, daemon=True)
    worker.start()

def camera_loop():
    global state, last_frame, preview, click_serial, last_click, pinch_closed
    cap = tracker = None
    try:
        state = {'detected': False, 'status': '正在连接摄像头...', 'camera_name': '连接中'}
        cap, cam_name = open_camera()
        if cap is None:
            raise RuntimeError('无法打开摄像头，请确保手机端 Iriun Webcam 已连接并重试')
        tracker = StrictDiagnosticTracker(calib)
        if 'MEDIAPIPE' not in tracker.modes:
            raise RuntimeError('MediaPipe 不可用，暂不启用肤色识别')
        tracker.mode = 'MEDIAPIPE'
        while not stopping.is_set():
            ok, raw = cap.read()
            if not ok or raw is None:
                raise RuntimeError('摄像头断流，请重新连接后重试')
            frame = cv2.resize(raw, (640, 480))
            is_black = bool(frame.mean() < 2.0)
            if is_black:
                cv2.putText(frame, "Iriun 无画面输出: 请确保手机 App 在前台运行", (20, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            tip = tracker.track(frame) if not is_black else None
            with lock:
                ratio = tracker.pinch_ratio if tip is not None else None
                # ponytail: palm-normalized 2D distance needs tuning against the actual camera angle.
                if ratio is None or ratio >= 0.50:
                    pinch_closed = False
                elif ratio <= 0.32 and not pinch_closed:
                    pinch_closed = True
                    if calib.is_calibrated():
                        tu, tv = calib.cam_to_norm(*tip)
                    else:
                        tu, tv = float('nan'), float('nan')
                    if np.isfinite(tu) and np.isfinite(tv) and -.12 <= tu <= 1.12 and -.12 <= tv <= 1.12:
                        click_serial += 1
                        last_click = {'id':click_serial,'u':tu,'v':tv,'at':time.monotonic()}
                packet = {
                    'detected': False,
                    'status': '已连接',
                    'calibrated': calib.is_calibrated(),
                    'camera_name': current_cam_info['name'],
                    'camera_index': current_cam_info['index'],
                    'pinch_closed':pinch_closed,
                    'pinch_ratio':ratio,
                    'session_id':session_id
                }
                if is_black:
                    packet['status'] = '等待手机画面传输'
                elif calib.is_calibrated():
                    if tip is not None:
                        u, v = calib.cam_to_norm(*tip)
                        if np.isfinite(u) and np.isfinite(v) and -.12 <= u <= 1.12 and -.12 <= v <= 1.12:
                            col, row = int(np.clip(round(u*8),0,8)), int(np.clip(round(v*9),0,9))
                            packet.update(detected=True, u=u, v=v, col=col, row=row,
                                          snapped=bool(np.hypot(np.clip(u*8,0,8)-col,np.clip(v*9,0,9)-row) < .55))
                    for c in range(9):
                        cv2.line(frame, calib.norm_to_cam(c/8,0), calib.norm_to_cam(c/8,1), (0,150,0),1)
                    for r in range(10):
                        cv2.line(frame, calib.norm_to_cam(0,r/9), calib.norm_to_cam(1,r/9), (0,150,0),1)
                if tip is not None:
                    cv2.circle(frame, tip, 6, (0,0,255), -1)
                ok, jpg = cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,80])
                if ok:
                    preview = jpg.tobytes()
                state = packet
                last_frame = time.monotonic()
    except Exception as exc:
        state = {'detected': False, 'status': str(exc), 'camera_name': current_cam_info.get('name', '错误')}
    finally:
        if cap is not None: cap.release()
        if tracker is not None and hasattr(tracker,'hands'): tracker.hands.close()


def validate_corners(points):
    pts = np.asarray(points, dtype=np.float32)
    if pts.shape != (4,2) or not np.isfinite(pts).all():
        raise ValueError('需要四个有效角点')
    if (pts < 0).any() or (pts[:,0] >= 640).any() or (pts[:,1] >= 480).any():
        raise ValueError('角点必须在相机画面内')
    if not cv2.isContourConvex(pts) or cv2.contourArea(pts,oriented=True) <= 1000:
        raise ValueError('请按左上、右上、右下、左下依次点击边框四角')
    return pts.tolist()


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime='application/json; charset=utf-8', code=200):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        try: self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError): pass

    def do_GET(self):
        route = self.path.split('?')[0]
        if route == '/hand':
            with lock:
                data = dict(state)
                data['session_id'] = session_id
                if last_click is not None:
                    data['pinch'] = {**last_click, 'age':time.monotonic()-last_click['at']}
            if time.monotonic()-last_frame > .5:
                data['detected'] = False
                data.pop('pinch',None)
            self.reply(json.dumps(data,ensure_ascii=False).encode())
        elif route == '/camera.jpg':
            with lock: data = preview
            self.reply(data,'image/jpeg',200 if data else 503)
        elif route in ('/hand_chess_input.js','/hand_chess_paper.html'):
            mime = 'application/javascript' if route.endswith('.js') else 'text/html'
            self.reply((ROOT/route[1:]).read_bytes(),mime+'; charset=utf-8')
        elif route == '/':
            html=(ROOT/'stage5_hologram_chess.html').read_text(encoding='utf-8-sig')
            self.reply(html.replace('</body>','<script src="/hand_chess_input.js"></script></body>').encode(),'text/html; charset=utf-8')
        else: self.send_error(404)

    def do_POST(self):
        global preferred_cam_idx, pinch_closed
        try:
            if self.path == '/start' or self.path == '/retry':
                start_camera()
            elif self.path == '/switch':
                new_idx = 0 if preferred_cam_idx == 1 else 1
                start_camera(new_idx)
            elif self.path == '/calibrate':
                size=int(self.headers.get('Content-Length','0'))
                if not 0 < size <= 2048: raise ValueError('无效标定数据')
                points=validate_corners(json.loads(self.rfile.read(size)))
                with lock:
                    calib.update_corners(points)
                    pinch_closed = False
            else:
                self.send_error(404)
                return
            self.reply(b'{"ok":true}')
        except (ValueError,TypeError,KeyError,cv2.error) as exc:
            self.reply(json.dumps({'error':str(exc)},ensure_ascii=False).encode(),code=400)

    def log_message(self,*_): pass

if __name__ == '__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    print('Ready: http://127.0.0.1:8765/ (camera off until requested)',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        stopping.set()
        if worker: worker.join(timeout=3)
        server.server_close()
