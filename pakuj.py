"""Budowa trzech paczek x86-64 na Linuksie. Nie wymaga uprawnień administratora."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess as sp
import sys
import tarfile
import zipfile

src = Path(__file__).resolve().parent
cache = Path(os.environ.get("ORION_CACHE",src/".build")).resolve()
out = Path(os.environ.get("ORION_OUT",src/"dist")).resolve()
cache.mkdir(parents=True,exist_ok=True)
out.mkdir(parents=True,exist_ok=True)
app = cache/"Orion.AppDir"
win = cache/"windows"
files = ("gra.py silnik.py razem.py siec.py dzwiek.py start.py modele.py ruch.py "
         "interfejs.py planety.py orion.npz scena.wgsl obraz.wgsl DejaVuSans.ttf "
         "DejaVuSans-Bold.ttf LICENSE DejaVu-LICENSE.txt CZYTAJ.txt").split()
debian = "https://deb.debian.org/debian/pool/main/"
downloads = {
    "py.tar.gz": ("https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.13.18%2B20261211-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
        "611aa9224aa2888f72cb561e68938a16fd6fdfef92a2bbdaee439adf54b61dca"),
    "runtime": ("https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64",
        "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46"),
    "python-win.zip": ("https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip",
        "76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0"),
    "squash.deb": (debian+"s/squashfs-tools/squashfs-tools_4.6.1-1_amd64.deb",
        "0e185122f5858132bbc709e26228ba28cf7f0c41f6ed26e3f55f518f2a53b59d"),
    "nsis.deb": (debian+"n/nsis/nsis_3.11-1_amd64.deb",
        "e6eb6ffb70f0df09e95dedb2d2cf55ad3c2679f7c2ae357d0c00cc4c83178690"),
    "nsis-common.deb": (debian+"n/nsis/nsis-common_3.11-1_all.deb",
        "103a3284c1a5356efa0aba90fdfc391c3cde8e7df8726377cef0f98471584047"),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args, **kw):
    sp.run(args,check=True,**kw)


def fetch(name):
    url,digest=downloads[name]
    dest=cache/name
    if not dest.exists() or sha(dest)!=digest:
        run("curl","-fsSL","--retry","3","-o",dest,url)
    if sha(dest)!=digest:
        raise ValueError(f"Niezgodny SHA-256 pliku {name}. Sprawdź wersję i sumę wydawcy.")
    return dest


def tools():
    prefix=cache/"tools"
    prefix.mkdir(exist_ok=True)
    for name in ("squash.deb","nsis.deb","nsis-common.deb"):
        data=sp.check_output(["ar","p",fetch(name),"data.tar.xz"])
        run("tar","-xJf","-","-C",prefix,input=data)


def libs(platform):
    dest=cache/("linuxlibs" if platform=="linux" else "win/lib")
    args = ["--platform","win_amd64"] if platform=="windows" else [
        opt for tag in ("manylinux_2_28_x86_64","manylinux_2_27_x86_64","manylinux_2_17_x86_64",
                        "manylinux2014_x86_64") for opt in ("--platform",tag)]
    if not (dest/"wgpu").is_dir():
        run(sys.executable,"-m","pip","install","--no-compile","--target",dest,"--only-binary=:all:",
            *args,"--python-version","3.13","-r",src/"requirements.txt")
    return dest


def assets(dest):
    dest.mkdir(parents=True,exist_ok=True)
    for name in files:
        shutil.copyfile(src/name,dest/name)


def clean(path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir()


def linux():
    clean(app)
    with tarfile.open(fetch("py.tar.gz")) as archive:
        archive.extractall(app,filter="data")
    py=app/"python"
    lib=py/"lib"/"python3.13"
    for path in (py/"share",py/"include",lib/"ensurepip",lib/"site-packages",lib/"idlelib",
                 lib/"tkinter",lib/"turtledemo"):
        if path.is_dir():shutil.rmtree(path)
    for path in (py/"bin").iterdir():
        if path.name not in ("python","python3","python3.13"):path.unlink()
    shutil.copytree(libs("linux"),lib/"site-packages",ignore=shutil.ignore_patterns("bin","__pycache__","tests"))
    assets(app/"gra")
    run(py/"bin/python3","-B",src/"ikona.py",app/"artemis2.png")
    (app/".DirIcon").symlink_to("artemis2.png")
    (app/"AppRun").write_text("""#!/bin/sh
set -eu
app=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$app/python/bin/python3" -E -s -B "$app/gra/start.py" "$@"
""")
    (app/"AppRun").chmod(0o755)
    (app/"artemis2.desktop").write_text("""[Desktop Entry]
Type=Application
Name=Artemis II - Orion
Exec=AppRun
Icon=artemis2
Terminal=false
Categories=Game;Simulation;
""")
    image=out/"Artemis-II-x86_64.AppImage"
    image.unlink(missing_ok=True)
    runtime=fetch("runtime")
    run(cache/"tools/usr/bin/mksquashfs",app,image,"-offset",str(runtime.stat().st_size),"-noappend",
        "-no-progress","-all-root","-comp","zstd","-Xcompression-level","17","-b","1M","-processors","4","-quiet")
    with image.open("r+b") as f:f.write(runtime.read_bytes())
    image.chmod(0o755)
    script=out/"instaluj_artemis.sh"
    with script.open("wb") as f:
        f.write((src/"instalator_poczatek.sh").read_text().replace("@SHA256@",sha(image)).encode())
        with image.open("rb") as payload:shutil.copyfileobj(payload,f)
    script.chmod(0o755)
    return [image,script]


def windows():
    clean(win)
    with zipfile.ZipFile(fetch("python-win.zip")) as z:z.extractall(win)
    (win/"python313._pth").write_text("python313.zip\n.\nlib\ngra\n")
    shutil.copytree(libs("windows"),win/"lib",ignore=shutil.ignore_patterns("bin","__pycache__","tests"))
    assets(win/"gra")
    (cache/"orion.ico").write_bytes((src/"orion.ico").read_bytes())
    shutil.copyfile(src/"windows.nsi",cache/"windows.nsi")
    with (cache/"odinstaluj.nsh").open("w") as f:
        for path in sorted(win.rglob("*"),key=lambda p:-len(p.parts)):
            op = "RMDir" if path.is_dir() else "Delete"
            name=str(path.relative_to(win)).replace("/","\\").replace("$","$$")
            f.write(f'{op} "$INSTDIR\\game\\{name}"\n')
    env={**os.environ,"NSISDIR":str(cache/"tools/usr/share/nsis")}
    run(cache/"tools/usr/bin/makensis","-V2","windows.nsi",cwd=cache,env=env)
    exe="Artemis-II-Windows-x64.exe"
    shutil.copyfile(cache/exe,out/exe)
    return [out/exe]


if __name__=="__main__":
    tools()
    targets=sys.argv[1:] or ["linux","windows"]
    built=[]
    for target in targets:
        built.extend({"windows":windows,"linux":linux}[target]())
    packages = [out/n for n in ("Artemis-II-x86_64.AppImage","instaluj_artemis.sh","Artemis-II-Windows-x64.exe")]
    (out/"SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in packages if p.is_file()))
    for p in built:print(p, p.stat().st_size)
