# 域名规则维护入口

主分支 `master` 统一管理域名数据和生成器。IP、ASN、MMDB 由 [ImAubrey/geoip](https://github.com/ImAubrey/geoip) 独立维护。现有的文件名、分支和客户端标签保持兼容。

| 想修改的规则 | 唯一维护位置 | 发布位置 |
| --- | --- | --- |
| 默认直连、代理、广告的增删 | [rules/overrides](rules/overrides) | [主库 Release](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest) 和 [release 分支](https://github.com/ImAubrey/v2ray-rules-dat/tree/release) |
| GeoSite 自定义分类 | [cust-data](cust-data) | `geosite.dat`，自动计入 `ALL` |
| 不受欢迎的广告域名 | [unwelcome-domain](cust-data/unwelcome-domain) | `geosite:unwelcome-domain`，另有独立的 [unwelcome-domain.dat](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/unwelcome-domain.dat) |
| AdGuard 聚合来源、手写例外 | [upstreams.txt](block-list/adguard/upstreams.txt)、[mylist.txt](block-list/adguard/mylist.txt) | `ext:block-list.dat:adguard-github` 和 [AdGuard 文本镜像](https://github.com/ImAubrey/AdGuard-Rule/tree/main/rule) |
| 独立私人规则 | [single-custom-list.txt](block-list/adguard/single-custom-list.txt) | `ext:block-list.dat:adguard-aubrey-custom` |
| PCDN 专用调度与边缘节点 | [厂商列表](block-list/extra-data/pcdn) | 默认广告组、AdGuard 及独立 `category-pcdn` |
| 代理及带宽共享分类 | [extra-data](block-list/extra-data)、[extra-sources.json](block-list/extra-sources.json) | [外置库](https://github.com/ImAubrey/v2ray-rules-dat/tree/block-list) |
| 原有日本银行及 CDN 文本订阅 | [rules/compat](rules/compat) | [custom-meta-rule 镜像](https://github.com/ImAubrey/custom-meta-rule) |

普通广告组与 AdGuard 组仍为独立策略，一方的放行规则不影响另一方。兼容目录中的 CDN 关键词只用于独立订阅。
[维护和回滚说明](MAINTENANCE.md) 记录了发布检查、来源和旧地址。

## 外置 extra 规则库（block-list.dat）

独立构建的 `block-list.dat` 通过 `block-list` 分支发布，使用
`ext:block-list.dat:<分类>` 引用。已有的 `ADGUARD-GITHUB` 是其中一个分类，
来源是 [ImAubrey/AdGuard-Rule](https://github.com/ImAubrey/AdGuard-Rule) 的
`rule/all.txt`；它是域名规则的可表达子集。
两条构建流程共用 PCDN 源清单，其他外置规则保持独立。

`ADGUARD-DOH` 使用 [Dibdot DoH-IP-blocklists](https://github.com/dibdot/DoH-IP-blocklists)
的 `master/doh-domains.txt` 活跃域名表，替换此前从 Wiki 抓取的
`jameshas/Public-DoH-Lists` 来源。该来源的主清单人工维护，
输出区分活跃和失效域名。本仓库只导入域名表，保持纯域名输入的精确匹配范围，
使用方式仍为 `ext:block-list.dat:adguard-doh`。

构建在源转换和最终二进制校验两个阶段检查 `github.com`、`api.github.com`、
`raw.githubusercontent.com`、`t.co`；任意规则匹配到这些保护域名即拒绝发布，
保留上一份产物。检查结果记录在 `block-list-report.json` 的
`protected_domains_checked` 中。这是保护关键业务域名的回归检查，
不代表其他条目已逐个通过 DoH 协议验证。
Dibdot 数据遵循 GPL-3.0，发布目录同时附带本仓库的 GPL-3.0 `LICENSE`。

`ADGUARD-GITHUB` 在生成时会二次应用自身的 `-allow` 与
`-important-allow` 白名单。域名相同，或任意一方是另一方的子域，
就从普通及 important 拦截列表中移除整条拦截记录。例如：

- block 为 `abc.d.com`、allow 为 `d.com`：移除 `abc.d.com`。
- block 为 `d.com`、allow 为 `abc.d.com`：移除整个 `d.com` 拦截项。
- block 为 `abc.d.com`、allow 为 `xyz.d.com`：属于不同子域，保留拦截项。

比较按完整域名标签进行，`notd.com` 与 `d.com` 不视为重叠。
这是本仓库明确采用的白名单覆盖策略；allow 也覆盖 important 拦截，
父域条目会整条删除，调用方只需引用 `ext:block-list.dat:adguard-github`。
白名单分类继续发布供审计；`block-list-report.json` 的
`allow_overrides` 记录删除数量和样例。其他来源不套用此策略。

### PCDN 专用分类

[外置库](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/block-list.dat)和[校验文件](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/block-list.dat.sha256sum)的订阅地址保持不变。使用 `ext:block-list.dat:category-pcdn` 选取下列四组的并集，也可以只选一家。默认广告库和 AdGuard 订阅包含 PCDN。无需重复添加相同的域名规则。只需要 PCDN 的用户可以单独订阅 [category-pcdn.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/category-pcdn.txt)（[SHA-256](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/block-list/category-pcdn.txt.sha256sum)）。

- `geosite:category-ads`、`geosite:category-ads-all` 和引用它们的汇总分类继承 PCDN。默认库也支持 `geosite:category-pcdn` 及四个子分类。`reject-list.txt` 继续输出纯主机名，使用该文件的工具自行决定匹配范围。
- `ext:block-list.dat:adguard-github` 使用合并后的 `all.txt`，保留 AdGuard 放行覆盖规则。`all.txt`、`adgh.txt` 及 `domain.txt` 均含 PCDN 规则。
- 默认库排除项和 AdGuard 的例外分别生效，独立的 PCDN 分类保留完整清单。单独启用专属阻断规则也会阻断广告组已放行的目标。如需统一放行，应在两个阻断规则前配置例外。代理与带宽共享组 `category-proxyware-all` 保持独立。

| 分类 | 已核实范围 |
| --- | --- |
| [CATEGORY-PCDN-XY](block-list/extra-data/pcdn/xy.txt) | 星域 XYVodSDK 的调度和 XYP NAT 专用主机 |
| [CATEGORY-PCDN-TENCENT](block-list/extra-data/pcdn/tencent.txt) | 腾讯视频 PeerLogin 和 P2P NAT 服务 |
| [CATEGORY-PCDN-BAIDU](block-list/extra-data/pcdn/baidu.txt) | 百度网盘种子和 POP 调度 |
| [CATEGORY-PCDN-BILIBILI](block-list/extra-data/pcdn/bilibili.txt) | B 站播放器 Tracker 和 MCDN 专属域 |

纯主机行只匹配完整域名。仅 `||mcdn.bilivideo.cn^` 覆盖根域及其子域。不要加入共享视频 API、整站 CDN、统计域名、通用 STUN 服务或短期住宅节点 IP。字节、阿里、爱奇艺仅有预留文件，没有已发布标签。确认专用域名后再登记来源、并集成员并更新测试。

aCore 可在 `firewall.rules` 中分别匹配域名和协议。两条规则各自生效，无需同时命中。不限定 UDP，以覆盖 TCP 调度。协议标签依赖支持 PCDN 的内核及启用的全局嗅探器。部分程序可能共用这些专用服务，命中不能用于判断某用户正在上传。

~~~json
[
  {"domain": ["ext:block-list.dat:category-pcdn"], "action": "block", "ruleTag": "block-pcdn-domain"},
  {"protocol": ["pcdn"], "action": "block", "ruleTag": "block-pcdn-protocol"}
]
~~~

### 代理与带宽共享

新增分类如下，分类名不区分大小写：

| 分类 | 范围 |
| --- | --- |
| `CATEGORY-PROXYWARE-ALL` | 以下六类的完整并集，包含全部手工补充及自动更新的社区规则 |
| `CATEGORY-PROXYWARE` | TraffMonetizer、Honeygain、EarnApp、Pawns.app、PacketStream、Repocket、Earn.FM、Peer2Profit、ProxyLite、ByteLixir、Bitping、PacketShare |
| `CATEGORY-DEPIN-BANDWIDTH` | Grass、Nodepay、Gradient、Meson、GagaNode、Pipe CDN 的带宽节点候选 |
| `CATEGORY-DVPN-EXIT` | Mysterium / MystNodes、Hola、Urban VPN |
| `CATEGORY-PROXY-PROVIDER` | Bright Data / Luminati、IPRoyal、Infatica、Massive、NetNut、Proxidize 商业代理和 SDK 品牌 |
| `CATEGORY-COMPUTE-SHARING` | 原转发记录中的 Fluidstack、LoadTeam、Koii 算力或节点候选，独立于代理出口分类 |
| `PROXYWARE-COMMUNITY` | 自动同步 Flo5k5/proxyware-blocklist；包含 SDK、商业代理、dVPN、DePIN 等混合条目，按需选择 |

下方是 [extra-merge.json](block-list/extra-merge.json) 中的代理与带宽共享合并项。

~~~json
{
  "category-proxyware-all": [
    "category-proxyware",
    "category-depin-bandwidth",
    "category-dvpn-exit",
    "category-proxy-provider",
    "category-compute-sharing",
    "proxyware-community"
  ]
}
~~~

统一覆盖上述全部项目时引用 `ext:block-list.dat:category-proxyware-all`；
原来的六个分类继续支持单独引用。构建时使用分类包含关系生成并集，
编译器去重，社区源更新也会进入合并项。增减成员只需修改这份 JSON，
无需复制域名。也可以添加其他合并项或引用另一个合并项；
构建器会拒绝不存在的分类、循环引用和覆盖已有分类名。

本地补充依据 2026-12-06 的转发记录整理，源文件位于
`block-list/extra-data/`，由 `block-list/extra-sources.json` 登记。
记录中的 API 子域由根域规则覆盖；例如 `||traffmonetizer.io^` 会编译为
`domain:traffmonetizer.io`，覆盖根域及所有子域。保留旧 `.com` 并补充当前
`.io`，因此不依赖社区清单是否及时收录新域名。社区规则的来源及 MIT
许可证见 [Flo5k5/proxyware-blocklist](https://github.com/Flo5k5/proxyware-blocklist)
和 `block-list/licenses/proxyware-community-MIT.txt`。

这些分类供管理员制定策略，查询或访问相关域名本身不证明正在运行出口节点。
合并项包含商业代理、算力及 DePIN，启用时按六类的全部范围匹配。
下载数据库本身不会自动启用封禁。
建议先使用 Acore 的 `mark` 动作观察：

~~~json
{
  "firewall": {
    "rules": [
      {
        "domain": ["ext:block-list.dat:CATEGORY-PROXYWARE-ALL"],
        "action": "mark",
        "ruleTag": "observe-proxyware"
      }
    ]
  }
}
~~~

需要阻断时使用 `action: "block"`，将规则放在可能提前放行的规则之前；
其他分类可以分别配置。外置库命中使用规则事件和 `ruleTag` 留证，
默认连接的 GeoSite 分类仍取自默认数据库。
订阅下载或替换文件后，需要显式热加载引用它的 `firewall`、`routing`
或 `dns` 模块，并检查任务成功状态。

构建会同时保留已有银行、AdGuard 等分类，并在
`block-list-report.json` 记录每个输入的来源、SHA-256、记录数、跳过的规则和合并项成员。
本地清单使用相对于清单文件的路径，构建器拒绝越界路径和重复分类名。

## 规则文件生成方式

### geoip.dat

主构建从 [ImAubrey/geoip 的 release 分支](https://github.com/ImAubrey/geoip/tree/release) 下载 DAT 及校验文件，通过 SHA-256 检查后随域名库发布。IP 数据源和国家、ASN、云厂商、Anycast 分类见 [GeoIP 配置](https://github.com/ImAubrey/geoip/blob/master/config.json)。

### geosite.dat

- 使用 [V2Fly 社区数据](https://github.com/v2fly/domain-list-community/tree/master/data) 和仓内 [GeoSite 编译器](tools/geosite) 生成。
- `geosite:all`：构建时自动汇总最终保留的全部分类，包含本仓库的自定义分类。只引用未被其他分类完整包含的顶层分类，减少重复规则。`geosite:!all` 是 acore 等支持 GeoSite 反选的路由器对该分类取反；只有目标域名时才能按 GeoSite 分类。
- 本仓库的 [IP 分类构建脚本](scripts/filter_ip_geo_detect.py) 从[上游 IP 检测规则](https://github.com/v2fly/domain-list-community/blob/master/data/category-ip-geo-detect)生成两个独立分类。只想屏蔽查询网页时，拦截规则只引用 `geosite:category-ip-geo-detect`。`geosite:all` 会汇总两个分类。
  - `geosite:category-ip-geo-detect` 用于 IP 查询网站。保留网页入口的 `full:` 精确主机和属性，排除已知 API、回显、混用服务、内部探测和用途不明的条目。网站按上游注释和命名规则筛选，未逐站验证。
  - `geosite:category-ip-geo-api` 用于 IP 查询服务商。每次构建时，[刷新脚本](scripts/refresh_ip_api_catalog.py)读取 [Public APIs](https://github.com/public-apis/public-apis) 的最新 README，从表格名称或说明中提取含 IP、IPv4、IPv6、GeoIP 或 geolocation 的记录，与 V2Fly 的直接域名规则取交集。脚本只解析目录，不访问条目中的网址。相同服务商去重，保留上游后缀、精确匹配和属性。其余被排除的域名不会自动加入。
  - [发布快照](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/ip-geo-api-catalog.json)记录目录提交、文件校验值和本次使用的服务商域名。刷新失败、数据为空或原有服务商减少超过四分之一时，构建会告警并沿用上次发布的快照。首次没有快照且刷新失败时使用[内置目录](scripts/ip_geo_detect_policy.json)。若上次快照无法读取或校验，构建停止，以免覆盖已发布的数据。
  - 服务商后缀会覆盖其子域，例如 `ipify.org` 包含 `api.ipify.org`。同一服务商的官网和其他产品也可能命中，GeoSite 无法按 URL 路径区分网页和 API。使用这两个分类需加载[本仓库发布的 geosite.dat](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geosite.dat)。
- **加入大量中国大陆域名、Apple 域名和 Google 域名**：
  - [@felixonmars/dnsmasq-china-list/accelerated-domains.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/accelerated-domains.china.conf) 加入到 `geosite:china-list` 和 `geosite:cn` 类别中
  - [@felixonmars/dnsmasq-china-list/apple.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/apple.china.conf) 加入到 `geosite:geolocation-!cn` 类别中（如希望本文件中的 Apple 域名直连，请参考下面 [geosite 的 Routing 配置方式](https://github.com/Loyalsoldier/v2ray-rules-dat#geositedat-1)）
  - [@felixonmars/dnsmasq-china-list/google.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/google.china.conf) 加入到 `geosite:geolocation-!cn` 类别中（如希望本文件中的 Google 域名直连，请参考下面 [geosite 的 Routing 配置方式](https://github.com/Loyalsoldier/v2ray-rules-dat#geositedat-1)）
- **加入 GFWList 域名**：
  - 基于 [@gfwlist/gfwlist](https://github.com/gfwlist/gfwlist) 数据，通过仓库 [@cokebar/gfwlist2dnsmasq](https://github.com/cokebar/gfwlist2dnsmasq) 生成
  - 加入到 `geosite:gfw` 类别中，供习惯于 PAC 模式并希望使用 [GFWList](https://github.com/gfwlist/gfwlist) 的用户使用
  - 同时加入到 `geosite:geolocation-!cn` 类别中
- **加入 EasyList 和 EasyListChina 广告域名**：通过 [@AdblockPlus/EasylistChina+Easylist.txt](https://easylist-downloads.adblockplus.org/easylistchina+easylist.txt) 获取并加入到 `geosite:category-ads-all` 类别中
- **加入 AdGuard DNS Filter 广告域名**：通过 [@AdGuard/DNS-filter](https://kb.adguard.com/en/general/adguard-ad-filters#dns-filter) 获取并加入到 `geosite:category-ads-all` 类别中
- **加入 Peter Lowe 广告和隐私跟踪域名**：通过 [@PeterLowe/adservers](https://pgl.yoyo.org/adservers) 获取并加入到 `geosite:category-ads-all` 类别中
- **加入 Dan Pollock 广告域名**：通过 [@DanPollock/hosts](https://someonewhocares.org/hosts) 获取并加入到 `geosite:category-ads-all` 类别中
- **加入 Windows 操作系统相关的系统升级和隐私跟踪域名**：
  - 基于 [@crazy-max/WindowsSpyBlocker](https://github.com/crazy-max/WindowsSpyBlocker/tree/master/data/hosts) 数据
  - [**慎用**] Windows 操作系统使用的隐私跟踪域名 [@crazy-max/WindowsSpyBlocker/hosts/spy.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/spy.txt) 加入到 `geosite:win-spy` 类别中
  - [**慎用**] Windows 操作系统使用的系统升级域名 [@crazy-max/WindowsSpyBlocker/hosts/update.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/update.txt) 加入到 `geosite:win-update` 类别中
  - [**慎用**] Windows 操作系统附加的隐私跟踪域名 [@crazy-max/WindowsSpyBlocker/hosts/extra.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/extra.txt) 加入到 `geosite:win-extra` 类别中
  - 关于这三个类别的使用方式，请参考下面 [geosite 的 Routing 配置方式](https://github.com/Loyalsoldier/v2ray-rules-dat#geositedat-1)
- [rules/overrides](rules/overrides) 下的 `direct.txt`、`proxy.txt`、`reject.txt` 用于添加域名。对应的 `*-need-to-remove.txt` 用于从生成列表排除相同域名，不能覆盖其他列表中的父域规则。

## 规则文件下载地址

> 如果无法访问域名 `raw.githubusercontent.com`，可以使用第二个地址 `cdn.jsdelivr.net`。
> 如果无法访问域名 `cdn.jsdelivr.net`，可以将其替换为 `fastly.jsdelivr.net`。
>
> *.sha256sum 为校验文件。

- **geoip.dat**：
  - [https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geoip.dat](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geoip.dat)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/geoip.dat](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/geoip.dat)
- **geosite.dat**：
  - [https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geosite.dat](https://github.com/ImAubrey/v2ray-rules-dat/releases/latest/download/geosite.dat)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/geosite.dat](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/geosite.dat)
- **直连域名列表 direct-list.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/direct-list.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/direct-list.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/direct-list.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/direct-list.txt)
- **代理域名列表 proxy-list.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/proxy-list.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/proxy-list.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/proxy-list.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/proxy-list.txt)
- **广告域名列表 reject-list.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/reject-list.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/reject-list.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/reject-list.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/reject-list.txt)
- **@felixonmars/dnsmasq-china-list 仓库收集的在中国大陆可直连的域名列表 china-list.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/china-list.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/china-list.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/china-list.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/china-list.txt)
- **Apple 在中国大陆可直连的域名列表 apple-cn.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/apple-cn.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/apple-cn.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/apple-cn.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/apple-cn.txt)
- **Google 在中国大陆可直连的域名列表 google-cn.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/google-cn.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/google-cn.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/google-cn.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/google-cn.txt)
- **GFWList 域名列表 gfw.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/gfw.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/gfw.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/gfw.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/gfw.txt)
- **Windows 操作系统使用的隐私跟踪域名列表 win-spy.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-spy.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-spy.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-spy.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-spy.txt)
- **Windows 操作系统使用的系统升级域名列表 win-update.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-update.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-update.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-update.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-update.txt)
- **Windows 操作系统使用的附加隐私跟踪域名列表 win-extra.txt**：
  - [https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-extra.txt](https://raw.githubusercontent.com/ImAubrey/v2ray-rules-dat/release/win-extra.txt)
  - [https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-extra.txt](https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/win-extra.txt)

## 规则文件使用方式

### geoip.dat

<details>
  <summary>点击查看在 <b>V2Ray</b> 和 <b>Xray-core</b> 中的使用方法</summary>
  <br/>
  <p>需要先下载 <code>geoip.dat</code> 格式文件，并放置在程序目录内。</p>

```json
"routing": {
  "rules": [
    {
      "type": "field",
      "outboundTag": "Direct",
      "ip": [
        "geoip:cn",
        "geoip:private",
        "ext:cn.dat:cn",
        "ext:private.dat:private",
        "ext:geoip-only-cn-private.dat:cn",
        "ext:geoip-only-cn-private.dat:private"
      ]
    },
    {
      "type": "field",
      "outboundTag": "Proxy",
      "ip": [
        "geoip:us",
        "geoip:jp",
        "geoip:facebook",
        "geoip:telegram",
        "ext:geoip-asn.dat:facebook",
        "ext:geoip-asn.dat:telegram"
      ]
    }
  ]
}
```
</details>

<details>
  <summary>点击查看在 <b>mihomo</b> 中的使用方法</summary>

```yaml
geodata-mode: true
geox-url:
  geoip: "https://cdn.jsdelivr.net/gh/ImAubrey/v2ray-rules-dat@release/geoip.dat"
```
</details>

<details>
  <summary>点击查看在 <b>hysteria</b> 中的使用方法</summary>
  <br/>
  <p>需要先下载 <code>geoip.dat</code> 格式文件，并放置在 hysteria 程序目录内。</p>

```
direct(geoip:cn)
proxy(geoip:telegram)
proxy(geoip:us)
```
</details>

<details>
  <summary>点击查看在 <b>Trojan-Go</b> 中的使用方法</summary>
  <br/>
  <p>需要先下载 <code>geoip.dat</code> 格式文件，并放置在 Trojan-Go 程序目录内。</p>

```json
"router": {
  "enabled": true,
  "bypass": ["geoip:cn"],
  "proxy": ["geoip:telegram", "geoip:us"],
  "block": ["geoip:jp"],
  "default_policy": "proxy",
  "geoip": "./geoip.dat"
}
```
</details>

### geosite.dat

跟 V2Ray 官方 `geosite.dat` 配置方式相同。相比官方 `geosite.dat` 文件，本项目特有的类别：

- `geosite:china-list`：包含 [@felixonmars/dnsmasq-china-list/accelerated-domains.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/accelerated-domains.china.conf) 文件里的域名，供有特殊 DNS 分流需求的用户使用。
- `geosite:apple-cn`：包含 [@felixonmars/dnsmasq-china-list/apple.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/apple.china.conf) 文件里的域名，供希望 Apple 域名直连（不走代理）的用户使用。
- `geosite:google-cn`：包含 [@felixonmars/dnsmasq-china-list/google.china.conf](https://github.com/felixonmars/dnsmasq-china-list/blob/master/google.china.conf) 文件里的域名，供希望 Google 域名直连（不走代理）的用户使用。
- [**慎用**]`geosite:win-spy`：包含 [@crazy-max/WindowsSpyBlocker/hosts/spy.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/spy.txt) 文件里的域名，供希望屏蔽 Windows 操作系统隐私跟踪域名的用户使用。
- [**慎用**]`geosite:win-update`：包含 [@crazy-max/WindowsSpyBlocker/hosts/update.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/update.txt) 文件里的域名，供希望屏蔽 Windows 操作系统自动升级的用户使用。
- [**慎用**]`geosite:win-extra`：包含 [@crazy-max/WindowsSpyBlocker/hosts/extra.txt](https://github.com/crazy-max/WindowsSpyBlocker/blob/master/data/hosts/extra.txt) 文件里的域名，供希望屏蔽 Windows 操作系统附加隐私跟踪域名的用户使用。

> ⚠️ 注意：在 Routing 配置中，类别越靠前（上），优先级越高，所以 `geosite:apple-cn` 和 `geosite:google-cn` 要放置在 `geosite:geolocation-!cn` 前（上）面才能生效。

#### 高级用法

v2fly/domain-list-community 项目 [data](https://github.com/v2fly/domain-list-community/tree/master/data) 目录中某些列表里的规则会被标记诸如 `@cn` 的 attribute（如下所示），意为该域名在中国大陆有接入点，可直连。

```
steampowered.com.8686c.com @cn
steamstatic.com.8686c.com @cn
```

对于玩 Steam 国区游戏，想要直连的用户，可以设置类别 `geosite:steam@cn` 为直连，意为将 [steam](https://github.com/v2fly/domain-list-community/blob/master/data/steam) 列表内所有被标记了 `@cn` attribute 的规则（域名）设置为直连。同理，由于 [category-games](https://github.com/v2fly/domain-list-community/blob/master/data/category-games) 列表包含了 `steam`、`ea`、`blizzard`、`epicgames` 和 `nintendo` 等常见的游戏厂商。设置类别 `geosite:category-games@cn` 为直连，即可节省大量服务器流量。

> ⚠️ 注意：在 Routing 配置中，类别越靠前（上），优先级越高，所以 `geosite:category-games@cn` 等所有带有 `@cn` attribute 的规则都要放置在 `geosite:geolocation-!cn` 前（上）面才能生效。
> 
> `category-games` 列表内的规则（域名）可能会有疏漏，请留意规则命中情况。如发现遗漏，欢迎到项目 v2fly/domain-list-community 提 [issue](https://github.com/v2fly/domain-list-community/issues) 反馈。

#### 配置参考下面 👇👇👇

**白名单模式 Routing 配置方式**：

```json
"routing": {
  "rules": [
    {
      "type": "field",
      "outboundTag": "Reject",
      "domain": ["geosite:category-ads-all"]
    },
    {
      "type": "field",
      "outboundTag": "Direct",
      "domain": [
        "geosite:private",
        "geosite:apple-cn",
        "geosite:google-cn",
        "geosite:tld-cn",
        "geosite:category-games@cn"
      ]
    },
    {
      "type": "field",
      "outboundTag": "Proxy",
      "domain": ["geosite:geolocation-!cn"]
    },
    {
      "type": "field",
      "outboundTag": "Direct",
      "domain": ["geosite:cn"]
    },
    {
      "type": "field",
      "outboundTag": "Proxy",
      "network": "tcp,udp"
    }
  ]
}
```

**黑名单模式 Routing 配置方式：**

```json
"routing": {
  "rules": [
    {
      "type": "field",
      "outboundTag": "Reject",
      "domain": ["geosite:category-ads-all"]
    },
    {
      "type": "field",
      "outboundTag": "Proxy",
      "domain": ["geosite:gfw"]
    },
    {
      "type": "field",
      "outboundTag": "Proxy",
      "ip": ["geoip:telegram"]
    },
    {
      "type": "field",
      "outboundTag": "Direct",
      "network": "tcp,udp"
    }
  ]
}
```

**DNS 配置方式**：

```json
"dns": {
  "hosts": {
    "dns.google": "8.8.8.8",
    "dns.pub": "119.29.29.29",
    "dns.alidns.com": "223.5.5.5",
    "geosite:category-ads-all": "127.0.0.1"
  },
  "servers": [
    {
      "address": "https://1.1.1.1/dns-query",
      "domains": ["geosite:geolocation-!cn"],
      "expectIPs": ["geoip:!cn"]
    },
    "8.8.8.8",
    {
      "address": "114.114.114.114",
      "port": 53,
      "domains": ["geosite:cn", "geosite:category-games@cn"],
      "expectIPs": ["geoip:cn"],
      "skipFallback": true
    },
    {
      "address": "localhost",
      "skipFallback": true
    }
  ]
}
```

### 自用 V2Ray v4 版本客户端配置（不适用于 V2Ray v5 及更新的版本）

注意事项：

- 由于下面客户端配置的 DNS 使用了 `skipFallback` 选项，所以必须使用 v4.37.2 或更新版本的 [V2Ray](https://github.com/v2fly/v2ray-core/releases)
- 下面客户端配置使 V2Ray 在本机开启 SOCKS 代理（监听 1080 端口）和 HTTP 代理（监听 2080 端口），允许局域网内其他设备连接并使用代理
- BT 流量统统直连（实测依然会有部分 BT 流量走代理，如果服务商禁止 BT 下载，请不要为下载软件设置代理）
- 最后，不命中任何路由规则的请求和流量，统统走代理
- `outbounds` 里的第一个大括号内的配置，即为 V2Ray 代理服务的配置。请根据自身需求进行修改，并参照 V2Ray 官网配置文档中的 [配置 > Outbounds > OutboundObject](https://www.v2fly.org/config/outbounds.html#outboundobject) 部分进行补全

```jsonc
{
  "log": {
    "loglevel": "warning"
  },
  "dns": {
    "hosts": {
      "dns.google": "8.8.8.8",
      "dns.pub": "119.29.29.29",
      "dns.alidns.com": "223.5.5.5",
      "geosite:category-ads-all": "127.0.0.1"
    },
    "servers": [
      {
        "address": "https://1.1.1.1/dns-query",
        "domains": ["geosite:geolocation-!cn", "geosite:google@cn"],
        "expectIPs": ["geoip:!cn"]
      },
      "8.8.8.8",
      {
        "address": "114.114.114.114",
        "port": 53,
        "domains": [
          "geosite:cn",
          "geosite:icloud",
          "geosite:category-games@cn"
        ],
        "expectIPs": ["geoip:cn"],
        "skipFallback": true
      },
      {
        "address": "localhost",
        "skipFallback": true
      }
    ]
  },
  "inbounds": [
    {
      "protocol": "socks",
      "listen": "0.0.0.0",
      "port": 1080,
      "tag": "Socks-In",
      "settings": {
        "ip": "127.0.0.1",
        "udp": true,
        "auth": "noauth"
      },
      "sniffing": {
        "enabled": true,
        "destOverride": ["http", "tls"]
      }
    },
    {
      "protocol": "http",
      "listen": "0.0.0.0",
      "port": 2080,
      "tag": "Http-In",
      "sniffing": {
        "enabled": true,
        "destOverride": ["http", "tls"]
      }
    }
  ],
  "outbounds": [
    {
      //下面这行，协议类别要改为socks、shadowsocks、vmess或vless等（记得删除本行文字说明）
      "protocol": "协议类别",
      "settings": {},
      //下面这行，tag的值对应Routing里的outboundTag，这里为Proxy（记得删除本行文字说明）
      "tag": "Proxy",
      "streamSettings": {},
      "mux": {}
    },
    {
      "protocol": "dns",
      "tag": "Dns-Out"
    },
    {
      "protocol": "freedom",
      "tag": "Direct",
      "settings": {
        "domainStrategy": "UseIPv4"
      }
    },
    {
      "protocol": "blackhole",
      "tag": "Reject",
      "settings": {
        "response": {
          "type": "http"
        }
      }
    }
  ],
  "routing": {
    "domainStrategy": "IPIfNonMatch",
    "domainMatcher": "mph",
    "rules": [
      {
        "type": "field",
        "outboundTag": "Direct",
        "protocol": ["bittorrent"]
      },
      {
        "type": "field",
        "outboundTag": "Dns-Out",
        "inboundTag": ["Socks-In", "Http-In"],
        "network": "udp",
        "port": 53
      },
      {
        "type": "field",
        "outboundTag": "Reject",
        "domain": ["geosite:category-ads-all"]
      },
      {
        "type": "field",
        "outboundTag": "Proxy",
        "domain": [
          "full:www.icloud.com",
          "domain:icloud-content.com",
          "geosite:google"
        ]
      },
      {
        "type": "field",
        "outboundTag": "Direct",
        "domain": [
          "geosite:tld-cn",
          "geosite:icloud",
          "geosite:category-games@cn"
        ]
      },
      {
        "type": "field",
        "outboundTag": "Proxy",
        "domain": ["geosite:geolocation-!cn"]
      },
      {
        "type": "field",
        "outboundTag": "Direct",
        "domain": ["geosite:cn", "geosite:private"]
      },
      {
        "type": "field",
        "outboundTag": "Direct",
        "ip": ["geoip:cn", "geoip:private"]
      },
      {
        "type": "field",
        "outboundTag": "Proxy",
        "network": "tcp,udp"
      }
    ]
  }
}
```

## 致谢

- [@Loyalsoldier/geoip](https://github.com/Loyalsoldier/geoip)
- [@v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)
- [@Loyalsoldier/domain-list-custom](https://github.com/Loyalsoldier/domain-list-custom)
- [@felixonmars/dnsmasq-china-list](https://github.com/felixonmars/dnsmasq-china-list)
- [@gfwlist/gfwlist](https://github.com/gfwlist/gfwlist)
- [@cokebar/gfwlist2dnsmasq](https://github.com/cokebar/gfwlist2dnsmasq)
- [@AdblockPlus/EasylistChina+Easylist.txt](https://easylist-downloads.adblockplus.org/easylistchina+easylist.txt)
- [@AdGuard/DNS-filter](https://kb.adguard.com/en/general/adguard-ad-filters#dns-filter)
- [@PeterLowe/adservers](https://pgl.yoyo.org/adservers)
- [@DanPollock/hosts](https://someonewhocares.org/hosts)
- [@crazy-max/WindowsSpyBlocker](https://github.com/crazy-max/WindowsSpyBlocker)

## 项目 Star 数增长趋势

[![Stargazers over time](https://starchart.cc/Loyalsoldier/v2ray-rules-dat.svg)](https://starchart.cc/Loyalsoldier/v2ray-rules-dat)
