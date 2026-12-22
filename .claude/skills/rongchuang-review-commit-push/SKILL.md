---
name: rongchuang-review-commit-push
description: 辰光 Agent 平台产物交付总流程（三阶段：双轨审核 → 本地提交 → 推送 GitHub）。用于任何产物（文档/代码/脚本/UI 原型等）交付前，由用户一句话触发；commit message 必须用户指定，禁止自拟。
---

# 辰光产物交付流程：review-commit-push

三阶段固定流程。触发方式：用户一句话 `rongchuang-review-commit-push`（可附带 commit 消息与推送远端；未带消息则先询问）。

## 阶段一：双轨并行审核
并行派生两个子智能体（同一消息内两个 Agent 调用）：

| 子智能体 | 名称 | 职责 |
|---|---|---|
| AI 审核 | AI-Review-Agent | 独立通读全部产物，对照代码库与需求逐条核验，输出问题清单并给出修订；主线程汇总后应用修订。 |
| 用户审核 | My-Review-Agent | 生成「用户审核单」：产物清单、关键决策点/开放项、需确认问题、每个产物的查看方式；主线程呈现给用户并**等待用户拍板**。用户确认通过 = 该轨通过。 |

两轨都通过（AI 修订已应用 + 用户确认）才算「审核通过」。每次审核在产物内留痕（审查记录章节：第 N 轮 AI 审核 / 第 N 轮人工审查，含发现与修订）。

## 阶段二：本地提交（commit 消息由用户指定）
- 仅审核通过后执行；`git add` 全部产物并提交本地仓库。
- **commit 消息由用户指定**：用户触发时未带消息则先询问，**不得自拟后直接提交**；单行中文摘要即可。
- git 不在 PATH 时用全路径调用：`D:\AI tools\Git\cmd\git.exe`（或 `git`，若已在 PATH）。
- **禁止入库**：`.env`、`chenguang.db`、`chenguang.db.bak_*`（均已在 `.gitignore`）。

## 阶段三：推送 GitHub
- 本地提交成功后立即 `git push -u origin master`，远端缺省 `https://github.com/shikiyin0722-web/Hong.git`（origin，用户可随时更换）。
- 推送后用 `git ls-remote origin refs/heads/master` 验证本地 HEAD 与远端一致。
- 认证失败（缺 PAT 等）时**停下如实报告**，不得静默跳过或谎报成功。

## 注意
- 用户审核单里不要代用户做决定；「用户确认通过」必须是用户真实回复。
- 提交范围严格限定在本轮产物；用户既有未相关人员改动（如 `docs/prd/PROJECT_SPEC_V3.md`、`docs/design/ui/*`、`docs/design/stitch/*`）默认不纳入，除非用户明确要求。
