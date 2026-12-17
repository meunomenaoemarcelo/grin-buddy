"""On-demand hints only. Never launch an app or read a project or desktop entry."""
import os
from pathlib import Path
import re
import stat
import sys

# Display name -> additional uninstall names or macOS bundle names.
NAMES = {
    "Adobe Premiere Pro": ("Adobe Premiere",),
    "Adobe Media Encoder": (),
    "Adobe After Effects": (),
    "DaVinci Resolve": ("DaVinci Resolve Studio",),
    "Final Cut Pro": ("Final Cut Pro X",),
    "Logic Pro": ("Logic Pro X",),
    "Adobe Illustrator": (),
    "Cinema 4D": ("Maxon Cinema 4D",),
    "Avid Media Composer": ("Media Composer",),
    "VEGAS Pro": (),
    "CapCut": (),
    "Kdenlive": (),
    "Shotcut": (),
    "Blender": (),
    "OBS Studio": ("OBS",),
    "Adobe Audition": (),
    "REAPER": (),
    "Pro Tools": ("Avid Pro Tools",),
    "Ableton Live": (),
    "Audacity": (),
    "Adobe Lightroom": (),
    "Adobe Lightroom Classic": ("Adobe Photoshop Lightroom Classic", "Lightroom Classic"),
    "Adobe Photoshop": (),
    "Affinity": ("Affinity Photo", "Affinity Designer", "Affinity Publisher"),
    "HandBrake": (),
}

DESKTOP = {
    "com.blackmagicdesign.resolve": "DaVinci Resolve", "blender_blender": "Blender",
    "obs-studio_obs-studio": "OBS Studio", "kdenlive_kdenlive": "Kdenlive",
    "shotcut_shotcut": "Shotcut", "audacity_audacity": "Audacity",
    "org.kde.kdenlive": "Kdenlive", "org.shotcut.shotcut": "Shotcut",
    "org.blender.blender": "Blender", "com.obsproject.studio": "OBS Studio",
    "obs-studio": "OBS Studio", "cockos-reaper": "REAPER",
    "org.audacityteam.audacity": "Audacity", "fr.handbrake.ghb": "HandBrake",
    "ghb": "HandBrake",
}


def identify(name):
    name = name.strip().casefold()
    for app, aliases in NAMES.items():
        for alias in (app, *aliases):
            base = alias.casefold()
            if not name.startswith(base):
                continue
            suffix = name[len(base):]
            if app == "Cinema 4D":
                suffix = re.sub(r"^ R(?=\d)", " ", suffix, flags=re.I)
            if app == "Ableton Live":
                suffix = re.sub(r" (suite|standard|intro|lite)$", "", suffix)
            if re.fullmatch(r"(?: (?:cc |v)?\d+(?:\.\d+)*)?(?: \(?(?:x64|64-bit|x86)\)?)?", suffix):
                return app


def uninstall_names():
    import winreg

    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as root:
                    for index in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                                name, kind = winreg.QueryValueEx(key, "DisplayName")
                                if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                                    yield name
                        except OSError:
                            continue
            except OSError:
                continue


# macOS ships these as links to /private/...; they are part of the system, not a redirect chosen by someone.
SYSTEM_LINKS = {"/var": "/private/var", "/tmp": "/private/tmp", "/etc": "/private/etc"} if sys.platform == "darwin" else {}


def _system_link(part):
    target = SYSTEM_LINKS.get(str(part))
    return target is not None and os.path.realpath(part) == target


def local_info(path):
    if not path.is_absolute() or ".." in path.parts:
        return False
    if sys.platform == "win32":
        from ctypes import windll
        if len(path.drive) != 2 or windll.kernel32.GetDriveTypeW(path.anchor) != 3:
            return False
    try:
        for part in (*reversed(path.parents), path):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) and _system_link(part):
                info = part.stat()
            elif stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return False
        return info
    except (ValueError, OSError):
        return False


def local_file(path):
    info = local_info(path)
    return bool(info and stat.S_ISREG(info.st_mode) and os.access(path, os.X_OK))


def has_cli():
    windows = sys.platform == "win32"
    roots = [Path(p) for p in os.get_exec_path() if p]
    if windows:
        roots.append(Path(os.environ.get("ProgramFiles", "")) / "HandBrake")
    return any(local_file(root / ("HandBrakeCLI.exe" if windows else "HandBrakeCLI")) for root in roots)


def windows_files():
    for variable, targets in (
        ("ProgramFiles", {"HandBrake/HandBrake.exe": "HandBrake", "Shotcut/shotcut.exe": "Shotcut",
                          "obs-studio/bin/64bit/obs64.exe": "OBS Studio",
                          "Blackmagic Design/DaVinci Resolve/Resolve.exe": "DaVinci Resolve"}),
        ("LOCALAPPDATA", {"CapCut/Apps/CapCut.exe": "CapCut"}),
    ):
        root = Path(os.environ.get(variable, ""))
        for relative, app in targets.items():
            if local_file(root / relative):
                yield app


def entries(folder):
    try:
        with os.scandir(folder) as items:
            for item in items:
                yield item
    except OSError:
        return


def bundles(folder, nested=False):
    for item in entries(folder):
        try:
            if not item.is_dir(follow_symlinks=False):
                continue
            name = item.name
            if name.lower().endswith(".app"):
                yield identify(name[:-4])
            elif not nested and (name.startswith(("Adobe ", "Maxon Cinema 4D", "Cinema 4D")) or name in ("DaVinci Resolve", "Avid")):
                yield from bundles(item.path, nested=True)
        except OSError:
            continue


def desktops(folder):
    for item in entries(folder):
        if item.name.endswith(".desktop"):
            try:
                # Flatpak exports are often symlinks. Match the name without following it.
                if item.is_symlink() or item.is_file(follow_symlinks=False):
                    stem = item.name[:-8].casefold()
                    yield DESKTOP.get(stem) or identify(stem)
            except OSError:
                continue


def detect():
    if sys.platform == "win32":
        found = {identify(name) for name in uninstall_names()}
        found.update(windows_files())
    elif sys.platform == "darwin":
        found = set(bundles("/Applications")) | set(bundles(Path.home() / "Applications"))
    elif sys.platform.startswith("linux"):
        roots = [Path("/usr/share"), Path("/usr/local/share"), Path.home() / ".local/share",
                 Path("/var/lib/flatpak/exports/share"), Path.home() / ".local/share/flatpak/exports/share",
                 Path("/var/lib/snapd/desktop")]
        found = {app for root in roots for app in desktops(root / "applications")}
    else:
        return []
    if has_cli():
        found.add("HandBrakeCLI")
    return sorted(found - {None})
