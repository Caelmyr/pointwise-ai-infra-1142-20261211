# 工位实操与交接

先登记工位线，再接收来自质检员的试片损失页。一条试片同时有两版的损失，允许重复发送相同页或原样重新切页。`freeze` 固定试片事实并写入验收指纹。关于母模的来源声明另记，声明到达后仍可保留冻结试片和之前打印的铭条。

```sh
export PYTHONPATH="$PWD/src"
work=$(mktemp -d)
yard() { python3 -m glyphyard --dir "$work" "$@"; }
yard open mill examples/lines.json
yard feed mill examples/mixed-casts.json
yard freeze mill
yard observe mill
yard stat mill
yard plan mill > "$work/plan.json"
yard activate mill "$work/plan.json"
yard label mill examples/label-a.json
yard label mill examples/label-b.json
yard pallet mill examples/pallet.json > "$work/pallet.json"
yard decode mill "$work/pallet.json"
```

`plan` 先形成可移动文件，`activate` 对当前证据验签后将其启用。`label` 写原始码流和订单回执，`pallet` 单独给整托解码器传制品。`receipt` 或 `read-label` 可在另一个进程查询历史订单。`decode` 可在没有工位数据的终端读取文件，工位自己的 `pallet-check` 也可核对源签。

收到关于旧母模的新证据，可以先 `merge-preview` 检查影响，再把正式 JSON 文档交给 `merge`。`witness` 查询两名母模之间的具体同源声明，`groups` 查已知母模组。`snapshot`、`installed`、`route-delta`、`journal` 分别显示当前工位、上次激活、证据变化和活动历史。运行中的文件保存在 `--dir` 下，每个工位一个快照和锁。API 与 CLI 写同一个事务文件。
