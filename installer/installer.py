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


def desktop_dir():
    buf = ctypes.create_unicode_buffer(260)   # the real desktop, which OneDrive may have moved
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)   # 0x10 = CSIDL_DESKTOPDIRECTORY
    return buf.value or os.path.join(os.path.expanduser("~"), "Desktop")


def start_menu_dir():
    return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")


def our_shortcuts():
    """Every shortcut Setup makes (or made under the old name)."""
    return [os.path.join(d, n) for d in (desktop_dir(), start_menu_dir()) for n in ("Pro Tool.lnk", "Pro Tool v2.lnk")]


def run_ps(script, **env):
    try:
        return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                              env=dict(os.environ, **env), creationflags=CREATE_NO_WINDOW, timeout=25,
                              capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def shortcut_target(link):
    return run_ps("(New-Object -ComObject WScript.Shell).CreateShortcut($env:PT_LNK).TargetPath", PT_LNK=link)


def is_install(folder):
    return bool(folder) and any(os.path.exists(os.path.join(folder, n)) for n in (APP_NAME, OLD_NAME, "dist"))


def find_install():
    """The folder Pro Tool is installed in: the default one, or wherever its shortcuts point. "" if none."""
    if is_install(default_dir()):
        return default_dir()
    for link in our_shortcuts():
        if os.path.isfile(link):
            folder = os.path.dirname(shortcut_target(link))
            if is_install(folder):
                return folder
    return ""


def close_running(folder):
    """Stop a Pro Tool that runs from this folder, so its exe can be replaced or deleted."""
    run_ps("Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($env:PT_DIR + '\\', "
           "[StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force", PT_DIR=os.path.normpath(folder))
    time.sleep(0.8)                               # let Windows release the file


def leftovers(folder):
    """Files a failed update or the old app name can leave behind."""
    exe = os.path.join(folder, APP_NAME)
    return [exe + ".part", exe + ".new", exe + ".old", os.path.join(folder, OLD_NAME),
            os.path.join(folder, OLD_NAME + ".new"), os.path.join(folder, OLD_NAME + ".old")]


def remove(path):
    try:
        os.remove(path)
        return True
    except OSError:
        return False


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
        self.found = ""          # folder of an existing install (for Repair / Uninstall)

    def info(self):
        self.found = find_install()
        return {"version": app_version(), "defaultDir": default_dir(), "installed": self.found}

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
        desktop, progs = desktop_dir(), start_menu_dir()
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

    def repair(self):
        """Put a fresh copy of the app and its shortcuts back. Never touches the data folder."""
        folder = self.found
        if not folder:
            return {"ok": False, "error": "Couldn't find Pro Tool on this PC. Use Install instead."}
        close_running(folder)
        done = []
        r = self.install({"folder": folder})           # fresh exe from inside Setup (also drops the old v2 exe)
        if not r["ok"]:
            return r
        done.append("Replaced the app with a fresh copy")
        gone = sum(remove(p) for p in leftovers(folder))
        if gone:
            done.append(f"Removed {gone} leftover file{'s' * (gone > 1)} from an old or unfinished update")
        made = 0
        for link in (os.path.join(desktop_dir(), "Pro Tool.lnk"), os.path.join(start_menu_dir(), "Pro Tool.lnk")):
            made += os.path.isdir(os.path.dirname(link)) and make_shortcut(link, r["path"], folder)
        if made:
            done.append(f"Made {made} shortcut{'s' * (made > 1)} (desktop and Start menu)")
        data = os.path.join(folder, "dist")
        if os.path.isdir(data) and os.access(data, os.R_OK | os.W_OK):
            done.append("Your settings, accounts and results are fine - left untouched")
        elif os.path.isdir(data):
            done.append("Your data folder can't be written to - check its permissions")
        else:
            done.append("No saved data found - Pro Tool will start fresh")
        return {"ok": True, "path": r["path"], "done": done}

    def uninstall(self, opts):
        """Remove the app and its shortcuts; the data folder too only if asked."""
        folder = self.found
        if not folder:
            return {"ok": False, "error": "Couldn't find Pro Tool on this PC."}
        close_running(folder)
        exe = os.path.join(folder, APP_NAME)
        if os.path.exists(exe) and not remove(exe):
            return {"ok": False, "error": "Pro Tool is still open or in use. Close it and try again."}
        for p in leftovers(folder) + our_shortcuts():
            remove(p)
        data = os.path.join(folder, "dist")
        if (opts or {}).get("data") and os.path.isdir(data):
            shutil.rmtree(data, ignore_errors=True)
        try:
            os.rmdir(folder)                          # only if nothing is left in it
        except OSError:
            pass
        kept = os.path.isdir(data)
        return {"ok": True, "kept": kept, "path": folder}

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
