from __future__ import annotations
import ctypes
import http.server
import logging
import mimetypes
import os
import platform
import socketserver
import sys
import threading
from ctypes import wintypes
from urllib.parse import unquote, urlsplit
from pathlib import Path

import webview
from backend.api import BortehAPI
from backend.store import data_dir

ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
FRONTEND = ROOT / 'frontend'
ASSETS = ROOT / 'assets'
LOG_DIR = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Borteh_001_Desktop_2' / 'logs'
LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=LOG_DIR / 'application.log', level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

class QuietHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == '/':
            target = FRONTEND / 'index.html'
        elif path.startswith('/assets/'):
            target = ASSETS / path[len('/assets/'):]
        elif path.startswith('/uploads/'):
            target = data_dir() / path.lstrip('/')
        elif path.startswith('/'):
            target = FRONTEND / path.lstrip('/')
        else:
            self.send_error(404); return
        try:
            target = target.resolve()
            front_root = FRONTEND.resolve()
            assets_root = ASSETS.resolve()
            upload_root = (data_dir() / 'uploads').resolve()
            if not (target.is_relative_to(front_root) or target.is_relative_to(assets_root) or target.is_relative_to(upload_root)):
                self.send_error(403); return
            if not target.is_file():
                self.send_error(404); return
            data = target.read_bytes()
            content_type = mimetypes.guess_type(str(target))[0] or 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:
            logging.exception('Static file request failed: %s', exc)
            self.send_error(500)

    def log_message(self, *_args):
        return

class LocalServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def set_windows_app_identity():
    if platform.system() == 'Windows':
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Borteh001.BusinessSuite.Desktop.2')
        except Exception:
            logging.exception('Could not set Windows application identity')


def apply_windows_icon():
    """Set the Borteh logo as the native taskbar/window icon."""
    icon = ASSETS / 'borteh.ico'
    if platform.system() != 'Windows' or not icon.exists():
        return
    try:
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        IMAGE_ICON, LR_LOADFROMFILE, WM_SETICON = 1, 0x0010, 0x0080
        ICON_SMALL, ICON_BIG = 0, 1
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        small_icon = user32.LoadImageW(None, str(icon), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        large_icon = user32.LoadImageW(None, str(icon), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        enum_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        process_id = os.getpid()
        def visit(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != process_id:
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(length + 2)
            user32.GetWindowTextW(hwnd, title, len(title))
            if 'Borteh_001' in title.value:
                if large_icon:
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, large_icon)
                if small_icon:
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, small_icon)
                return False
            return True
        callback = enum_type(visit)
        user32.EnumWindows(callback, 0)
    except Exception:
        logging.exception('Could not apply the Borteh desktop icon')


def main():
    set_windows_app_identity()
    api = BortehAPI()
    server = LocalServer(('127.0.0.1', 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, name='BortehLocalUI', daemon=True)
    thread.start()
    host, port = server.server_address
    url = f'http://{host}:{port}/'
    logging.info('Starting Borteh_001 Desktop 4.0.0 at %s', url)
    window = webview.create_window(
        'Borteh_001 Business Suite', url=url, js_api=api,
        width=1510, height=940, min_size=(1120, 720),
        background_color='#111827', text_select=True,
        easy_drag=False, confirm_close=True,
    )
    window.events.shown += apply_windows_icon
    def shutdown():
        logging.info('Desktop window closed')
        try:
            server.shutdown(); server.server_close()
        except Exception:
            pass
    window.events.closed += shutdown
    try:
        webview.start(debug=False, private_mode=False, storage_path=str((Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Borteh_001_Desktop_2' / 'webview').resolve()))
    except TypeError:
        webview.start(debug=False)
    finally:
        shutdown()

if __name__ == '__main__':
    main()
