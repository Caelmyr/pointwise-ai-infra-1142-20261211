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
