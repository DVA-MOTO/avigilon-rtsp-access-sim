from __future__ import annotations

import argparse
import ctypes
import os
import sys
import threading
import tkinter as tk
import webbrowser
from ctypes import wintypes
from pathlib import Path

from orchestrator.supervisor.service_control import control_simulator, get_runtime_status


def resolve_tray_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def resolve_tray_icon_path(app_root: Path) -> Path | None:
    candidates = [
        app_root / "assets" / "tray_icon.ico",
        Path(getattr(sys, "_MEIPASS", app_root)) / "assets" / "tray_icon.ico",
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


class _Win32TrayIcon:
    """Pure Win32 Shell_NotifyIconW system tray icon with custom branded .ico and right-click popup menu."""

    WM_TRAY = 0x0400 + 20
    WM_LBUTTONDBLCLK = 0x0203
    WM_RBUTTONUP = 0x0205
    NIM_ADD = 0x00000000
    NIM_MODIFY = 0x00000001
    NIM_DELETE = 0x00000002
    NIF_MESSAGE = 0x00000001
    NIF_ICON = 0x00000002
    NIF_TIP = 0x00000004
    TPM_RETURNCMD = 0x0100
    TPM_NONOTIFY = 0x0080
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x00000010
    LR_DEFAULTSIZE = 0x00000040

    def __init__(self, icon_path: Path | None, on_open_ui: callable, on_show_win: callable, on_action: callable, on_exit: callable) -> None:
        self._icon_path = icon_path
        self._on_open_ui = on_open_ui
        self._on_show_win = on_show_win
        self._on_action = on_action
        self._on_exit = on_exit
        self._hwnd = 0
        self._u32 = ctypes.windll.user32
        self._k32 = ctypes.windll.kernel32
        self._custom_hicon = self._load_custom_icon()

    def _load_custom_icon(self) -> int:
        if self._icon_path and self._icon_path.is_file():
            hicon = self._u32.LoadImageW(
                None,
                str(self._icon_path),
                self.IMAGE_ICON,
                16,
                16,
                self.LR_LOADFROMFILE,
            )
            if hicon:
                return int(hicon)
        return 0

    def _build_nid(self, tip: str, overall: str) -> ctypes.Structure:
        u32 = self._u32
        if overall == "running" and self._custom_hicon:
            hicon = self._custom_hicon
        else:
            # IDI_APPLICATION=32512, IDI_WARNING=32515, IDI_ERROR=32513
            icon_id = 32512 if overall == "running" else (32515 if overall == "degraded" else 32513)
            hicon = self._custom_hicon or u32.LoadIconW(None, ctypes.c_void_p(icon_id))

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uTimeout", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD),
            ]

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = hicon
        nid.szTip = tip[:127]
        return nid

    def run(self) -> None:
        u32 = self._u32
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        def _wnd_proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == self.WM_TRAY:
                if lparam == self.WM_LBUTTONDBLCLK:
                    self._on_show_win()
                elif lparam == self.WM_RBUTTONUP:
                    menu = u32.CreatePopupMenu()
                    u32.AppendMenuW(menu, 0, 1001, "Open Service Control Window")
                    u32.AppendMenuW(menu, 0, 1002, "Open Simulator Web UI")
                    u32.AppendMenuW(menu, 0x0800, 0, None)
                    u32.AppendMenuW(menu, 0, 1003, "Start All Services")
                    u32.AppendMenuW(menu, 0, 1004, "Restart All Services")
                    u32.AppendMenuW(menu, 0, 1005, "Stop All Services")
                    u32.AppendMenuW(menu, 0x0800, 0, None)
                    u32.AppendMenuW(menu, 0, 1006, "Exit Tray Manager")
                    pt = wintypes.POINT()
                    u32.GetCursorPos(ctypes.byref(pt))
                    u32.SetForegroundWindow(hwnd)
                    cmd = u32.TrackPopupMenu(menu, self.TPM_RETURNCMD | self.TPM_NONOTIFY, pt.x, pt.y, 0, hwnd, None)
                    u32.DestroyMenu(menu)
                    if cmd == 1001: self._on_show_win()
                    elif cmd == 1002: self._on_open_ui()
                    elif cmd == 1003: self._on_action("start")
                    elif cmd == 1004: self._on_action("restart")
                    elif cmd == 1005: self._on_action("stop")
                    elif cmd == 1006: self._on_exit()
            return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._proc_ref = WNDPROC(_wnd_proc)
        hinst = self._k32.GetModuleHandleW(None)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HICON), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
            ]

        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc_ref
        wc.hInstance = hinst
        wc.lpszClassName = "AvigilonSimTrayWnd"
        u32.RegisterClassW(ctypes.byref(wc))
        self._hwnd = u32.CreateWindowExW(0, wc.lpszClassName, "AvigilonSimTray", 0, 0, 0, 0, 0, 0, 0, hinst, None)
        nid = self._build_nid("Avigilon RTSP & Access Simulator", "running")
        ctypes.windll.shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(nid))

        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))

    def update(self, tip: str, overall: str) -> None:
        if self._hwnd:
            nid = self._build_nid(tip, overall)
            ctypes.windll.shell32.Shell_NotifyIconW(self.NIM_MODIFY, ctypes.byref(nid))

    def remove(self) -> None:
        if self._hwnd:
            nid = self._build_nid("", "stopped")
            ctypes.windll.shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(nid))
            self._u32.PostQuitMessage(0)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--elevated-action", choices=["start", "stop", "restart"], default=None)
    parser.add_argument("--app-root", default=None)
    args, _ = parser.parse_known_args()

    app_root = Path(args.app_root).resolve() if args.app_root else resolve_tray_root()

    # Headless elevated execution path triggered by UAC prompt on AvigilonSimTray.exe
    if args.elevated_action:
        control_simulator(app_root, args.elevated_action)
        return

    if sys.platform == "win32":
        _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\AvigilonSimTraySingleInstanceMutex")
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return

    icon_path = resolve_tray_icon_path(app_root)
    root = tk.Tk()
    root.title("Avigilon Simulator - Service Control Manager")
    root.geometry("460x285")
    root.resizable(False, False)
    root.configure(bg="#0b1120")
    if icon_path:
        try:
            root.iconbitmap(default=str(icon_path))
        except Exception:
            pass

    lbl_overall = tk.Label(root, text="Checking services...", font=("Segoe UI", 12, "bold"), fg="#e2e8f0", bg="#0b1120")
    lbl_overall.pack(pady=(14, 4))
    lbl_detail = tk.Label(root, text="", font=("Consolas", 9), fg="#94a3b8", bg="#0b1120", justify="left")
    lbl_detail.pack(pady=(0, 12))
    lbl_busy = tk.Label(root, text="", font=("Segoe UI", 9, "italic"), fg="#38bdf8", bg="#0b1120")
    lbl_busy.pack(pady=(0, 8))

    btns: list[tk.Button] = []

    def _run_action(action: str) -> None:
        for b in btns: b.configure(state="disabled")
        lbl_busy.configure(text=f"Executing '{action.upper()}' on simulator services...")
        def _worker() -> None:
            try:
                control_simulator(app_root, action)
            finally:
                root.after(0, _done)
        def _done() -> None:
            for b in btns: b.configure(state="normal")
            lbl_busy.configure(text="")
            _refresh()
        threading.Thread(target=_worker, daemon=True).start()

    def _open_ui() -> None:
        st = get_runtime_status(app_root)
        webbrowser.open(f"http://127.0.0.1:{st.http_port}")

    row1 = tk.Frame(root, bg="#0b1120"); row1.pack(pady=4)
    for txt, act, bg in [("Start All Services", "start", "#16a34a"), ("Restart All", "restart", "#2563eb"), ("Stop All Services", "stop", "#dc2626")]:
        b = tk.Button(row1, text=txt, width=16, bg=bg, fg="white", relief="flat", pady=6, command=lambda a=act: _run_action(a))
        b.pack(side="left", padx=4); btns.append(b)

    row2 = tk.Frame(root, bg="#0b1120"); row2.pack(pady=6)
    tk.Button(row2, text="Open Web UI", width=22, bg="#1e293b", fg="#e2e8f0", relief="flat", pady=6, command=_open_ui).pack(side="left", padx=4)
    tk.Button(row2, text="Open Logs Folder", width=22, bg="#1e293b", fg="#e2e8f0", relief="flat", pady=6,
              command=lambda: os.startfile(str(app_root / "logs")) if (app_root / "logs").is_dir() else None).pack(side="left", padx=4)

    tray = _Win32TrayIcon(
        icon_path=icon_path,
        on_open_ui=lambda: root.after(0, _open_ui),
        on_show_win=lambda: root.after(0, lambda: (root.deiconify(), root.lift())),
        on_action=lambda a: root.after(0, lambda: _run_action(a)),
        on_exit=lambda: root.after(0, _quit_all),
    )

    def _quit_all() -> None:
        tray.remove()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", root.withdraw)

    def _refresh() -> None:
        st = get_runtime_status(app_root)
        color = "#22c55e" if st.overall == "running" else ("#f59e0b" if st.overall == "degraded" else "#ef4444")
        lbl_overall.configure(text=f"Status: {st.overall.upper()} ({st.mode.upper()} MODE)", fg=color)
        lbl_detail.configure(text=f"MediaMTX Broker : {st.mediamtx_state}\nOrchestrator API: {st.orchestrator_state}\nActive Ports    : Web UI TCP {st.http_port} | RTSP TCP {st.rtsp_port}")
        tray.update(f"Avigilon Simulator: {st.overall.upper()} (HTTP {st.http_port})", st.overall)
        root.after(3000, _refresh)

    threading.Thread(target=tray.run, daemon=True).start()
    _refresh()
    root.mainloop()


if __name__ == "__main__":
    main()