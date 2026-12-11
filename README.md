# Glyphyard 铭条质检台

Glyphyard 保管成对的试片判读损失、母模记录、字典计划和已签的真实铭条。单根铭条可凭原订单读回，整托制品可在独立环境用一套字典解码。

## 本机启动

在项目根目录用 Python 3.11。只用标准库，直接从源码运行。

```sh
export PYTHONPATH="$PWD/src"
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
work=$(mktemp -d)
python3 -m glyphyard --dir "$work" demo mill
python3 -m glyphyard --dir "$work" read-label mill ap
```

演练使用独立母模案例，两个工位印出的铭条可以在一个字典下解成 `OUTLET-1`、`SLOT-2`。另一个进程读到首条真实订单 `ap`。

证据以互相独立的母模根为可交换单位：同一物理根（含同源声明传递的别名）的试片统一交换，根在本线的贡献取其试片改善的平均值，各根等权；单侧精确 `tail <= 1/20` 且观测改善为正才算有证据换版。`examples/mixed-casts.json` 里 B 线六件试片同属一块母模，只给一个单位，不能换版；`examples/independent-casts.json` 成对损失逐条相同，但 B 线来自六块独立母模，仍然达标。

默认交付 `local` 承诺：达标的线当班用新字典，其余继续旧字典；不同代的实际铭条不能合成一份同字典整托，`pallet` 入口会按实际已签铭条明确拒发（`positions` 先列出受阻铭条）。需要全线可互读时用 `plan --mode fleet`，等所有线达标才整体换版。同源补登（`examples/merge-alpha.json`）会自动调和已部署路线，已签铭条原样保留、可跨进程以原字典核对。

[实操](docs/DESIGN.md) 给出单步工作流。[接口](docs/SPEC.md) 记录 JSON 和文件格式。

```sh
python3 -m glyphyard --dir "$work" serve --host 127.0.0.1 --port 8080
```

另开终端用 `curl http://127.0.0.1:8080/healthz` 检查服务。工位读口如 `/yards/mill/receipt?value=ap` 和 `/yards/mill/installed`。

## 可选 Docker Compose

```sh
docker compose up -d --build
curl http://127.0.0.1:23310/healthz
docker compose exec -T app python -m glyphyard --dir /yard demo mill
docker compose down
```

容器用独立命名卷保管工位文件。重启后使用相同工位名即可核对原签。
