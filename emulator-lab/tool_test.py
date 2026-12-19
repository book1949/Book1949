#!/usr/bin/env python3
"""模拟器验证 MuseHand 干净版：下载我们编译的 universal 包安装打开。"""
import subprocess, time, hashlib, urllib.request, zipfile, io
URL="https://nightly.link/book1949/AutoJs6/actions/runs/50444041511/release-universal-apk.zip"
def adb(*a): return subprocess.run(["adb",*a],capture_output=True,text=True).stdout.strip()
data=urllib.request.urlopen(URL,timeout=180).read()
z=zipfile.ZipFile(io.BytesIO(data)); name=[n for n in z.namelist() if n.endswith('.apk')][0]
apk=z.read(name); open("musehand.apk","wb").write(apk)
print(f"::notice::MuseHand下载 {name} {len(apk)}字节 SHA256 {hashlib.sha256(apk).hexdigest()[:16]}")
adb("push","musehand.apk","/data/local/tmp/musehand.apk")
r=subprocess.run(["adb","shell","pm","install","-r","-t","/data/local/tmp/musehand.apk"],capture_output=True,text=True,timeout=300)
print("::notice::MuseHand安装结果 "+(r.stdout+r.stderr).replace("\n"," ")[:200])
pkgs=[l[8:] for l in adb("shell","pm","list","packages").splitlines() if "autojs" in l]
print(f"::notice::MuseHand包名 {pkgs}")
if pkgs:
    adb("shell","monkey","-p",pkgs[0],"-c","android.intent.category.LAUNCHER","1"); time.sleep(6)
    adb("shell","uiautomator","dump","/sdcard/tool.xml"); adb("pull","/sdcard/tool.xml","tool.xml")
    import xml.etree.ElementTree as ET
    texts=sorted({(n.get("text") or "").strip() for n in ET.parse("tool.xml").getroot().iter("node") if (n.get("text") or "").strip()})
    print("::notice::MuseHand首屏文字 "+" | ".join(texts[:15]))
