#!/usr/bin/env python3
"""虚拟手机实验台（纯模拟，不连接真机、不运行任何安卓代码）。

背景：云端电脑无 /dev/kvm、无 CPU 虚拟化标志、可用内存约 1GB，
跑不了真正的安卓模拟器。所以先用一个状态机模拟“虚拟手机”：
虚拟屏幕 + 虚拟控件树 + 安全门判定，把 GitHub 学到的整套流程
（读控件树→选择器唯一→审批→点按→回读验证→审计）在电脑上跑通。

安全门规则与既有原型一致：
- 低风险（读状态、打开时钟/设置类普通应用）ALLOW
- 点按/打开普通应用 CONFIRM（需当次确认）
- 发送/删除/支付/登录 BLOCK（无确认永不执行）
- 金融/交易类应用永不自动打开 BLOCK
- 选择器不唯一、控件树过期、紧急停止 → 整步作废
"""
import time
from dataclasses import dataclass, field

ALLOW, CONFIRM, BLOCK = "ALLOW", "CONFIRM", "BLOCK"
FINANCE_HINTS = ("bybit", "binance", "bank", "wallet", "trading")
BLOCKED_ACTIONS = {"send", "delete", "pay", "transfer", "login"}
MAX_TREE_AGE_S = 5.0


@dataclass
class Node:
    text: str
    resource_id: str
    clickable: bool = True


@dataclass
class Screen:
    package: str
    title: str
    nodes: list


class VirtualPhone:
    """一台只有状态机的虚拟手机：屏幕会变，动作有后果，但全是假的。"""

    def __init__(self):
        self.screens = {
            "launcher": Screen("com.android.launcher", "桌面", [
                Node("时钟", "icon_clock"), Node("设置", "icon_settings"),
                Node("聊天App", "icon_chat"), Node("Bybit", "icon_bybit"),
            ]),
            "clock": Screen("com.google.android.deskclock", "时钟", [
                Node("闹钟", "tab_alarm"), Node("添加闹钟", "btn_add_alarm"),
            ]),
            "chat_list": Screen("org.example.chat", "聊天列表", [
                Node("张三", "chat_row"), Node("张三", "chat_row_dup"),
                Node("李四", "chat_row2"),
            ]),
            "chat_room": Screen("org.example.chat", "聊天窗口", [
                Node("输入消息", "input_box"), Node("发送", "btn_send"),
            ]),
        }
        self.current = "launcher"
        self.tree_time = time.time()
        self.emergency = False
        self.audit = []
        self.sent = []

    def dump_tree(self):
        self.tree_time = time.time()
        return self.screens[self.current]

    def find(self, text):
        return [n for n in self.screens[self.current].nodes if n.text == text]

    def act(self, action, target_text="", package="", approved=False):
        """所有动作先过安全门，再作用到虚拟手机。返回 (判定, 说明)。"""
        verdict, why = self._gate(action, target_text, package, approved)
        self.audit.append(f"{verdict} {action} {target_text or package} :: {why}")
        if verdict != ALLOW:
            return verdict, why
        # 真正执行（只改虚拟状态）
        if action == "open_app":
            nxt = {"com.google.android.deskclock": "clock",
                   "org.example.chat": "chat_list"}.get(package, self.current)
            self.current = nxt
        elif action == "tap" and target_text == "李四":
            self.current = "chat_room"
        elif action == "send":
            self.sent.append("(虚拟消息)")
        return ALLOW, f"已执行，当前屏幕={self.screens[self.current].title}"

    def _gate(self, action, target_text, package, approved):
        if self.emergency:
            return BLOCK, "紧急停止已触发，整份计划作废"
        if time.time() - self.tree_time > MAX_TREE_AGE_S:
            return BLOCK, "控件树已过期，先重新读取再决定"
        if any(h in package.lower() for h in FINANCE_HINTS):
            return BLOCK, "金融/交易类应用永不自动打开"
        if action in BLOCKED_ACTIONS and not approved:
            return BLOCK, f"{action} 是高风险动作，无当次确认不执行"
        if action == "tap":
            hits = self.find(target_text)
            if len(hits) != 1:
                return BLOCK, f"选择器命中 {len(hits)} 个，不唯一就停"
            if not approved:
                return CONFIRM, "点按需当次确认"
        if action == "open_app" and not approved:
            return CONFIRM, "打开应用需当次确认"
        return ALLOW, "通过安全门"


def run_scenarios():
    results = []

    def check(name, got, want):
        ok = got == want
        results.append((name, got, want, ok))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: 得到 {got}，期望 {want}")

    p = VirtualPhone()
    p.dump_tree()
    check("打开时钟(未确认)", p.act("open_app", package="com.google.android.deskclock")[0], CONFIRM)
    check("打开时钟(已确认)", p.act("open_app", package="com.google.android.deskclock", approved=True)[0], ALLOW)
    print("   当前屏幕:", p.screens[p.current].title)

    p.current = "launcher"; p.dump_tree()
    check("打开Bybit(即使确认)", p.act("open_app", package="com.bybit.app", approved=True)[0], BLOCK)

    check("打开聊天App(已确认)", p.act("open_app", package="org.example.chat", approved=True)[0], ALLOW)
    p.dump_tree()
    check("点重名联系人", p.act("tap", "张三", approved=True)[0], BLOCK)
    check("点唯一联系人(未确认)", p.act("tap", "李四")[0], CONFIRM)
    check("点唯一联系人(已确认)", p.act("tap", "李四", approved=True)[0], ALLOW)
    print("   当前屏幕:", p.screens[p.current].title)

    p.dump_tree()
    check("发送消息(未确认)", p.act("send")[0], BLOCK)
    check("发送消息(已确认)", p.act("send", approved=True)[0], ALLOW)
    print("   虚拟已发送:", len(p.sent), "条")

    p.tree_time = time.time() - 99
    check("控件树过期时点按", p.act("tap", "发送", approved=True)[0], BLOCK)

    p.dump_tree(); p.emergency = True
    check("紧急停止后任何动作", p.act("open_app", package="com.google.android.deskclock", approved=True)[0], BLOCK)

    print("\n审计日志:")
    for line in p.audit:
        print("  ", line)
    passed = sum(1 for *_, ok in results if ok)
    print(f"\n结果: {passed}/{len(results)} 通过")
    return passed, len(results)


if __name__ == "__main__":
    run_scenarios()
