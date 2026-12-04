import ctypes, ctypes.wintypes as wt
time.sleep(2)
found = []
cb_t = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(h, _):
    pid = wt.DWORD(); ctypes.windll.user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    buf = ctypes.create_unicode_buffer(256); ctypes.windll.user32.GetClassNameW(h, buf, 256)
    if "SystemTrayIcon" in buf.value or "pystray" in buf.value.lower():
        found.append((pid.value, buf.value))
    return True
ctypes.windll.user32.EnumWindows(cb_t(cb), 0)
print("tray windows:", found)
# also find the process tree: exe pid vs found pid
print("exe pid:", proc.pid)
