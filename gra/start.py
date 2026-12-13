"""Wspólny start aplikacji i testów dla Linuksa oraz Windows."""
from pathlib import Path
import os
import sys
import traceback


def main():
    if os.name == 'nt':
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,"reconfigure"):
                stream.reconfigure(encoding="utf-8",errors="backslashreplace")
        root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Artemis II"
        os.environ.setdefault("XDG_CONFIG_HOME", str(root / "config"))
        os.environ.setdefault("XDG_CACHE_HOME", str(root / "cache"))
    log_dir = Path(os.environ.get("XDG_CACHE_HOME", Path.home()/".cache"))/"artemis2gra"
    log_dir.mkdir(parents=True,exist_ok=True)
    logfile = log_dir/"gra.log"
    if sys.stdout is None or sys.stderr is None:
        sys.stdout = sys.stderr = logfile.open("w",encoding="utf-8",buffering=1)
    try:
        import gra
        gra.main(test="--test" in sys.argv)
    except Exception:
        msg = traceback.format_exc()
        print(msg, file=sys.stderr)
        if os.name=="nt":
            if "--test" not in sys.argv:
                import ctypes
                ctypes.windll.user32.MessageBoxW(0,f"Nie udało się uruchomić gry.\n{msg.splitlines()[-1]}\n\nLog: {logfile}","Artemis II",16)
        else:
            logfile.write_text(msg,encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
