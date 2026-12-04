# 09 首次独立审查

固定 base `074506eb1f704569abf6c97192bb884e9c836156`、交接 `7f1cd9f476eea52a6b88d51b8672bf38b69ef19e`，实际普通供应 `d9577e23080cfdf0724bf3b9849d2f2e101bb107`。两轴 packet 分别生成、根验证后派发新鲜上下文；各轴只读取本轴与公共快照。以下在两份报告收齐后聚合，原件位于 `out/qaplet-m3/09-review-handoff-7f1cd9f/`。本票暂不签发根验收。

Standards：一项 P2 文档规范违反，零启发式建议。TextEncoder/Decoder 的 encode、encodeInto、decode 和 fatal、ignoreBOM、stream 在类型生成器中硬编码，但能力 matrix 只登记构造器；违反 ADR0012 对 method/option 单一能力源及查询/类型一致性的要求。需登记实际方法、选项及已选 labels，并由相同源生成或验证类型与查询。

Spec：五项已确认公开差异。四项 P2 分别为 slice/subarray 重复转换 start，UTF-16LE 高代理项加奇数字节尾部错误地产生两个替换符，空 concat 列表仍采用指定总长分配，以及 Uint8Array 自有 length 属性使 from 的逐项复制掩盖原版 typed-source 越界错误；一项 P3 为 TextDecoder.decode 拒绝函数形式的 options，而原版接受。五个原始公开 fixture 在固定 Node 均退出0、封存产品均退出1，普通用户 Windows regular-file stdio 原件位于 `spec-probes/regression-report.json`。早先 sandbox 启动空输出超时不作为产品失败证据。

根复核232个配方文件在工作树/Git/冻结供应字节一致，631份按轴上下文快照摘要正确。已有两平台九项公开 fixture、同字节包外 C、engine45 的通过保留 d957 原范围；loop 首次67/68失败仍保留且原因未知，精确用例重放和完整68项重跑通过不等于解释首次失败。受控 engine-storage observer、输入选择/晋级、旧回归与普通最终供应保持各自输入和执行身份，未据静态检查或两次重放签发正式 M3。

新鲜修复实施者将在已接收06的集成基线上整合本候选，修复上述两轴问题，保留共同资源/原生分配与实际退役责任，然后固定新的普通组合供应和复审材料；不得将旧成绩改写成新源码成绩。10继续等待09，07的全process实现独立推进。

## 首次修复与实际组合供应复审

复审 base `2f3a5bc2a27f11df97be9d56349205032a1e3e8c` 是已接收06集成与原09候选的机械并集，Buffer/allocator/engine输入与原候选逐字节一致；交接 head `7c4edeb39fb46dd15bcab85fa86a83c1d3f7bbe4`，实际普通供应 `7a9583ca657e3d290b9b492ce340e400dff6848e`。两轴新packet生成、验证后并行派发，各自只收到本轴前次报告。Standards初次尝试误读已排除的aggregate叙述，停止且不签发审查结果，由全新上下文替换；仅将替换后的有效报告与Spec报告聚合。原件位于 `out/qaplet-m3/reviews/09-review-fix-7a9583c/`。

Standards：零发现，前次ADR0012问题关闭，方法、选项、只读属性及label profile由matrix生成/验证并进入公共查询。Spec：前五项发现全部关闭，另确认一个P2：fill使用显式Number()，使BigInt、包装BigInt及转换返回BigInt的对象被接受；原版Node对fill(1n)和alloc(2,1n)均以普通TypeError拒绝，且无code。新公开文件在固定Node退出0、新供应退出1，原件 `spec-probes/fill-bigint-report.json`。这是已选fill/构造合同中原有的相邻转换问题，不是五项修复引入；尚不接收09。

实际组合供应配方275项、冻结快照764项和根复核2344项证据身份一致；两平台各15个冻结fixture、五个逐字节原审查fixture、同字节包外Buffer C、05/06/11组合及其独立受控所有权负测通过，engine45/loop68各实际完成千次生命周期。全部保持7a供应身份，不能外推为后续fill修复成绩。原d957首次loop失败仍原因未知；一次探索使用尚未提供的console和另一处own-length预期错误均保持fixture问题，没有计为产品缺陷。

由新的独立实施者修复真实ToNumber拒绝通道，补BigInt及返回BigInt对象的公开正负闭环、失败不写入/回收责任，固定新普通供应后再次复审；保留所有既有原件，不扩大不相关API或重写父合同。

## BigInt窄修复复审

固定机械并集base `2f50c31b1cd9439d28f15f5ebca52f23586b96bc`、交接 `4113039ac33bba9f37689a25eb9b4a0ede742c61`，普通供应 `da31d6adf3c242117cdb3b7e4f08d810b36adc61`。新的两轴packet重新生成、验证后并行派发，仅附各轴最新有效报告；全部有效报告返回后记录如下，原件 `out/qaplet-m3/reviews/09-bigint-da31d6a/`。

Standards零发现，ADR0012保持关闭；Spec关闭非空BigInt转换问题，但再确认一个默认空区间P2：`Buffer.alloc(0).fill(1n)`在原版Node抛无code的普通TypeError，产品因默认参数抹去omitted-offset区别而提前返回。显式`.fill(value,0)`、`.fill(value,0,0)`和`Buffer.alloc(0,value)`在原版会跳过转换，因此不能无条件把转换移到所有空区间返回之前。新同字节公开fixture固定Node退出0、供应APE退出1，见 `spec-probes/fill-bigint-empty-report.json`。

da31的两平台16项冻结文件、六个逐字节原审查文件、同字节包外C与展开后backing回收/可恢复验证通过；根复核276配方、766快照及2686项索引身份。仅五项配方与7a不同，原生/resource/engine/POD字节不变，旧7a广泛组合回归继续保持旧范围。两次C参数路由拒绝都发生在编译前，第三次正确调用成功，全部原件保留。后续由新的独立实施者按实际固定Node fill的参数分支收口默认/显式offset、empty-range及错误优先序，并补公开矩阵；09继续未接收，10不解锁。

## fill参数流程修复复审

机械并集base `ab8476d077e4c89f785e90d31630bf0a457df599`、交接 `12fa42bc745b701266a88341f4a6240f02632d4d`，最终普通供应 `9e7cb304b3d19b77394fa8f15757e19b1fa16399`。实际固定Node源和448项探索形成默认/显式offset、字符串编码重载、错误顺序及全部ArrayBufferView字节模式的修复。初始e53的C失败来自测试漏算仍存活空Buffer的保留容量；公开快照证明真实基线后，只修fixture，重新冻结9e7并供应，未把e53失败改成通过。

新两轴packet分别生成验证、并行派发、仅提供各自最新有效结论；以下在两份报告均返回后聚合，原件 `out/qaplet-m3/reviews/09-fill-defaults-9e7cb30/`。Standards零发现，能力源及真实展开屏障保持关闭；Spec关闭默认空BigInt问题，另复现一个P2：对象编码虽通过JS规范化验证，Node字节填充分支仍接收原始非字符串参数并以UTF-8回退，不能把规范化结果替换成hex来执行。对象length=3、toString返回hex时，原版fill('ab')产生97,98,97,98，产品产生171,171,171,171。新公开同字节fixture在Node退出0、供应APE退出1，见 `spec-probes/encoding-object-report.json`；单字符快捷路径也须保持其独立规范化语义。

9e7双平台19项冻结文件、八个原始审查/追踪文件、同字节包外C和冻结检查通过；根复核279配方、770快照和4931项索引身份。旧e53失败、da31及7a广泛成绩保持原范围；native/resource/engine/POD未改动。09继续待新的独立实施者分离编码验证与原始参数的字节填充语义，并执行多编码对象/装箱值/副作用矩阵；10仍未解锁。

## 编码原始参数修复最终复审

固定机械并集base `8891de43d1ed06d73d1e4be8ac8ae0a75e8c2c59`、交接 `4e0a1a0936978081e3a04d19bd9c0ab903e10088`，普通供应 `037c22c11e97a54a1ee4ca93e2b87ce0ced7ead5`。新两轴packet分别生成、验证后并行派发，仅提供各自最新有效结论；两份报告均返回后聚合，原件 `out/qaplet-m3/reviews/09-encoding-037c22c/`。

Standards零规范违反、零建议，ADR0012继续关闭；Spec零新发现，编码对象P2关闭。JS规范化仅决定验证和ASCII/latin1单字符快捷路径，原始非字符串编码仍按实际Node字节分支回退UTF-8，不再把对象验证结果替换成hex执行。偏序、原始异常、一次转换、empty/default、全部View字节模式、重叠及额度行为保持已修范围。

固定供应的两平台20个公开Buffer文件、九个逐字节原始文件、同字节包外C及冻结检查通过；最终七项能力合同在冻结源cwd运行，初始六项main-cwd检查保留main范围。根复核280项配方raw/Git/冻结字节、772项快照和2674项索引路径，索引中删除的临时包路径通过实际保留字节摘要映射，未改写原执行记录。当前可交新鲜merger合入09；旧7a广泛05/06/11/engine45/loop68及全部失败继续保持原身份，正式M3/多平台/64K/耐久/发布未签发，本文本身不宣称最终合并。
