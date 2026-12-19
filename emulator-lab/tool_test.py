#!/usr/bin/env python3
import subprocess, time, urllib.request, zipfile, io
import xml.etree.ElementTree as ET
URL="https://nightly.link/book1949/AutoJs6/actions/runs/50493700083/release-universal-apk.zip"
results=[]
def adb(*a): return subprocess.run(["adb",*a],capture_output=True,text=True).stdout.strip()
def dump():
    adb("shell","uiautomator","dump","/sdcard/tool.xml"); adb("pull","/sdcard/tool.xml","tool.xml")
    nodes=list(ET.parse("tool.xml").getroot().iter("node"))
    return nodes,[(n.get("text") or "").strip() for n in nodes if (n.get("text") or "").strip()]
def check(label,cond,detail=""):
    results.append((label,bool(cond))); print(f"检查 {label} {'通过' if cond else '失败'} {detail}")
def tap(nodes,text):
    for n in nodes:
        if (n.get("text") or "").strip()==text:
            b=n.get("bounds").replace("][",",").strip("[]").split(",")
            adb("shell","input","tap",str((int(b[0])+int(b[2]))//2),str((int(b[1])+int(b[3]))//2)); time.sleep(4); return True
    return False
HOME="开始陪我操作（你说话，我点屏幕）"
def back_home():
    for _ in range(4):
        adb("shell","input","keyevent","4"); time.sleep(2)
        _,t=dump()
        if HOME in " ".join(t): return True
    adb("shell","monkey","-p","org.autojs.autojs6","-c","android.intent.category.LAUNCHER","1"); time.sleep(5)
    _,t=dump(); return HOME in " ".join(t)
data=urllib.request.urlopen(URL,timeout=180).read()
z=zipfile.ZipFile(io.BytesIO(data)); name=[n for n in z.namelist() if n.endswith('.apk')][0]
apk=z.read(name); open("musehand.apk","wb").write(apk)
check("下载安装包",len(apk)>1000000,f"{name} {len(apk)}字节")
adb("push","musehand.apk","/data/local/tmp/musehand.apk")
r=subprocess.run(["adb","shell","pm","install","-r","-t","/data/local/tmp/musehand.apk"],capture_output=True,text=True,timeout=300)
check("安装","Success" in r.stdout,(r.stdout+r.stderr).replace("\n"," ")[:120])
adb("shell","monkey","-p","org.autojs.autojs6","-c","android.intent.category.LAUNCHER","1"); time.sleep(7)
nodes,t=dump(); joined=" | ".join(t)
check("首次打开到中文首页",HOME in joined,joined[:300])
check("无插件向导","插件安装向导" not in joined)
check("无权限向导","Permission wizard" not in joined)
for btn in ["✦ "+HOME,"权限设置（开不开你说了算）","急停（立刻停下所有操作）","重要提醒（像来电一样响铃弹窗）","高级功能（脚本与文件，平时不用）"]:
    check(f"首页按钮 {btn}",btn in t)
nodes,t=dump(); check("点急停",tap(nodes,"急停（立刻停下所有操作）")); time.sleep(1); _,t=dump()
check("急停后仍在首页",HOME in " ".join(t))
nodes,t=dump(); tap(nodes,"✦ "+HOME); nodes,t=dump()
check("开始陪我操作跳转权限页","无障碍服务（让我能点屏幕）" in t," | ".join(t)[:300])
for item in ["无障碍服务（让我能点屏幕）","显示在其他应用上层（悬浮急停按钮）","所有文件访问（读写脚本文件）","应用权限（相机、麦克风等）","全屏通知（重要事像来电弹窗）","忽略电池优化（后台不被杀掉）"]:
    nodes,t=dump()
    for _ in range(4):
        if item in t: break
        adb("shell","input","swipe","500","1800","500","700","300"); time.sleep(2); nodes,t=dump()
    if item not in t:
        for _ in range(4):
            adb("shell","input","swipe","500","700","500","1800","300"); time.sleep(2); nodes,t=dump()
            if item in t: break
    if item not in t:
        check("权限项 %s 未找到[%s]"%(item,"/".join(t)[:120]),False); continue
    tap(nodes,item); _,t2=dump()
    check(f"权限项跳转 {item}","无障碍服务（让我能点屏幕）" not in t2," | ".join(t2)[:160])
    for _ in range(6):
        nodes,t=dump()
        if "无障碍服务（让我能点屏幕）" in t: break
        if "权限设置（开不开你说了算）" in t:
            tap(nodes,"权限设置（开不开你说了算）"); nodes,t=dump(); break
        adb("shell","input","keyevent","4"); time.sleep(2)
    else:
        adb("shell","monkey","-p","org.autojs.autojs6","-c","android.intent.category.LAUNCHER","1"); time.sleep(4)
        nodes,t=dump()
        if "权限设置（开不开你说了算）" in t:
            tap(nodes,"权限设置（开不开你说了算）"); nodes,t=dump()
check("回首页",back_home())
nodes,t=dump(); tap(nodes,"重要提醒（像来电一样响铃弹窗）"); time.sleep(2); nodes,t=dump()
check("重要提醒全屏弹窗","知道了（关闭提醒）" in t," | ".join(t)[:200])
tap(nodes,"知道了（关闭提醒）"); time.sleep(2)
check("关闭提醒回首页",back_home())
adb("shell","cmd","audio","set-ringer-mode","silent"); adb("shell","settings","put","system","mode_ringer","0"); time.sleep(2)
mode=adb("shell","settings","get","system","mode_ringer")+" "+adb("shell","cmd","audio","get-ringer-mode")
check(f"设为静音模式[{mode[:60]}]","SILENT" in mode.upper() or mode.strip().startswith("0"),mode[:80])
nodes,t=dump(); tap(nodes,"重要提醒（像来电一样响铃弹窗）"); time.sleep(2); nodes,t=dump()
check("静音时重要提醒只弹窗","知道了（关闭提醒）" in t," | ".join(t)[:200])
tap(nodes,"知道了（关闭提醒）"); time.sleep(2)
check("静音提醒关闭回首页",back_home())
adb("shell","cmd","audio","set-ringer-mode","normal"); time.sleep(1)
nodes,t=dump(); tap(nodes,"高级功能（脚本与文件，平时不用）"); time.sleep(4); nodes,t=dump(); joined=" | ".join(t)
check("高级功能打开脚本页",len(t)>3,joined[:300])
check("高级功能无插件向导","插件安装向导" not in joined)
check("高级功能无权限向导","Permission wizard" not in joined)
fails=[r for r in results if not r[1]]
print("::notice::逐项验证汇总 共%d项 通过%d 失败%d %s || %s"%(len(results),len(results)-len(fails),len(fails),[f[0] for f in fails]," ; ".join(f"{a}={'通过' if b else '失败'}" for a,b in results)))
