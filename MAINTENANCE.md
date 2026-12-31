# 构建与订阅兼容

## 两条发布流程

- 主库每天 22:00 UTC 计划构建。主库文件由 [run.yml](.github/workflows/run.yml) 上传至草稿。只有本地验证通过且 GitHub 上的附件名、上传状态、文件长度和 SHA-256 均匹配，才会将草稿发布为 Latest。保留 [GeoIP](https://github.com/ImAubrey/geoip/releases/latest/download/geoip.dat) 和 [GeoSite](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geosite.dat) 的两个独立更新入口。不要把临时文件单独发布为 Latest。
- 外置库每天 22:17 UTC 计划构建。工作流将同一轮的 [block-list.dat](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/block-list.dat)、校验文件、报告及 [AdGuard 文本](https://github.com/ImAubrey/v2ray-rules-dat/tree/block-list/adguard) 放入同一个提交。所有订阅源都必须成功，发现空源、网页错误、关键分类缺失或 t.co 被拦截时停止发布。生成器使用精确去重，保留原始修饰符和例外。下载来源和摘要见 `adguard/sources.json`。
- 两条产物分支以现有提交为父提交，常规快进推送。[Meta 订阅镜像](https://github.com/ImAubrey/custom-meta-rule/actions/workflows/sync.yml) 用原仓 Actions 同步。[AdGuard 镜像](https://github.com/ImAubrey/AdGuard-Rule) 由本仓的外置库工作流在快照发布成功后同步。
- 需要回滚时，回退对应的源变更并重建。紧急情况下把上一个核验完整的 Release 恢复为 Latest，并将此前通过校验的分支文件按新提交重新发布。客户端仍使用原订阅地址。不要重写分支历史。

## AdGuard 镜像

[外置库工作流](https://github.com/ImAubrey/v2ray-rules-dat/actions/workflows/block-list.yml) 的独立同步任务在干净的运行器上读取 `block-list` 分支。八个固定文件必须与 `adguard/SHA256SUMS` 一一匹配，才能将它们连同清单一起快进推送到 `ImAubrey/AdGuard-Rule` 的 `main`。没有变化时不提交。构建失败时不更新镜像，推送冲突时保留对方的提交。

如果只需重试同步，在上面的工作流选 `Run workflow`，分支选 `master`，勾选 `mirror_only`。这会读取已有的最新成功快照，不重新下载上游列表。可在镜像仓库的根目录执行 `sha256sum -c SHA256SUMS` 复核。

镜像任务仅有只读的 `GITHUB_TOKEN`。只有最后的 SSH 推送步骤使用 `adguard-mirror` 环境中的 `ADGUARD_MIRROR_DEPLOY_KEY`。环境只接受 `master`，公钥只在目标仓库注册。轮换时先注册新的专用部署公钥，更新环境密钥，待一次真实写入验证后撤销旧公钥。GitHub 更换 SSH 主机密钥时需先核对[官方指纹](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)。

## 来源与边界

- [tools/geosite](tools/geosite) 来自 [domain-list-custom 4139a15](https://github.com/ImAubrey/domain-list-custom/tree/4139a15bf9ecafd97ea6c52e9b782bbf6b8c3df1)，保留原模块与 MIT 许可。两条工作流共用同一编译器。原仓已不存在的 release 文本链接以前没有贡献规则，现移除这两次请求。
- [tools/adguard](tools/adguard) 从 [AdGuard-Rule 5bb6de3](https://github.com/ImAubrey/AdGuard-Rule/tree/5bb6de39ff4c000ead79ec183a2ea66a7c48c2af) 的分类逻辑移植，保留 MIT 许可。移除重复的 filter_30 和失效的 custom-block.txt 引用。私人分类继续独立编译。
- [rules/overrides](rules/overrides) 取自 [hidden 2d123e7](https://github.com/ImAubrey/v2ray-rules-dat/tree/2d123e7d89c2888a8447a873e041b66001b83a32)。旧分支仅留作历史参考。不要再在那里修改线上策略。
- [rules/compat](rules/compat) 取自 [custom-meta-rule dc6a7e2](https://github.com/ImAubrey/custom-meta-rule/tree/dc6a7e2c22a1a671970d6f3c2f70c68af5929f2e)。保留原文件名与格式。默认 GeoSite 与外置库中的日本银行组仍使用 V2Fly 社区分类。
- 社区数据直接取自 V2Fly。默认 DoH 数据取自 jameshas，外置 DoH 取自 dibdot。个人的 domain-list-community 与 Public-DoH-Lists 副本不参加本仓构建。

## 本地检查

`geosite:wechat` 的规则在 [cust-data/wechat](cust-data/wechat)，主库将它纳入 `geosite:tencent`。每日编译开始时检查微信官网的 Android APK 构建号。构建号没有增加时直接使用已有规则。发现新版时下载 APK，验证腾讯签名，再把媒体库中符合规则的主机名以精确匹配写入 [cust-data/wechat-apk](cust-data/wechat-apk)，提交后进入同一次编译。查询或验签失败时沿用已有规则。旧版观察到的域名继续保留，直到人工清理。

`geosite:unwelcome-domain` 收录成人和盗版站点使用的广告域名，对应的 IP 列表是 [ImAubrey/geoip](https://github.com/ImAubrey/geoip) 的 `geoip:unwelcome-ip`。手写部分在 [cust-data/unwelcome-domain](cust-data/unwelcome-domain)。smartreco 广告网络的域名由 `scripts/refresh_unwelcome_domains.py` 在每日构建前读取站点公布的域名池，写入 [cust-data/unwelcome-domain-reco](cust-data/unwelcome-domain-reco)。固定站点不可用时改用 urlscan 的公开记录寻找其他站点。只收录符合该网络命名规律的域名，其他域名只在日志中给出警告，需人工确认。读取失败时沿用已有规则，旧域名保留到人工清理。

手动运行主库工作流时也可以启用 `check_wechat`。下面的命令可以单独列出包内域名和来源文件，使用 `--apk /path/to/wechat.apk` 可读取本地文件。

```bash
python3 scripts/extract_wechat_domains.py --official --output /path/to/output/wechat-domains.tsv
```

使用 Python 3.11 以上版本、Go 1.21.10 以上版本和 curl。下面的最后一行用于已有 V2Fly 数据目录的联网试编，指定一个新的输出目录。

```bash
python3 -B -m unittest discover -s scripts
python3 -B -m unittest discover -s block-list
python3 -B -m unittest discover -s tools/adguard
go test -C tools/geosite ./...
bash scripts/build_block_list.sh /path/to/domain-list-community/data /path/to/output
```
