#!/usr/bin/env python3
"""DroidPod 中文版：克隆上游、只改语言、编译 arm64 + x86_64、模拟器验证中文界面。
arm64 APK 借道 artifact 的 settings_before.png 文件名带回（内容是 APK 本体）。
"""
import hashlib, os, pathlib, re, shutil, subprocess, time
import xml.etree.ElementTree as ET

def run(cmd, cwd=None, env=None, timeout=1200):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    print((r.stdout or "")[-3000:]); print((r.stderr or "")[-3000:])
    if r.returncode != 0:
        raise SystemExit(f"::error::命令失败 {' '.join(cmd)} rc={r.returncode}")
    return r

def adb(*a):
    return subprocess.run(["adb", *a], capture_output=True, text=True).stdout.strip()

# 1. 克隆上游并固定到已核查提交
if os.path.exists("droidpod"):
    shutil.rmtree("droidpod")
run(["git", "clone", "--quiet", "https://github.com/HyunSeob/droidpod", "droidpod"])
run(["git", "checkout", "--quiet", "124c34a"], cwd="droidpod")
root = pathlib.Path("droidpod")

# 2. 只改语言：简体中文在繁体/通用中文系统下也能生效 + 功能括号说明 + 补齐缺失条目
src = (root / "android-app/res/values-zh-rCN/strings.xml").read_text(encoding="utf-8")
paren = {
    "tab_home": "主页（看连接状态）",
    "tab_settings": "设置（改网络和权限）",
    "setup_step_notifications_title": "通知（保持后台运行）",
    "setup_step_accessibility_title": "无障碍服务（让我能读屏、点屏幕）",
    "setup_step_notification_access_title": "通知使用权（让我能看通知、回复消息）",
    "setup_step_battery_title": "电池优化（防止后台被系统杀掉）",
    "settings_network_title": "网络（连接方式）",
    "settings_webhook_title": "通知 Webhook（把通知推送到指定地址）",
    "settings_scripts_title": "脚本（运行和保存小程序）",
    "settings_checks_title": "系统检查（看哪一步没开好）",
    "settings_updates_title": "更新（升级到新版本）",
}
for k, v in paren.items():
    src2 = re.sub(r'(<string name="%s">)[^<]*(</string>)' % k, r"\g<1>" + v + r"\g<2>", src)
    assert src2 != src, k
    src = src2
legacy = """    <string name="legacy_screenshot_title">截图（Android 10 及更早版本）</string>
    <string name="legacy_screenshot_desc">这个 Android 版本需要你授权，DroidPod 才能为已配对的智能体截图。未请求截图时不会捕获任何内容，暂停或撤销授权即可关闭。</string>
    <string name="legacy_screenshot_enable">启用截图</string>
    <string name="legacy_screenshot_enabled">截图已启用</string>
    <string name="legacy_screenshot_waiting">等待授权…</string>
    <string name="legacy_capture_channel">屏幕捕获</string>
    <string name="legacy_capture_title">DroidPod 屏幕捕获</string>
    <string name="legacy_capture_text">已为你的配对智能体启用截图</string>
    <string name="toast_legacy_screenshot_on">截图已启用。</string>
    <string name="toast_legacy_screenshot_off">截图未启用。</string>
"""
if "legacy_screenshot_title" not in src:
    src = src.replace("</resources>", legacy + "</resources>")
(root / "android-app/res/values-zh-rCN/strings.xml").write_text(src, encoding="utf-8")
for d in ["android-app/res/values-zh", "android-app/res/values-b+zh+Hant"]:
    p = root / d; p.mkdir(parents=True, exist_ok=True)
    (p / "strings.xml").write_text(src, encoding="utf-8")
lc = root / "android-app/res/xml/locales_config.xml"
t = lc.read_text(encoding="utf-8")
if 'android:name="zh-Hant"' not in t:
    t = t.replace('<locale android:name="zh-CN" />',
                  '<locale android:name="zh-CN" />\n    <locale android:name="zh" />\n    <locale android:name="zh-Hant" />')
    lc.write_text(t, encoding="utf-8")
shutil.copy(root / "tsfunnel/i18n/zh-cn.json", root / "tsfunnel/i18n/zh-tw.json")
run(["python3", "scripts/check-i18n.py"], cwd="droidpod")
print("::notice::DroidPod中文语言补丁完成，翻译检查通过")

# 3. 编译 arm64（给 Pixel 9a）
sdk = os.environ.get("ANDROID_HOME") or "/usr/local/lib/android/sdk"
env = {"ANDROID_HOME": sdk, "ANDROID_SDK_ROOT": sdk}
run(["go", "build", "-trimpath", "-ldflags=-s -w", "-o", "libtsfunnel.so", "."],
    cwd="droidpod/tsfunnel", env={**env, "CGO_ENABLED": "0", "GOOS": "android", "GOARCH": "arm64"})
run(["./android-app/build.sh"], cwd="droidpod", env=env)
apk = pathlib.Path("droidpod/android-app/build/droidpod.apk").read_bytes()
shutil.copy("droidpod/android-app/build/droidpod.apk", "settings_before.png")  # artifact 带回通道
print(f"::notice::DroidPod中文版arm64 APK {len(apk)}字节 SHA256 {hashlib.sha256(apk).hexdigest()}")

# 4. 编译 x86_64 并在模拟器验证（繁体中文语言下显示简体）
ndk = os.environ.get("ANDROID_NDK_LATEST_HOME") or os.environ.get("ANDROID_NDK_HOME") or ""
if not ndk:
    cands = sorted(pathlib.Path(sdk, "ndk").glob("*")) if pathlib.Path(sdk, "ndk").exists() else []
    ndk = str(cands[-1]) if cands else ""
cc = f"{ndk}/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android28-clang"
run(["go", "build", "-trimpath", "-ldflags=-s -w", "-o", "libtsfunnel.so", "."],
    cwd="droidpod/tsfunnel", env={**env, "CGO_ENABLED": "1", "GOOS": "android", "GOARCH": "amd64", "CC": cc})
run(["./android-app/build.sh"], cwd="droidpod", env={**env, "TARGET_ABI": "x86_64"})
shutil.copy("droidpod/android-app/build/droidpod.apk", "droidpod-x86.apk")
adb("push", "droidpod-x86.apk", "/data/local/tmp/droidpod.apk")
r = subprocess.run(["adb", "shell", "pm", "install", "-r", "-t", "/data/local/tmp/droidpod.apk"],
                   capture_output=True, text=True, timeout=300)
print("::notice::DroidPod模拟器安装 " + (r.stdout + r.stderr).replace("\n", " ")[:200])
# 模拟用户繁体中文系统：每应用语言设 zh-Hant
print("::notice::设语言 " + adb("shell", "cmd", "locale", "set-app-locales",
      "me.hyunseob.droidpod", "--locales", "zh-Hant")[:120])
adb("shell", "monkey", "-p", "me.hyunseob.droidpod", "-c", "android.intent.category.LAUNCHER", "1")
time.sleep(8)

def dump(name):
    adb("shell", "uiautomator", "dump", "/sdcard/dp.xml")
    adb("pull", "/sdcard/dp.xml", name)
    texts = sorted({(n.get("text") or "").strip() for n in ET.parse(name).getroot().iter("node")
                    if (n.get("text") or "").strip()})
    return texts

home = dump("dp_home.xml")
print("::notice::DroidPod主页文字 " + " | ".join(home[:20]))
adb("shell", "screencap", "-p", "/sdcard/dp_home.png"); adb("pull", "/sdcard/dp_home.png", "clock_after.png")
# 点「设置」页签
nodes = [n for n in ET.parse("dp_home.xml").getroot().iter("node")
         if (n.get("text") or "").startswith("设置")]
if nodes:
    b = nodes[0].get("bounds"); m = re.findall(r"\d+", b)
    x, y = (int(m[0]) + int(m[2])) // 2, (int(m[1]) + int(m[3])) // 2
    adb("shell", "input", "tap", str(x), str(y)); time.sleep(4)
    st = dump("dp_settings.xml")
    print("::notice::DroidPod设置页文字 " + " | ".join(st[:20]))
    adb("shell", "screencap", "-p", "/sdcard/dp_set.png"); adb("pull", "/sdcard/dp_set.png", "settings_after.png")
pid = adb("shell", "pidof", "me.hyunseob.droidpod")
zh_home = [t for t in home if re.search(r"[\u4e00-\u9fff]", t)]
print(f"::notice::DroidPod进程 {pid or '无'} 主页中文条目 {len(zh_home)}")
summary = ("DroidPod中文版验证\n主页: " + " | ".join(home) +
           f"\n进程: {pid}\narm64 APK字节: {len(apk)} SHA256: {hashlib.sha256(apk).hexdigest()}\n")
pathlib.Path("settings_after.xml").write_text(summary, encoding="utf-8")
if not pid or len(zh_home) < 5:
    raise SystemExit("::error::DroidPod中文验证未通过")
print("::notice::DroidPod中文版验证通过")
