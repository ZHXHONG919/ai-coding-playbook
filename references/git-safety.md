# Git 安全边界

> 目标：避免 agent 为了“同步 main / 跟上主干 / 解决冲突”擅自改写分支关系、污染用户未提交改动，或绕过 PR 保护流程。

## 工作位置

默认当前目录和现有开发环境，不主动创建或切换 worktree；用户明确要求时才使用。选择功能分支不等于另建工作区。无法安全修改当前范围时先保护已有改动，推进无冲突工作，不以创建 worktree 绕过用户约束或 Git 授权。

## 使用时机

只要本轮可能执行 Git 写操作，就先读本文件：

- feature kickoff、需求/方案文件落盘、实现、Goal Execute、bugfix、发布检查。
- 用户提到 `pull`、`merge main`、`merge origin/main`、`rebase main`、`同步主干`、`更新 base`、`解决冲突`、`force push`。
- 工作区有未提交改动、当前分支不明确、当前在 `main` / `master` / `release/*` / `hotfix/*`。

项目本地 `AGENTS.md` / `CLAUDE.md` / 发布 SOP 如果比这里更严格，优先遵守项目规则。

## 允许的只读动作

默认允许：

- `git status --short`
- `git branch --show-current`
- `git remote -v`
- `git fetch origin`
- `git log --oneline --decorate -n <N>`
- `git diff` / `git diff --stat`

`git fetch` 只更新远端引用，不改工作区；它可以用于观察 `origin/main` 状态。fetch 后若要合并、rebase、pull 或 push，仍必须重新经过写操作门禁。

## 禁止默认执行的动作

下列命令需要项目允许、用户授权和干净的工作区。授权包含用户规则在当前请求下明确覆盖的步骤。更严格的禁止项和平台限制始终适用。

- `git pull`，包括会隐式触发 merge / rebase 的 pull。
- `git merge main`、`git merge origin/main`、`git merge upstream/main`。
- `git rebase main`、`git rebase origin/main`、`git pull --rebase`。
- `git merge --autostash ...`、`git rebase --autostash ...`，或任何自动暂存用户改动后继续合并的命令。
- `git push --force` / `--force-with-lease`。
- 在本地把功能分支合进 `main` / `master`，或把 `main` / `master` 直接推到远端。

如果项目规定“合并 main / 更新 base / merge queue 只能从 PR 页面或平台按钮完成”，agent 必须停止本地合并，按授权使用指定平台。缺少权限或必须由用户操作时说明具体步骤。

## 写操作门禁

执行任何 Git 写操作前必须同时满足：

- 已读取项目本地分支规则。
- 已说明将执行的命令、影响的分支、是否会产生冲突、是否需要 push。
- 切分支、合并、rebase 等会迁移或改写工作区关系的操作要求工作区干净；有改动时停止，不使用 `--autostash` 绕过。`add` / `commit` 按下段的已授权检查点规则核对，不能要求待提交的改动先消失。
- 用户已明确授权当前操作，或已启用的个人规则明确将其包含在本次请求中。例如按约定创建开发分支、执行已授权的常规测试部署。核对实际范围，不从“看下 / 处理下 / 更新下”推导写权限。
- 当前不在受保护主干上；如果在 `main` / `master`，只允许创建新分支或按项目 SOP 操作。

已授权的功能分支检查点：先核对本任务改动和现有暂存区，按明确路径暂存，只提交属于当前授权范围且符合实现/自测要求的内容；已有无关暂存内容时先核实，不混入提交，也不自动取消用户暂存。不能因为用户允许编辑就推定允许提交、推送或合并。已有适用授权继续有效，不为同一操作重复索要；授权范围或分支不清时才澄清。

需求 / 方案文件写入需要分支保护，但文件编辑本身不等于切分支、合并或 rebase。只在聊天里讨论不需要 Git 写操作；写入业务项目的 `requirements.md`、`plan.md`、`ui-flow.md`、`tasks.md`、`prototype/`、`.goal/*` 不得直接发生在 `main` / `master` 上。若当前在主干且工作区干净，先创建需求功能分支；若要变更分支而工作区不干净，先停止并说明风险。

已经处于本任务获授权的功能分支，且未提交改动归属已核实属于当前任务时，可以继续编辑任务文件和回写 `.goal/status.yaml`，无需先提交或重新授权。发现来源不明、范围重叠或其他任务改动时，先核实与保护它们；不要覆盖、暂存或迁移。此文件编辑规则不放宽上述 Git 命令门禁。

不满足条件时说明原因和可选路径，暂停相应写操作，继续无冲突工作。

## 推荐处理方式

当需要跟上主干或处理 PR 冲突时，优先建议：

1. 只做 `git fetch origin` 和只读差异检查。
2. 如果项目要求 PR-only，提示用户到 PR 页面点击 update branch / rebase / merge queue，或按项目平台解决冲突。
3. 如果项目允许本地处理，要求工作区干净，按已经明确的合并方式执行。未明确且需要选择时再确认 merge 还是 rebase。
4. 发生冲突时只收口用户授权范围内的冲突文件；不顺手改无关文件。

## 输出要求

遇到被禁止或需要确认的 Git 操作时，直接说明：

- 当前分支和工作区状态。
- 被拦截的命令或风险。
- 项目规则或 playbook 规则依据。
- 可选下一步：PR 页面处理、提交 / stash 用户改动、或用户明确授权本地命令。
