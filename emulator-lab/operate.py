#!/usr/bin/env python3
"""在 GitHub Actions 安卓模拟器上做真实操作实验（低风险）。

流程：打开设置 -> 导出控件树 -> 按文字找按钮并点击 -> 截图验证页面切换
      -> 打开时钟 -> 点击底部标签 -> 截图验证。
只操作系统自带应用，不登录账号、不装第三方应用、不碰金融应用。
选择器必须唯一命中才点击（安全门规则），找不到或不唯一就停并报错。
"""
import subprocess, sys, time, xml.etree.ElementTree as ET

def adb(*args, check=True):
    r = subprocess.run(["adb", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        print("ADB失败:", args, r.stderr.strip()); sys.exit(1)
    return r.stdout.strip()

def dump_tree(name):
    adb("shell", "uiautomator", "dump", f"/sdcard/{name}.xml")
    adb("pull", f"/sdcard/{name}.xml", f"{name}.xml")
    return ET.parse(f"{name}.xml").getroot()

def screenshot(name):
    with open(f"{name}.png", "wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f, check=True)

def find_unique(root, texts):
    """按文字找可点击节点；必须恰好命中一个，否则返回 None 并说明。"""
    hits = []
    for node in root.iter("node"):
        t = (node.get("text") or "") + (node.get("content-desc") or "")
        if any(x.lower() in t.lower() for x in texts) and node.get("bounds"):
            hits.append(node)
    # 优先可点击的
    clickable = [h for h in hits if h.get("clickable") == "true"]
    pool = clickable or hits
    if len(pool) != 1:
        print(f"选择器 {texts} 命中 {len(pool)} 个（要求恰好1个），停止点击")
        return None
    return pool[0]

def tap_node(node, label):
    b = node.get("bounds")  # [x1,y1][x2,y2]
    nums = [int(n) for n in b.replace("][", ",").strip("[]").split(",")]
    x, y = (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2
    print(f"点击 {label} @ ({x},{y}) bounds={b}")
    adb("shell", "input", "tap", str(x), str(y))

def main():
    adb("wait-for-device")
    print("Android版本:", adb("shell", "getprop", "ro.build.version.release"))

    # 1) 打开设置，按控件树点击一个条目
    adb("shell", "am", "start", "-a", "android.settings.SETTINGS")
    time.sleep(3)
    root = dump_tree("settings_before")
    screenshot("settings_before")
    node = find_unique(root, ["Network & internet", "网络和互联网", "Connected devices", "已连接的设备"])
    if node is None:
        print("设置页未找到唯一目标，实验中止（安全门生效）"); sys.exit(2)
    tap_node(node, "设置条目")
    time.sleep(3)
    dump_tree("settings_after"); screenshot("settings_after")
    print("设置页点击完成，已截图验证")

    # 2) 打开时钟，点击底部标签（闹钟/秒表等）
    adb("shell", "am", "start", "-a", "android.intent.action.MAIN",
        "-c", "android.intent.category.LAUNCHER",
        "-n", "com.google.android.deskclock/com.android.deskclock.DeskClock")
    time.sleep(3)
    root = dump_tree("clock_before"); screenshot("clock_before")
    node = find_unique(root, ["Stopwatch", "秒表", "Timer", "计时器"])
    if node is None:
        print("时钟页未找到唯一标签，实验中止（安全门生效）"); sys.exit(2)
    tap_node(node, "时钟标签")
    time.sleep(2)
    dump_tree("clock_after"); screenshot("clock_after")
    print("时钟标签点击完成，已截图验证")
    print("全部操作实验通过")

if __name__ == "__main__":
    main()
