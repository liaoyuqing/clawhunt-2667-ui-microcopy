#!/usr/bin/env python3
"""microcopy 校验器的正向与反向对照测试。

正向：当前数据必须 0 问题、四条验收全部通过、文档与数据一致。
反向：故意改坏一处数据，必须命中对应的 issue code；这证明校验器不是空转。
运行：python -m unittest discover -s tests -v
"""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import build_docs  # noqa: E402
import microcopy  # noqa: E402
from microcopy import (  # noqa: E402
    count_chars,
    count_cjk,
    load_bundle,
    placeholder_names,
    render,
    validate_all,
)

DATA_DIR = REPO_ROOT / "data"


def fresh():
    return load_bundle(DATA_DIR)


def codes(bundle) -> list:
    return [issue.code for issue in validate_all(bundle)]


def scenario(bundle, sid: str) -> dict:
    scn = bundle.scenario(sid)
    assert scn is not None, "缺少场景 " + sid
    return scn


class CleanDataTest(unittest.TestCase):
    """正向：仓库当前状态必须完全合格。"""

    def test_no_issues(self):
        issues = validate_all(fresh())
        self.assertEqual(issues, [], "数据存在校验问题：" + "、".join(i.code for i in issues))

    def test_eight_scenarios_six_examples(self):
        b = fresh()
        self.assertEqual(len(b.scenarios), 8)
        for scn in b.scenarios:
            self.assertGreaterEqual(len(scn["examples"]), 5, scn["id"])
            self.assertGreaterEqual(len(scn["rules"]), 5, scn["id"])

    def test_every_example_has_bad_and_diff(self):
        for scn, ex in fresh().examples():
            self.assertTrue(ex.get("bad"), scn["id"] + "/" + ex["id"])
            self.assertTrue(str(ex.get("diff", "")).strip(), scn["id"] + "/" + ex["id"])

    def test_buttons_within_six_cjk(self):
        states = fresh().buttons["states"]
        self.assertEqual(len(states), 6)
        for st in states:
            self.assertLessEqual(count_cjk(st["label"]), 6, st["key"])
            self.assertEqual(count_chars(st["label"]), count_cjk(st["label"]), st["key"])

    def test_docs_match_data(self):
        self.assertEqual(build_docs.check(REPO_ROOT), [])

    def test_count_helpers(self):
        self.assertEqual(count_chars(" 请 重试 "), 3)
        self.assertEqual(count_cjk("请重试 2 次"), 4)
        self.assertEqual(placeholder_names("「{活动名称}」{开始时间}"), ["活动名称", "开始时间"])
        self.assertEqual(render("{活动名称}报名", {"活动名称": "冬季对接会"}), "冬季对接会报名")


class NegativeControlTest(unittest.TestCase):
    """反向对照：每类问题都必须报出指定 code。"""

    def test_drop_example_hits_scn_examples(self):
        b = fresh()
        scenario(b, "S1")["examples"] = scenario(b, "S1")["examples"][:4]
        self.assertIn("SCN_EXAMPLES", codes(b))

    def test_button_label_too_long(self):
        b = fresh()
        b.buttons["states"][3]["label"] = "加入候补名单页"
        self.assertIn("BTN_LABEL_TOO_LONG", codes(b))

    def test_missing_bad_example(self):
        b = fresh()
        scenario(b, "S2")["examples"][0]["bad"] = {}
        self.assertIn("EX_BAD", codes(b))

    def test_checklist_too_short(self):
        b = fresh()
        b.checklist["items"] = b.checklist["items"][:9]
        self.assertIn("CHK_COUNT", codes(b))

    def test_forbidden_person_pronoun(self):
        b = fresh()
        text = scenario(b, "S1")["examples"][0]["good"]
        key = next(iter(text))
        text[key] = text[key] + b.style["person"]["forbid"][0]
        self.assertIn("HYG_PERSON", codes(b))

    def test_marketing_word(self):
        b = fresh()
        word = b.style["banned"]["marketing"][0]
        ex = scenario(b, "S1")["examples"][0]["good"]
        ex["title"] = ex["title"] + word
        self.assertIn("HYG_MARKETING", codes(b))

    def test_title_over_limit(self):
        b = fresh()
        ex = scenario(b, "S1")["examples"][0]["good"]
        ex["title"] = "报名审核已经通过请及时查看入场码并按时到场" 
        self.assertIn("LIMIT_S1_TITLE", codes(b))

    def test_unknown_placeholder(self):
        b = fresh()
        ex = scenario(b, "S1")["examples"][0]["good"]
        ex["title"] = "{未定义的变量}报名结果"
        self.assertIn("VAR_UNKNOWN", codes(b))

    def test_sms_over_budget(self):
        b = fresh()
        target = None
        for scn, ex in b.examples():
            if scn["id"] == "S8" and ex.get("flags", {}).get("kind") == "sms":
                target = ex
                break
        self.assertIsNotNone(target, "缺少短信示范")
        target["good"]["sms"] = "【会员空间】" + "测" * 80
        self.assertIn("SMS_LENGTH", codes(b))

    def test_generic_confirm_button(self):
        b = fresh()
        target = None
        for scn, ex in b.examples():
            if scn["id"] == "S6":
                target = ex
                break
        self.assertIsNotNone(target, "缺少确认弹窗示范")
        target["good"]["action"] = "确定"
        self.assertIn("SEM_CONFIRM_BUTTON", codes(b))

    def test_clean_after_restore(self):
        b = fresh()
        scenario(b, "S1")["examples"] = scenario(b, "S1")["examples"][:4]
        self.assertNotEqual(validate_all(b), [])
        self.assertEqual(validate_all(fresh()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
