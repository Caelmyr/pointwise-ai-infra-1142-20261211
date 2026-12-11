# JSON 契约

HTTP 使用 `/yards/{yard}/{action}`。`GET /healthz` 是进程健康。写口送 `application/json` 格式。单值读口参数名是 `value`，`plan` 的显式档位参数是 `mode`。CLI 用相同动作名，文档类操作用文件路径参数。

| 动作 | HTTP 方法 | 参数 |
|---|---|---|
| `open` | POST | 非空工位线 ID 数组 |
| `feed` | POST | `page` 和 `casts`；每个试片有 `cast`、`line`、`mould`、`old`、`new` |
| `freeze` | POST | 无 |
| `observe`, `stat`, `snapshot`, `moulds`, `groups` | GET | 无 |
| `merge-preview`, `merge` | POST | `left`、`right` 两个母模和同源声明 ID `record` |
| `plan` | GET | 可选 `mode` 为 `local` 或 `fleet` |
| `activate` | POST | 原计划文件 |
| `label` | POST | `order`、`line`、`code` |
| `receipt`, `read-label` | GET | `value` 是订单 ID |
| `pallet` | POST | 实际已签订单 ID 数组 |
| `decode`, `pallet-check` | POST | 整托制品 |
| `journal` | GET | 可选 `after`、`limit`、`action` |

ID 接受 ASCII 字母数字和 `._-`。损失值使用非负整数或有理数字符串。空读数应留在采样台，未收件的工位线能在 `observe` 查到空统计。精确比较有独立的运算规模上限，超出由命令给出错误。

证据按独立母模根计数：同根（含经同源声明传递的别名母模）试片统一交换，根在本线的贡献是其试片改善量的平均值，各根等权，零平均贡献不给方向。统计行含 `casts`、`roots`、`units`（非零贡献根）、逐根 `root_detail`（`root`、`moulds`、`casts`、`contribution`）、精确单侧 `tail`、总改善 `delta` 与 `eligible`（观测改善为正且 `tail <= 1/20`）。重复页、重切与传送顺序不改变证据；新增独立母模增加一个单位，同母模新增试片不增加。

计划含 `yard`、`epoch`、`mode`、`route` 和 `proof`。`mode` 为 `local`（默认，逐线按证据换版）或 `fleet`（全线同字典，全部达标才整体换）。原铭条有订单、记名工位线、上线的字典、线码和签发时证据代。整托文件有单一 `edition`、`orders` 和按顺序对应的 `wires`。旧协议码流以 `O.` 起头，新协议以 `N.` 起头。`pallet` 在入口按实际已签铭条检查：不同字典代的铭条不能合成整托，会明确拒发并列出各铭条代别；同字典整托保持可用。签发后的原始码流可以在各自的字典下独立读回，历史码流不会被转写。

同源 `merge` 接受新声明后，已部署计划按当前证据自动调和（追加 `activate` 事件）；已签铭条实体不变，跨进程仍以原字典核对，原样重发返回原签；之后的新订单按调和后的路线签发。

CLI 在业务输入错误时以 2 退出。HTTP 对应 JSON 400；不存在路由 404，动作方法不匹配 405，文档过大 413，错误媒体类型 415，存储不可用 503。
