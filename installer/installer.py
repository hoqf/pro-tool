# Pro Tool Setup - a small themed installer. It carries the Pro Tool app inside it, lets you pick a
# folder, copies the app there, makes shortcuts, and can launch it. The app updates itself after that.
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time

import webview

FROZEN = getattr(sys, "frozen", False)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_NAME = "Pro Tool.exe"
OLD_NAME = "Pro Tool v2.exe"                 # what the app was called before; Setup replaces it
CREATE_NO_WINDOW = 0x08000000
DETACHED = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

WINDOW = None


def payload_exe():
    """The Pro Tool app bundled inside Setup (or, running from source, the project's built exe)."""
    p = os.path.join(BASE, "payload", APP_NAME)
    if os.path.isfile(p):
        return p
    dev = os.path.join(os.path.dirname(BASE), APP_NAME)      # installer/ -> project root
    return dev if os.path.isfile(dev) else p


def app_version():
    for p in (os.path.join(BASE, "payload", "version.txt"), os.path.join(os.path.dirname(BASE), "version.txt")):
        try:
            return open(p, encoding="utf-8").read().strip()
        except OSError:
            continue
    return ""


def default_dir():
    root = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(root, "Pro Tool")


def make_shortcut(link, target, workdir):
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PT_LNK);"
          "$s.TargetPath=$env:PT_TGT;$s.WorkingDirectory=$env:PT_WD;$s.IconLocation=$env:PT_TGT;"
          "$s.Description='Pro Tool - Discord username checker';$s.Save()")
    env = dict(os.environ, PT_LNK=link, PT_TGT=target, PT_WD=workdir)
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       env=env, creationflags=CREATE_NO_WINDOW, timeout=25,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.isfile(link)
    except Exception:
        return False


class Api:
    def __init__(self):
        self.installed = ""      # full path of the installed app once done

    def info(self):
        return {"version": app_version(), "defaultDir": default_dir()}

    def browse(self):
        start = os.path.dirname(WINDOW_PATH["dir"]) if WINDOW_PATH["dir"] else default_dir()
        try:
            res = WINDOW.create_file_dialog(webview.FOLDER_DIALOG, directory=start)
        except Exception:
            res = None
        if not res:
            return ""
        chosen = res[0] if isinstance(res, (list, tuple)) else res
        # a chosen folder that isn't obviously ours gets a "Pro Tool" subfolder, so files aren't loose
        if os.path.basename(chosen).lower() not in ("pro tool", "protool"):
            chosen = os.path.join(chosen, "Pro Tool")
        WINDOW_PATH["dir"] = chosen
        return chosen

    def install(self, opts):
        opts = opts or {}
        folder = (opts.get("folder") or "").strip()
        if not folder:
            return {"ok": False, "error": "Please choose a folder to install into."}
        src = payload_exe()
        if not os.path.isfile(src):
            return {"ok": False, "error": "Setup is missing its copy of Pro Tool. Please download Setup again."}
        dest = os.path.join(folder, APP_NAME)
        try:
            os.makedirs(folder, exist_ok=True)
            tmp = dest + ".part"
            shutil.copyfile(src, tmp)
            os.replace(tmp, dest)
        except PermissionError:
            return {"ok": False, "error": "That folder is read-only or in use. Pick another folder, "
                                          "or close Pro Tool if it's already running there."}
        except OSError as e:
            return {"ok": False, "error": f"Couldn't write to that folder ({e.strerror or e})."}
        self.installed = dest
        buf = ctypes.create_unicode_buffer(260)   # the real desktop, which OneDrive may have moved
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)   # 0x10 = CSIDL_DESKTOPDIRECTORY
        desktop = buf.value or os.path.join(os.path.expanduser("~"), "Desktop")
        progs = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
        old = os.path.join(folder, OLD_NAME)
        if os.path.isfile(old):                   # an older install here: drop it and its shortcuts (same settings folder)
            for f in (old, os.path.join(desktop, "Pro Tool v2.lnk"), os.path.join(progs, "Pro Tool v2.lnk")):
                try:
                    os.remove(f)
                except OSError:
                    pass                          # still open, or not there: harmless
        if opts.get("desktop"):
            make_shortcut(os.path.join(desktop, "Pro Tool.lnk"), dest, folder)
        if opts.get("startmenu") and os.path.isdir(progs):
            make_shortcut(os.path.join(progs, "Pro Tool.lnk"), dest, folder)
        return {"ok": True, "path": dest}

    def open_folder(self):
        if self.installed:
            try:
                subprocess.Popen(["explorer", "/select,", self.installed])
            except Exception:
                pass

    def launch(self):
        if self.installed:
            try:
                subprocess.Popen([self.installed], cwd=os.path.dirname(self.installed),
                                 creationflags=DETACHED, close_fds=True)
            except Exception:
                return
        self.close()

    def close(self):
        def shut():
            time.sleep(0.2)
            try:
                WINDOW.destroy()
            except Exception:
                os._exit(0)
        threading.Thread(target=shut, daemon=True).start()


WINDOW_PATH = {"dir": ""}


def main():
    global WINDOW
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    WINDOW_PATH["dir"] = default_dir()
    html = os.path.join(BASE, "web", "setup.html")
    if not os.path.isfile(html):                                  # running from source
        html = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "setup.html")
    icon = os.path.join(BASE, "app.ico")
    if not os.path.isfile(icon):
        icon = os.path.join(os.path.dirname(BASE), "src", "web", "icons", "app.ico")
    api = Api()
    WINDOW = webview.create_window("Pro Tool Setup", html, js_api=api, width=760, height=560,
                                   resizable=False, frameless=True, easy_drag=False,
                                   background_color="#000000")
    kw = {}
    if FROZEN and os.path.isfile(icon):
        kw["icon"] = icon
    try:
        webview.start(**kw)
    except TypeError:
        webview.start()                                           # older pywebview without icon=


if __name__ == "__main__":
    main()
