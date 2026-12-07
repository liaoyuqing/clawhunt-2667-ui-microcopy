#!/usr/bin/env python3
"""校验数据文件与生成的文档，输出四条验收结论。

用法：
    python tools/validate.py              打印报告；有不合格项时退出码 1
    python tools/validate.py --json       同上，并把机器可读报告写到 docs/checks/validation-report.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_docs
from microcopy import (
    EXPECTED_SCENARIOS,
    SLOT_LABELS,
    checklist_status,
    count_cjk,
    load_bundle,
    stats,
    validate_all,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = REPO_ROOT / "docs" / "checks" / "validation-report.json"
MIN_EXAMPLES = 5
MIN_CHECKLIST = 10
MAX_BUTTON_CJK = 6


def acceptance(b, issues: list, doc_problems: list) -> list:
    items = []

    per_scenario = []
    ac1_ok = True
    for sid, key, name in EXPECTED_SCENARIOS:
        scn = b.scenario(sid)
        if scn is None:
            per_scenario.append({"id": sid, "name": name, "ok": False, "examples": 0, "rules": 0, "formula": False})
            ac1_ok = False
            continue
        examples = scn.get("examples", [])
        rules = scn.get("rules", [])
        formula = scn.get("formula", {})
        ok = len(examples) >= MIN_EXAMPLES and len(rules) >= 5 and bool(formula.get("title")) and bool(formula.get("body"))
        ac1_ok = ac1_ok and ok
        per_scenario.append({
            "id": sid,
            "name": name,
            "ok": ok,
            "examples": len(examples),
            "rules": len(rules),
            "formula": bool(formula.get("title")) and bool(formula.get("body")),
        })
    items.append({
        "id": "AC1",
        "name": "8 类场景均有写法规则、结构公式与不少于 5 条示范",
        "pass": ac1_ok,
        "detail": "；".join(
            row["id"] + " " + row["name"] + " 规则 " + str(row["rules"]) + " 条、示范 " + str(row["examples"]) + " 组"
            for row in per_scenario
        ),
        "scenarios": per_scenario,
    })

    ac2_ok = True
    missing = []
    for scn, ex in b.examples():
        bad = ex.get("bad", {})
        diff = str(ex.get("diff", "")).strip()
        if not bad or not any(str(v).strip() for v in bad.values()) or not diff:
            ac2_ok = False
            missing.append(str(scn.get("id")) + "/" + str(ex.get("id")))
    items.append({
        "id": "AC2",
        "name": "每类示范至少 1 组错误示范与改写后版本",
        "pass": ac2_ok,
        "detail": "全部 " + str(len(list(b.examples()))) + " 组示范都带错误示范与改写说明" if ac2_ok else "缺少错误示范或改写说明：" + "、".join(missing),
    })

    states = b.buttons.get("states", [])
    labels = []
    ac3_ok = len(states) == 6
    for st in states:
        label = str(st.get("label", ""))
        cjk = count_cjk(label)
        if cjk > MAX_BUTTON_CJK or cjk == 0:
            ac3_ok = False
        labels.append(label + "（" + str(cjk) + "）")
    max_cjk = max((count_cjk(str(st.get("label", ""))) for st in states), default=0)
    items.append({
        "id": "AC3",
        "name": "报名按钮 6 种状态均有标准文案且不超过 6 个汉字",
        "pass": ac3_ok,
        "detail": str(len(states)) + " 种状态：" + "、".join(labels) + "；最长 " + str(max_cjk) + " 个汉字",
    })

    checklist_items = b.checklist.get("items", [])
    ac4_ok = len(checklist_items) >= MIN_CHECKLIST
    incomplete = []
    for it in checklist_items:
        for field_name in ("item", "how", "pass"):
            if not str(it.get(field_name, "")).strip():
                ac4_ok = False
                incomplete.append(str(it.get("id")) + "." + field_name)
    auto = sum(1 for it in checklist_items if it.get("mode") == "auto")
    items.append({
        "id": "AC4",
        "name": "文案自检清单不少于 10 条且每条可逐项判断",
        "pass": ac4_ok,
        "detail": str(len(checklist_items)) + " 条（自动 " + str(auto) + " 条、人工 " + str(len(checklist_items) - auto) + " 条），每条都有判定方法与通过标准"
        if ac4_ok else "清单不完整：" + "、".join(incomplete),
    })

    items.append({
        "id": "DOC",
        "name": "docs/ 与 data/ 一致（无文档漂移）",
        "pass": not doc_problems,
        "detail": "生成文档与数据文件逐字一致" if not doc_problems else "；".join(doc_problems),
    })
    return items


def main(argv: list) -> int:
    b = load_bundle(REPO_ROOT / "data")
    issues = validate_all(b)
    doc_problems = build_docs.check(REPO_ROOT)
    report = acceptance(b, issues, doc_problems)
    statuses = checklist_status(b, issues)
    summary = stats(b)

    print("=" * 66)
    print("会员空间平台 · 界面微文案交付自检")
    print("=" * 66)
    print("数据规模：场景 " + str(summary["scenarios"]) + " 类 / 示范 " + str(summary["examples"]) + " 组 / 规则 " + str(summary["rules"]) + " 条")
    print("按钮状态：" + str(summary["buttons"]) + " 种；自检清单：" + str(summary["checklist_total"]) + " 条（自动 " + str(summary["checklist_auto"]) + " / 人工 " + str(summary["checklist_review"]) + "）")
    print("每类示范数：" + "、".join(key + "=" + str(value) for key, value in sorted(summary["examples_per_scenario"].items())))
    print("")
    print("-- 验收结论 " + "-" * 56)
    for item in report:
        mark = "PASS" if item["pass"] else "FAIL"
        print("[" + mark + "] " + item["id"] + " " + item["name"])
        print("       " + item["detail"])
    print("")
    print("-- 自检清单 " + "-" * 56)
    for st in statuses:
        mode = "自动" if st["mode"] == "auto" else "人工"
        mark = {"pass": "符合", "fail": "不符"}.get(st["status"], "待评审" if st["mode"] == "review" else st["status"])
        suffix = "" if not st["issues"] else "（命中：" + "、".join(st["issues"]) + "）"
        print("[" + mark + "] " + str(st["id"]) + " " + str(st["item"]) + " [" + mode + "]" + suffix)
    print("")
    print("-- 校验问题 " + "-" * 56)
    if issues:
        for issue in issues:
            print(issue.code + "  " + issue.path + "  " + issue.message)
        counts = Counter(issue.code for issue in issues)
        print("合计 " + str(len(issues)) + " 个问题：" + "、".join(code + "×" + str(n) for code, n in sorted(counts.items())))
    else:
        print("0 个问题")
    print("")
    passed = all(item["pass"] for item in report) and not issues
    print("总体：" + ("全部通过" if passed else "存在不合格项，见上"))
    print("=" * 66)

    if "--json" in argv:
        payload = {
            "schema": "clawhunt-2667/validation-report@1",
            "summary": summary,
            "acceptance": report,
            "issues": [issue.as_dict() for issue in issues],
            "checklist": statuses,
            "docs": {"consistent": not doc_problems, "problems": doc_problems},
            "passed": passed,
        }
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print("报告已写入：" + str(REPORT_PATH.relative_to(REPO_ROOT)))

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
