"""Generate the extension icons (16/32/48/128 PNG) from the app's own logo (app.make_icon).

Run:  .venv/Scripts/python.exe extension/make_icons.py
Falls back to the committed app.py (git HEAD) if the working copy cannot be imported.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "icons")


def load_make_icon():
    sys.path.insert(0, ROOT)
    try:
        import app  # noqa: E402
        return app.make_icon
    except Exception as e:  # app.py may be mid-edit
        print("working app.py not importable (%s); using git HEAD copy" % e)
    src = subprocess.check_output(["git", "-C", ROOT, "show", "HEAD:app.py"])
    tmp = os.path.join(tempfile.gettempdir(), "sahab_app_head.py")
    with open(tmp, "wb") as f:
        f.write(src)
    spec = importlib.util.spec_from_file_location("sahab_app_head", tmp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.make_icon


def main():
    make_icon = load_make_icon()
    os.makedirs(OUT, exist_ok=True)
    for s in (16, 32, 48, 128):
        p = os.path.join(OUT, "icon%d.png" % s)
        make_icon(s).save(p, optimize=True)
        print(p, os.path.getsize(p))


if __name__ == "__main__":
    main()
