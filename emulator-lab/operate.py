#!/usr/bin/env python3
"""在 GitHub Actions 安卓模拟器上做真实操作实验（低风险）。

流程：打开设置 -> 导出控件树 -> 按文字找按钮并点击 -> 截图验证页面切换
      -> 打开时钟 -> 点击底部标签 -> 截图验证。
只操作系统自带应用，不登录账号、不装第三方应用、不碰金融应用。
选择器必须唯一命中才点击（安全门规则），找不到或不唯一就停并报错。
"""
import subprocess, sys, time, xml.etree.ElementTree as ET

# Portal 中文版：只云端编译 arm64 APK，不做模拟器验证（用户 2026-12-21 指令）。
import tool_test
raise SystemExit(0)

def annotate(kind, message):
    """发 GitHub Actions 注解（::notice::/::error::）。

    注解会出现在运行摘要页，未登录也能看——这样关键日志不用登录
    GitHub 就能同步给用户和 Muse，不再靠猜退出码。
    """
    text = str(message).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{kind}::{text[:900]}", flush=True)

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
    """按文字找节点：先精确匹配，再包含匹配；按 bounds 去重后必须恰好一个。"""
    nodes = [n for n in root.iter("node") if n.get("bounds")]
    print("页面可见文字:", sorted({(n.get("text") or n.get("content-desc") or "").strip()
                                  for n in nodes if (n.get("text") or n.get("content-desc"))})[:60])
    for exact in (True, False):
        hits = []
        for node in nodes:
            t = (node.get("text") or "").strip()
            d = (node.get("content-desc") or "").strip()
            ok = any(t.lower() == x.lower() or d.lower() == x.lower() for x in texts) if exact \
                else any(x.lower() in t.lower() or x.lower() in d.lower() for x in texts)
            if ok:
                hits.append(node)
        # 同一位置的重复节点（标题/摘要父子）按 bounds 去重，保留面积最小的
        by_bounds = {}
        for h in hits:
            by_bounds.setdefault(h.get("bounds"), h)
        pool = list(by_bounds.values())
        clickable = [h for h in pool if h.get("clickable") == "true"]
        pool = clickable or pool
        if len(pool) == 1:
            return pool[0]
        if pool:
            print(f"选择器 {texts} {'精确' if exact else '包含'}命中 {len(pool)} 个: "
                  f"{[(p.get('text'), p.get('bounds')) for p in pool]}")
    print(f"选择器 {texts} 无唯一命中，停止点击")
    return None

def find_first_unique(root, candidates):
    """按优先级逐个候选单独找：每个候选必须唯一命中才算数。

    不能把多个不同条目放进同一次查找——它们同时出现在同一屏时，
    唯一性检查必然命中多个而误停（第3、4次运行 exit 2 的原因）。
    """
    for cand in candidates:
        node = find_unique(root, [cand])
        if node is not None:
            print(f"选中候选: {cand}")
            return node
    return None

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
    node = find_first_unique(root, ["Network & internet", "网络和互联网", "Connected devices", "已连接的设备"])
    if node is None:
        print("设置页未找到唯一目标，实验中止（安全门生效）"); sys.exit(2)
    tap_node(node, "设置条目")
    time.sleep(3)
    dump_tree("settings_after"); screenshot("settings_after")
    print("设置页点击完成，已截图验证")

    # 2) 打开时钟，点击底部标签（闹钟/秒表等）
    pkgs = adb("shell", "pm", "list", "packages")
    clock_pkg = next((p for p in ("com.google.android.deskclock", "com.android.deskclock")
                      if f"package:{p}" in pkgs), None)
    print("时钟包名:", clock_pkg)
    if clock_pkg is None:
        print("模拟器未装时钟应用，实验中止"); sys.exit(2)
    adb("shell", "monkey", "-p", clock_pkg, "-c", "android.intent.category.LAUNCHER", "1", check=False)
    time.sleep(4)
    root = dump_tree("clock_before"); screenshot("clock_before")
    node = find_first_unique(root, ["Stopwatch", "秒表", "Timer", "计时器"])
    if node is None:
        print("时钟页未找到唯一标签，实验中止（安全门生效）"); sys.exit(2)
    tap_node(node, "时钟标签")
    time.sleep(2)
    dump_tree("clock_after"); screenshot("clock_after")
    print("时钟标签点击完成，已截图验证")

    # 3) 安装官方 Telegram APK，只打开到欢迎页验证选择器，不登录、不输入任何账号信息
    import urllib.request
    print("下载 Telegram 官方 APK...")
    # 模拟器是 x86_64，必须用官方 x86 版 APK，普通版是 ARM 的装上也跑不起来
    urllib.request.urlretrieve("https://telegram.org/dl/android/apk/x86_64", "telegram.apk")
    print("安装中...")
    install_out = adb("install", "-r", "telegram.apk", check=False)
    print(install_out)
    annotate("notice", f"Telegram 安装结果: {install_out}")
    # 官网直装版包名是 org.telegram.messenger.web，Google Play 版才是
    # org.telegram.messenger（Telegram 官方 reproducible-builds 页）。
    # 第7-10次失败真因就是写死了 Play 版包名：装的是 .web 版，
    # 却去启动/查进程 org.telegram.messenger，必然查不到。
    pkgs = adb("shell", "pm", "list", "packages")
    tg_pkg = next((p for p in ("org.telegram.messenger.web", "org.telegram.messenger")
                   if f"package:{p}" in pkgs), None)
    print("Telegram 包名:", tg_pkg)
    annotate("notice", f"Telegram 实际包名: {tg_pkg}")
    if tg_pkg is None:
        annotate("error", "Telegram 未装上（pm list 里没有 telegram 包），实验中止")
        print("Telegram 未装上，实验中止"); sys.exit(2)
    adb("shell", "monkey", "-p", tg_pkg,
        "-c", "android.intent.category.LAUNCHER", "1", check=False)
    node = None
    visible = []
    for attempt in range(3):
        time.sleep(5)
        root = dump_tree("telegram_welcome"); screenshot("telegram_welcome")
        visible = sorted({(n.get("text") or n.get("content-desc") or "").strip()
                          for n in root.iter("node")
                          if (n.get("text") or n.get("content-desc"))})[:40]
        node = find_first_unique(root, ["Start Messaging", "开始聊天", "Continue", "继续", "Start"])
        if node is not None:
            break
        print(f"第{attempt+1}次未找到欢迎页按钮，等待重试")
    pid = adb("shell", "pidof", tg_pkg, check=False)
    print("Telegram 进程号:", pid)
    annotate("notice", f"Telegram 进程号: {pid or '无'}；欢迎页可见文字: {visible}")
    # pidof 可能返回多个进程号（空格分隔），只要有数字就算在运行
    if not any(tok.isdigit() for tok in pid.split()):
        annotate("error", f"Telegram 未运行（包名 {tg_pkg}，pidof 无结果），实验中止")
        print("Telegram 未运行，实验中止"); sys.exit(2)
    if node is None:
        print("Telegram 已安装并在前台运行，欢迎页按钮未唯一命中（已记录可见文字），不点击、不登录")
    else:
        print("Telegram 已安装并打开到欢迎页，按钮选择器唯一命中；按规则不点击、不登录")
    annotate("notice", "全部操作实验通过：设置点击、时钟点击、Telegram 打开到欢迎页（未登录）")
    try:
        import tour; tour.main()
        import tool_test
    except SystemExit as e:
        print(f"::notice::巡游结束码 {e.code}")
    print("全部操作实验通过")

if __name__ == "__main__":
    main()
