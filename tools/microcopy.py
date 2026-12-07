"""会员空间平台产品微文案：数据加载、字数统计与校验规则。

仅依赖 Python 3.11 标准库。校验问题用 Issue(code, path, message) 表示；
code 前缀与 data/checklist.json 中「自动」条目一一对应，供 validate.py 汇总自检报告。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

CJK_MIN = 0x4E00
CJK_MAX = 0x9FFF

EXPECTED_SCENARIOS = [
    ("S1", "notification", "系统通知与站内信"),
    ("S2", "form", "表单校验提示"),
    ("S3", "error", "错误提示"),
    ("S4", "empty", "空状态"),
    ("S5", "success", "成功反馈"),
    ("S6", "confirm", "确认弹窗"),
    ("S7", "loading", "加载与等待"),
    ("S8", "message", "订阅消息与短信"),
]

EXPECTED_BUTTON_NAMES = ["可报名", "已报名", "候补中", "已满可候补", "需审核", "已结束"]
EXPECTED_DISABLED = {
    "open": False,
    "registered": True,
    "waitlisted": True,
    "full_waitlist": False,
    "review": False,
    "ended": True,
}
GENERIC_BUTTONS = {"确定", "确认", "是", "否", "好的", "OK", "ok"}
EMPTY_ACTION_BLACKLIST = {"刷新", "返回", "重试", "新建", "确定", "取消"}

SLOT_LABELS = {
    "title": "标题",
    "body": "正文",
    "message": "提示文案",
    "toast": "Toast 文案",
    "desc": "说明",
    "action": "主按钮",
    "secondary": "次按钮或次链接",
    "text": "等待文案",
    "ui": "界面状态",
    "sms": "短信全文",
    "sub_title": "订阅消息标题",
    "sub_body": "订阅消息正文",
    "field": "字段",
    "helper": "辅助说明",
    "code": "错误编号",
}

IMPLEMENTED_CHECKS = {
    "person",
    "marketing",
    "relative_time",
    "notification_next",
    "error_action",
    "title_limit",
    "button_limit",
    "form_action",
    "system_no_tech",
    "system_trace",
    "empty_action",
    "confirm_button",
    "confirm_irreversible",
    "placeholder",
    "sms_budget",
    "success_next",
    "loading_eta",
}

CHECK_PREFIX = {
    "person": ["HYG_PERSON"],
    "marketing": ["HYG_MARKETING"],
    "relative_time": ["HYG_RELATIVE"],
    "title_limit": ["LIMIT_S1_TITLE", "LIMIT_S6_TITLE", "LIMIT_S8_SUB_TITLE"],
    "button_limit": ["BTN_LABEL"],
    "notification_next": ["SEM_NOTIFICATION_NEXT"],
    "form_action": ["SEM_FORM_ACTION"],
    "error_action": ["SEM_ERROR_ACTION"],
    "system_no_tech": ["SEM_SYSTEM_TECH"],
    "system_trace": ["SEM_SYSTEM_TRACE"],
    "empty_action": ["SEM_EMPTY_ACTION"],
    "confirm_button": ["SEM_CONFIRM_BUTTON"],
    "confirm_irreversible": ["SEM_CONFIRM_IRREV"],
    "placeholder": ["VAR_"],
    "sms_budget": ["SMS_"],
    "success_next": ["SEM_SUCCESS_NEXT"],
    "loading_eta": ["SEM_LOADING_ETA"],
}

REQUIRED_LIMITS = {
    "S1": {"title": 20},
    "S8": {"sms": 70, "sub_title": 20, "sub_body": 60},
}


@dataclass(frozen=True)
class Issue:
    code: str
    path: str
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "path": self.path, "message": self.message}


@dataclass
class Bundle:
    root: Path
    style: dict
    scenarios: list
    buttons: dict
    checklist: dict

    def scenario(self, sid: str) -> dict | None:
        for scn in self.scenarios:
            if scn.get("id") == sid:
                return scn
        return None

    def examples(self) -> Iterator[tuple[dict, dict]]:
        for scn in self.scenarios:
            for ex in scn.get("examples", []):
                yield scn, ex


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_bundle(data_dir: Path | str) -> Bundle:
    root = Path(data_dir)
    doc = load_json(root / "scenarios.json")
    return Bundle(
        root=root,
        style=load_json(root / "style.json"),
        scenarios=doc["scenarios"],
        buttons=load_json(root / "button-states.json"),
        checklist=load_json(root / "checklist.json"),
    )


def count_chars(text: str) -> int:
    return len("".join(text.split()))


def count_cjk(text: str) -> int:
    return sum(1 for ch in text if CJK_MIN <= ord(ch) <= CJK_MAX)


def count(mode: str, text: str) -> int:
    if mode == "chars":
        return count_chars(text)
    if mode == "cjk":
        return count_cjk(text)
    raise ValueError(f"未知计数方式：{mode}")


def placeholder_names(text: str) -> list[str]:
    names: list[str] = []
    index = 0
    while index < len(text):
        if text[index] == "{":
            end = text.find("}", index + 1)
            if end == -1:
                names.append(text[index + 1:])
                break
            names.append(text[index + 1:end])
            index = end + 1
            continue
        index += 1
    return names


def render(text: str, variables: dict) -> str:
    out = text
    for name in sorted(variables, key=len, reverse=True):
        out = out.replace("{" + name + "}", str(variables[name]))
    return out


def _vars(ex: dict) -> dict:
    return ex.get("flags", {}).get("vars", {})


def _flags(ex: dict) -> dict:
    return ex.get("flags", {})


def good_slots(b: Bundle) -> Iterator[tuple[dict, dict, str, str]]:
    for scn, ex in b.examples():
        for slot, text in ex.get("good", {}).items():
            yield scn, ex, slot, text


def add(issues: list, code: str, path: str, message: str) -> None:
    issues.append(Issue(code, path, message))


def validate_style(b: Bundle) -> list:
    issues: list = []
    style = b.style
    if len(style.get("principles", [])) < 3:
        add(issues, "STYLE_PRINCIPLES", "style.json", "语气原则应不少于 3 条")
    if len(style.get("terms", [])) < 6:
        add(issues, "STYLE_TERMS", "style.json", "统一用词表应不少于 6 组")
    if len(style.get("channels", [])) != 3:
        add(issues, "STYLE_CHANNELS", "style.json", "三端差异表应覆盖工作台、小程序、官网")
    if not style.get("count_rule"):
        add(issues, "STYLE_COUNT_RULE", "style.json", "缺少字数计算口径")
    placeholder = style.get("placeholder", {})
    if not placeholder.get("example") or not placeholder.get("rules"):
        add(issues, "STYLE_PLACEHOLDER", "style.json", "缺少占位写法规则")
    banned = style.get("banned", {})
    for group in ("marketing", "relative_time", "blame"):
        if not banned.get(group):
            add(issues, "STYLE_BANNED", "style.json", f"缺少禁用词分组 {group}")
    return issues


def validate_structure(b: Bundle) -> list:
    issues: list = []
    if len(b.scenarios) != len(EXPECTED_SCENARIOS):
        add(issues, "SCN_COUNT", "scenarios.json",
            f"应为 {len(EXPECTED_SCENARIOS)} 类场景，实际 {len(b.scenarios)} 类")
    for index, expected in enumerate(EXPECTED_SCENARIOS):
        sid, key, name = expected
        if index >= len(b.scenarios):
            add(issues, "SCN_MISSING", sid, f"缺少场景「{name}」")
            continue
        scn = b.scenarios[index]
        if scn.get("id") != sid:
            add(issues, "SCN_ORDER", str(scn.get("id")), f"场景编号应为 {sid}")
        if scn.get("key") != key:
            add(issues, "SCN_KEY", sid, "key 应为 " + key + "，实际 " + str(scn.get("key")))
        if scn.get("name") != name:
            add(issues, "SCN_NAME", sid, f"名称应为「{name}」")
        if not scn.get("where") or not scn.get("goal"):
            add(issues, "SCN_META", sid, "适用位置与目标不能为空")
        if len(scn.get("rules", [])) < 5:
            add(issues, "SCN_RULES", sid, "写法规则应不少于 5 条，实际 " + str(len(scn.get("rules", []))) + " 条")
        formula = scn.get("formula", {})
        for field_name in ("title", "body"):
            if not formula.get(field_name):
                add(issues, "SCN_FORMULA", sid, f"结构公式缺少 {field_name}")
        if len(scn.get("examples", [])) < 5:
            add(issues, "SCN_EXAMPLES", sid, "示范应不少于 5 组，实际 " + str(len(scn.get("examples", []))) + " 组")
        if len(scn.get("anti_patterns", [])) < 3:
            add(issues, "SCN_ANTI", sid, "反例清单应不少于 3 条")
    seen: set = set()
    for scn, ex in b.examples():
        eid = str(ex.get("id"))
        path = str(scn.get("id")) + "/" + eid
        if eid in seen:
            add(issues, "EX_DUP", path, "示范编号重复")
        seen.add(eid)
        if not ex.get("scene"):
            add(issues, "EX_SCENE", path, "缺少场景说明")
        good = ex.get("good", {})
        bad = ex.get("bad", {})
        if not good or not any(str(v).strip() for v in good.values()):
            add(issues, "EX_GOOD", path, "改写后版本不能为空")
        if any(not str(v).strip() for v in good.values()):
            add(issues, "EX_GOOD_BLANK", path, "改写后版本存在空槽位")
        if not bad or not any(str(v).strip() for v in bad.values()):
            add(issues, "EX_BAD", path, "缺少错误示范")
        if good and good == bad:
            add(issues, "EX_BAD_SAME", path, "错误示范与改写后版本完全相同")
        if not ex.get("diff"):
            add(issues, "EX_DIFF", path, "缺少「改了什么」说明")
        for slot in list(good) + list(bad):
            if slot not in SLOT_LABELS:
                add(issues, "EX_SLOT", path, f"未知槽位 {slot}，无法渲染")
    return issues


def validate_limits(b: Bundle) -> list:
    issues: list = []
    for scn, ex in b.examples():
        variables = _vars(ex)
        limits = {lim["slot"]: lim for lim in scn.get("limits", [])}
        base = str(scn.get("id")) + "/" + str(ex.get("id"))
        for slot, text in ex.get("good", {}).items():
            lim = limits.get(slot)
            if not lim:
                continue
            value = render(str(text), variables)
            actual = count(lim["unit"], value)
            if actual > lim["max"]:
                code = "LIMIT_" + str(scn.get("id")) + "_" + slot.upper()
                add(issues, code, base + "." + slot,
                    SLOT_LABELS[slot] + " " + str(actual) + " " + lim["unit"] + "，超过上限 " + str(lim["max"]))
    for sid, required in REQUIRED_LIMITS.items():
        scn = b.scenario(sid)
        if scn is None:
            continue
        limits = {lim["slot"]: lim["max"] for lim in scn.get("limits", [])}
        for slot, maximum in required.items():
            if limits.get(slot) != maximum:
                add(issues, "LIMIT_REQUIRED", sid + "/" + slot,
                    "需求要求上限 " + str(maximum) + "，实际 " + str(limits.get(slot)))
    return issues


def validate_vars(b: Bundle) -> list:
    issues: list = []
    compiled = re.compile(b.style["placeholder"]["pattern"])
    for scn, ex in b.examples():
        variables = _vars(ex)
        base = str(scn.get("id")) + "/" + str(ex.get("id"))
        used: set = set()
        for slot, text in ex.get("good", {}).items():
            for name in placeholder_names(str(text)):
                used.add(name)
                token = "{" + name + "}"
                if not compiled.fullmatch(token):
                    add(issues, "VAR_FORMAT", base + "." + slot,
                        "占位 " + token + " 不符合 " + b.style["placeholder"]["example"] + " 格式")
                if name not in variables:
                    add(issues, "VAR_UNKNOWN", base + "." + slot, "占位 " + token + " 没有给出示例取值")
        for name in variables:
            if name not in used:
                add(issues, "VAR_UNUSED", base, "示例取值「" + str(name) + "」未在文案中使用")
    return issues


def validate_buttons(b: Bundle) -> list:
    issues: list = []
    btn = b.buttons
    if btn.get("limit_cjk") != 6:
        add(issues, "BTN_LIMIT", "button-states.json", "按钮汉字上限应为 6")
    states = btn.get("states", [])
    if len(states) != 6:
        add(issues, "BTN_COUNT", "button-states.json", "状态应为 6 种，实际 " + str(len(states)) + " 种")
    names = [st.get("name") for st in states]
    if names != EXPECTED_BUTTON_NAMES:
        add(issues, "BTN_STATE_NAMES", "button-states.json", "状态名称或顺序不符：" + "、".join(str(n) for n in names))
    for st in states:
        key = str(st.get("key"))
        label = str(st.get("label", ""))
        if not label:
            add(issues, "BTN_LABEL_EMPTY", key, "按钮文案不能为空")
            continue
        cjk = count_cjk(label)
        if cjk > 6:
            add(issues, "BTN_LABEL_TOO_LONG", key, "按钮「" + label + "」" + str(cjk) + " 个汉字，超过 6")
        if count_chars(label) != cjk:
            add(issues, "BTN_LABEL_CHARSET", key, "按钮「" + label + "」含非汉字字符")
        if key in EXPECTED_DISABLED and bool(st.get("disabled")) != EXPECTED_DISABLED[key]:
            add(issues, "BTN_DISABLED", key, "状态「" + str(st.get("name")) + "」可点状态不符")
        for field_name in ("when", "click", "helper", "aria_label", "analytics"):
            if not str(st.get(field_name, "")).strip():
                add(issues, "BTN_FIELD", key, "缺少 " + field_name)
        if count_chars(str(st.get("helper", ""))) > 30:
            add(issues, "BTN_HELPER_LONG", key, "辅助说明超过 30 字")
        if st.get("disabled") and "不响应" not in str(st.get("click", "")):
            add(issues, "BTN_CLICK_DISABLED", key, "不可点状态需说明点击行为")
    return issues


def validate_checklist(b: Bundle) -> list:
    issues: list = []
    items = b.checklist.get("items", [])
    if len(items) < 10:
        add(issues, "CHK_COUNT", "checklist.json", "自检清单应不少于 10 条，实际 " + str(len(items)) + " 条")
    seen: set = set()
    for it in items:
        iid = str(it.get("id"))
        if iid in seen:
            add(issues, "CHK_DUP", iid, "自检条目编号重复")
        seen.add(iid)
        for field_name in ("item", "how", "pass"):
            if not str(it.get(field_name, "")).strip():
                add(issues, "CHK_FIELD", iid, "缺少 " + field_name)
        mode = it.get("mode")
        if mode not in ("auto", "review"):
            add(issues, "CHK_MODE", iid, "未知判定方式 " + str(mode))
        if mode == "auto" and it.get("check") not in IMPLEMENTED_CHECKS:
            add(issues, "CHK_AUTO_IMPL", iid, "自动项没有对应实现：" + str(it.get("check")))
    return issues


def validate_hygiene(b: Bundle) -> list:
    issues: list = []
    style = b.style
    person = style.get("person", {}).get("forbid", [])
    banned = style.get("banned", {})
    groups = [
        ("HYG_PERSON", person, "敬称"),
        ("HYG_MARKETING", banned.get("marketing", []), "营销用语"),
        ("HYG_RELATIVE", banned.get("relative_time", []), "相对时间"),
        ("HYG_BLAME", banned.get("blame", []), "责备用语"),
    ]
    for scn, ex, slot, text in good_slots(b):
        path = str(scn.get("id")) + "/" + str(ex.get("id")) + "." + slot
        for code, words, label in groups:
            for word in words:
                if word in str(text):
                    add(issues, code, path, "出现" + label + "「" + word + "」")
    for st in b.buttons.get("states", []):
        for field_name in ("label", "helper", "aria_label", "click"):
            text = str(st.get(field_name, ""))
            path = "button-states/" + str(st.get("key")) + "." + field_name
            for code, words, label in groups:
                for word in words:
                    if word in text:
                        add(issues, "HYG_BUTTON", path, "按钮文案出现" + label + "「" + word + "」")
    return issues


def validate_semantics(b: Bundle) -> list:
    issues: list = []
    for scn, ex in b.examples():
        sid = str(scn.get("id"))
        eid = str(ex.get("id"))
        base = sid + "/" + eid
        key = scn.get("key")
        good = ex.get("good", {})
        flags = _flags(ex)
        if key == "notification":
            body = str(good.get("body", ""))
            has_time = re.search(r"\d{1,2}\s*月\s*\d{1,2}\s*日|\d{1,2}:\d{2}", body) is not None
            has_entry = any(word in body for word in ("页", "中心", "我的", "入口"))
            if not (has_time or has_entry):
                add(issues, "SEM_NOTIFICATION_NEXT", base + ".body", "正文缺少具体时间或明确入口")
        if key == "form":
            message = str(good.get("message", ""))
            if not any(word in message for word in ("需", "请填", "请重新", "改为", "最多", "超过", "晚于", "如", "请选择")):
                add(issues, "SEM_FORM_ACTION", base + ".message", "提示缺少修改方式")
        if key == "error":
            kind = flags.get("kind")
            message = str(good.get("message", ""))
            if kind == "user":
                if not any(word in message for word in ("加入", "重试", "重新", "压缩", "点", "选择", "上传")):
                    add(issues, "SEM_ERROR_ACTION", base + ".message", "用户可处理类缺少可执行动作")
            if kind == "system":
                lowered = message.lower()
                for token in ("http", "exception", "traceback", "sql", "stack", "500", "502", "503", "404"):
                    if token in lowered:
                        add(issues, "SEM_SYSTEM_TECH", base + ".message", "系统故障文案泄漏技术细节")
                        break
                if re.search(r"[A-Z0-9]{4}-[A-Z0-9]{4}", message) is None:
                    add(issues, "SEM_SYSTEM_TRACE", base + ".message", "缺少错误编号")
                if "联系" not in message:
                    add(issues, "SEM_SYSTEM_TRACE", base + ".message", "缺少联系入口")
        if key == "empty":
            action = str(good.get("action", ""))
            if action in EMPTY_ACTION_BLACKLIST or count_cjk(action) < 3:
                add(issues, "SEM_EMPTY_ACTION", base + ".action", "空状态主按钮「" + action + "」不是有效动作")
            if flags.get("kind") == "no_result":
                echo = str(flags.get("echo", ""))
                blob = "".join(str(v) for v in good.values())
                if echo and echo not in blob:
                    add(issues, "SEM_EMPTY_ECHO", base, "搜索无结果未回显搜索词")
        if key == "confirm":
            action = str(good.get("action", ""))
            if action in GENERIC_BUTTONS:
                add(issues, "SEM_CONFIRM_BUTTON", base + ".action", "确认弹窗主按钮使用了通用词")
            if count_cjk(action) < 3:
                add(issues, "SEM_CONFIRM_BUTTON", base + ".action", "主按钮应写成动词＋对象")
            if flags.get("irreversible"):
                body = str(good.get("body", ""))
                if not any(word in body for word in ("无法恢复", "不能恢复", "不可恢复", "不能再用")):
                    add(issues, "SEM_CONFIRM_IRREV", base + ".body", "不可逆操作未说明不可恢复")
                if re.search(r"\d+", body) is None:
                    add(issues, "SEM_CONFIRM_IRREV", base + ".body", "未写明受影响数量")
        if key == "success":
            desc = str(good.get("desc", ""))
            if not any(word in desc for word in ("站内信", "通知", "小时", "工作日", "「", "后", "可", "当天")):
                add(issues, "SEM_SUCCESS_NEXT", base + ".desc", "成功反馈缺少下一步或后续")
        if key == "loading":
            wait = flags.get("wait_seconds", 0)
            text = str(good.get("text", ""))
            if wait > 3:
                if not any(word in text for word in ("预计", "最多")):
                    add(issues, "SEM_LOADING_ETA", base + ".text", "超过 3 秒未给预计时间")
                if re.search(r"\d+\s*(秒|分钟)", text) is None:
                    add(issues, "SEM_LOADING_ETA", base + ".text", "预计时间缺少数字与单位")
        if key == "message":
            check_message_example(issues, base, good, flags)
    return issues


def check_message_example(issues: list, base: str, good: dict, flags: dict) -> None:
    kind = flags.get("kind")
    variables = flags.get("vars", {})
    if kind in ("sms", "code"):
        sms = render(str(good.get("sms", "")), variables)
        length = count_chars(sms)
        if length > 70:
            add(issues, "SMS_LENGTH", base + ".sms", "代入变量后 " + str(length) + " 字，超过 70")
        if "【会员空间】" not in sms:
            add(issues, "SMS_SIGNATURE", base + ".sms", "缺少签名【会员空间】")
        if kind == "sms" and "退订回T" not in sms:
            add(issues, "SMS_OPTOUT", base + ".sms", "缺少退订方式")
        if kind == "code" and "退订" in sms:
            add(issues, "SMS_CODE_OPTOUT", base + ".sms", "验证码短信不应包含退订")
    if kind == "sub":
        title = render(str(good.get("sub_title", "")), variables)
        body = render(str(good.get("sub_body", "")), variables)
        if count_chars(title) > 20:
            add(issues, "SMS_SUB_TITLE", base + ".sub_title", "订阅消息标题超过 20 字")
        if count_chars(body) > 60:
            add(issues, "SMS_SUB_BODY", base + ".sub_body", "订阅消息正文超过 60 字")


def validate_all(b: Bundle) -> list:
    issues: list = []
    for func in (
        validate_style,
        validate_structure,
        validate_limits,
        validate_vars,
        validate_buttons,
        validate_checklist,
        validate_hygiene,
        validate_semantics,
    ):
        issues.extend(func(b))
    issues.sort(key=lambda item: (item.code, item.path))
    return issues


def checklist_status(b: Bundle, issues: list) -> list:
    status = []
    for it in b.checklist.get("items", []):
        failed: list = []
        if it.get("mode") == "auto":
            for prefix in CHECK_PREFIX.get(it.get("check"), []):
                failed.extend(issue.code for issue in issues if issue.code.startswith(prefix))
        status.append({
            "id": it.get("id"),
            "item": it.get("item"),
            "mode": it.get("mode"),
            "status": "pass" if not failed else "fail",
            "issues": sorted(set(failed)),
        })
    return status


def stats(b: Bundle) -> dict:
    examples = list(b.examples())
    per_scenario = {}
    for scn in b.scenarios:
        per_scenario[str(scn.get("id"))] = len(scn.get("examples", []))
    return {
        "scenarios": len(b.scenarios),
        "examples": len(examples),
        "examples_per_scenario": per_scenario,
        "reward_bad_examples": sum(1 for _, ex in examples if ex.get("bad")),
        "buttons": len(b.buttons.get("states", [])),
        "checklist_total": len(b.checklist.get("items", [])),
        "checklist_auto": sum(1 for it in b.checklist.get("items", []) if it.get("mode") == "auto"),
        "checklist_review": sum(1 for it in b.checklist.get("items", []) if it.get("mode") == "review"),
        "rules": sum(len(scn.get("rules", [])) for scn in b.scenarios),
    }
