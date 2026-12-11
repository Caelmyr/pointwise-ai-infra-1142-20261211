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

计划含 `yard`、`epoch`、`mode`、`route` 和 `proof`。原铭条有订单、记名工位线、上线的字典、线码和签发时证据代。整托文件有单一 `edition`、`orders` 和按顺序对应的 `wires`。旧协议码流以 `O.` 起头，新协议以 `N.` 起头。签发后的原始码流可以在各自的字典下独立读回。

CLI 在业务输入错误时以 2 退出。HTTP 对应 JSON 400；不存在路由 404，动作方法不匹配 405，文档过大 413，错误媒体类型 415，存储不可用 503。
