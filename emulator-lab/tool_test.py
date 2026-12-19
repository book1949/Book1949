#!/usr/bin/env python3
"""MuseHand v2 完整验证: 安装->首页->权限页->返回->高级功能, 查向导."""
import subprocess, time, hashlib, urllib.request, zipfile, io
import xml.etree.ElementTree as ET
URL="https://nightly.link/book1949/AutoJs6/actions/runs/50491391211/release-universal-apk.zip"
def adb(*a): return subprocess.run(["adb",*a],capture_output=True,text=True).stdout.strip()
def dump(label):
    adb("shell","uiautomator","dump","/sdcard/tool.xml"); adb("pull","/sdcard/tool.xml","tool.xml")
    nodes=list(ET.parse("tool.xml").getroot().iter("node"))
    texts=sorted({(n.get("text") or "").strip() for n in nodes if (n.get("text") or "").strip()})
    print(f"::notice::{label} "+" | ".join(texts[:20]))
    return nodes
def tap_text(nodes, text):
    for n in nodes:
        if (n.get("text") or "").strip()==text:
            b=n.get("bounds").replace("][",",").strip("[]").split(",")
            x=(int(b[0])+int(b[2]))//2; y=(int(b[1])+int(b[3]))//2
            adb("shell","input","tap",str(x),str(y)); time.sleep(4); return True
    print(f"::notice::未找到按钮 {text}"); return False
data=urllib.request.urlopen(URL,timeout=180).read()
z=zipfile.ZipFile(io.BytesIO(data)); name=[n for n in z.namelist() if n.endswith('.apk')][0]
apk=z.read(name); open("musehand.apk","wb").write(apk)
print(f"::notice::MuseHand下载 {name} {len(apk)}字节 SHA256 {hashlib.sha256(apk).hexdigest()[:16]}")
adb("push","musehand.apk","/data/local/tmp/musehand.apk")
r=subprocess.run(["adb","shell","pm","install","-r","-t","/data/local/tmp/musehand.apk"],capture_output=True,text=True,timeout=300)
print("::notice::MuseHand安装结果 "+(r.stdout+r.stderr).replace("\n"," ")[:200])
adb("shell","monkey","-p","org.autojs.autojs6","-c","android.intent.category.LAUNCHER","1"); time.sleep(7)
nodes=dump("MuseHand首页文字")
if tap_text(nodes,"权限设置"):
    dump("MuseHand权限页文字")
    adb("shell","input","keyevent","4"); time.sleep(3)
    nodes=dump("MuseHand返回首页文字")
if tap_text(nodes,"高级功能"):
    time.sleep(3); dump("MuseHand高级功能文字")
