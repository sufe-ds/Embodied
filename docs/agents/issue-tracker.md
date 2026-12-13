# Issue Tracker：GitHub

本仓库的 issue 与 spec 以 GitHub Issues 形式存放，所有操作使用 `gh` CLI。仓库为 `sufe-ds/Embodied`。

## 约定

- **创建 issue**：`gh issue create --title "..." --body "..."`。多行正文使用 heredoc。
- **读取 issue**：`gh issue view <number> --json number,title,body,labels,comments`。
- **列出 issue**：`gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'`，配合适当的 `--label` 与 `--state` 过滤。
- **把 issue 设为父 issue 的子 issue**：`gh issue create --parent <parent> ...`，或之后用 `gh issue edit <parent> --add-sub-issue <child>`（`gh` 2.94+）。旧版 `gh`：`gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>`（database id，见下方 **Blocking**）。若不支持 sub-issue，在子 issue 正文顶部写 `Part of #<parent>`。
- **评论**：`gh issue comment <number> --body "..."`
- **添加 / 移除标签**：`gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **关闭**：`gh issue close <number> --comment "..."`

在 clone 内运行 `gh` 时会自动从 `git remote -v` 推断仓库。

## Pull request 作为 triage 表面

**PR 作为请求表面：否。** _（若本仓库把外部 PR 视为功能请求，改为 `yes`；`/triage` 会读取这个开关。）_

设为 `yes` 时，PR 使用与 issue 相同的标签与状态流程，命令换成 `gh pr` 对应版本：

- **读取 PR**：`gh pr view <number> --comments`，diff 用 `gh pr diff <number>`。
- **列出用于 triage 的外部 PR**：`gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`。
- **评论 / 打标签 / 关闭**：`gh pr comment`、`gh pr edit --add-label`/`--remove-label`、`gh pr close`。

GitHub 的 issue 与 PR 共用一个编号空间，裸 `#42` 可能是两者之一：先用 `gh pr view 42` 解析，失败再 `gh issue view 42`。

## 当 skill 说 “publish to the issue tracker”

创建一个 GitHub issue。

## 当 skill 说 “fetch the relevant ticket”

按上方 **读取 issue** 的方式读取。

## Wayfinding 操作

供 `/wayfinder` 使用。**map** 是一个带 `wayfinder:map` 标签的 issue，其**子 issue** 即 ticket。

- **Map**：单个 issue 打 `wayfinder:map` 标签，正文承载 Notes / Decisions-so-far / Fog。`gh issue create --label wayfinder:map`。
- **子 ticket**：通过 GitHub sub-issue 关联到 map（见 **把 issue 设为父 issue 的子 issue**）。不支持 sub-issue 时，把子 issue 加入 map 正文的任务列表，并在子 issue 正文顶部写 `Part of #<map>`。标签：`wayfinder:<type>`（`research`/`prototype`/`grilling`/`task`）。认领后 assign 给执行的开发者。
- **Blocking**：使用 GitHub 原生 issue 依赖，这是规范且 UI 可见的表示。用 `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>` 添加边，其中 `<blocker-db-id>` 是阻塞者的数字 **database id**（`gh api repos/<owner>/<repo>/issues/<n> --jq .id`，**不是** `#number` 或 `node_id`）。GitHub 通过 `issue_dependencies_summary.blocked_by` 报告（仅打开的阻塞者，即实时门禁）。依赖功能不可用时，回退为子 issue 正文顶部的 `Blocked by: #<n>, #<n>` 行。所有阻塞者关闭后 ticket 才算解除阻塞。
- **Frontier 查询**：列出 map 的打开子 issue（`gh issue list --state open`，限定于 map 的 sub-issues / 任务列表），剔除存在打开阻塞者（`issue_dependencies_summary.blocked_by > 0`，或 `Blocked by` 行中仍有打开的 issue）或已有 assignee 的项；按 map 顺序取第一个。
- **认领**：`gh issue edit <n> --add-assignee @me`，这是本次会话的第一次写操作。
- **解决**：`gh issue comment <n> --body "<答案>"`，然后 `gh issue close <n>`，再把上下文指针（gist + 链接）追加到 map 的 Decisions-so-far。
