# Feature DevFlow

[English](README-En.md)

一个面向 AI 编程助手（支持 **Codex**、**Claude Code**、**Antigravity** 及通用 Agent Skills 生态）的中大型功能开发插件。它先把需求拆成可独立验证的小模块，逐个模块优先复用仓库现有实现和公开成熟实践，再写出便于人工评审的中文方案；方案获批后按团队规范分模块实施，并由独立只读子 Agent 审查。关键决策由可恢复的计划文件和两个显式审批门控制。

> 适用于需要设计取舍、跨文件改动或风险控制的功能开发；不适合只有单个明确改动点的简单任务。

## 快速开始

安装完成后的**新任务**中，直接说明要开发的功能，并显式调用 Skill：

```text
使用 feature-devflow 规划并开发用户登录功能。
先探索现状、拆分模块并核实复用方案；在我批准方案前不要修改生产代码。
```

对于中等复杂度或高风险任务，插件会先探索现状并拆分模块，逐个模块核实可复用的现有实现和公开实践，再生成一份中文评审稿等待你批准；批准后才开始分模块实现，实现后还会独立审查变更。

## 提供的 Skill 与子角色

插件仅注册 **1 个对外 Skill**（避免内部角色污染宿主的 Skill 列表），其目录完全自包含（自带 `references/`、`roles/` 与 `templates/`）：

- **`feature-devflow`（Skill）**：编排器，也是唯一允许修改生产代码、测试和计划文件的角色。

内部提供 **4 个只读子角色**（单一真相源位于 `skills/feature-devflow/roles/`；在 Claude Code 上通过 `claude-agents/` 注册为带工具白名单的原生子 Agent，在 Antigravity 上优先通过禁用写工具的只读子 Agent 执行，在 Codex 及其他宿主上由编排器传入绝对路径并遵循只读约束）：

- `explorer`（`feature-devflow-explorer`）：代码库探索，定位可复用的现有实现、基础设施原语与项目约定。
- `researcher`（`feature-devflow-researcher`）：工程实践调研，寻找已有开源实现与一手经验，解释机制、流程与适用边界。
- `architect`（`feature-devflow-architect`）：架构设计，针对单个模块或关联模块组给出简明方案与证据。
- `reviewer`（`feature-devflow-reviewer`）：实现后审查，检查缺陷、是否符合项目约定以及是否引入不必要的复杂度。

## 推荐审查依赖

`feature-devflow-reviewer` 会优先使用 `open-code-review-delegate` skill 与 `ocr delegate` 来获得确定性的审查文件列表、排除原因和规则分组。该依赖不会随本插件打包；如需最佳审查路径，建议单独安装 `open-code-review-delegate` skill，并确保本机可运行 `ocr delegate`。

如果该 skill 或 `ocr delegate` 不可用，`feature-devflow-reviewer` 仍会在自身内部降级为基于 Git 或完整 diff artifact 的只读审查，并在报告中说明 OCR 规则和排除信息不可用。

## 适用范围

优先在以下场景显式使用 `feature-devflow`：

- 多文件功能开发，或新增接口、数据流、跨层逻辑；
- 仓库里可能已有类似实现，或属于验证码、幂等、缓存等通用技术问题，需要先复用再设计；
- 需要把探索结论、决策和实施进度保留在仓库中；
- 身份认证、权限、迁移、并发、支付等高风险改动。

对于拼写修正、单文件且行为明确的低风险改动，直接说明需求通常更高效，无须启用完整工作流。

## 工作流

对于中等复杂度或高风险任务，`feature-devflow` 使用**五步主流程**和两个审批门。独立模块按依赖顺序处理；共享状态或一致性要求的选择先联合设计，再分模块串行实施。多视角并行用于当前模块或关联模块组，避免先定一个模块的存储，再让后续模块被动接受。

1. **探索现状，拆分需求**：写清用户操作、预期结果和约束；查看入口、调用链和相似实现；先找成文规则，没有才生成项目约定卡。区分业务要求、本轮明确技术约束、历史选型和已核实的仓库事实；历史批准不直接证明技术必要性，本轮约束须遵守。模块记录职责、依赖和验收场景，重要歧义按澄清协议处理。
2. **逐模块核实复用方案**：先看现有实现和基础设施，再查公开实践。涉及状态时先明确生命周期、丢失/重试行为、原子操作与审计要求，再比较存储。最简候选满足就采用，不满足才说明具体缺口和增加复杂度的补救；未知不能当作否定证据。共享状态联合比较，有真实取舍才开多视角 architect。调研问题、来源及子 Agent 证据保留在 `findings.md`。
3. **撰写方便评审的方案**：生成给 Agent 用的 `architecture.md` 和给人读的 `design-review.md`，先讲用户流程，再讲方案与决策。交付前检查理由是否循环、来源是否支持选型、局部缺陷是否被放大、候选是否覆盖真正的选择；不通过就回到相关选型。此检查由 Agent 完成，不增加人工审批门。**Gate 1 评审方案。**
4. **按团队规范分模块实施**：每个模块动手前先声明适用的规则、参考实现和预计改动的文件；新代码落在参考实现所在的目录/模块和层级；完成一块验证一块，结果记为 `verified / partial / failed`。方案与代码冲突时，只回到该模块重新核实。
5. **验证并评审**：先验证各模块的成功、边界和失败场景，再跑跨模块主流程，并检查已有调用方和测试；随后由独立 `feature-devflow-reviewer` 审查。**Gate 2 处置审查结论。**

子 Agent 均为只读，只返回结构化结论；只有编排器可以写入代码和计划文件，避免并发修改冲突。视角数量随不确定性与风险缩放：步骤 1 和步骤 5 按整体任务风险决定（高风险使用三个视角），步骤 2 按**每个模块自身**的风险（`high-risk` / `standard`）缩放，避免高风险任务中的普通模块白白多开架构师；若步骤 1 已核实某模块的现有调用与可复用代码，或模块仅做复用/小幅扩展而无真实架构取舍，步骤 2 会自动短路冗余的探索或架构派发。

公开实践调研优先寻找开源实现、产品实现指南和开发团队的一手经验，解释具体机制、典型流程与适用边界，再用平台/协议文档和安全规范核对。仅列规范或 API 名称不算回答工程选型；没有直接案例时说明检索范围，区分已证实能力与推导组合，并保留待核实任务。

## 审批门

本插件不会把关键决策悄悄推进：

- **Gate 1（方案确认）**：中等复杂度和高风险任务必须展示 `design-review.md`（含模块拆分、各模块方案、待决策清单），获得明确批准后才能修改生产代码。清单包含新增表、迁移、依赖或存储，拟改变的历史选型/当前约束，以及影响多个模块的联合选择。调整时回到所有受影响的模块，并同步两份方案与计划。
- 审批项默认写推荐、依据与代价，有真实取舍才列备选。技术未知在 `task_plan.md` 中记录下一步核实、所需输入、完成条件和受影响模块，证据放在 `findings.md`。决定方案成立的关键事实未核实前保持讨论稿，批准方向不能代替证据；不影响方案方向的实施和环境检查安排到后续相应步骤。
- **Gate 2（评审处置）**：实施后的审查发现必须先展示给用户；用户批准处置方式后，才会修复审查问题或宣布任务完成。若修复实质性改动了公共接口、共享契约、并发/状态逻辑或安全敏感路径，需在宣布完成前对修复 diff 做一次聚焦增量复审。
- 高风险任务不能跳过 Gate 1，即使用户要求“直接做”。
- 规划过程中的业务澄清和技术资料请求不属于审批门，不必等到 Gate 1 才提出。

高风险包括身份认证、权限、密钥、PII、支付、不可逆写入或删除、数据库或数据迁移、公共 API/兼容性变更、并发或分布式行为、安全敏感改动，以及跨系统的大范围重构。

## 持久化计划

每个功能在项目目录中使用独立的规划目录，各文件**单一职责、按步骤懒创建**（避免多处双写或提前终止时留下空模板）：

```text
.planning/<feature-slug>/
  task_plan.md       # Step 1 创建：任务状态、模块拆分、验收场景、技术核实台账、Gate 状态
  findings.md        # Step 1 创建：已核实事实、输入分类、复用/候选/调研证据、Gate 1 前证据检查
  design-review.md   # Step 3 创建：面向人工评审的中文方案、待决策清单、复杂度说明
  architecture.md    # Step 3 创建：面向 Agent 的实施蓝图（获批方案、文件映射、共享接口、验证命令）
  progress.md        # Step 4 创建：实施声明、验收场景结果、偏离记录
  review.md          # Step 5 创建：独立审查报告、缺陷清单、Gate 2 处置记录
```

上下文压缩或新会话续跑时，编排器先读 `task_plan.md`，再按当前阶段按需加载（Step 2 读 `findings.md` 的输入分类、耦合与相关模块 → Step 3 / Gate 1 读 `design-review.md` 第 1、5 节与 `architecture.md` → Step 4–5 读 `progress.md`、`review.md` 及当前模块的 `architecture.md`），避免丢失关键决策。

仓库没有成文规范时，还会生成项目级的 `.planning/conventions.md`（项目约定卡），记录目录/模块结构、分层、命名、错误处理与数据/响应结构、外部调用方式和测试写法，并附样例文件路径，供之后的需求复用。

它兼容 `planning-with-files` 与 `planning-with-files-zh` 的 `.planning/` 文件协议；即使未安装这两个 skill，插件也会自行维护同一套文件。插件会直接复用已有的 `.planning/` 目录或软链接，不会擅自修改 `.gitignore` 或提交规划文件；若 `.planning/` 尚未被 Git 跟踪或忽略，会先询问用户的处理偏好。

## 仓库结构

一套源码通过多宿主清单零复制共存，同时支持 Codex、Claude Code 与 Antigravity：

```text
.agents/plugins/marketplace.json            # Codex Marketplace 清单
.claude-plugin/marketplace.json             # Claude Code Marketplace 清单
plugins/
  feature-devflow/
    .codex-plugin/plugin.json               # Codex 插件清单
    .claude-plugin/plugin.json              # Claude Code 插件清单（声明 claude-agents/）
    plugin.json                             # Antigravity 插件清单
    claude-agents/                          # Claude Code 原生只读子 Agent（由 sync-agents.py 生成）
    skills/
      feature-devflow/                      # 完全自包含的主 Skill
        SKILL.md                            # 编排器主指令
        references/                         # 派发、澄清与决策证据参考（3 份）
        roles/                              # 子角色单一真相源（4 份）
        templates/                          # 规划文件模板（7 份）
docs/                                       # 改造设计与验收用例
scripts/
  sync-agents.py                            # 从 roles/ 同步生成 Claude Code 原生子 Agent
  check-plugin.py                           # 三端插件静态一致性校验脚本
README.md
README-En.md
ATTRIBUTION.md
```

## 安装与使用

### 1. Codex

**桌面端安装（推荐）**：
1. 打开 Codex 桌面端 → **Plugins** → **Add** → **Add Marketplace** → **Add from a repository**。
2. 输入仓库地址并 Sync，在 **Huazzi Plugins** 中找到 **Feature DevFlow** 点击 **Install**。
3. 新建一个 Codex 任务后即可使用。

**CLI 全局安装**：

```bash
codex plugin marketplace add Huazzi/feature-devflow --ref master
codex plugin list --marketplace huazzi-plugins --available
codex plugin add feature-devflow@huazzi-plugins
```

本地 clone 目录也可直接作为 Marketplace 添加：

```bash
codex plugin marketplace add /path/to/feature-devflow
codex plugin add feature-devflow@huazzi-plugins
```

### 2. Claude Code

在 Claude Code 中添加本仓库作为 Marketplace 并安装插件：

```bash
claude plugin marketplace add Huazzi/feature-devflow
claude plugin install feature-devflow@huazzi-plugins
```

或使用本地目录进行开发测试：

```bash
claude --plugin-dir /path/to/feature-devflow/plugins/feature-devflow
```

### 3. Antigravity

将 `plugins/feature-devflow/` 复制或软链接到 Antigravity 用户插件目录：

```bash
ln -s /path/to/feature-devflow/plugins/feature-devflow ~/.gemini/config/plugins/feature-devflow
```

然后在 Antigravity 的 **Customizations / Plugins** 页面确认 **Feature DevFlow** 已启用，新建对话即可使用。

### 4. 通用 Agent Skills 目录（兼容其他支持 SKILL.md 的助手）

由于 `skills/feature-devflow/` 完全自包含（内置 `references/`、`roles/` 和 `templates/`），只需将这一个目录软链接到 `~/.agents/skills/` 即可：

```bash
ln -s /path/to/feature-devflow/plugins/feature-devflow/skills/feature-devflow ~/.agents/skills/feature-devflow
```

### 调用方式

为获得稳定、可预期的行为，请在需求中显式提及 Skill：

```text
Use feature-devflow to plan this feature.
```

或中文：

```text
使用 feature-devflow 执行高风险功能开发流程。
```

## 维护与发布校验

修改 `skills/feature-devflow/roles/*.md` 后，先重新生成 Claude Code 原生子 Agent 定义：

```bash
python3 scripts/sync-agents.py
```

修改 Skill、角色、模板或任意宿主 `plugin.json` 后，在仓库根目录运行静态一致性校验（校验三端清单、版本号对齐、Skill 内链不逃逸目录、模板引用、角色同步与 Claude Code 子 Agent 清单）：

```bash
python3 scripts/check-plugin.py
```

若使用 Codex 本地缓存刷新（`update_plugin_cachebuster.py`），`check-plugin.py` 会自动按基础语义化版本号与 `SKILL.md` 比对，兼容 `+codex.*` 后缀。

## 归属说明

本插件是为多宿主 AI 编程助手独立实现的工作流，受到 Anthropic Claude Code 的 `feature-dev` plugin 工作流结构启发，并借鉴了 [github/spec-kit](https://github.com/github/spec-kit) 的部分机制（澄清提问格式、复杂度说明表、`NEEDS CLARIFICATION` 标记等）。本仓库不包含这些项目的源文件、命令或 agent 定义。详见 [ATTRIBUTION.md](ATTRIBUTION.md)。
