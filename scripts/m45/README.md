# M4.5 本地复验

单文件试用包只需要 console.com。请在独立、可写、仅当前用户可访问的目录启动。浏览器访问终端打印的 127.0.0.1 临时端口。配置保存在当前目录下的 qaplet-console-data/settings.json。点击 Stop server 等待终端打印 closed。浏览器关闭不会自动停止进程。

```powershell
.\console.com
```

```sh
chmod +x qaplet.com console.com
./console.com
```

源码包带有原版 Hono、页面资源和适配器。在试用包解压目录可以用以下命令独立重建。

```sh
./qaplet.com pack source -o demo.qjb
./qaplet.com inspect demo.qjb --json
./qaplet.com verify demo.qjb --portable
./qaplet.com run demo.qjb
# Stop server 后继续
./qaplet.com compile demo.qjb -o demo.com
./demo.com
```

## 维护者复验

以下命令仅供开发测试使用。需要 Python 3、OpenSSL、仓库原有离线缓存、锁定的 Node 和独立核定的开发工具 SHA-256。首次在 Ubuntu x64 生成供件，Windows 消费同一目录。使用当前检出根作为工作目录。

```sh
# TOOL 和 CLI_SHA 分别指向开发工具及其已核定摘要
# CACHE 是仓库缓存的绝对路径，KIT 与 OUT 选择两个未使用的绝对路径
NODE="$CACHE/node-oracle/v24.21.0/executables/linux-x64/node"
python3 -B scripts/m45/upgrade.py --node "$NODE" --cli "$TOOL" --cache "$CACHE/m43/npm" --temp-root "$PWD"
python3 -B scripts/m45/ws/portable.py --node "$NODE" --cache "$CACHE/m43/npm" --build \
  --tool "$TOOL" --tool-sha256 "$CLI_SHA" --kit "$KIT/ws" --out "$OUT/ws"
python3 -B scripts/m45/express/extended.py --cache "$CACHE" --build \
  --tool "$TOOL" --tool-sha256 "$CLI_SHA" --kit "$KIT/express" --out "$OUT/express"
python3 -B scripts/m45/axios/check.py --cache "$CACHE" --build --scan "$ECO8/compatibility.json" \
  --tool "$TOOL" --tool-sha256 "$CLI_SHA" --kit "$KIT/axios" --out "$OUT/axios"
```

Windows 复验去掉 --build，使用缓存中的 win-x64/node.exe，指定新的 OUT。另行调查扩展协商时，在 ws/portable.py 命令中去掉 --build，追加 --extensions 并改用新的输出目录。保持原有九项应用与额外依赖探针分开计数。Axios 默认入口缺失 http2，浏览器导出加 Fetch 的限定结果不能计入默认成绩。静态依赖扫描结果只提供定位线索，保留无法证明的导入路径。
