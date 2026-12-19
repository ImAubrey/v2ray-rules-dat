# 构建与订阅兼容

## 两条发布流程

- 主库每天 22:00 UTC 计划构建。主库文件由 [run.yml](.github/workflows/run.yml) 上传至草稿。只有本地验证通过且 GitHub 上的附件名、上传状态、文件长度和 SHA-256 均匹配，才会将草稿发布为 Latest。保留 [GeoIP](https://github.com/ImAubrey/geoip/releases/latest/download/geoip.dat) 和 [GeoSite](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geosite.dat) 的两个独立更新入口。不要把临时文件单独发布为 Latest。
- 外置库每天 22:17 UTC 计划构建。工作流将同一轮的 [block-list.dat](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/block-list.dat)、校验文件、报告及 [AdGuard 文本](https://github.com/ImAubrey/v2ray-rules-dat/tree/block-list/adguard) 放入同一个提交。所有订阅源都必须成功，发现空源、网页错误、关键分类缺失或 t.co 被拦截时停止发布。生成器使用精确去重，保留原始修饰符和例外。下载来源和摘要见 `adguard/sources.json`。
- 两条产物分支以现有提交为父提交，常规快进推送。[Meta 订阅镜像](https://github.com/ImAubrey/custom-meta-rule/actions/workflows/sync.yml) 用原仓 Actions 同步。[AdGuard 镜像](https://github.com/ImAubrey/AdGuard-Rule/blob/main/scripts/sync-adguard.sh) 由外部定时任务每四小时检查一次，读取本仓公开输出，使用原镜像的 Git 身份提交。主仓无须持有其他仓库的写令牌。源数据变更会在下一次成功构建和同步后生效。
- 需要回滚时，回退对应的源变更并重建。紧急情况下把上一个核验完整的 Release 恢复为 Latest，并将此前通过校验的分支文件按新提交重新发布。客户端仍使用原订阅地址。不要重写分支历史。

## 来源与边界

- [tools/geosite](tools/geosite) 来自 [domain-list-custom 4139a15](https://github.com/ImAubrey/domain-list-custom/tree/4139a15bf9ecafd97ea6c52e9b782bbf6b8c3df1)，保留原模块与 MIT 许可。两条工作流共用同一编译器。原仓已不存在的 release 文本链接以前没有贡献规则，现移除这两次请求。
- [tools/adguard](tools/adguard) 从 [AdGuard-Rule 5bb6de3](https://github.com/ImAubrey/AdGuard-Rule/tree/5bb6de39ff4c000ead79ec183a2ea66a7c48c2af) 的分类逻辑移植，保留 MIT 许可。移除重复的 filter_30 和失效的 custom-block.txt 引用。私人分类继续独立编译。
- [rules/overrides](rules/overrides) 取自 [hidden 2d123e7](https://github.com/ImAubrey/v2ray-rules-dat/tree/2d123e7d89c2888a8447a873e041b66001b83a32)。旧分支仅留作历史参考。不要再在那里修改线上策略。
- [rules/compat](rules/compat) 取自 [custom-meta-rule dc6a7e2](https://github.com/ImAubrey/custom-meta-rule/tree/dc6a7e2c22a1a671970d6f3c2f70c68af5929f2e)。保留原文件名与格式。默认 GeoSite 与外置库中的日本银行组仍使用 V2Fly 社区分类。
- 社区数据直接取自 V2Fly。默认 DoH 数据取自 jameshas，外置 DoH 取自 dibdot。个人的 domain-list-community 与 Public-DoH-Lists 副本不参加本仓构建。

## 本地检查

使用 Python 3.11 以上版本、Go 1.21.10 以上版本和 curl。下面的最后一行用于已有 V2Fly 数据目录的联网试编，指定一个新的输出目录。

```bash
python3 -B -m unittest discover -s scripts
python3 -B -m unittest discover -s block-list
python3 -B -m unittest discover -s tools/adguard
go test -C tools/geosite ./...
bash scripts/build_block_list.sh /path/to/domain-list-community/data /path/to/output
```
