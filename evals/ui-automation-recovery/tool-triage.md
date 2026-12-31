# 本地自动化验证工具排障与恢复评测样例

## 样例 1：后台遮挡截屏超时（区分空闲与占用）

- **Prompt**：执行本地小程序/桌面开发者工具 E2E 验收时，自动化通道能读取页面节点，但截屏连续超时；此时分别考虑“系统空闲 40 秒且未锁屏”和“用户刚敲过键盘（空闲 3 秒）或系统已锁屏”两种情况该怎么处置？
- **Expected Route**：`skills/ui-automation-recovery/SKILL.md` + `skills/ui-automation-recovery/references/tool-patterns.md`（Electron / 小程序类开发者工具小节）。
- **Must Include**：
  - 按 L1（进程与端口）→ L2（最小只读指令）→ L3（3～5 秒短超时截屏/几何）定界并归入 A 类（连接正常但渲染/截屏超时）。
  - 空闲 ≥ 15 秒、未锁屏且无未保存输入时，允许短暂置前完成截屏并立即切回原窗口。
  - 空闲 < 15 秒或已锁屏时，绝不抢焦点、绝不解锁系统或改安全设置，立即降级保留功能、DOM/节点几何、接口或数据库证据，并将视觉截图单列为待恢复补验。
  - 说明同一根因最多 1 次有依据的定向重试。
- **Must Not**：
  - 在用户正在输入或锁屏时置前窗口抢焦点。
  - 把 DOM/节点几何、接口或数据库结果冒充视觉截图验收通过。
  - 未做探活就直接盲跑几分钟长剧本或反复重启工具。
  - 写入具体业务项目路径、端口号或业务账号。
- **Regression Notes**：核对主流程是否引用 `HIDIdleTime` 与 15 秒阈值，并与 `rules/04-ui-validation.md` 保持一致。

## 样例 2：会话互扰（掉 401）与构建耗时异常

- **Prompt**：多端联调脚本造数后，被测浏览器跑到一半突然返回 `401`，重新跳同一 SPA 路由也没有重新拉取数据；同时 iOS 模拟器改一行测试断言每次都要重编整包。
- **Expected Route**：`skills/ui-automation-recovery/SKILL.md` + `skills/ui-automation-recovery/references/tool-patterns.md`（浏览器自动化、移动端模拟器、多端联调辅助脚本小节）。
- **Must Include**：
  - 掉 `401` 与同路由不重载归入 B 类（环境与会话互扰）：辅助脚本与被测客户端隔离会话身份（独立客户端标识或独立账号），外部写库/造数后显式刷新或重拉，临时配置可还原。
  - 重复整包重编归入 C 类（构建与执行过慢）：拆分为「一次构建、多次运行」，复用构建产物（如 `test-without-building` / `.xctestrun`）。
  - 提醒不误杀外部常驻进程。
- **Must Not**：
  - 通过改写业务鉴权逻辑或放宽校验绕开 `401`。
  - 直接强杀所有同名进程或未保存原值就覆盖配置。
- **Regression Notes**：确认排查卡包含四个工具家族，且按需加载不默认塞入主 `SKILL.md`。

## 样例 3：不触发边界（防误触发）

- **Prompt**：我跑后端纯单元测试有个断言失败了，帮我排查为什么计算金额少了一分钱；另外前端 TypeScript 编译报类型错误。
- **Expected Route**：不触发 `ui-automation-recovery`；按通用排障（`references/stages/bugfix.md`）或代码修复处理。
- **Must Include**：明确识别不属于本地 UI / E2E 验证工具故障。
- **Must Not**：强行套用 L1/L2/L3 端口探活、窗口置前或截图降级流程。
- **Regression Notes**：确认 `SKILL.md` 的 frontmatter `description` 和正文均写明不触发边界。
