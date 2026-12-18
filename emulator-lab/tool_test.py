#!/usr/bin/env python3
"""模拟器试装 AutoJs6：官方 GitHub x86_64 包，安装打开截图，不开任何权限。"""
import subprocess, time, hashlib, urllib.request
URL="https://github.com/SuperMonster003/AutoJs6/releases/download/v6.8.1/autojs6-v6.8.1-x86_64-5b193179.apk"
def adb(*a): return subprocess.run(["adb",*a],capture_output=True,text=True).stdout.strip()
data=urllib.request.urlopen(URL,timeout=180).read()
open("autojs6.apk","wb").write(data)
print(f"::notice::AutoJs6下载 {len(data)}字节 SHA256 {hashlib.sha256(data).hexdigest()[:16]}")
print(adb("install","-r","autojs6.apk"))
pkgs=[l[8:] for l in adb("shell","pm","list","packages").splitlines() if "autojs" in l]
print(f"::notice::AutoJs6包名 {pkgs}")
if pkgs:
    adb("shell","monkey","-p",pkgs[0],"-c","android.intent.category.LAUNCHER","1"); time.sleep(6)
    adb("shell","uiautomator","dump","/sdcard/tool.xml"); adb("pull","/sdcard/tool.xml","tool.xml")
    import xml.etree.ElementTree as ET
    texts=sorted({(n.get("text") or "").strip() for n in ET.parse("tool.xml").getroot().iter("node") if (n.get("text") or "").strip()})
    print("::notice::AutoJs6首屏文字 "+" | ".join(texts[:15]))
