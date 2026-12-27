# CONTRA 6.15.5-rc.1 独立评审部署

**性能候选，未上线。** 正式版保持 v6.15.4。此候选的宿主端口为 3617，容器端口仍为 3616，命名卷与正式评审版隔离。请用独立目录、域名与 Compose 项目名，禁止复用正式环境的数据库、额度或私有文件。禁止用新库绕过既有额度，启用前须核对并扣除其他部署已用和预留金额。恢复正式版时只停止候选，同源新旧版本不得并行接待同一用户。

**无需外部服务的验证**　运行 `npm ci --ignore-scripts --no-audit --no-fund`、`npm test` 以及 `docker compose -p contra6155rc config -q`。亦可直接导入离线镜像。未配置时容器拒绝启动，符合预期。详见 [阶段策略与复核](docs/PERFORMANCE.md)。

**以下联网步骤须另获授权。** 本次仅离线校验，没有执行模型发现、连接测试或真实会谈。

## 先备齐四项

1. 公司批准的单台 Linux 主机、独立域名、TLS 和持久磁盘。不要与个人站共享源、Cookie、数据库、凭证或材料。只让批准的评委网络访问，先在内网或本机验收。
2. 在服务端和评委所在地区均允许使用的 DeepSeek 官方服务。须确认处理数据的地区、合同、组织和材料授权。未确认就保持关闭，禁止用代理绕过区域限制。
3. 主办方专用的 DeepSeek 凭证文件和已批准的美元预算。请为该活动单独限制供应商账户的可用支出，核对[官方价格](https://api-docs.deepseek.com/quick_start/pricing)。本版按每百万输入 1.32 美元、输出 3.96 美元封顶估算。价格、模型或计费规则变化时暂停使用，复核代码后再启用。
4. Linux amd64，Docker Engine 与 Compose v2 插件，宿主机 Caddy 2。实测 Caddy 2.10.2。容器内 Node 24.22.3，宿主无需 npm、Office、LibreOffice 或本地模型。构建需能下载指定 Node 镜像和 npm 锁文件依赖，或使用已核验的离线镜像。可用 `docker version`、`docker compose version` 和 `caddy version` 预检。

## 最短启动路径

在解压后的源代码根目录，用受限管理账号执行。密钥文件预先由组织的秘密管理工具下发，不要把内容粘贴到命令行、仓库、前端或 .env。普通 Docker 的文件挂载应让容器 uid 1000 只读。示例用 0700 父目录，便于 rootless 容器读取隔离文件。若平台支持专用 Secret 挂载，优先用容器 uid 1000 的 0400 文件代替。

```sh
export COMPOSE_PROJECT_NAME=contra6155rc
umask 077
mkdir -p secrets
chmod 700 secrets
install -m 0444 /secure/path/to/approved-deepseek-file secrets/deepseek
cp .env.example .env
```

编辑 `.env`。下方为示例，域名换成批准的独立 HTTPS 源，不能有路径、末尾斜线或用户信息。所有 yes 只能在实际确认后设置。不要填写 OpenAI 配置。其余字段留空。

```dotenv
REVIEW_ORIGIN=https://review.example
REVIEW_TOTAL_CALLS=400
REVIEW_TOTAL_MICRO_USD=40000000
REVIEW_REGION_APPROVED=yes
REVIEW_RATE_APPROVED=yes
REVIEW_ENABLED=yes
```

```sh
docker compose config -q
docker compose build
docker compose run --rm --no-deps review migrate
docker compose run --rm --no-deps review check
docker compose up -d --no-build
docker compose ps
curl -fsS http://127.0.0.1:3617/healthz
```

如果有随包提供的 Linux amd64 镜像，在核对 SHA-256 后以 `docker load -i contra-review-6.15.5-rc.1-linux-amd64.tar.gz` 代替 build。`check` 仅向官方请求已授权模型列表，不发送材料，不代表真实推理通过。列表失败先停查，不能改接其他端点。上面的命令不会修改个人版。

可选的离线源码构建需要本机已有 Dockerfile 指定的基础镜像及支持命名构建上下文的 BuildKit。在相同 CPU 和 Linux 版本的联网构建机，使用仅为本次创建的空目录运行 `npm ci --omit=dev --ignore-scripts --no-audit --no-fund --cache /tmp/contra-npm`。只转移该缓存的 `_cacache` 到离线构建机空目录 `/opt/contra-cache/_cacache`。运行 `docker build --network=none --build-context npmcache=/opt/contra-cache -t contra-review:6.15.5-rc.1 .`。不要复制个人 npm 配置、令牌或日志。

## HTTPS 和验收

应用仅映射到宿主机回环地址 3617。请用包内 Caddyfile 做 TLS 终止。正式域名应已指向该主机，确保公司允许证书签发及对外服务，防火墙禁止外部直连 3617。测试没有真实域名时只可在受控本地 HTTPS 环境验证。不要改用明文登录。

```sh
export REVIEW_ORIGIN=https://review.example
caddy validate --config ./Caddyfile
caddy run --config ./Caddyfile
```

上例前台运行。长期使用时由系统服务托管 Caddy，将同一个 REVIEW_ORIGIN 注入服务，保留 Host、Origin、Cookie 和请求断开信号。不要记录请求体、Cookie、体验码或完整模型响应。不要合并或缓存流式响应。禁止直接开放 `npm start`、开发身份请求头或个人 Worker。

另开一个管理终端并再次设置 `export COMPOSE_PROJECT_NAME=contra6155rc`。先验证登录页、健康检查和匿名拒绝，再签发测试码。管理员只在受保护终端查看一次性输出，不要放进日志。

```sh
curl -fsS https://review.example/healthz
curl -sS -o /dev/null -w '%{http_code}\n' https://review.example/api/providers
docker compose exec -T review node review/main.mjs issue 90 120 12000000
docker compose exec -T review node review/main.mjs status
```

匿名 providers 应为 401。issue 的三个参数依次为有效分钟、最大供应商请求数、最大微美元。示例为 90 分钟、120 次、12 美元。记录 id，保密传递 code。一个评委一枚，不通过 URL 传递。每次登录最长两小时，至体验码失效时间为止。重复登录会替换原登录并清除原会谈，额度不重置。用两个独立浏览器配置检查隔离，再用 `docker compose exec -T review node review/main.mjs revoke 1` 撤销指定编号，替换示例中的 1。

评委使用最新版浏览器，输入体验码，导入获准外发的文字 PDF 或 PPTX，核对原页，设置目标与席位。开场后先核对模型和权限。勾选并提交才会触发付费推理。接口失败时按提示手动重试或结束。请在退出前保存纪要，下载文件由持有人负责。重启后原标签页可继续使用未过期的会话。刷新后可能需重新确认外发，未完成的请求不能保证免费重试。

## 配置与计费

| 项目 | 默认或范围 |
|---|---|
| REVIEW_ENABLED、REVIEW_RATE_APPROVED、REVIEW_REGION_APPROVED | 均须为 yes，缺少任一项拒绝启动 |
| REVIEW_TOTAL_CALLS | 按持久数据库累计，1 到 1,000,000 |
| REVIEW_TOTAL_MICRO_USD | 全场微美元，1 美元为 1,000,000，最高 10,000 美元 |
| REVIEW_ORIGIN | 精确 HTTPS 源，服务端拒绝跨源写入 |
| REVIEW_KEY_FILE | Compose 固定为 /run/secrets/review，必须单独挂载 |
| REVIEW_DB_DIR、PORT | 镜像使用 /data、3616。Node 裸机默认 ./review-data、127.0.0.1:3616 |
| REVIEW_FOLIO_APPROVED、REVIEW_FOLIO_SHA256 | 留空。未获对评委展示和外发授权时禁止放入任何预置材料 |

按供应商请求数计量，一次发言可触发多笔。每次在同一事务中同时检查个人与总额，并先计入请求数和最高金额。为保障上限，按 1,048,576 输入 token 与服务端规定的 8,192 或 12,288 输出上限预留，单笔上限分别为 1,416,561、1,432,781 微美元。首轮可同时预留 5 笔。剩余额度可能比实际成本高却不足以发起下一笔。有效回执按输入全部未命中缓存和输出峰时费率向上取整，释放差额。断流、缺失用量、异常型号、崩溃等未结清记录保留上界。status 中 used.money 为保守占用，pending 为未结笔数，不是供应商发票。不得手改账本释放预留。

## 运维与回滚

- 健康检查仅看进程存活。用 `docker compose logs --tail 30 review` 检查固定路由、HTTP 状态与耗时。流开始后的业务失败在末条消息中报告，HTTP 200 不代表推理通过。用 status 查看额度并与供应商账单核对。
- 单实例单进程。`contra-review-6155-rc-data` 为本机 Docker 命名卷。SQLite 使用 WAL 和 user_version 迁移。首次启动创建 v1，旧程序遇更高版本拒绝启动。不要让两个应用实例共享卷，也不要在未核账时换空库。
- 停止新流量后执行 `docker compose stop review`。在本机断网或受限环境备份完整卷，包含数据库及可能存在的 WAL 文件。下例在私有空备份目录执行，需加密保存备份。不要对该卷执行 down -v。

```sh
mkdir -m 700 backup
docker run --rm --network none --user 0 --entrypoint tar -v contra-review-6155-rc-data:/data:ro contra-review:6.15.5-rc.1 -C /data -cf - . > backup/review.tar
```

- 回滚只使用已审核的带评审认证版本。保持原卷和最新账本，镜像与迁移兼容才可重启。若只能恢复老备份，先核对恢复点以来的供应商扣费，禁止旧码复用或重复消费。停服后可把快照恢复到单独空卷，先以隔离环境核验 status，再决定是否切换。6.15.3 只作为个人版历史，不能接管评审认证。个人站可由站点历史恢复前一版本。
- 撤场时停反代，撤销全部体验码，核账、停服，按批准的保留期销毁数据和凭证。`docker compose down` 保留卷，默认无自动重启策略。更新环境配置后用 `docker compose up -d --no-build --force-recreate` 重建服务。
- 如采用裸机 Node，需 24.22.3、`npm ci`、`npm run build` 和同样的进程环境变量，另设 REVIEW_KEY_FILE 指向受保护的文件。`node review/main.mjs migrate` 后运行 `npm run start:review`。禁止设置容器专用 REVIEW_CONTAINER。服务仍只监听回环，必须有独立 HTTPS 入口。
