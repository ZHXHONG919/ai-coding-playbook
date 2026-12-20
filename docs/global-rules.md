# Playbook 共享全局规则与一键安装

## 安装前

受支持的环境为已登录图形桌面的 macOS 用户，需有 Git、系统 Python 3、提供 clang 和 macOS SDK 的 Xcode 命令行工具及要使用的客户端。安装只作用于当前用户，无需 sudo。请先核实安装包来源，阅读共享规则。安装会让整套规则在所选客户端的所有项目中生效，包括分支、数据库、测试部署授权、审核限制和本机工具约定。规则不会替用户授予系统权限、安装 Impeccable 或提供业务凭据。

当前版本将原有 108 条全部共享，保留正文中的历史标题。主干上的后续变更也会自动生效。安装前应确认自己信任该仓库的维护者和 `main` 发布流程。安装包内可阅读 `release/AGENTS.md`，仓库内按顺序阅读 `rules/` 下的五个文件。

## 让 Agent 安装或升级

信任仓库并授权接入三个客户端后，可以直接把这一段发给本机 Agent。

> 请安装或更新 [AI Coding Playbook](https://github.com/ZHXHONG919/ai-coding-playbook)。复用本地仓库，没有就克隆。保护未提交改动，核对 origin，仅快进到最新 main。阅读 docs/global-rules.md 和共享规则，在仓库根目录执行 `bash install.command --target all`，再执行 `bash install.command --sync` 和 `bash install.command --check`。保留已有个人设置，遇到冲突不要强制覆盖。报告三端采用的提交、规则和 Skill 检查结果，用新会话核对可用客户端，区分文件校验和实际加载。

仅拉取仓库不会注册新客户端。首次接入、为旧版增加 Cursor 或升级同步程序时由 Agent 执行一次安装命令。旧版已接入目标的用户可以让 Agent 在最新 main 执行 `bash install.command`，保留当前目标并启用唤醒和解锁监听。日常使用只需下方的自动更新或手动同步。GitHub 私有仓库要求当前用户已有读取权限。

## 安装目标

在源码仓库根目录或新版安装包解压目录执行所需的一条命令。双击 `install.command` 与不带参数执行等效。

| 命令 | 作用 |
| --- | --- |
| `bash install.command --target all` | 安装 Codex、反重力、Cursor，也可从已安装的单端或双端直接增加到三端 |
| `bash install.command` | 首次默认三端，重复安装保留已有目标 |
| `bash install.command --target both` | 兼容旧版的 Codex 和反重力双端 |
| `bash install.command --target cursor` | 只接入 Cursor，其他单端可用 `codex` 或 `antigravity` |

安装后打开新会话。缩减或更换目标须先还原。旧安装包用户可以从同一 HTTPS origin 的最新完整仓库执行安装，转为监听该仓库本地 main。仓库版升级继续使用原工作目录。仅安装技能的旧命令适用于未接管的客户端。

## 自动更新

| 触发时机 | 同步内容 |
|---|---|
| 登录 macOS | 自动检查一次远端 `main`。首次安装和更新后重新加载登录任务也会触发一次。单独打开客户端不会触发。 |
| 电脑从系统休眠中唤醒 | 收到系统唤醒通知后检查远端 `main`，仅显示器亮屏不触发。 |
| 锁屏后解锁 | 收到当前用户的解锁通知后检查远端 `main`，无需注销。 |
| 本地 `main` 变化 | 源码仓库版直接从本地提交生成并切换规则和 Skill，不联网。独立安装包无需本地工作仓库。 |
| 手动执行 `bash install.command --sync` | 立即检查配置的远端和本地主干，更新后核对已安装的客户端。 |

没有定时轮询。配置远端时，安装程序在本机编译一个用户级监听器，由 macOS 登录时启动。监听器空闲时等待通知，收到 [NSWorkspace 唤醒通知](https://developer.apple.com/documentation/AppKit/NSWorkspace/didWakeNotification) 或 `com.apple.screenIsUnlocked` 后，在首次事件的 5 秒后发起一次同步，合并期间的连续通知，给网络恢复留出时间。解锁通知依赖 macOS 版本，属于未公开承诺的通知。监听器不解锁电脑，也不更改电源、休眠或锁屏设置。

同步任务串行执行。收到唤醒或解锁事件时，如果距上次成功检查远端不足 60 秒，跳过重复检查。登录和手动同步不受限制，检查失败不会刷新成功时间。无网络时保留已采用版本，下次事件可重新检查。仅更新本地 main 或补充规则不会占用远端去重时间。未配置远端的仓库不安装事件监听器。

编辑本机 Codex 补充规则只在本地重新合成，不检查远端。曾安装定时检查版的用户请用新版安装入口覆盖安装一次，无需先卸载。

安装包使用包内初始版本，Git 信息保存在用户的独立目录。更新绑定生成时记录的 GitHub HTTPS 仓库。源码仓库版在安装时自动识别已配置的 `origin`，保留旧参数 `--follow-origin` 的兼容性。未配置远端时只检查本地 `main`。检查远端需要 Git 读取权限，私有仓库请预先配置本机认证。

同步只获取远端 `main` 到专用引用，不切换、合并或推送工作分支。同一条历史上只向前更新，较旧的本地或远端版本不会覆盖已生效的新版本。如果两条主干历史分叉，保留当前版本并记录问题。
- 共享规则、Skill、平台入口描述、阶段文档与模板来自同一棵 Git 树。开发分支、未提交修改不自动发布。首次迁移允许原规则完全一致的旧安装采用迁移快照。主干尚未包含规则时，保留初始版本。
- 后台程序先验证当前入口和来源，再生成新版本并整体切换。新增且没有同名冲突的技能也会自动接入。网络或认证失败、远端历史回退、已安装技能缺失、改名或发生同名冲突、规则文件缺失或入口被独立修改时，继续使用原版本并留下日志。自动更新不替换同步程序本身，程序升级需再次运行经审阅的安装入口。
- 已经打开的会话可能仍使用旧版本。登录时网络不可用会保留原版本，等下次登录、唤醒、解锁或联网后手动执行 `bash install.command --sync`。

## 规则、技能与本机内容

| 内容 | 维护位置 |
|---|---|
| 全部共享规则 | 仓库 `rules/`，只改源文件 |
| 任务路由 | Playbook 根目录 `AGENTS.md` |
| 跨技能共享的顺序和验收条件 | `references/` |
| 专项方法和平台触发描述 | `skills/<名称>/SKILL.md`、`platforms/<平台>/overlays/` |
| 本机已有的额外 Codex 规则 | `~/.config/ai-coding-playbook/codex.md`，变更自动合成，仅本机 Codex 使用 |
| 本机已有的其他反重力规则 | 原有的 `~/.gemini/config/rules/` 独立文件，原地保留 |
| 项目业务事实和部署流程 | 各业务项目自身 |

共享规则按下表顺序拼接，文件间多一个换行。保持二级标题和末尾换行。脚本校验反重力每份文件不超过 24,000 字节，禁止会自动展开的文件引用。不能在共享源写入凭据、个人绝对路径或客户数据。

| 源文件 | 内容 | 反重力分组 |
|---|---|---|
| `01-development.md` | 研发协作 | 1 |
| `02-data.md` | 开发、数据库、本地验证 | 1 |
| `03-git-release.md` | 分支与发布 | 2 |
| `04-ui-validation.md` | 原型、界面、锁屏、验收和截图 | 2 |
| `05-communication.md` | 输出表达与设计资料约定 | 2 |

Codex 使用 `~/.codex/AGENTS.md` 和 `~/.codex/skills/` 中的受管链接。反重力使用两个 `always_on` 全局规则文件。安装器核对 `~/.gemini/config/skills.json`，已有兼容登记时复用，否则仅增加指向受管技能目录的条目。反重力单独安装不要求存在 Codex。其他工具的配置不变。已有独立同名技能、冲突链接、无法解析的配置或规则覆盖文件需要先核对，安装器不强制替换。

安装器保留原件，不对自然语言规则做语义合并。已有独立 Codex 规则追加在共享正文之后，完整相同的开头不重复添加。新用户的本机补充不会进入团队仓库。发现不同规则对同一步骤要求冲突时，按用户明确指示、实际项目约定和授权范围核实，继续无冲突工作。

## Cursor 新会话

安装程序在 `~/.cursor/hooks.json` 的 `sessionStart` 中追加一条只读命令。新会话通过 `/bin/cat` 读取当前快照的 `cursor-context.json`，其中 `additional_context` 是共享规则全文。不会把会话输入传给外部服务，不会写入项目文件或改动 Cursor Settings 中的 User Rules。旧 User Rules 仍可能同时生效，发现冲突需核实。Cursor 的 Skill 链接位于 `~/.cursor/skills/`，采用 Cursor 自己的入口描述，正文和工作流取自同一提交。

使用支持并允许 sessionStart 的 Cursor 版本。文件核对通过后，在空目录新开会话，请它不调用工具，按顺序列出“界面操作与交付”的三级标题，再核对实际内容。团队策略禁用钩子、客户端未加载或上下文截断时，单独记录待补验的客户端。升级保留原有钩子，卸载时恢复原文件或仅移除受管项。

## 检查和还原

```bash
bash install.command --check
bash install.command --sync
bash install.command --uninstall
```

第一条只读核对当前采用版本、备份、链接、登记与后台任务，不联网。第二条立即检查并同步配置的主干。第三条卸载当前用户的后台任务，恢复接管前规则、旧命令和 Skill 链接，移除本安装器新增的反重力登记。卸载后保留本机补充文件和归档。卸载前如有新的本机补充，请自行决定是否并入还原的原件。

运行目录为 `~/.local/share/ai-coding-playbook/global-rules/`。查看 `sync.log` 排查更新异常，使用 `launchctl print gui/$(id -u)/com.local.ai-coding-playbook.global-rules` 核对登录任务。配置远端并需要监听本地文件时，另有同名加 `.local` 后缀的本地任务。配置远端后，用 `launchctl print gui/$(id -u)/com.local.ai-coding-playbook.global-rules.events` 检查监听进程。不要直接修改快照或生成入口。

实机核验时，在自然解锁或唤醒后等待 5 秒和 Git 操作完成，在 `sync.log` 查找 `wake`、`unlock` 或 `wake+unlock` 和对应的结果。用 `bash install.command --check` 核对已采用的内容，打开三个客户端的新会话验证实际加载。启动任务存在和模拟事件测试通过都不能代替物理唤醒或解锁验证。

## 维护者验证与打包

在开发分支修改源文件，运行 `bash scripts/check-playbook.sh --repo-only`，并核对 `evals/global-rules.md` 中的实际客户端场景。采用版本合入主干后无需逐个平台复制。要生成新的本机安装包，在已同步的主干上运行：

```bash
python3 -B scripts/package-playbook.py Playbook-macOS.zip
```

命令默认打包本地 `main`。仅在明确试用未合入版本时加 `--candidate`，打包前核对所选源码。打包器不读取用户的全局入口、登录信息、本地补充或备份。生成安装包不代表已经发布主干。
