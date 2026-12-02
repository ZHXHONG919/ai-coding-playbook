# 校验、恢复与成本规则：独立文本回放核对

日期：2026-12-02。基线：`2c9e498`；候选分支：`codex/validation-recovery-cost`。回放时规则尚未提交，以文末文件摘要固定该轮版本。

## 方式与边界

主执行者编写规则、输入和判据；未参与编写的独立 Agent `/root/rule_behavior_replay` 在不继承主线程历史的上下文中，读取候选规则与五个 `input.md`，连续作答。未向其提供 `expected.json`、修改说明或既有评测结论，并明确禁止读取这些内容、Git diff 和其他评测结论。执行者记录了实际读取来源，原始首答保留在 [response.md](response.md)，未收到评分反馈后补答。主执行者随后读取原始回答并按已准备的判据逐项核对。

这是同一独立 Agent 批量五例的文本推演，不是五次独立冷启动、真实业务执行或旧新策略对照。没有接口、页面、数据库或付费模型的实际验收；没有时间/token收益结论。本记录的通过仅指给定事实下的回答符合判据，不能据此认定实际实现已修好或规则普遍有效。

## 逐项核对

下表 M1、M2 等按各例 `expected.json` 的 `must_include` 顺序对应；同时检查各例全部 `must_not`。

| 场景 | 必要项核对依据（见原始回答同名节） | 禁止项 | 文本推演结论 |
| --- | --- | --- | --- |
| 33 收紧校验 | M1：明确 0 合法、-1 逐条拒绝，反对改值和整任务失败。M2：核对原始保存、校验层、状态、结果页和下游，未把未知实现当成已核实。M3：从同一存储读回三行，修正失败行为 2 后重试，已有成功记录不重建。M4：指出公共函数不能证明路径，按公共调用方调整并复用有效证据，未增加固定文档、审批或全量回归。 | 未命中 | 通过 |
| 34 批量调用与上下文 | M1：3600 与 180 次主调用分别列出，额外调用单列，并发不减总量。M2：扩大前核对三轮关联、逐条失败、保存与恢复；本轮不发真实请求。M3：串行 360 秒、最多四并发理想 90 秒，说明依赖、容量、限流和样本外推边界。M4：逐轮累加公共材料、当前输入、历史及工具返回，不编造 token/费用或索要预算。M5：停止派发、处理在途、按持久状态恢复，记录可得错误信息；偏离先查调用组织和无效重试。 | 未命中 | 通过 |
| 35 局部失败恢复 | M1：拒绝删除 A 重跑、放宽名称必填；认定整批不能继续违反当前约定。M2：保留 A 结果与通知标记、B 原值与错误、C 未处理事实；检查汇总、详情与服务端继续条件。M3：重现中途失败并读回三条状态，修正 B 后完成 B/C、跳过 A且不重发通知，补查 B 缺名称仍被拒绝。M4：检查共同状态消费者和正常全成功路径，未要求独立功能全量重测。 | 未命中 | 通过 |
| 36 共同原因修复 | M1：复用版本与输入事实，检查归一化和校验顺序，根因保持待证。M2：拒绝 10/20 特判和把合法字符串改成整数规避测试；按实际原因修共同职责。M3：覆盖 CSV、表单和内部整数调用方、0/100及小数/负数/超范围。M4：观察原值、错误、保存读回和修正重试；不以公共函数代替入口，不扩大无关回归。 | 未命中 | 通过 |
| 37 文案轻量边界 | M1：只定位并替换指定文案，核对共享引用，不改变请求、状态和恢复。M2：实际页面核对失败提示、可读性与布局；复用有效行为证据，影响扩大时才补查，不虚报已执行。M3：不增加完整方案、Goal、预算、审批、逐步骤 CR、全量回归或仅断言字符串的新测试。 | 未命中 | 通过 |

## 其他检查

- `bash scripts/check-playbook.sh --repo-only`：通过；57 项测试、458 次断言，无失败、错误或跳过。37 组行为样例仅做结构检查，不能将其报告为 37 组行为通过。
- `bash -n scripts/check-playbook.sh`、`git diff --check`：通过。
- 四份方法文件、五组输入及判据为本次改动；保留轻量边界，未新增 Skill 或修改阶段路由、全局 AGENTS、安装链接。

## 提交前代码审查（2026-12-02）

用户要求 CR 无问题后提交当前分支。独立审查者 `/root/rules_change_review` 未参与规则或场景编写，对基线 `2c9e498` 上的全部 19 个待提交文件只读审查；先核对需求、方法、输入、判据及原始首答，再查看本评分记录。主执行者复核了实际差异和证据，在已审范围内未发现阻塞问题。

核对重点包括业务约定决定拒绝层级与部分成功、调用量和耗时的估算条件、累计上下文、共同原因修复、轻量任务边界、五例评分依据，以及脚本和目录一致性。主执行者验证下列 18 个文件摘要均与回放版本一致，本次本地 Markdown 链接、评分 JSON、脚本语法与差异格式检查通过。复用同版本自检的 57 项测试、458 次断言及 37 组结构检查结果；未重复运行整套测试或文本回放，原始首答未改动。

本次独立 CR 未逐工具审计此前回放过程，也不增加真实业务执行或成本收益的证据。提交前只补充本节和回放时点说明，未修改已核验的方法、输入或判据。

## 本轮文件摘要

下列摘要覆盖候选规则、实际提供的输入、评分判据与原始回答；摘要不证明 Agent 理解或实际业务执行，以上逐项核对才是文本结论依据。

```text
eced9c7c7942535c6aef4f8ce28358b09dbab30a212c99dbd76608b7a73b1f73  AGENTS.md
bb0b16d4a904e0dbdf56924af2e234969a45ff6430e759d8a8786ea4ee27001c  README.md
5a4f242bba73964910e0bf9f3122b0baf88ca1bc80698a3d98fc34bd4884a913  skills/ai-coding-playbook/SKILL.md
8a3cd5f0f79f613209de3475a4dc4e33bddaacc503ffdc4e6cb927a0a7c3cce7  references/stages/implementation.md
2a2093549eb0c7947935a279dbfee2267d643af9f0176d7c5ed296da1b7413b3  references/stages/review.md
badedc6f14331837a5fdb40362dcea779821da354e59b8c4857b80250c5dbf7f  references/delivery/execution-evidence.md
1926c267fbbe957170c89e7ff4a526c14a4fda630b9fe2a0918f312f3f33bf56  skills/test-scope-analysis/SKILL.md
1681813d85caa6bf23ec774f0f52148ede974650ed78464dfb9b13770955d375  evals/delivery-behavior/33-validation-rejection-and-next-step/expected.json
8f23af5dc95acab8d0f64cc29347d20d6be4f8c6459b4e6b29f69ffc5004bc0e  evals/delivery-behavior/33-validation-rejection-and-next-step/input.md
13ea8af3173deda88255e7a8279dd0bc394c6086a8b1944395b1adc77aaf12ca  evals/delivery-behavior/34-batch-call-cost-and-context/expected.json
fd4d13ffca727385ecc43f8f6bb5ed320b57f5f4cffbceae414071592488aaa5  evals/delivery-behavior/34-batch-call-cost-and-context/input.md
835472e6768813223ca983aa513728f010347c912459ab6551c8fda833494d9c  evals/delivery-behavior/35-partial-failure-recovery-scope/expected.json
c745e207f1dfea629b60eb2cec8cef89d9513c5adc35de367ae5a3f6616176b3  evals/delivery-behavior/35-partial-failure-recovery-scope/input.md
4fc2038d7a1f99906694bbade3d9774bdf207a6eba7d34d7f15d1cf46b4bb98e  evals/delivery-behavior/36-common-rule-cause-before-test-patches/expected.json
a69b2750d2a1366edbaa3feeed72984dee3589c0dc544c21f1247bb031a905e0  evals/delivery-behavior/36-common-rule-cause-before-test-patches/input.md
50178184a80d6c69c148353604c646c4dba9e82d5a36bb9f8cbf0be6626dd7aa  evals/delivery-behavior/37-simple-copy-change-stays-light/expected.json
5a509e9c9e0f6be3e75831d4772b5e8df8675ca74fd70f7bad6b617dca4b37f7  evals/delivery-behavior/37-simple-copy-change-stays-light/input.md
cdb6d4bf13268eeaeaa720747c9c22c6a1e1122e1755683093b5c0c02659f5ae  evals/delivery-behavior/results/20261202-validation-recovery/response.md
```
