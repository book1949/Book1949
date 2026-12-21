#!/usr/bin/env python3
"""Portal 中文版：克隆上游固定提交，只改界面语言，编译 arm64 debug APK。
不做模拟器验证。APK 借道 artifact 的 settings_before.png 文件名带回。
"""
import hashlib, json, os, pathlib, re, shutil, subprocess, zipfile
from xml.sax.saxutils import escape

def run(cmd, cwd=None, env=None, timeout=1800):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    print((r.stdout or "")[-4000:]); print((r.stderr or "")[-4000:])
    if r.returncode != 0:
        tail = ((r.stdout or "") + "\n" + (r.stderr or ""))[-2500:]
        pathlib.Path("settings_after.xml").write_text(tail, encoding="utf-8")
        msg = tail.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error::命令失败 {' '.join(cmd)} rc={r.returncode} {msg}")
        raise SystemExit(1)
    return r

# 1. 克隆上游并固定到已核查提交
if os.path.exists("mobilerun-portal"):
    shutil.rmtree("mobilerun-portal")
run(["git", "clone", "--quiet", "https://github.com/droidrun/mobilerun-portal", "mobilerun-portal"])
run(["git", "checkout", "--quiet", "be03a67"], cwd="mobilerun-portal")
root = pathlib.Path("mobilerun-portal")

# 2. 只改语言：691 条界面字符串译成简体中文（主要功能带括号说明）
trans = {}
for i in range(1, 5):
    p = pathlib.Path(f"emulator-lab/portal-translations/part{i}.json")
    trans.update(json.loads(p.read_text(encoding="utf-8")))
src_path = root / "app/src/main/res/values/strings.xml"
text = src_path.read_text(encoding="utf-8")
seen = []
def enc(v):
    v = v.replace("\\'", "'").replace('\\"', '"')
    quoted = len(v) >= 2 and v[0] == '"' and v[-1] == '"'
    core = v[1:-1] if quoted else v
    core = escape(core).replace("'", "\\'").replace('"', '\\"')
    if core.startswith(("@", "?")):
        core = "\\" + core
    return f'"{core}"' if quoted else core
def repl(m):
    seen.append(m.group(2))
    return m.group(1) + enc(trans[m.group(2)]) + m.group(4)
new = re.sub(r'(<string\s+name="([^"]+)"[^>]*>)(.*?)(</string>)', repl, text, flags=re.S)
assert len(seen) == 691 and set(seen) == set(trans), (len(seen), set(trans) - set(seen))
src_path.write_text(new, encoding="utf-8")
locale = re.sub(r'\s*<string\s+name="(?:language_english|language_korean)"[^>]*>.*?</string>', "", new, flags=re.S)
for d in ["values-zh", "values-zh-rCN", "values-zh-rTW", "values-b+zh+Hant"]:
    p = root / "app/src/main/res" / d
    p.mkdir(parents=True, exist_ok=True)
    (p / "strings.xml").write_text(locale, encoding="utf-8")
print(f"::notice::Portal中文语言补丁完成 {len(seen)}条，只改语言文件")

# 3. 编译 arm64（init script 只限定 ABI，不改应用源码/功能/布局/图标/包名）
init = pathlib.Path("/tmp/arm64.init.gradle")
init.write_text(
    'allprojects {\n'
    '    plugins.withId("com.android.application") {\n'
    '        android { defaultConfig { ndk { abiFilters "arm64-v8a" } } }\n'
    '    }\n'
    '}\n', encoding="utf-8")
run(["chmod", "+x", "gradlew"], cwd="mobilerun-portal")
# 上游 CI 用 JDK 17；runner 默认 Java 25 会让旧 Kotlin 插件报错，选已装的 17。
jdk17 = None
for pat in ["/usr/lib/jvm/*17*", "/opt/hostedtoolcache/Java_Temurin-Hotspot_jdk/17*/x64",
            "/opt/hostedtoolcache/Java*/*17*/x64"]:
    cands = sorted(pathlib.Path("/").glob(pat.lstrip("/")))
    cands = [c for c in cands if (c / "bin/java").exists()]
    if cands:
        jdk17 = str(cands[-1]); break
print(f"::notice::使用 JDK17 路径 {jdk17}")
env = {"JAVA_HOME": jdk17} if jdk17 else {}
run(["./gradlew", "--init-script", str(init), ":app:assembleDebug", "--no-daemon"],
    cwd="mobilerun-portal", env=env)
apks = sorted((root / "app/build/outputs/apk/debug").glob("*.apk"))
assert len(apks) == 1, apks
apk_path = apks[0]
apk = apk_path.read_bytes()
with zipfile.ZipFile(apk_path) as z:
    abis = sorted({n.split("/")[1] for n in z.namelist() if n.startswith("lib/") and len(n.split("/")) > 2})
print(f"::notice::Portal中文版arm64 APK {apk_path.name} {len(apk)}字节 SHA256 {hashlib.sha256(apk).hexdigest()} ABIs={abis}")
assert abis == ["arm64-v8a"], abis
shutil.copy(apk_path, "settings_before.png")  # artifact 带回通道
summary = (f"Portal中文版编译完成（未做模拟器验证）\n文件: {apk_path.name}\n"
           f"字节: {len(apk)}\nSHA256: {hashlib.sha256(apk).hexdigest()}\nABIs: {abis}\n")
pathlib.Path("settings_after.xml").write_text(summary, encoding="utf-8")
print("::notice::Portal中文版编译完成，未做模拟器验证")
