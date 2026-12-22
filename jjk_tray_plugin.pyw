"""Windows System Tray Quick-Launch Plugin for JJK Desktop Pets (Sukuna + Gojo + Mahoraga).

Lives in the Windows taskbar notification area (right next to the sound/volume icon).
- Left-click icon: Launch all 3 desktop pets at once (Sukuna, Gojo, Mahoraga)!
- Right-click icon: Context menu to launch all 3, launch individually, or exit tray plugin.
Pure Win32 ctypes (zero extra dependencies beyond stdlib).
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ICO_PATH = os.path.join(BASE_DIR, "jjk_tray.ico")

# Win32 Constants
WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205

NIM_ADD = 0x00000000
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010
LR_DEFAULTSIZE = 0x00000040
IDI_APPLICATION = 32512

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_LEFTALIGN = 0x0000
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080

CMD_LAUNCH_ALL = 1001
CMD_LAUNCH_SUKUNA = 1002
CMD_LAUNCH_GOJO = 1003
CMD_LAUNCH_MAHORAGA = 1004
CMD_EXIT = 1099

user32 = ctypes.windll.user32
shell32 = ctypes.windll.shell32
kernel32 = ctypes.windll.kernel32

# Explicit 64-bit safe argtypes/restypes
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.LoadIconW.restype = wintypes.HANDLE
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.AppendMenuW.restype = wintypes.BOOL
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
user32.TrackPopupMenu.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
    ]


def _pythonw_exe() -> str:
    py = sys.executable
    pyw = py.replace("python.exe", "pythonw.exe")
    return pyw if os.path.exists(pyw) else py


def launch_pet(folder: str) -> None:
    script = os.path.join(BASE_DIR, folder, "main.py")
    if not os.path.exists(script):
        return
    try:
        subprocess.Popen([_pythonw_exe(), script], cwd=os.path.join(BASE_DIR, folder))
    except Exception:
        pass


def launch_all_three() -> None:
    def _worker() -> None:
        launch_pet("sukuna_pet")
        time.sleep(0.28)
        launch_pet("gojo_pet")
        time.sleep(0.28)
        launch_pet("mahoraga_pet")

    threading.Thread(target=_worker, daemon=True).start()


def _load_tray_icon() -> wintypes.HANDLE:
    for path in (
        ICO_PATH,
        os.path.join(BASE_DIR, "sukuna_pet", "assets", "sukuna.ico"),
        os.path.join(BASE_DIR, "gojo_pet", "assets", "gojo.ico"),
    ):
        if os.path.exists(path):
            h = user32.LoadImageW(None, path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if h:
                return h
    return user32.LoadIconW(None, ctypes.cast(IDI_APPLICATION, wintypes.LPCWSTR))


def main() -> None:
    # Ensure only one tray icon instance runs at a time
    mutex = kernel32.CreateMutexW(None, False, "Local\\JJKDesktopPetsTrayLauncherMutex")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return

    hinstance = kernel32.GetModuleHandleW(None)
    class_name = "JJKDesktopPetsTrayWindow"
    wm_taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
    nid = NOTIFYICONDATAW()

    def _show_context_menu(hwnd: wintypes.HWND) -> None:
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, CMD_LAUNCH_ALL, "一鍵同時啟動三隻桌寵 (宿儺＋五條悟＋魔虛羅)")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_LAUNCH_SUKUNA, "啟動：兩面宿儺")
        user32.AppendMenuW(menu, MF_STRING, CMD_LAUNCH_GOJO, "啟動：五條悟")
        user32.AppendMenuW(menu, MF_STRING, CMD_LAUNCH_MAHORAGA, "啟動：魔虛羅")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_EXIT, "關閉右下角啟動插件")

        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(
            menu,
            TPM_LEFTALIGN | TPM_BOTTOMALIGN | TPM_RETURNCMD | TPM_NONOTIFY,
            pt.x,
            pt.y,
            0,
            hwnd,
            None,
        )
        user32.DestroyMenu(menu)
        if cmd == CMD_LAUNCH_ALL:
            launch_all_three()
        elif cmd == CMD_LAUNCH_SUKUNA:
            launch_pet("sukuna_pet")
        elif cmd == CMD_LAUNCH_GOJO:
            launch_pet("gojo_pet")
        elif cmd == CMD_LAUNCH_MAHORAGA:
            launch_pet("mahoraga_pet")
        elif cmd == CMD_EXIT:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            user32.PostQuitMessage(0)

    def _wnd_proc(hwnd: wintypes.HWND, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_TRAYICON:
            ev = lparam & 0xFFFF
            if ev == WM_LBUTTONUP:
                launch_all_three()
                return 0
            elif ev == WM_RBUTTONUP:
                _show_context_menu(hwnd)
                return 0
        elif msg == wm_taskbar_created and wm_taskbar_created != 0:
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
            return 0
        elif msg == WM_DESTROY:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    wndproc_cb = WNDPROC(_wnd_proc)
    wc = WNDCLASSW()
    wc.lpfnWndProc = wndproc_cb
    wc.hInstance = hinstance
    wc.lpszClassName = class_name
    user32.RegisterClassW(ctypes.byref(wc))

    hwnd = user32.CreateWindowExW(0, class_name, "JJK Pets Tray", 0, 0, 0, 0, 0, 0, 0, hinstance, None)

    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd
    nid.uID = 1
    nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
    nid.uCallbackMessage = WM_TRAYICON
    nid.hIcon = _load_tray_icon()
    nid.szTip = "咒術迴戰桌寵｜點我一鍵啟動宿儺＋五條悟＋魔虛羅"
    shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))

    if mutex:
        kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
