# Qaplet Data Explorer

**Windows x64 / Ubuntu x64** · Check the ZIP against a trusted SHA-256 before opening it. Extract into a fresh private writable directory and start there. Keep the included notices. Run trusted code only. Applications can access your files and processes. `SHA256SUMS` checks contents and provides no publisher authentication.

先用可信 SHA-256 检查 ZIP，再解压到新的私有可写目录。以下命令从解压根目录执行，遇到错误请停止。保留许可与声明。只运行可信应用，程序可以访问本机文件和进程。包内 `SHA256SUMS` 供核对内容，不能证明发布者身份。

Use an installed Edge or Chrome on Windows, or Chrome or Chromium in a graphical Linux session. Allow IPv4 loopback. A browser session uses a temporary profile. Keep any local launch URL private.

Windows 需要已安装的 Edge 或 Chrome，图形 Linux 需要 Chrome 或 Chromium。请允许 IPv4 回环通信。应用使用临时浏览器配置目录，请勿分享本机启动地址。

## Browse / 浏览

Open `explorer/explorer.com` on Windows or run `bash ./explorer/explorer.com` on Linux. Select **Next**, filter for `North Pier`, then choose **Close**. The embedded 1 MiB JSON Lines sample shows ten rows at a time. **Open file** accepts local UTF-8 CSV or JSON Lines.

在 Windows 打开 `explorer/explorer.com`，Linux 用 Bash 启动。点下一页，按 `North Pier` 筛选，最后关闭。内嵌示例为 1 MiB，每页最多十条。也可打开本地 UTF-8 CSV 或 JSON Lines。

Use LF or CRLF line endings. Each record can use up to 8 KiB, including any trailing CR. For JSON Lines, put one object on each nonblank line. For CSV, use a header of at most 1 KiB with up to 128 unique, nonblank names. Match the header’s field count in every record. Each row must fit in 12 KiB after conversion to JSON.

文件用 LF 或 CRLF 换行。每条记录最多 8 KiB，行尾的 CR 也计入。JSON Lines 每个非空行写一个对象。CSV 表头最多 1 KiB，列名最多 128 个，不能留空或重复。每条记录的字段数须与表头一致，转换为 JSON 后不能超过 12 KiB。

## Build with M7 STORE resources / 构建大资源应用

These commands create a 64 MiB dataset and two executables in a fresh directory. Allow 300 MiB free space. Use a new output directory on each run.

以下命令生成 64 MiB 数据与两个应用，请预留 300 MiB 空间。每次使用新的输出目录。

```powershell
New-Item -ItemType Directory -Path trial
Set-Location trial
..\qaplet.com --timeout-ms 180000 run --compat=node ../explorer/generate.mjs -- readings.jsonl 64
..\qaplet.com compile ../explorer/app --store readings.jsonl -o embedded.com
..\qaplet.com verify embedded.com --assets
..\qaplet.com pack ../explorer/app --store readings.jsonl -o viewer.qjb
..\qaplet.com verify viewer.qjb --assets
..\qaplet.com compile viewer.qjb -o external.com
.\embedded.com --mode=cli --filter=Review
.\external.com --mode=cli --filter=Review
Set-Location ..
```

```bash
chmod u+x ./qaplet.com
mkdir trial
cd trial
bash ../qaplet.com --timeout-ms 180000 run --compat=node ../explorer/generate.mjs -- readings.jsonl 64
bash ../qaplet.com compile ../explorer/app --store readings.jsonl -o embedded.com
bash ../qaplet.com verify embedded.com --assets
bash ../qaplet.com pack ../explorer/app --store readings.jsonl -o viewer.qjb
bash ../qaplet.com verify viewer.qjb --assets
bash ../qaplet.com compile viewer.qjb -o external.com
bash ./embedded.com --mode=cli --filter=Review
bash ./external.com --mode=cli --filter=Review
cd ..
```

Both commands should return the same ten rows, starting with ID 4. `embedded.com` carries its own data. For `external.com` and `viewer.qjb`, keep the matching `assets.qap` in the working directory. Replacing or removing that file invalidates the pair. Keep data unchanged while open.

两次输出的十条记录应一致，首条 ID 为 4。单文件版内含数据。外置版应用与 QJB 都需要在工作目录中配套的 `assets.qap`。请勿替换、删除或就地修改使用中的资源。

When upgrading from v0.3.0-alpha.3, close the app, back up your files and rebuild from source in a new directory. Check `--assets` and the first page before switching. Roll back the application and its resources together.

从 v0.3.0-alpha.3 升级时，先关闭应用并备份，在新目录从源码重建。校验资源和第一页后再切换。程序及其配套资源应一同回退。
