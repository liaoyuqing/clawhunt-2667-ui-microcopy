# 验收对照：需求 → 产物 → 证据

本文件把需求里的每一条验收项映射到具体文件、章节与可复现命令。仓库内所有数字都可以用 `python tools/validate.py` 重新算一遍。

## 一、四条验收项

| # | 验收要求 | 落点 | 证据（可复现） | 结论 |
|---|---|---|---|---|
| 1 | 8 类场景每类都有写法规则、结构公式与不少于 5 条示范 | `data/scenarios.json`（8 类，每类 6 组示范）；`docs/microcopy-chapter.md` 第 7 章 7.1–7.8 | `python tools/validate.py` 输出 AC1 = PASS：S1–S8 每类规则 7–8 条、示范 6 组，合计 58 条规则、48 组示范 | 满足，超出最低要求 1 组/类 |
| 2 | 每类示范至少包含 1 组错误示范与改写后版本 | 每个 example 都有 `bad`、`good`、`diff` 三个字段；文档里以「错误示范 / 改写后 / 改了什么」三段呈现 | AC2 = PASS：48 组示范全部带错误示范与改写说明；删掉任一组的 `bad` 会命中 `EX_BAD`（见 tests 反向对照） | 满足，48/48 |
| 3 | 报名按钮 6 种状态都有标准文案，按钮文字均不超过 6 个汉字 | `data/button-states.json`；`docs/button-states.md` | AC3 = PASS：立即报名（4）、已报名（3）、候补中（3）、加入候补（4）、申请报名（4）、已结束（3），最长 4 个汉字；把任一文案改成 7 个汉字会命中 `BTN_LABEL_TOO_LONG` | 满足，最长 4 字，留 2 字余量 |
| 4 | 文案自检清单不少于 10 条，每条都能逐项判断 | `data/checklist.json`；`docs/checklist.md` | AC4 = PASS：18 条，每条都有判定方法与通过标准；16 条绑定自动检查并全部显示「符合」，2 条人工项由评审当场判定 | 满足，18 条 > 10 条 |

机器可读结果：`docs/checks/validation-report.json`（`acceptance` 数组里 AC1–AC4 与 DOC 均为 `true`）。

## 二、需求正文里的其他要求

| 需求点 | 落点 | 证据 |
|---|---|---|
| 通知标题 ≤20 字、正文先结果再原因与下一步 | S1 场景 `limits` 与 `formula`；`SEM_NOTIFICATION_NEXT` 校验正文必须有具体时间或明确入口 | AC1 明细；全部 S1 正文通过语义校验 |
| 表单校验指出哪里错、怎么改、不责备 | S2 场景；`SEM_FORM_ACTION` 校验修改方式；`banned.blame` 禁用「输入有误」「非法」「请正确填写」等 | `validate.py` 0 问题；tests 插入「您」命中 `HYG_PERSON` |
| 错误提示分「用户可处理 / 系统故障」，系统故障不暴露技术细节并给重试或联系入口 | S3 六组示范：三组 `kind=user`、三组 `kind=system`；`SEM_SYSTEM_TECH` 拦 http/exception/sql/500 等，`SEM_SYSTEM_TRACE` 要求编号 + 联系入口 | S3-4 到 S3-6 的正文明文写「联系空间运营」并带编号（如 A7F3-2210、B2C9-1047、C4D1-8830） |
| 空状态分首次使用 / 搜索无结果 / 无权限，各配引导动作 | S4 六组示范覆盖三种 `kind`；`SEM_EMPTY_ACTION` 拦「刷新/返回/重试/新建/确定」这类空动作，`SEM_EMPTY_ECHO` 要求搜索无结果回显搜索词 | S4 主按钮为「创建第一个活动」「清空筛选」「申请加入空间」等具体动作 |
| 成功反馈 | S5 六组；`success_next` 要求说明后续（站内信、工作日、可撤回等） | AC1 明细 |
| 确认弹窗危险操作按钮用明确动词 | S6 六组；`SEM_CONFIRM_BUTTON` 拦「确定/确认/是/好的/OK」并要求动词＋对象；`SEM_CONFIRM_IRREV` 要求不可逆操作写明后果与数量 | S6 主按钮如「取消活动并退款」「删除这份报名」；反向对照把按钮改成「确定」命中 `SEM_CONFIRM_BUTTON` |
| 加载与等待 >3 秒给进度说明 | S7 六组，`wait_seconds` 标记等待时长；`SEM_LOADING_ETA` 要求「预计/最多 + 数字 + 秒/分钟」 | S7 文案如「正在生成 128 份报名名单，预计 20 秒」 |
| 订阅消息与短信有字数限制、{活动名称} 占位、无营销夸大 | S8 六组（`kind` 为 sms/code/sub）；`SMS_LENGTH`、`SMS_SIGNATURE`、`SMS_OPTOUT`、`SMS_SUB_TITLE`、`SMS_SUB_BODY` 分别校验；`HYG_MARKETING` 拦「限时」「抢购」「最后机会」等 | 短信代入变量后逐条统计 ≤70 字；订阅消息标题 ≤20、正文 ≤60 |
| 示例全部使用虚构数据、不出现客户名称 | `data/*.json` 中活动名、人名、企业名、金额、编号均为虚构；仓库全文检索无 `localhost`、内网 IP、本机盘符路径、密钥前缀 | `docs/checks/unittest.log` 与 `validate.py` 均 0 问题 |

## 三、可复现命令与实测结果

```text
python tools/build_docs.py              -> 已生成 3 个文档，退出码 0（docs/checks/build.log）
python tools/validate.py --json         -> 四类验收 + DOC 全部 PASS，0 个问题，退出码 0（docs/checks/validate.log）
python -m unittest discover -s tests -v -> Ran 17 tests, OK，退出码 0（docs/checks/unittest.log）
python tools/build_docs.py --check      -> 文档与数据完全一致，退出码 0（docs/checks/docs-check.log）
```

## 四、已知边界

- 人工项 C02「一句话只有一个动作或一个结果」、C09「表单提示含字段名与修改方式」靠评审判断：前者需要理解句意，后者需要看到字段布局，机器只能校验「有修改方式」这一必要条件。
- 字数口径按「汉字、数字、字母、标点各计 1，空白不计」。小程序原生 Toast 的展示宽度还受字号与屏宽影响，落地时以组件实测为准，本规范只保证文案本身不超预算。
- 校验器拦的是可枚举的写法问题（禁用词、字数、占位、按钮用词、短信签名），不能判断业务事实是否正确，例如活动时间是否真的改了。
- 文案示例覆盖报名、审核、候补、支付、上传、导出等常见流程，未覆盖客服工单、发票、退款审核等后台场景；扩展时按 `data/scenarios.json` 的结构追加示范即可，校验规则无需改动。
