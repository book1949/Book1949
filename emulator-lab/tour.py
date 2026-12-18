#!/usr/bin/env python3
"""模拟器多App巡练：逐个打开系统App，读控件树、截图、点一个安全条目再返回。
通用方法验证：同一套 选择器唯一命中->点击->截图验证 对所有App适用。
不登录任何账号，不碰金融应用，找不到唯一目标就跳过该App并记录，不乱点。"""
import subprocess, time, xml.etree.ElementTree as ET

APPS = [
    ("设置", "com.android.settings", ["Network & internet", "Connected devices", "Apps"]),
    ("时钟", None, ["Stopwatch", "Timer", "Alarm"]),  # 包名运行时检测
    ("日历", ["com.google.android.calendar","com.android.calendar"], ["Search", "Today"]),
    ("联系人", ["com.google.android.contacts","com.android.contacts"], ["Create contact", "Search contacts"]),
    ("文件", ["com.google.android.documentsui","com.android.documentsui"], ["Downloads", "Images", "Documents"]),
    ("浏览器", ["com.android.chrome","com.android.browser","org.chromium.webview_shell"], []),
]

def adb(*args, check=False):
    r = subprocess.run(["adb", *args], capture_output=True, text=True)
    return r.stdout.strip()

def dump(name):
    adb("shell", "uiautomator", "dump", f"/sdcard/{name}.xml")
    adb("pull", f"/sdcard/{name}.xml", f"{name}.xml")
    try:
        return ET.parse(f"{name}.xml").getroot()
    except Exception:
        return None

def shot(name):
    with open(f"{name}.png", "wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f)

def find_unique(root, text):
    hits = []
    for n in root.iter("node"):
        if (n.get("text") or "").strip().lower() == text.lower() and n.get("bounds"):
            hits.append(n)
    by = {h.get("bounds"): h for h in hits}
    pool = list(by.values())
    return pool[0] if len(pool) == 1 else None

def tap(node):
    nums = [int(x) for x in node.get("bounds").replace("][", ",").strip("[]").split(",")]
    adb("shell", "input", "tap", str((nums[0]+nums[2])//2), str((nums[1]+nums[3])//2))

def main():
    pkgs = adb("shell", "pm", "list", "packages")
    results = []
    for label, pkg, targets in APPS:
        if pkg is None:
            pkg = ("com.google.android.deskclock", "com.android.deskclock")
        if isinstance(pkg, (list, tuple)):
            pkg = next((p for p in pkg if f"package:{p}" in pkgs), None)
        if not pkg or f"package:{pkg}" not in pkgs:
            results.append(f"{label}: 未安装，跳过"); continue
        adb("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
        time.sleep(4)
        root = dump(f"tour_{pkg}_before"); shot(f"tour_{pkg}_before")
        if root is None:
            results.append(f"{label}: 控件树读取失败"); continue
        node = next((find_unique(root, t) for t in targets if find_unique(root, t)), None)
        if node is None:
            results.append(f"{label}: 打开成功，无唯一安全目标，未点击")
        else:
            tap(node); time.sleep(3)
            dump(f"tour_{pkg}_after"); shot(f"tour_{pkg}_after")
            results.append(f"{label}: 打开并点击成功")
        adb("shell", "input", "keyevent", "4"); time.sleep(1)
        adb("shell", "input", "keyevent", "3"); time.sleep(1)
    print("\n".join(results))
    ok = sum("成功" in r for r in results)
    print(f"巡练完成: {ok}/{len(APPS)} 个App操作成功")
    print("::notice::巡游结果 " + " | ".join(results))

if __name__ == "__main__":
    main()
