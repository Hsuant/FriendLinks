# FriendLinks

> 友链数据源：自动检测、审核并发布博客友链。

前端页面： http://blog.devnest.top/links/

## 什么类型的网站可以添加

必须同时满足：
 1. 非营利性、无商业广告、无木马植入，不违反中华人民共和国网络安全法。
 2. 需要安全连接HTTPS，不需备案，有自己的域名（包括*.github.io等二级域名）。
 3. 建站需半年或有十篇原创文章以上，仅限博客，类型不限，内容积极向上，保持更新。
 4. 无违反国家相关法律法规和道德底线的内容，不涉反动言论和政治敏感话题，不传播色情淫秽，邪教组织等内容。
 5. 申请前请确保贵站已经添加本站。
 6. 看我心情。
## 如何添加

按照 [Issue 模板](https://github.com/Hsuant/FriendLinks/issues/new/choose) 填写并提交。

提交或编辑 Issue 后，Actions 会自动检查网站链接和头像。检测报告会更新在同一条 Issue 评论中；自动检测通过只代表地址可达，不会直接上线。维护者审核后添加 `active` 与对应分组标签，CDN 更新完成后博客通常会在几分钟内看到友链。

## 标签约定

- `active`：人工审核通过并允许发布；`active.json` 汇总全部已发布友链。
- `activate`、`checklist`、`suspend`、`needs-fix`：任一存在时都禁止发布；`needs-fix` 由自动检测在失败时添加并同时移除 `active`。
- `玄阁`、`玄友`、`玄族`、`玄主`：仅用于生成对应展示分组文件。

Issue 内容被编辑时，工作流会先移除 `active`，重新检测后必须再次人工确认，避免未审核内容直接上线。

## 如何邮箱订阅

按照 [Issue模板](https://github.com/Hsuant/Friend-Circle-Lite/issues/new/choose) 内容填写并提交，下次博客更新会通过邮箱推送。

## 友链添加逻辑
![友链添加逻辑](./images/mind_map.png)

## 本地验证

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```
