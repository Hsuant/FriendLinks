# FriendLinks

> 友链数据源：自动检测、审核并发布博客友链。

## 本站信息

申请前请先在你的博客添加本站。

<!-- site:start -->
| 项目 | 内容 |
| --- | --- |
| 站名 | Hsuant |
| 简介 | 在代码与技术的世界探索，分享技术与生活感悟。 |
| 首页 | <https://blog.devnest.top/> |
| 头像 | <https://blog.devnest.top/icon.svg> |
| 友链页 | <https://blog.devnest.top/links> |
| RSS | <https://blog.devnest.top/rss.xml> |
<!-- site:end -->

## 什么类型的网站可以添加

必须同时满足：
 1. 非营利性、无商业广告、无木马植入，不违反中华人民共和国网络安全法。
 2. 需要安全连接HTTPS，不需备案，有自己的域名（包括*.github.io等二级域名）。
 3. 建站需半年或有十篇原创文章以上，仅限博客，类型不限，内容积极向上，保持更新。
 4. 无违反国家相关法律法规和道德底线的内容，不涉反动言论和政治敏感话题，不传播色情淫秽，邪教组织等内容。
 5. 申请前请确保贵站已经添加本站。
 6. 看我心情。
## 如何添加

在本仓库选择 **Issues → New issue → 友链模板**，填写并提交。

提交或编辑 Issue 后，Actions 会自动检查网站链接和头像。检测报告会更新在同一条 Issue 评论中；自动检测通过只代表地址可达，不会直接上线。维护者审核后添加 `active` 与对应分组标签，Generator 会将更新后的友链清单发布到 CDN。

## 部署与仓库配置

[config.yml](config.yml) 中的 `issues.repo` 默认留空。[Generator](.github/workflows/generator.yml) 在 GitHub Actions 中读取当前仓库的 Issue，Fork 或改名后会自动跟随。例如，`alice/my-links` 默认读取自己的 Issue，并发布到 `alice/CDN`。若要读取其他仓库，可将 `issues.repo` 填为 `owner/repo`，并确保工作流令牌有读取权限。

### Fork 配置与发布顺序

本仓库预设为 Hsuant 的博客，默认同时刷新状态页和朋友圈。Fork 后请先替换 [config.yml](config.yml) 中的 `site`，并按实际部署选择联动方式。仓库都在同一账号下且沿用默认名称时，所有 `repo` 字段都可留空，目标会跟随当前所有者。

| 部署范围 | `refresh.enabled` | `refresh.friend_link_status.enabled` | `refresh.feedglide.enabled` |
| --- | --- | --- | --- |
| 只发布 CDN | `false` | 任意 | 任意 |
| 仅刷新状态页 | `true` | `true` | `false` |
| 仅刷新朋友圈 | `true` | `false` | `true` |
| 同时刷新两个项目（本站配置） | `true` | `true` | `true` |

1. 准备公开的 CDN 仓库及其 `main` 分支。在 FriendLinks 启用 Issues 和 Actions，创建[审核和分组标签](#标签约定)。将 `PAT` 存入 FriendLinks 的 Actions Secrets，授予 CDN 仓库 Contents 写入权限以及所选下游仓库 Actions 写入权限。
2. 先更新选用的 [FriendLinkStatus](https://github.com/Hsuant/FriendLinkStatus) 和 [FeedGlide](https://github.com/Hsuant/FeedGlide) 的 `main` 分支。两者可以并行发布。启用 Actions，确认对应工作流的手动运行表单已有 `cdn_repo` 输入框。首次部署且 CDN 尚无名单时，先完成下一步再运行检测或抓取。
3. 更新 FriendLinks 默认分支的 `config.yml`。检查「同步本站信息」和 Generator 的运行结果，确认 CDN 的 `links/active.json` 和 `links/site.json` 已更新。若没有配置变更，可手动运行 Generator。
4. 检查所选下游的 Actions 和 `page` 分支部署。状态页应提供 `result.json`，朋友圈应提供 `all.json` 和 `errors.json`。已有 CDN 数据未变时，可手动运行所选下游。最后更新博客友链页，确认公开名单与展示一致。

### 同步本站信息

Fork 后请先将 [config.yml](config.yml) 的 `site` 改为自己的博客资料。只需在这里维护站名 `title`、首页 `link`、头像 `avatar`、简介 `descr` 和友链页 `links`。地址使用 HTTPS，站名和简介各写一行。`rss` 和邮件订阅入口 `subscribe_url` 留空时不显示。

配置更新到默认分支后，[同步本站信息](.github/workflows/sync_site.yml) 会更新本页和[友链申请表单](.github/ISSUE_TEMPLATE/template_friend.yaml) 中的表格。也可在 **Actions → 同步本站信息 → Run workflow** 选择默认分支手动同步。已有 Issue 不受影响。

同一次配置更新还会触发 [Generator](.github/workflows/generator.yml)，把 `links/site.json` 和名单一起发布。即使只改站名，开启联动后也会刷新选中的下游项目。首次接入已有项目时，可手动运行一次 **Generator**。该文件只包含上述公开字段和根据 `issues.repo` 解析出的 `issues_repo`，空的可选地址会省略。请勿在这些字段中填写密钥。`active.json` 的 v1 格式保持不变。

| 使用方 | 读取方式 |
| --- | --- |
| FriendLinkStatus | 使用 `title` 显示页脚署名，使用 `issues_repo` 生成申请入口。 |
| FeedGlide | 使用 `title`、`link`、`links` 和 `issues_repo` 生成标题与导航。启用站长邮件订阅后也可使用共享站名、博客和 `rss`。 |
| 博客友链页 | 直接读取 `active.json` 中的 `content` 作为名单，仅按 `link` 匹配状态站 `result.json` 的延迟。状态站离线时仍可展示，已撤回站点不会通过检测历史重新加入。 |

两个下游默认尝试读取以 `/active.json` 结尾的清单同目录下的 `site.json`。可以分别设置 `SITE_SOURCE_URL` 指定完整地址，或填 `off` 独立部署。缺少共享信息时使用各自的本地配置和默认值。

文档同步工作流使用内置 `GITHUB_TOKEN`，仅在内容有变化时写回 README 和申请表单。请保留两处表格前后的 `site:start` 和 `site:end` 标记。如果默认分支要求通过 PR 修改，请在本地运行 `python -m generator.sync_site`，将生成的文件和配置一起提交审核。

### 发布仓库

在 [config.yml](config.yml) 中设置 `cdn.repo`。留空时默认使用当前 FriendLinks 仓库所有者名下的 `CDN` 仓库，例如 `alice/FriendLinks` 发布到 `alice/CDN`。自定义仓库填写 `所有者/仓库名`，无需填写完整 URL。

```yaml
cdn:
  repo: "" # 留空使用 <owner>/CDN，或填 my-org/blog-assets
```

**取值优先级**为非空的 Actions Variable `CDN_REPO` → `config.yml` 中的 `cdn.repo` → `<owner>/CDN`。已有部署可继续在 FriendLinks 的 **Settings → Secrets and variables → Actions → Variables** 中覆盖。删除或清空变量后恢复使用配置文件。

发布和联动前的公开文件校验使用同一个 CDN 仓库。关闭 `refresh` 时仍会发布。所有目标仓库使用 `main` 分支。**发布时会替换 CDN 仓库的 `links/` 目录**，请确保该目录专用于友链。

在 **Actions → Secrets** 中配置 `PAT`，授予它对 CDN 仓库的 Contents 写入权限。不要把令牌写进 `config.yml`。

### 可选的跨仓库联动

下面的示例只触发 FriendLinkStatus，适合未部署 FeedGlide 的站点。

```yaml
refresh:
  enabled: true
  friend_link_status:
    enabled: true
    repo: "" # 留空时跟随当前仓库所有者，也可填 my-org/status
  feedglide:
    enabled: false
    repo: ""
```

**每个字段独立取值**，依次优先使用 FriendLinks 仓库的非空 Actions Variable、`config.yml` 配置、内置默认值。变量 `false` 会覆盖文件中的 `true`。删除变量或留空后恢复使用文件配置。仓库地址填写 `所有者/仓库名`，留空时 `<owner>` 为当前 FriendLinks 仓库的所有者。

| `config.yml` 字段 | Actions Variable | 本仓库预设 | 用途 |
| --- | --- | --- | --- |
| `refresh.enabled` | `ENABLE_REFRESH` | `true` | 总开关，关闭时不触发任何下游 |
| `refresh.friend_link_status.enabled` | `REFRESH_FRIEND_LINK_STATUS` | `true` | 是否刷新友链状态 |
| `refresh.friend_link_status.repo` | `FRIEND_LINK_STATUS_REPO` | `<owner>/FriendLinkStatus` | 运行 `check_friend_links.yml` 的仓库 |
| `refresh.feedglide.enabled` | `REFRESH_FEEDGLIDE` | `true` | 是否刷新朋友圈 |
| `refresh.feedglide.repo` | `FEEDGLIDE_REPO` | `<owner>/FeedGlide` | 运行 `friend_circle_lite.yml` 的仓库 |

旧版配置缺少 `refresh.enabled` 时仍默认关闭联动，可继续使用 `ENABLE_REFRESH=true` 开启。

除 CDN 写入权限外，`PAT` 只需对选中的下游仓库拥有 Actions 写入权限。选中的工作流须支持 `workflow_dispatch`。未选中的项目无需部署或授权。两个项目开关都设为 `false` 时会跳过整个 `refresh` 任务。

### 下游自动跟随 CDN

同一账号或组织下、仓库名为 `FriendLinks` 时，只需在本仓库的 `config.yml` 设置 `cdn.repo`。例如填入 `my-org/blog-assets`，两个下游就会读取该仓库的 `main/links/active.json`，默认也从同目录读取 `site.json`。即使关闭自动联动，定时和手动运行仍会跟随公开配置。

- **联动运行**时，Generator 将实际发布的仓库名作为 `cdn_repo` 输入传给下游，包含本次 `CDN_REPO` 变量覆盖的结果。升级时请先更新下游工作流，使其接受该输入。
- **定时或手动运行**时，未指定输入的下游读取 `<当前所有者>/FriendLinks` 默认分支的公开 `config.yml`。若上游改名或跨账号部署，在下游设置 `FRIEND_LINKS_REPO=组织名/实际仓库名`。上游配置返回 404 或 `cdn.repo` 留空时默认使用上游所有者的 `CDN` 仓库。
- **变量覆盖**只在所属仓库生效。定时任务无法读取本仓库的 Actions Variables。需要各次运行都保持一致时，把长期地址写入 `cdn.repo`，清除与其冲突的 `CDN_REPO` 覆盖。

申请仓库自动跟随 `issues_repo`。如需单独覆盖，可在下游设置 `FRIEND_LINKS_REPO`。FriendLinkStatus 的 `SITE_NAME` 以及 FeedGlide 的 `CIRCLE_TITLE`、`BLOG_URL`、`LINKS_URL` 均优先于共享值。已有部署若想完全跟随上游，请清除相应的覆盖变量。

**独立部署**时，下游可用 `CDN_SOURCE_URL` 或 `CDN_REPO` 固定数据源，FeedGlide 还可填写 `spider_settings.json_url`。这些值优先于联动输入和上游配置，按上面列出的顺序取第一个非空值。想自动跟随时，请清空这些覆盖项。

Generator 仅在 CDN 有变更且公开的 `active.json` 和 `site.json` 均通过本次发布的校验后，才触发选中的工作流。只修改联动开关或下游仓库地址不会改变 CDN 数据，因此不会立即触发刷新。如需立即更新，可在对应下游仓库手动运行工作流。

这些开关只控制 FriendLinks 发起的联动。下游仍可手动运行，FriendLinkStatus 每天北京时间 09:00、21:00 的检测和 FeedGlide 每 4 小时一次的抓取均保持不变。

## 标签约定

- `active`：人工审核通过并允许发布；`active.json` 汇总全部已发布友链。
- `activate`、`checklist`、`suspend`、`needs-fix`：任一存在时都禁止发布；`needs-fix` 由自动检测在失败时添加并同时移除 `active`。
- `玄阁`、`玄友`、`玄族`、`玄主`：仅用于生成对应展示分组文件。

编辑 Issue 时，检测工作流先移除 `active`。确认撤销审核后，检测任务结束时会直接调用 Generator 重建名单，即使地址检测失败也会撤下旧记录。请等报告更新后再审核，重新添加 `active` 才会恢复发布。若撤销标签本身失败，请检查工作流权限并重试。

## 如何邮箱订阅

若站长已开放邮件订阅，请使用「本站信息」中的订阅入口，在对应的 FeedGlide 仓库提交邮箱订阅申请。请勿在友链申请中填写邮箱。

## 友链添加逻辑
![友链添加逻辑](./images/mind_map.png)

## 本地验证

本地执行 `python -m generator.main` 时需设置 `GITHUB_TOKEN`。如果 `issues.repo` 留空，还需将 `GITHUB_REPOSITORY` 设为 `owner/repo`。以下单元测试无需令牌。

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```
