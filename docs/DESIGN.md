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
yard positions mill examples/pallet.json
yard pallet mill examples/pallet.json   # 两线不同字典时在此明确拒发
yard decode mill "$work/pallet.json"
```

## 证据按独立母模根计数

可以分别交换两版读数的最小单位是互相独立的母模根，而不是试片条数。同一物理根（含经 `merge` 传递声明的别名母模）下的所有试片统一交换，根在本线的贡献是这些试片改善量（旧损失减新损失）的平均值；每条根等权，平均改善为零的根不提供方向证据。重复页、合法重切和传送顺序只保留试片物理身份，不会增加观察单位；新增一块独立母模才会增加一个单位。

`stat` 对每条线给出 `casts`（试片数）、`roots`（独立母模根数）、`units`（非零贡献根数）、逐根 `root_detail`、精确 `tail` 与 `eligible`。`tail` 是无换版改善时，独立交换允许出现至少这么强的正向改善的比例（精确分数）。观测改善为正且 `tail <= 1/20` 才算本线有证据换版。`mixed-casts.json` 里 B 线六件试片同属母模 `b1`，只有一个单位（`tail=1/2`），不能换版；`independent-casts.json` 成对损失逐条相同，但 B 线六块母模互相独立，`tail=1/64`，可以换版。

## 两种字典承诺与默认计划

- 默认 `local`：有证据的线当班领新字典铭条，其余继续旧字典。代价是不同线（或同一线补登前后）的实际铭条可能分属两代，无法合成一份同字典整托；`positions` 会列出 `blocked` 的实际铭条，`pallet` 在入口直接拒发并说明各铭条使用的字典。
- `fleet`（`plan --mode fleet`）：所有线留在可互读的同一字典，只有本次所有线都满足换版条件才整体换新；代价是已有证据的线当班也领不到新标签。

一张实际铭条只写一套字典（线码前缀 `O.`/`N.`），离线整托读端只装载一套字典。`pallet` 以实际已签铭条为准检查，即使提交的计划本身完全正确，只要铭条不同代也会拒发；设备无法把历史码流转成别版，`decode` 与 `pallet-check` 继续按原签核对。

## 同源补登与已部署路线

`plan` 先形成可移动文件，`activate` 对当前证据验签后将其启用。之后收到合法同源声明时（如 `merge-alpha.json` 声明 A 的两块母模同源），冻结试片损失、铭条实体与已打印结果都不变：已发铭条仍可在另一进程用原字典核对，原样重发仍回原签。同时已部署路线会按仍然有效的证据自动调和到新证据代（日志追加一次 `activate`），无需操作员手工激活即可安全领取新订单；新订单按调和后的路线签发。若同线新旧铭条不同代，它们仍服从整托限制，新的合法领件不受影响。

`receipt` 或 `read-label` 可在另一个进程查询历史订单。`decode` 可在没有工位数据的终端读取文件，工位自己的 `pallet-check` 也可核对源签。

收到关于旧母模的新证据，可以先 `merge-preview` 检查影响，再把正式 JSON 文档交给 `merge`。`witness` 查询两名母模之间的具体同源声明，`groups` 查已知母模组。`snapshot`、`installed`、`route-delta`、`journal` 分别显示当前工位、上次激活、证据变化和活动历史。运行中的文件保存在 `--dir` 下，每个工位一个快照和锁。API 与 CLI 写同一个事务文件。
