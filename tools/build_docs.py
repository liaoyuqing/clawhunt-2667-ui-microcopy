#!/usr/bin/env python3
"""把 data/*.json 渲染成 docs/ 下的 Markdown，避免文档与数据两处维护。

用法：
    python tools/build_docs.py            重新生成 docs/
    python tools/build_docs.py --check    只比对磁盘内容，不写盘；不一致时退出 1
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from microcopy import Bundle, SLOT_LABELS, count_chars, count_cjk, load_bundle

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"

BANNED_LABELS = {
    "marketing": "营销与夸大",
    "relative_time": "相对时间",
    "blame": "责备用户",
    "vague": "空洞词",
}


def table(headers: list, rows: list) -> str:
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        cells = [str(cell).replace("|", "/") for cell in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def blockquote(lines: list) -> str:
    return "\n".join("> " + line for line in lines)


def render_example(index: int, ex: dict) -> str:
    out = ["#### 示范 " + str(index) + "（" + str(ex.get("id")) + "）", ""]
    out.append("**场景**：" + str(ex.get("scene", "")))
    out.append("")
    bad = ex.get("bad", {})
    good = ex.get("good", {})
    bad_lines = []
    for slot, text in bad.items():
        bad_lines.append("**" + SLOT_LABELS.get(slot, slot) + "**：" + str(text))
    out.append("**错误示范**")
    out.append("")
    out.append(blockquote(bad_lines))
    out.append("")
    good_lines = []
    for slot, text in good.items():
        good_lines.append("**" + SLOT_LABELS.get(slot, slot) + "**：" + str(text))
    out.append("**改写后**")
    out.append("")
    out.append(blockquote(good_lines))
    out.append("")
    out.append("**改了什么**：" + str(ex.get("diff", "")))
    out.append("")
    return "\n".join(out)


def render_scenario(scn: dict, order: int) -> str:
    sid = str(scn.get("id"))
    out = ["### 6." + str(order) + " " + str(scn.get("name")) + "（" + str(scn.get("key")) + "）", ""]
    out.append("**适用位置**：" + str(scn.get("where", "")))
    out.append("")
    out.append("**目标**：" + str(scn.get("goal", "")))
    out.append("")
    rules = scn.get("rules", [])
    out.append("**写法规则**")
    out.append("")
    for number, rule in enumerate(rules, start=1):
        out.append(str(number) + ". " + str(rule))
    out.append("")
    formula = scn.get("formula", {})
    out.append("**结构公式**")
    out.append("")
    for slot in ("title", "body"):
        if formula.get(slot):
            out.append("- " + SLOT_LABELS.get(slot, slot) + "：" + str(formula[slot]))
    if formula.get("example"):
        out.append("- 代入示例：" + str(formula["example"]))
    out.append("")
    limits = scn.get("limits", [])
    if limits:
        out.append("**字数上限**")
        out.append("")
        rows = []
        for lim in limits:
            unit = "字符" if lim.get("unit") == "chars" else "汉字"
            rows.append([
                SLOT_LABELS.get(str(lim.get("slot")), str(lim.get("slot"))),
                str(lim.get("max")) + " " + unit,
            ])
        out.append(table(["槽位", "上限"], rows))
        out.append("")
    out.append("**示范（" + str(len(scn.get("examples", []))) + " 组）**")
    out.append("")
    for number, ex in enumerate(scn.get("examples", []), start=1):
        out.append(render_example(number, ex))
    anti = scn.get("anti_patterns", [])
    if anti:
        out.append("**反例清单**")
        out.append("")
        for item in anti:
            out.append("- " + str(item))
        out.append("")
    return "\n".join(out)


def render_chapter(b: Bundle) -> str:
    style = b.style
    out = ["# " + str(style.get("title", "产品界面微文案手册")), ""]
    out.append("> 本文档由 tools/build_docs.py 从 data/*.json 生成。要改文案，改数据文件后重新生成，不要手改本文件。")
    out.append("")
    if style.get("scope"):
        out.append("**覆盖范围**：" + str(style["scope"]))
        out.append("")
    if style.get("audience"):
        out.append("**读者**：" + str(style["audience"]))
        out.append("")
    out.append("## 0. 怎么用这本手册")
    out.append("")
    for number, rule in enumerate(style.get("style_rules", []), start=1):
        out.append(str(number) + ". " + str(rule))
    out.append("")
    out.append("## 1. 语气三原则")
    out.append("")
    rows = [[str(p.get("name")), str(p.get("detail"))] for p in style.get("principles", [])]
    out.append(table(["原则", "说明"], rows))
    out.append("")
    person = style.get("person", {})
    out.append("## 2. 人称与称呼")
    out.append("")
    out.append("- 统一用「" + str(person.get("use", "你")) + "」。")
    if person.get("forbid"):
        out.append("- 禁止出现：" + "、".join("「" + str(w) + "」" for w in person["forbid"]) + "。")
    if person.get("note"):
        out.append("- " + str(person["note"]))
    out.append("")
    banned = style.get("banned", {})
    out.append("## 3. 禁用与慎用")
    out.append("")
    for group in ("marketing", "relative_time", "blame", "vague"):
        words = banned.get(group, [])
        if words:
            out.append("- **" + BANNED_LABELS.get(group, group) + "**：" + "、".join("「" + str(w) + "」" for w in words))
    out.append("")
    out.append("禁用词命中即为不合格；确需表达同一意思时，改成具体动作、具体时间或具体对象。")
    out.append("")
    out.append("## 4. 统一用词")
    out.append("")
    rows = []
    for term in style.get("terms", []):
        rows.append([
            str(term.get("concept")),
            str(term.get("use")),
            "、".join(str(w) for w in term.get("avoid", [])) or "无",
            str(term.get("note", "")),
        ])
    out.append(table(["概念", "统一写法", "不要写", "备注"], rows))
    out.append("")
    out.append("## 5. 三端差异")
    out.append("")
    rows = []
    for channel in style.get("channels", []):
        rows.append([
            str(channel.get("name")),
            str(channel.get("stack")),
            str(channel.get("patterns")),
            str(channel.get("limits")),
        ])
    out.append(table(["端", "技术栈", "常用组件与场景", "该端字数限制"], rows))
    out.append("")
    out.append("## 6. 字数与占位")
    out.append("")
    out.append("**字数口径**：" + str(style.get("count_rule", "")))
    out.append("")
    placeholder = style.get("placeholder", {})
    out.append("**变量占位写法**（示例 " + str(placeholder.get("example", "")) + "）")
    out.append("")
    for rule in placeholder.get("rules", []):
        out.append("- " + str(rule))
    out.append("")
    if style.get("error_code_pattern"):
        out.append("**错误编号格式**：" + str(style["error_code_pattern"]) + "（形如 C4D1-8830）。")
        out.append("")
    out.append("## 7. 八类场景")
    out.append("")
    out.append("每类都给出适用位置、目标、写法规则、结构公式、字数上限、示范与反例。示范里的 ❌ 是常见错误写法，紧跟的 ✅ 是可直接落地的改写。")
    out.append("")
    for order, scn in enumerate(b.scenarios, start=1):
        out.append(render_scenario(scn, order))
    return "\n".join(out).rstrip() + "\n"


def render_buttons(b: Bundle) -> str:
    btn = b.buttons
    states = btn.get("states", [])
    out = ["# 报名按钮六种状态文案", ""]
    out.append("> 本文档由 tools/build_docs.py 从 data/button-states.json 生成，请勿手改。")
    out.append("")
    if btn.get("scope"):
        out.append("**适用位置**：" + str(btn["scope"]))
        out.append("")
    out.append("**上限**：按钮文字不超过 " + str(btn.get("limit_cjk")) + " 个汉字，且只允许汉字。")
    out.append("")
    if btn.get("priority_note"):
        out.append("**状态判定顺序**：" + str(btn["priority_note"]))
        out.append("")
    out.append("## 一览")
    out.append("")
    rows = []
    for st in states:
        label = str(st.get("label", ""))
        rows.append([
            str(st.get("name")),
            label,
            str(count_cjk(label)),
            "否" if st.get("disabled") else "是",
        ])
    out.append(table(["状态", "按钮文案", "汉字数", "可点击"], rows))
    out.append("")
    for st in states:
        out.append("## " + str(st.get("name")) + "（" + str(st.get("key")) + "）")
        out.append("")
        label = str(st.get("label", ""))
        out.append("- 按钮文案：**" + label + "**（" + str(count_cjk(label)) + " 个汉字）")
        out.append("- 出现时机：" + str(st.get("when", "")))
        out.append("- 点击行为：" + str(st.get("click", "")))
        out.append("- 辅助说明：" + str(st.get("helper", "")))
        out.append("- 读屏标签：" + str(st.get("aria_label", "")))
        out.append("- 埋点事件：" + str(st.get("analytics", "")))
        out.append("")
    rules = btn.get("rules", [])
    if rules:
        out.append("## 按钮文案规则")
        out.append("")
        for number, rule in enumerate(rules, start=1):
            out.append(str(number) + ". " + str(rule))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_checklist(b: Bundle) -> str:
    chk = b.checklist
    items = chk.get("items", [])
    auto = sum(1 for it in items if it.get("mode") == "auto")
    out = ["# " + str(chk.get("title", "文案自检清单")), ""]
    out.append("> 本文档由 tools/build_docs.py 从 data/checklist.json 生成，请勿手改。")
    out.append("")
    if chk.get("intro"):
        out.append(str(chk["intro"]))
        out.append("")
    out.append("共 " + str(len(items)) + " 条：自动判定 " + str(auto) + " 条（tools/validate.py 执行），人工判定 " + str(len(items) - auto) + " 条（评审当场确认）。")
    out.append("")
    rows = []
    for it in items:
        rows.append([
            str(it.get("id")),
            str(it.get("item")),
            str(it.get("how")),
            str(it.get("pass")),
            "自动" if it.get("mode") == "auto" else "人工",
        ])
    out.append(table(["编号", "检查项", "判定方法", "通过标准", "方式"], rows))
    out.append("")
    out.append("## 逐项判断口径")
    out.append("")
    out.append("每条都必须能给出「符合 / 不符合」的结论，不打分、不使用「基本符合」。人工项由评审人对照示例与截图确认，结论写在评审记录里。")
    out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_all(b: Bundle) -> dict:
    return {
        "docs/microcopy-chapter.md": render_chapter(b),
        "docs/button-states.md": render_buttons(b),
        "docs/checklist.md": render_checklist(b),
    }


def write_all(b: Bundle, root: Path = REPO_ROOT) -> list:
    written = []
    for rel, text in render_all(b).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        written.append(path)
    return written


def check(root: Path = REPO_ROOT) -> list:
    b = load_bundle(root / "data")
    problems = []
    for rel, text in render_all(b).items():
        path = root / rel
        if not path.exists():
            problems.append(rel + " 不存在")
            continue
        disk = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if disk != text:
            problems.append(rel + " 与 data/ 不一致，请重新运行 python tools/build_docs.py")
    return problems


def main(argv: list) -> int:
    root = REPO_ROOT
    b = load_bundle(root / "data")
    if "--check" in argv:
        problems = check(root)
        for item in problems:
            print("[文档漂移] " + item)
        if problems:
            return 1
        print("[文档一致] docs/ 与 data/ 完全一致")
        return 0
    for path in write_all(b, root):
        print("[已生成] " + str(path.relative_to(root)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
