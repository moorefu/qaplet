# #43 ordinary checkpoint CLI evidence

The native Oracle lane now includes all 13 ordinary checkpoint CLI cases. The six additions use the original #16 JavaScript fixtures. Windows x64 and Ubuntu 22.04 WSL x64 each passed the full 13-case lane and an independent raw-case readback.

| Added case | Exit on both sides | Required observation |
| --- | --- | --- |
| `16-callback-error-mjs` | 1 | Ordinary tick failure |
| `16-cjs-rejected-export` | 1 | Exported rejection |
| `16-microtask-error-mjs` | 1 | Ordinary microtask failure |
| `16-uncaught-microtask-mjs` | 1 | Uncaught checkpoint callback before any forbidden file write |
| `16-uncaught-tick-mjs` | 1 | Uncaught checkpoint callback before any forbidden file write |
| `16-validation-mjs` | 0 | Original callback validation and receiver assertions with empty stdout and stderr |

The error cases require the named Node `TypeError` diagnostic and fixture stack frame in order, and the Qaplet code 7 diagnostic for the same first error. All 13 cases use regular-file stdio. The reader checks the raw captures and supervisor cleanup, including the timeout record. Each uncaught case has separate Oracle and product working directories. Within each directory the reader checks the declared forbidden file record and verifies the path is absent. The lane supplies the four fixed Node environment sentinels before the shared supervisor removes them on both sides.

Both runs consumed the sealed Round 20 supplier for source `c2c8543fece898ccc2a66110ab65df0c2c655b39` and recipe `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4`. The exact `qaplet.com` SHA-256 was `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825`. The Oracle was the signed Node v24.21.0 archive for each host. The local inputs, selected executable, runner argv, and stream identities are available in the retained readbacks and suite reports.

| Host | Local original and independent readback | Suite receipt SHA-256 |
| --- | --- | --- |
| Windows x64, direct PE | [Windows originals](D:/Workspace/dairn/qaplet/out/m3-r24-oracle-win/) | `7c1b26853a30aaad00567bd318df419fe0aa6d5e620cd43777b59f852a75c7a7` |
| Ubuntu WSL x64, locked ELF loader | [Ubuntu originals](D:/Workspace/dairn/qaplet/out/m3-r24-oracle-wsl/) | `016cf670bc9cc442f2289c2a180a6041d4a936e36a70a1eade4fa4930d209a0c` |

The five archived Round 20 Oracle inventories and per-case results replay identically. Each archived checkpoint suite retains seven passing cases and leaves the six additions pending. [Archived Oracle readback](D:/Workspace/dairn/qaplet/out/m3-r24-historical-oracle/)

The local two-host results use the candidate reader and the retained Ubuntu product. New same-source CI receipts require the extended suite and reader in the sealed recipe. New executions on Darwin x64, Darwin ARM64, and Linux ARM64 remain pending. #43 stays in progress.
