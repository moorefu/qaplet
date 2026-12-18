# 外部 QJB v1 · M5-01 STORE 子集

[实施计划 §10](../plans/qaplet-v1-implementation-plan-v1.5.md) 中的主机工具首版。适用对象为受信任应用源码与随附文件。工具只用 Python 标准库，按成员核对容器和内容。包未签名，CRC32 和内部 SHA-256 均不能证明发布者身份。运行代码前另行核对可信来源。QJB 不提供操作系统隔离。

## Portable Application 开发试用

只运行可信任、使用期间保持不变的应用。普通 Runtime Preview 发行件不含以下开发入口。

在已准备锁定缓存的 Ubuntu x64 开发树构建，输出目录须为新目录。编译时只用同次构建的专用 `app-host.com`。工具信任调用者提供的宿主，校验 APE 布局和 QJB，不验证宿主的身份或功能。

```sh
cache=$(python3 -B -c 'import sys; sys.path.insert(0, "scripts"); from workflow_support import workspace; from foundation import ROOT; print(workspace(ROOT)["cache_root"])')
python3 scripts/qjb_preview.py build -o out/preview
python3 scripts/qjb.py pack examples/commander-transform.mjs --npm commander --npm-cache "$cache/npm-m3-02" -o out/preview/commander.qjb
python3 scripts/qjb.py verify out/preview/commander.qjb --portable
python3 scripts/qjb_preview.py compile out/preview/commander.qjb --host out/preview/app-host.com -o out/preview/my-app.com
python3 scripts/qjb.py verify --embedded out/preview/my-app.com --portable
python3 scripts/qjb_preview_test.py out/preview
```

外置运行只需 `qaplet.com` 和 `commander.qjb`。单文件运行只需 `my-app.com`。以下示例在 Bash 中运行。Windows x64 在 PowerShell 中用 `Set-Content -Encoding ascii input.txt 'Hello Qaplet!'` 创建输入，再执行相同的两条应用命令。

```sh
chmod +x qaplet.com my-app.com
printf 'Hello Qaplet!\n' > input.txt
./qaplet.com run commander.qjb -- --source input.txt --output upper.txt
./my-app.com --source input.txt --output upper.txt
```

成功时打印 `converted`，输出文件内容为 `HELLO QAPLET!`。缺少必填参数退出 1，输入文件不存在退出 2。WSL 可能将 MZ 文件交给 Windows，此时用 `bash ./my-app.com` 或 `bash ./qaplet.com` 加上相同参数。Linux 使用 Shell 启动 APE，可在私有可写的临时目录落地加载器缓存。未承诺原生 execve 或无辅助文件。

开发入口只接受至多 16 MiB 的上述 ASCII STORE 子集和 `.mjs`、`.cjs` 入口。启动时分块校验全包，保留只读索引及逐成员摘要，加载时按需读取并复核。每次调用仅挂载一份包。模块经原有 Node 兼容解析器加载，包外缺失依赖不从宿主补齐。ESM 身份分别为 `qjb://0000000000000001/app/…` 和 `qaplet://app/…`。支持以模块方式加载 JSON。普通 `node:fs` 文件名仍访问宿主。已发布的 Alpha.1 不支持挂载 URL 读取。Alpha.2 开发版的只读子集见下文。应用不受沙箱隔离。

文件模式已知差异 P2 见 [缓存重载样例](../../tests/fixtures/portable-preview/metadata.cjs)。使用 `qaplet.com run --compat=node tests/fixtures/portable-preview/metadata.cjs` 和 Node 24.21.0 分别运行。删除 `require.cache` 后，含默认导出的 ESM 在 Qaplet 中复用包装对象，Node 重建包装对象。两者默认导出对象身份不变，模块只求值一次。

## Alpha.2 开发版

在 Windows x64、Debian x64 和 Ubuntu x64 上均可离线生成应用。使用单文件版 `qaplet-one.com`（可改名为 `qaplet.com`），或把分离版 CLI 与同次构建的 `app-host.com` 放在一起。两者按相同摘要核对模板。单文件版从 ZipOS 读取压缩宿主，无需解压到用户目录。从源码构建开发工具仍在 Ubuntu 使用锁定的工具链与 `.cache/npm-m3-02` 中的七份已核定 npm 输入。以下命令使用开发版 CLI。查看与校验针对可运行的外部包子集，不执行应用。校验同时检查可移植限制，未签名。查看内嵌包和更细的拒绝分类仍用 Python。

```sh
./qaplet.com inspect commander.qjb --json
./qaplet.com verify commander.qjb
./qaplet.com pack examples/install-bootstrap -o install.qjb
./qaplet.com run install.qjb -- demo-one
./qaplet.com compile install.qjb -o install.com
./install.com demo-two
./qaplet.com compile examples/install-bootstrap -o second.com
```

使用专用的应用目录。工具收集目录下的普通文件，包括隐藏文件与已准备的 `node_modules`，不会读取父目录来补依赖。不要在目录中存放密钥、配置凭据或无关资料。拒绝链接、控制目录 `.git`、`.qaplet` 及原生插件。输出必须是源树和依赖缓存以外的新路径，使用支持硬链接的本地文件系统。默认选择根 `main.mjs`，其次 `main.cjs` 或唯一的根入口。也可用 `--entry cli.mjs` 指定源相对路径。自定义清单留给 Python。

### 离线 npm

开发包中的 `example/` 和 `wizard/` 是干净源码，`inputs/` 为固定输入。下面的构建不安装 Node、npm、Python 或编译器。

```sh
./qaplet.com pack example --npm commander --npm-cache inputs -o freshly-packed.qjb
./qaplet.com compile example --npm commander --tgz inputs/commander-15.0.0.tgz -o convert.com
./qaplet.com compile wizard --entry cli.mjs --npm '@clack/prompts' --npm-cache inputs -o configure.com
```

1. 发现依赖时检查根 `package.json` 的直接 dependencies 是否有对应的离线包清单。该文件遵守应用成员体积上限，独立 JSON 解析器限制为 64 MiB 堆和 256 KiB 栈，结构过于复杂的清单可能被拒绝。不会静态推断所有动态导入，也不对手工准备的依赖树承诺版本范围解析。
2. 显式 `--npm` 使用现有锁中的固定版本和传递闭包，与本地 `node_modules` 互斥。每次接受一个锁定根。未支持通用 npm registry 解析。
3. 获取独立于构建。维护者可显式使用已有 `scripts/npm_inputs.py fetch`，本机开发 CLI 不联网，不执行生命周期脚本。
4. 工具生产时复用原始输入验证器核对归档、Registry 记录、SRI 和许可。原生端只接受与锁定长度和 SHA-256 一致的本地 tgz，逐文件复核路径、范围和摘要。若根包有传递依赖，使用 `--tgz` 时还须提供 `--npm-cache`。
5. 按生产时核定的 tar 成员边界在有界内存中展开，依赖不写入工作目录。任意第三方 tgz 与 tar 扩展不在此子集内。
6. 统一按包内路径排序，生成规范清单及 CRC32、SHA-256，回读通过才提交目标。Python 差异检查入口为 `python3 scripts/qjb_native_test.py out/preview --npm-cache "$cache/npm-m3-02"`。

在私有、可写、无并发修改的工作目录中运行示例。安装应用递归复制包内 `assets/` 至全新的单层目录名。仅接受字母或数字开头、最长 63 字符的 ASCII 名称，后续还允许点、短横线及下划线，拒绝设备名及尾点。目标已存在即退出 1。参数数量错误退出 2。中途写入失败会尝试清理本次创建的目录，不保证崩溃原子性。仅用于可信内容，不解压不可信外部压缩包，不运行安装脚本。

```js
import { readFile, readdir } from 'node:fs/promises';
import { URL } from 'node:url';
const assets = new URL('./assets/', import.meta.url);
console.log(await readdir(assets));
console.log(await readFile(new URL('welcome.txt', assets), 'utf8'));
```

使用模块相对 URL 或其规范 href，保留大小写及百分号编码。普通字符串相对路径仍指向宿主工作目录。包内支持 `readFile`、`stat`、`lstat`、单层 `readdir`（包括 Dirent）的同步、回调与 Promise 形式，另有 `existsSync`。目录由文件前缀推导，时间等宿主元数据无实际含义。异步读取在运行时线程排队，仍受整文件、目录和内存限额约束。只读 `openSync`、`open`、FileHandle 与 `createReadStream` 使用已有描述符预算和关闭流程。可以指定读取位置及流范围。拒绝写入和递归 readdir。

16 MiB 限制作用于 QJB 文件，独立于虚拟地址空间和进程物理驻留量。启动仍完整读取成员以验证 CRC32 和 SHA-256。大于 8 KiB 的应用文件在这次遍历中额外生成每 8 KiB 一条 32 字节摘要。分段读取按触及的块复核，无需在打开描述符时复制整个文件。小于或等于一块的文件复用整文件摘要。反复小读同一块仍会重复校验。该机制不提供 ZIP64、文件映射或延迟首次完整性验证。应用读写宿主的能力保持不变。

## 单文件中的 QJB

仅有本项目生成的双架构 APE 时，使用 `--embedded` 查看内嵌的 `qaplet/app.qjb`。检查需要 Python 3，不运行宿主或 JavaScript，也不需要原应用目录、外部 QJB、Node 或 npm。

```sh
python3 scripts/qjb.py inspect --embedded my-app.com --json
python3 scripts/qjb.py verify --embedded my-app.com --portable
```

输入须为保持不变的普通文件。只接受无注释 ZIP32 外层，目录至多 8192 项、总计至多 8192 × 558 字节。宿主和内包分别受现有 QJB 归档上限约束。检查两种 CPU 切片的布局、外层本地头和目录、末尾唯一的 STORE 包和 CRC，再按普通 QJB 合同核对清单、索引及成员内容。JSON 中 `embedded.packageOffset` 相对整个文件，`embedded.packageSize` 为内包字节数，成员的 `dataOffset` 仍相对内包。可用 `embedded.packageSha256` 比对打包时记录的 QJB 摘要。

校验结果只覆盖内包及其定位结构，不证明宿主的其他内容、来源或可运行性。没有 `--embedded` 时仍严格读取普通 QJB 文件。

## 复验小应用

在仓库根目录执行。输出目录需预先存在，成功打包会原子替换指定输出文件。

```sh
mkdir -p out
python3 scripts/qjb.py pack tests/contracts/fixtures/qjb -o out/hello.qjb
python3 scripts/qjb.py inspect out/hello.qjb --json
python3 scripts/qjb.py verify out/hello.qjb
python3 -m unittest discover -s tests/contracts -p 'test_qjb*.py' -v
```

[小应用](../../tests/contracts/fixtures/qjb/main.mjs) 的包共 7 项、2,473 字节，SHA-256 为 `1bf2681c0ab2ca096a2d87880a5e6bfb805951a7fe4c2725b698a264f0f75d31`。入口 `app/main.mjs` 从原文件字节 1804 开始，长 100 字节。此向量依赖夹具原始 LF 字节。

`pack DIR [--entry REL] -o FILE` 递归包含稳定、专用预备目录中的所有普通文件，包括隐藏文件、许可证和已备好的 node_modules。默认入口为 `main.mjs`。`--entry` 使用相对 DIR 的正斜杠路径，禁止带包内前缀 `app/`。若源文件本身位于 `DIR/app/main.mjs`，可通过显式清单将入口指定为 `app/app/main.mjs`。

- 禁止输出到 DIR 内。除解析路径外，还比对输出父目录及其祖先和源树中每个目录的设备号与文件号，拒绝 bind mount 等别名。整个打包期间保持源树、挂载及输出目录稳定。
- `-o` 和 `--output` 在路径规范化前检查原始参数。末尾为宿主路径分隔符或最后一段为 `.`、`..` 时，返回 `ERR_QJB_PATH`，不创建或替换目标。Windows 同时识别 `\` 和 `/`。Windows 上的 `old.qjb\.` 会被拒绝，`./old.qjb` 仍可用。
- Windows 输出可使用普通相对路径或含绝对盘符的路径。拒绝驱动器相对路径（如 `D:report.qjb`）、路径段中嵌入的盘符和备用数据流（ADS）语法。解析父目录后复核最终目标的父目录和文件名，扫描与原子替换使用同一目标。
- 源树拒绝链接、重解析点、多硬链文件和特殊文件。主机扫描预算独立限制 8192 个子目录，计入空目录和 `.qaplet`，不计输入根。目录不生成 ZIP 成员，不占用下述归档成员额度。
- 打包先计算摘要，再分块复制并复核。主线程从创建临时文件前开始记录采用默认处理方式的首个 SIGINT 或 SIGTERM 请求，在每项写入前和关闭临时文件后检查。取消时清理临时文件、保留旧输出，SIGINT 退出 130，SIGTERM 退出 143。
- 关闭临时文件后的最后一次检查通过即进入不可撤回阶段。此后在替换期间收到的信号不再改变替换结果。成功发布退出 0，替换失败按文件错误处理并清理临时包。工具恢复原信号处理器，保留调用者自定义或忽略的处理方式。Windows 仅涵盖 Python 可接收的信号。SIGKILL、TerminateProcess 等强制终止无法保证清理。

### 从单文件入口收集已锁定的 npm 原包

在 Ubuntu 仓库根目录执行。使用现有 M3 原始输入缓存，缺少输入时会报错。链接工作树请把缓存路径换为主仓库的绝对路径。

```sh
mkdir -p out
python3 scripts/qjb.py pack examples/commander-transform.mjs --npm commander --npm-cache .cache/npm-m3-02 -o out/commander.qjb
python3 scripts/qjb.py inspect out/commander.qjb --json
python3 scripts/qjb.py verify out/commander.qjb
```

`--npm` 可重复指定 [M3 锁](../../toolchains/npm-m3.lock.json) 中的根包。工具复用原包元数据、归档、许可证和文件清单核验，按锁选择全部传递依赖。每包只处理一次。打包只读取入口文件和指定的原包，不会自动加入入口旁的文件。需要本地模块和资源时使用上述目录模式。打包端使用临时目录，目标端无需 npm。此步骤不联网、不执行安装脚本、不推断源码依赖，也不证明应用能够运行。

示例输入为 Commander 15.0.0 的 12 个原文件和未修改的应用入口。预期 16 个成员、214113 字节，SHA-256 为 `9d4e346f2d29530016bb921aadb95ea6471a20fd0c540d836932a1e08ecc015b`。

### 从专用源目录和锁定原包一起打包

在专用目录中准备入口、应用自己的模块和资源。以下命令把 `my-app/cli.mjs`、目录内其他文件以及 Commander 原包一起打进 QJB。

```sh
python3 scripts/qjb.py pack my-app --entry cli.mjs --npm commander --npm-cache .cache/npm-m3-02 -o out/my-app.qjb
python3 scripts/qjb.py verify out/my-app.qjb --portable
```

入口仍可用 `.qaplet/app.json` 指定，必须来自源目录。只显式收集所选 M3 锁定根及依赖，不读取 package.json 来下载包。指定 `--npm` 时，源目录和输入缓存必须分离，所有层级均不能预放 node_modules。源文件和依赖一起计入同一套路径、目录、成员和大小预算。为拒绝缓存目录与普通文件的挂载别名，目录组合模式另核对缓存中的设备号与文件号，最多 8192 个目录（包含根）和 16384 个目录项。不接受缓存内的符号链接或重解析点。未指定 `--npm` 的预备目录模式仍可包含手工准备的依赖。

### 编译前检查

`python3 scripts/qjb.py verify out/commander.qjb --portable` 先做常规完整性校验，再报告第一个已知的静态交付阻碍。当前私有原生读取器仅支持 ASCII 成员、默认 name 和 version 及空 requirements。预检还保守拒绝文件名以 `.node` 结尾的成员（忽略大小写），即使它只是数据。零退出码仅表示通过这些静态检查。工具不分析动态 require、不加载模块、不授予能力。不要为了通过检查而删除应用的真实需求。

两个读取命令均先完成全部校验，成功退出 0。`inspect` 列出入口、大小和数据偏移，`--json` 输出 `manifest`、`buildInfo`、`resources`、`members`、`integrity="verified"` 与 `signature="unsigned"`。每个 member 含 `path`、`dataOffset`、`size`、`crc32`，数值为非负整数。格式、路径、限额、清单、完整性和文件 I/O 错误退出 1，stderr 使用相应的 `ERR_QJB_FORMAT`、`ERR_QJB_PATH`、`ERR_QJB_LIMIT`、`ERR_QJB_MANIFEST`、`ERR_QJB_INTEGRITY`、`ERR_QJB_IO`。路径解析遇到链接环时，三个命令均退出 1 并写出 `ERR_QJB_PATH`。参数解析错误退出 2。

## 成员与清单

依次为 `.qaplet/app.json`、`.qaplet/build-info.json`、`.qaplet/resources.json` 和 `app/**`。无目录记录。三个元数据成员为规范 JSON，UTF-8 无 BOM，所有对象按键升序，冒号和逗号两侧无空白，非 ASCII 字符直接编码，末尾一个 LF。应用文件保留输入字节，不规范化 package.json 或换行。

可在源目录提供 `.qaplet/app.json` 代替 `--entry`。源配置允许 JSON 空白，拒绝重复键和未知字段。源配置与包内 app.json 分别限 64 KiB。归档总量只计实际存储的应用文件与三份规范化元数据，不重复计入原始配置。输入根的 `.qaplet` 仅接受该配置。以下是自动生成的字段，示例缩进仅便于阅读。

```json
{
  "schema": "qaplet.app.v1",
  "name": "app",
  "version": "0.0.0",
  "entry": "app/main.mjs",
  "moduleType": "module",
  "engine": "quickjs",
  "nodeCompatibility": "node24-subset",
  "requirements": {"capabilities": [], "platforms": []},
  "assets": {"root": "app/assets"},
  "integrity": {"manifestVersion": 1, "digestAlgorithm": "sha256"}
}
```

- name、version 为 1–256 个可打印字符，首尾无空白。entry 精确指向已收录的应用文件。`.mjs` 对应 module，`.cjs` 对应 commonjs，`.js` 默认 module，显式清单可指定 commonjs。这里仅校验入口声明。
- requirements 的两个数组各自禁止重复，元素匹配 `[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}`。空数组表示没有声明。声明不授予权限。其余字段固定，manifestVersion 必须为整数。资产根可缺省目录内容，禁止普通文件占用该路径或使用大小写别名。
- build-info.json 固定为 `{"compiler":null,"nodeOracle":null,"schema":"qaplet.build-info.v1","timestamp":"1980-01-01T00:00:00Z","tool":"qjb.py"}` 加 LF。无宿主路径、当前时间或编译身份假设。
- resources.json 对象含 `schema="qaplet.resources.v1"` 与 `members`。按归档顺序逐项列出除自身外的全体成员，每项含 path、size（字节）、sha256（64 字符小写十六进制）、compression（STORE）、purpose。两项元数据用途为 metadata。应用文件按后缀 .mjs/.cjs/.js、.json 依次标为 module、json。其余文件名首个点前的部分忽略大小写匹配 LICENSE、LICENCE、COPYING、NOTICE 时标为 license，余者为 asset。用途只供列示。
- 三份元数据以外的文件均保留在 app/ 下。不接受 modules.idx、字节码缓存声明、扩展元数据或旧格式。后续 Resolver、VFS、签名及 APE 按独立合同接入。

## ZIP32 字节合同与读取顺序

全部整数小端。只认单盘、无前导或尾随数据的连续 STORE。各成员按完整 UTF-8 路径字节递增，中央目录同序。总数上限 8192，单成员 16 MiB，全部成员内容合计 256 MiB，其中 app.json 最多 64 KiB。路径最多 512 字节、32 段。

1. 只读文件末尾 22 字节 EOCD（0x06054b50），两个盘号与注释长度均为零，两个计数相等。目录起点加长度必须恰好等于 EOCD 起点。边界和加法用可容纳文件长度的无符号宽整数验证。
2. 每个中央目录记录为 46 字节头（0x02014b50）及原名。made by 为 0x0314，提取版本 20，flags 恰为 0x0800，method 0，DOS time 0、date 33。两个长度相同。磁盘号、内部属性、extra 和注释长度均为零，外部属性为 `0x81a40000`（Unix 普通文件 0100644）。拒绝 ZIP64、多盘、加密、描述符、未知标志和特殊类型。
3. 按严格 UTF-8 解码，要求 NFC、可打印且相对路径使用正斜杠。拒绝空段、点段、末尾空格或句点、反斜杠、冒号、星号、双引号、尖括号、竖线、问号、井号、百分号及 Windows 设备名。逐段检查 Unicode casefold 冲突，覆盖隐含目录、重复项及文件与目录占用同一路径。
4. 第一个局部头偏移为 0。每个局部头为 30 字节（0x04034b50）及原名，与中央记录的版本、标志、方法、日期时间、CRC32、长度、名称字节逐项一致，extra 长度零。真实 `dataOffset = localOffset + 30 + nameBytes`，下一局部头偏移必须等于 `dataOffset + size`。最后一项结束于目录起点。任何间隙、越界、重叠或剩余记录均失败。
5. 在同一打开文件上定位各个范围。主机工具按至多 64 KiB 分块计算 CRC32 与 SHA-256，只解析有界 app.json。依据实际成员重新生成资源索引，并核对两份固定或派生元数据的规范字节长度和 SHA-256。文件内容不展开到目录或整包内存快照。

## 原生读取的当前边界

私有 `qjb_index_open` 在调用者提供的稳定普通文件上检查目录、本地头、范围和成员路径，持有独立描述符。不得将主机 inspect 输出的 JSON 当作可信偏移输入。调用者须保证文件从建索引至最后一次读取保持不变。原生层限 ASCII 路径，未接受主机工具支持的全部 Unicode 名称。索引成功只证明结构可读。只读挂载在独立的 `qjb://` 名称空间内按需读文件，拒绝越界和写入。

私有 `qjb_mount_read_range` 接受成员内的字节偏移和精确长度，目标为调用者独占的非空指针。允许在末尾读取零字节，越界返回 ERANGE。挂载限额按整件大小计算。每次都用 4 KiB 工作缓冲扫描整个成员并校验 CRC32，包括请求区间之外的内容。分段读取只减少调用者所需的缓冲空间，反复读取同一成员仍会反复扫描。仅成功后可消费结果，I/O 或 CRC 错误返回 EIO 并清零请求区间。

`qjb_verify` 对同一索引下所有成员分块执行 CRC32 和共享 SHA-256，重新生成有序资源清单的摘要并核对长度。当前接受上面的默认 name、version、空 requirements 以及合法入口和对应模块类型。完成全部核验才返回借用的入口，索引关闭时失效。内容一致性不授予执行权限。
