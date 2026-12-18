# MultisimForge 重建路线（2026-12-17 实战总结）

从「把 15 个老 .ms14 实验（D1–D8 + A2–A8）全部重做」里整出来的第二条路：
**别在老文件上做 XML 手术，直接拿真零件 + MultisimForge 重新 build 一遍。**

> 老文件（multisim-mcp 老 builder 生成）实测问题：`VCCPWR` 符号不供 5V（探针读 `vcc`=0V）；
> L/H 输入是悬空网；电阻引脚的 connect point 没有 Class；模型文本被压平。
> 结论：重建比修补快。

## 0. 一句话流程

```
harvest 真零件 → 写 spec.json（netlist + layout）→ multisimforge build → sim 读 CSV 自测
→（改 sim_time）→ 装回 build\ 与 build_connect\
```

## 1. 环境

- Windows + Multisim 14.3 + Python 3.12（32 位，`win32com` 要）+ MultisimForge（tools/multisimforge 或上游）。
- 关键环境变量（每个 pwsh 里先设）：

```powershell
$env:PYTHONPATH           = "<MultisimForge 目录>"
$env:MULTISIMFORGE_LIBRARY_DIR = "<库目录>"
$env:MULTISIMFORGE_PYTHON32    = "<python.exe>"
$env:MULTISIMFORGE_WORK_DIR    = "<work 目录>"
```

- MultisimForge 的 COM worker：`python -X utf8 -m multisimforge.com --serve`（后台）。
  **任何一次 `MultisimClient`/`survey` 的 `RunSimulation` 会把 Multisim 杀掉 → worker 死**。
  恢复：`Get-Process python | Stop-Process -Force`、删 `tmp\com_daemon.json`、重起 worker、等 8 s。

## 2. harvest 真零件

```powershell
python -m multisimforge parts harvest "<samples>.ms14"
python -m multisimforge parts show 74LS00D
```

- 从用户 `_samples\`（Multisim 自带样例等）里收出来的：`74LS00D`（4 节 NAND，d_nand）、
  `74LS138D`、`74175N`、`74HC74D_4V`、`74163N`、`74LS85N`、`74LS47N`、`LM555CM`、
  `LM741CN`、`LM339AD`、`LM317K`、`2N3904`、`2N3906`、`1N4001`、`SEVEN_SEG_DECIMAL_COM_A_BLUE` …
- 只有 **真样例里 harvest 出来的壳** Multisim 才认（自己拼的壳不认）。

## 3. spec.json（netlist + layout）

```json
{
  "netlist": "V1 VCC 0 DC 5\nV2 clk 0 PULSE(0 5 0.01 1u 1u 0.5 1)\nU1.A 74LS00D 1A=a 1B=b 1Y=y\nR1 y 0 10k\n",
  "output": "out.ms14",
  "layout": {"V1":[72,108], "V2":[72,252], "U1":[400,180], "R1":[700,108],
             "GND":[[54,162],[54,306],[360,300],[700,170]]},
  "sim_time": "5s"
}
```

- `multisimforge build spec.json [--allow-fallback]`
- netlist 语法要点：
  - 源：`V1 VCC 0 DC 5`；`PULSE(0 5 0.01 1u 1u 0.5 1)`（delay、rise、fall、width、period）；
    `SIN(0 0.005 1k)`（offset、amplitude、freq）。
  - R/C：`R1 VCC b 100k`、`C1 in b 10u`。
  - 三极管：`Q1 2N3904 C=c B=b E=e`；运放：`U1 LM741CN IN+=0 IN-=n1 OUT=out VS+=VCC VS-=VEE OFFSET1=o1 OFFSET2=o2`；
    比较器：`U2.A LM339AD 1IN+=u 1IN-=0 VS+=VCC VS-=0 1OUT=out2`（开集输出记得 `R out2 VCC 10k` 上拉）。
  - 多节件（74LS00D 有 A–D 四节）：`U1.A 74LS00D 1A=a 1B=b 1Y=y`、`U1.B … 2A/2B/2Y …`；
    节引脚名用 `parts show <名>` 查。忘了 `.A` 可能被误认。
  - 隐藏引脚（74163N 的 VCC/GND）自动接到 `VCC`/`GND` 网 → netlist 里要有 `VCC` 网和地。
  - `layout`：每个 refdes 一个坐标；`GND` 是地符号的坐标数组（多放几个）。
- **单脚网没有导线** → 探针挂不上（`No wire on net 'xxx'`）→ 输出接个 10k 到 0 作负载。
- 拥挤时 build 会给 "short circuit"（不同网导线叠一起）→ 把零件摊开（坐标拉开），
  或 `--allow-fallback` 接受「降级走线」（会有 cross 但仿真往往仍 PASS）。先看 `problems`。

## 4. sim 读波形

```powershell
python -m multisimforge sim out.ms14 --nets clk,q0,q1 --tran 5 --csv outdir
```

- 读 `outdir/tran.csv`；列名是 `time` + 各 net 小写。
- 阈值判断：数字电平 >2.5V 算 1。
- 验证例：D2 半加/全加器按 (A,B,Cin) 分组对真值表；D3 按 (C,B,A) 查 Y0–Y7 是否恰一低；
  D5 看 4 位托诵 0→15→0；A2 算幅度比与相移（增益 114.6、172°）。

## 5. 交互仿真结束时间

- spec 的 `"sim_time"` 就是交互 Run 的 **End of simulation time**（默认无示波器时 20 屏）。
- 建完改：`python -m multisimforge set-sim-time out.ms14 120`（单位秒）。
- 之前设太小（A 系列 5ms、D 系列 3–20s）→ 用户点 Run 「过一会就停」就是这个。
- 这次最终值：D1–D8 = 120 s；A2–A7 = 0.1 s；A8 = 2 s。

## 6. 数据库原版模型文本（74163N 壳 → 74LS160 / 74LS161）

- DB：`C:\ProgramData\National Instruments\Circuit Design Suite\14.3\database\MSCOMP_S.PRD`
  → 表 `SYS_MODEL`（MODEL_ID → DATA 字段是模型原文，带 CRLF）。
- 压平的文本不行（`Unable to identify XSPICE code model`）：必须保留换行。
- 换：把 CiModel 的 `CiaCString/@String`（带 `&ASC` 前缀）改成 DB 文本，
  并把第一行 `.MODEL <原名>` 改成该 CiModel 的 `LocalName`（如 `74163__74STD__1`）。
- 成功：74163N 壳 + 74LS160 文本 → 74LS160（D8/D6）；+74LS161 文本 → 74LS161（D6）。

## 7. 踩坑清单（这次新增的）

| 现象 | 原因 / 解决 |
|---|---|
| 7474N / 74175N（74STD 原配文本）仿真 300 s 超时或 COM 崩 | 74STD 的 d_chip 旧文本不行 → 不用 |
| 7474N 换 DB 74LS74 文本：能跑但 Q/~Q 恒 0，不翻转 | 也不行；74HC74D_4V 同 |
| NAND 交叉耦合 RS 锁存器：sim 报 `Output not found` | 纯组合反馈环在 sim 里不返回输出；反馈经过 d_chip（时序件）才行 |
| LM741 开环比较器输出飙到 ±1598 V | 开环 741 模型不稳 → 用 LM339AD 比较器 + 上拉 |
| 文氏桥振荡器仿真全 0（不起振） | 加一脚 kick（PULSE 1V 经 10k 打到 RC 节点），增益取 3.2（22k/10k）|
| 数字触发器要用 | Multisim 原语 `JK_FF` / `T_FF`（TIL 家族，能正常翻转）：JK_FF 引脚 J K CLK SET RESET Q ~Q；T_FF 引脚 T CLK SET RESET Q ~Q；SET/RESET 低有效接 0 |
| 4 位异步计数器的进位 | 下一级用前一级的 **~Q** 作 CLK（上升沿触发）→ 加法计数；用 Q → 减法 |
| 多节件写 `U6 74LS00D` 忘记 `.A` | 写成 `U6.A 74LS00D …` 稳 |
| 每次 survey/RunSimulation 后 sim 报 `COM connection lost` | Multisim 被杀、worker 死 → 重启 worker（见 §1） |

## 8. 本次的重建对照（给以后参考）

| 实验 | 最终实现 |
|---|---|
| D1 门电路 | 74LS00D：4 NAND 搭 XOR；NAND2；4 输入 NAND 用 5 NAND |
| D2 组合逻辑 | 74LS00D：半加器 + 全加器（XOR=4 NAND） |
| D3 译码/选择 | 74LS138D 译码 + 74LS00D 的 2 选 1 |
| D4 触发器 | T_FF（÷2）+ JK_FF（J=K=1 翻转 / 置1 / 清0）+ JK_FF+反相器 D FF |
| D5 时序电路 | 4×T_FF 异步二进制加法计数器（~Q 作下一级 CLK） |
| D6 计数译码显示 | 74163N+DB 74LS160 文本→74LS47→7 段；74163N+DB 74LS161 文本 12 进制（NAND 复位）|
| D7 555 | LM555CM 多谐 R1=10k R2=100k C=10u → 1.47 s |
| D8 秒表 | 74LS160×2 + 74LS47 + 数码管 + 555 |
| A2 单级放大 | 2N3904 共射，增益 ~114.6 反相 |
| A3 射极跟随 | 2N3904 共集，增益 0.985 |
| A4 差动放大 | 2N3904 长尾对 ±12V，差模增益 116.7 |
| A5 负反馈 | LM741 反相比例 100k/10k → ×10 |
| A6 运放应用 | LM741 反相加法 + LM339AD 比较器 |
| A7 信号+功放 | 文氏桥 LM741(1.6k/0.1µ)+kick + 2N3904/3906 互补射随（1.03 kHz） |
| A8 稳压电源 | 17V AC → 1N4001 桥 → 1000µ → LM317K(240/2k) → 11.77 V |

## 9. 从重建 wire 版生成「纯 connect 风格」（2026-12-18 实测 15/15）

用户样例 `test.ms14` 的风格：每个可见引脚挂一个同名 `CVirtualConnector` + 零长 stub 线，引脚之间不画导线，
同名 connector 并网。把 15 个 `build\*.ms14` 全转成这种风格的实测要点（细节/证据见 `docs/PITFALLS.md` §10）：

1. 跑 `convert_to_conn.py`：删全部旧 wire、`CONV_SKIPNETS=""`（电源网也挂 connector）、
   `CONV_NOWIRENM=1`（stub wire 不要继承模板 wire 的 NetModifier，否则整板短成一个网 —— D2/D7 的老 bug）、
   `CONV_REQUIRE_EP=1`（源里没有端点对象的悬空脚跳过）。
2. **并网开关**：把 connector 端点 `CODPinComp` item 从 `CODComposite/Objects` 挪进 `CODComposite/ReferencedComponents`。
3. 一致性：按实际 item 重建 `CiCircuit/Nodes` 与 `CiCircuit/Components`。
4. 网名与隐藏电源脚同名时（`vcc` vs 74LSxx 的隐藏 VCC 脚）会被 Multisim 当全局电源网合并 → connector 改名 `vcc_net`。
5. 新会话验证：`RunSimulation` `SimulationState=1` + `report_netlist` 分组与 wire 版逐网一致（忽略单脚网）。
6. **外观**：test.ms14 的 connector 并不是贴在引脚上——42 根 stub 中 41 根是 18/27/45/54 单位的真实导线。
   要把 connector 移到引脚外 18 单位（方向=器件引脚 bbox 中心指向该引脚；Ground 用符号图形 bbox 中心），
   并把 stub wire 的 Points 改成两端点；再用 `fix_conn_geometry.py` 按 native 布局重排 connector 内部
   （pin symbol 单位旋转 + 菱形 (-9,0) + 文本 (-7,-23)）。脚本 `add_conn_lead.py`，均并入 `make_connect_final.py`。
   导图才是“引脚 → 短引线 → 菱形 → 标签”。（详见 PITFALLS §10.7）
