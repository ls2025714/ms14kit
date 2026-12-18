# Multisim 14 .ms14 文件 — 踩坑记录

从把「图 3-7 动态扫描显示电路」改到仿真显示 5656 的过程里试出来的。全是从真实失败里拿到的教训。

## 0. 文件格式

- `.ms14` 是一个压缩容器（PKWare DCL implode），解出来是 XML（根 `MSMElectronicsWorkbench`）。
- 用 **electronics-workbench-decoder** 的 `ewd` / `ewe` CLI：
  - `node ewd.js a.ms14` → `a.ms14.xml`
  - `node ewe.js a.ms14.xml --format multisim` → `a.ms14`
- 别手撸二进制。解码出来的 xml 可以直接用 lxml 改。

## 1. 两个 lxml 坑（最容易翻车，先看这个）

### 1.1 属性值里的换行被压成空格 → 仿真不跑

XML 规范：解析属性值时，换行 → 空格。原文件里有一个 **`SimState="…"` 属性，12 万字节，全是 `\n` 分隔**（仿真设置）。
lxml parse → write 之后，换行变空格；Multisim 认不出 sim 设置 →
**netlist report 一切正常，但 RunSimulation 立刻停（SimulationState=0）**。

修法：`fix_newlines_any.py <original.xml> <edited.xml>`
- 从 original 找所有含换行的属性值（我们这次有 185 条：SimState 1 条 + String 85 + Value 73 + Output 26）
- 把它们在 edited 里的“空格版”替换回原始带换行的版本
- 修完 32 条匹配上就足够让仿真恢复（其余是重复文本 / 没被改到的）

### 1.2 SUBCKT 文本的空白被折叠 → 模型坏

SPICE 模型文本（`CiaSpiceTmpltExprt` 的 `Value`/`String` 属性）里 `\n` 也会被压平。
修法：`fix_subckt_any.py <file.xml>`（它有一张从原始文件建好的 norm 表：`re.sub(r"\s+"," ",x).strip()` → 原文本）。
我们那次 hit 46 miss 0。

## 2. 电气连接（netlist）的表示

- 每个引脚：`CIITPinSymbolComp`（`PortID` = 该引脚的 CiPort CiID）→ `Objects` 里有 `CIITPinConnectorComp`。
- 连接点：`CODPinComp` 端点对象（带 `CenterX/CenterY` 坐标）→ 它的 `ConnectList` 指回 connector 的 item ID。
- 导线：`CIITLinkComp` item — `Connect1` / `Connect2` 是两个端点的 ID；`Points` 是折线坐标（必须和端点 CenterX/CenterY 对齐，否则画面上看不到线）。
- 导线可以多个共用同一个端点（hub）——我们曾把 4 根线都接到同一个 endpoint id，report 认。

### ⚠ 千万不要改 CiNode 的 Ports 列表

试过把某个端口的 CiID 从 0 网节点 Ports 里删掉/加到 VCC 节点 Ports —
→ **`report_netlist` 直接崩**（exit -1073740940 / heap corruption）。
**要改连接，只能动 wire**：删掉旧 `CIITLinkComp`，给引脚 connector 建一个新端点 `CODPinComp`，再建新 wire。

建新端点的要点：
- 端点对象（clone 模板）的 `ConnectList` 里放：`<Item ID="connector 的 item ID" Class="CIITPinConnectorComp"/>`
- connector 的 `ConnectList` 里加：`<Item ID="新端点 ID" Class="CODPinComp"/>`
- 端点 `CenterX/CenterY` 要设到引脚处（`symbol 变换 + connector 的 ptCenterX/ptCenterY`，用 M00..M21 算）

## 3. connector 标号风格（CVirtualConnector）

> ⚠ 2026-12-18 更新：这一节能让同名 connector 真正并网的关键不在下面的 1–6 步，
> 而在**端点对象必须放进 `CODComposite/ReferencedComponents`**，以及 wire 克隆时不能带
> 原导线的 NetModifier。完整机制见 §10，下面保留最早（fig3-7 手改时代）的记录。

Multisim 里 **同名 CVirtualConnector 会自动互连**（report 里合并成一个 net）。
要把某根线改成「标签式」：

1. 深拷贝一套 connector：`CiComponent`（LocalName=名字）+ `CVirtualConnector` item + `CiPort` item
2. 重新分配拷贝里所有 `ID` 属性和 `PortID` 的数值（用映射表）
3. 改引用：`CVirtualConnector@CiComponent` → 新 CiComponent CiID；`CiPort@Component` → 新 CiID
4. 改显示文字：属性值 == 原名字（如 `&ASCa`）的地方改成新名字（如 `&ASCVCC`）
5. 把新 CiComponent 加入 `<CiCircuit><Components>` 列表
6. 给这个 connector 的 pin 建端点，拉根短线到目标引脚端点即可

名字别用 `VCC`/`0` 这类电源网名（试过：CVirtualConnector 叫 VCC 不会和 VCC 电源网合并 → 反而变成孤网）。
要接电源网就直接拉一根 wire 到最近的 VCC/0 网端点（找最近的端点按 CenterX/CenterY 距离挑）。

## 4. 克隆元件（电阻等）

深拷贝 `CiComponent` item + symbol item + 2 个 `CiPort` item，然后：
- 所有 `ID`、`PortID` 重新编号
- `CiComponent.LocalName`、`SymCompID` 改新的；**`InstanceID` 要换新的**（沿用原值会重）
- **`CiComponent/Ports` 里的 CiID 也要换成新 CiPort 的**（很容易忘！忘掉后 netlist report 认不出）
- `<CiCircuit><Components>` 里加 `<Item CiID="新 CiID"/>`
- 电阻的阻值在 `CiaParamList/parameters` 的第 2 个（index 1）`&ASC200` → `&ASC220`

## 5. 开关的 “Value”

交互式 SPDT 开关的初始位置字段是组件 `CiaCString` 列表的**第 5 个（index 4）**：'0' 或 '1'。
- '0'（默认）→ pin2 接 pin1（VCC）→ 逻辑 1
- '1' → pin2 接 pin3（0）→ 逻辑 0

（之前有一次"一改就仿真挂"其实是 1.1 的换行坑，不是这个字段。）

## 6. Multisim COM 自动化（multisim_mcp）

```python
from multisim_mcp.multisim_client import MultisimClient
c = MultisimClient(); c.connect(); c.open_circuit(path)
c.report_netlist(out_txt)        # 网表报告 → 文本
c.get_circuit_image(out_png)     # 导出电路图（看布局）
c.circuit.RunSimulation(0.5, False); c.circuit.SimulationState   # 1=在跑
```

- `SimulationState` 1 只在 RunSimulation 的这段时间出现；我们每 0.3s 采 8 次。
- 崩溃会留僵尸 Multisim 进程 → `Get-Process multisim | Stop-Process -Force`，
  然后 `Start-Process "…\Multisim.exe"` 等 ~25s 再 connect。
- 多实例时 connect 可能连到别的实例 → 状态全是 0，先清再开。
- `enum_outputs()` 返回空；`set_output_request("V(net)")` 会 COM error（-2147467259）。
  想看波形读不到，可以只看 导出的图片 / SimulationState。

## 7. netlist report 的名字对不上

report 的 “Component” 列是**显示名**，可能不是 CiComponent 的 LocalName：
例：LocalName 是 U6 的数码管 report 写 U4；开关 S3 显示 S1。
**认人请按端口 / 连通关系，不要按名字。**
（同理，report 的 net 名也不一定是 CiNode 的 LocalName。）

## 8. 图 3-7 的 5656 是怎么出来的（示例）

- 4511: DA=1Y, DB=2Y, DC→VCC, DD→0 → 5=0101, 6=0110
- 153 / 138 的 A←V2(0.4Hz), B←V1(0.2Hz)（同一对）
- 138: Y0~Y3 → O1~O4 → U3/U4/U6/U7 的 COM
- 153 数据：1C0~1C3 ← S01~S04；2C0~2C3 ← S05~S08（本地开关 S2..S9）
- 让 1C1、1C3、2C0、2C2 为 0 → 对应开关 S3、S5、S6、S8 的 CiaCString[4] 设 '1'
- 于是 (A,B)=00→5, 01→6, 10→5, 11→6 → 动态扫描显示 **5656**

成品见 `examples/fig37_5656/DynamicScan_5656_fig37.ms14`（760,195 字节）。

## 9. 2026-12-17 补：MultisimForge 重建路线

老 builder 的文件问题多（VCCPWR 不供 5V → 探针读 vcc=0V；L/H 悬空；模型文本压平）→
**直接 `multisimforge build` 重建**，详见 `docs/REBUILD_WORKFLOW.md`。要点：

- 真零件：`multisimforge parts harvest sample.ms14`（收到 74LS00D、74LS138D、74163N、LM741CN、LM339AD、2N3904/3906、1N4001、LM317K…）。
- 74163N 壳 + 数据库 74LS160 / 74LS161 模型文本（CRLF 换行，`.MODEL` 行改成实例 LocalName）→ 可用。
- 74LS74 / 74HC74 的 d_chip 在仿真里 Q 不翻（74STD 7474N/74175N 原文本直接超时/崩）→ 用原语 **JK_FF / T_FF**。
- 纯组合反馈（NAND 交叉耦合锁存器）→ sim 报 `Output not found`；反馈经过 d_chip 才行。
- 单脚网没有导线（探针放不上）→ 输出接 10k 到 0。
- 交互 Run 到点自动停 = spec 的 `sim_time`；`multisimforge set-sim-time file <秒>` 改。
- 每次 survey/RunSimulation 会杀 Multisim → MultisimForge 的 COM worker 要重启。

## 10. 2026-12-18 补：connect 风格真正生效的条件（15 个实验全部改成纯 connect）

背景：把 15 个重建 `.ms14`（A2–A8、D1–D8）做成 `test.ms14` 的 connect 风格——每个可见引脚挂一个
CVirtualConnector + 一段 18 单位短导线连到引脚，引脚之间不画导线，同名 connector 并网。**15/15 实测通过**
（新会话 RunSimulation `SimulationState=1`，report_netlist 的逐网分组与 wire 版一致，纯单脚网忽略）。

### 10.1 connector 能并网的 3 个硬条件（实测）

1. **connector 的端点 `CODPinComp` item 必须在 `CODComposite/ReferencedComponents` 里**（和普通引脚端点在同一个池子），
   放到 `CODComposite/Objects` 里不行。
   - 对“已删长线、只剩 stub、各脚成孤立网 1..14”的 A2 文件，**只把 connector 端点从 Objects 挪进 ReferencedComponents**
     （CiCircuit 列表都不修）→ 报告立刻按 connector 名并网。
   - 反过来只修 `CiCircuit/Nodes|Components`、不挪端点 → 仍是孤立网 1..14。
   - 结论：netlist 只认 ReferencedComponents 里的 endpoint；`Objects` 里的 CODPinComp 只是图形。
2. **connector 引脚 ↔ 目标引脚必须有 stub 导线**（`CIITLinkComp`，Connect1/Connect2=两个端点 ID）。
   没有任何 wire 时只有 connector 也不行（原生 test.ms14 全删 wire 只剩 Ground）。
3. **克隆的 stub 导线不能带原导线的 NetModifier**：若照抄源 wire 的
   `<ElectricalObject><ModifierInfo><Element NetModifier="&ASCNI_EWB_NET_NAME"><Item Value="&ASC<net>">`，
   所有 stub 会被钉到那一个网上（D2 的 `fc`、D7 的 `con`）→ 整张电路短成一个网，SimulationState 还可能是 0。
   克隆时删掉 `<ElectricalObject>`（或改成 AUTONAMED 空名）。这是 D2/D7 长期“一转换就并一网”的真凶。

### 10.2 不是原因的东西（都实测过，别再查）

- CVirtualConnector 子树本身：native 与 clone 的 deep-diff 除名字/Guid/外观数值外完全同构。
- `CDesignNetContainer/NetLabels` 里的 `CSchDesignNetLabel`（202 条）和两个 `CNetPropertyHandler` map：
  把原生 test_stubonly 的这些记录全清空，**netlist 仍按 connector 名并网**（打开时重建）→ 不用手写这张表。
- `CiComponent.LocalName` / `CIITSymTextCompName.Output` 改名、VIRTUAL modifier 的 `Item/@Guid` 全部相同（来自模板）、
  `CiNode.LocalName`、`wire.Node/NodeText`、引脚 `CiPort.Nodes` 的 stale 引用、`SymCompID` 撞车 —— 都不是并网键。
- CiCircuit.Nodes/Components 仅建议保持一致（不必依赖它）。

### 10.3 connector 的并网字段

`CVirtualConnector` → `CIITPinSymbolComp` →
`<ElectricalObject><ModifierInfo><Element NetModifier="&ASCNI_EWB_NET_VIRTUAL"><Item Value="&ASC<name>" Guid="{…}"/></Element></ModifierInfo></ElectricalObject>`。
`Value` 同名（去 `&ASC` 后的名字）的 connectors 在 netlist 里合成一个网。隐藏电源脚是 `NI_EWB_NET_HIDDEN` + pin 名；
普通 wire 是 AUTONAMED。

### 10.4 隐藏脚、无端点脚、命名冲突（新踩的坑）

- **隐藏电源脚**（`<HiddenPins>` 下的 CIITPinSymbolComp，无端点无 wire）不挂 connector；它们按 pin 名（VCC/GND…）隐式并网。
  全是隐藏脚的网（如 D1–D8 的 gnd 网）删掉旧 CiNode 后仍会以同名网出现在 report 里，不需要 connector。
- **没有端点对象的引脚**（`CIITPinSymbolComp/ConnectList` 里的 endpoint ID 在文件里找不到对应 CODPinComp 对象，
  如 D1/D2 的 V1.1）在 wire 版的 report 里本来就不出现。别给它造 connector（会凭空多一个连接：D1 会多出 V1.1 挂 VCC）。
  判据：`ConnectList` 的端点 ID 是否在“有 CenterX 的 CODPinComp item”集合里（`ep_coords`）。
- **设计网名与隐藏脚同名**（如 `vcc` 网：有可连引脚，同时 74LS00 有隐藏 VCC 脚）：connector 叫 `vcc` 会被
  Multisim 当成全局 VCC 电源网，与隐藏 VCC 脚并成一张网；而 wire 版基线里它们是分开的两组
  （`VCC`=有线组、`VCC_1`=隐藏脚组）。把该网 connector 改名 `vcc_net` 后分组与基线逐网一致（D3/D4/D6/D8 的做法；只名字不同）。
- 网名 `0`/`GND` 的 connector 正常可用（rebuild 的 `0` 网里 Ground 符号脚也是普通 CiComponent/CiPort）。

### 10.5 从 wire 版生成纯 connect 版的流程（本次 15 个的脚本 `make_connect_final.py`）

1. `xmlio.load(build.ms14)`。
2. pre-pass：某 CiNode 同时含“有端点对象的引脚”和“隐藏脚”，且网名（去 &ASC）与隐藏脚名大小写不敏感相等 →
   `CiNode.LocalName` 改 `&ASC<name>_net`。
3. `convert_to_conn.py`：不设 `CONV_KEEPWIRES`（删全部旧 wire）、`CONV_SKIPNETS=""`（电源网也挂）、
   `CONV_NOWIRENM=1`（stub wire 删 ElectricalObject）、`CONV_REQUIRE_EP=1`（无端点对象脚跳过）。
   它为每个真引脚 clone `CVirtualConnector+CiComponent+CiPort`、新端点、stub wire（先贴引脚，随后 `add_conn_lead.py` 拉出 18 单位），并给每对 (connector,pin) 建 CiNode。
4. **把 connector 新端点 item 从 `CODComposite/Objects` 挪到 `CODComposite/ReferencedComponents`**（并网开关）。
5. （一致性）按实际 item 重建 `CiCircuit/Nodes`、`CiCircuit/Components`。
6. `xmlio.save` → 新会话 `open_circuit → RunSimulation → SimulationState==1 → report_netlist → StopSimulation`。
7. 比对：report 按 net 分组（列间 ≥2 空格），`sorted(sorted(pins))` 比 ≥2 脚的组，单脚网忽略。

### 10.6 验证环境提示

- 每个文件用**新的 python 进程**并先 `Get-Process multisim | Stop-Process -Force`；同进程第二次 `open_circuit` 会静默崩。
- 设 `TEMP/TMP` 到可写目录，否则 Win32COM `gen_py` 会报 PermissionError。
- 15 个成品：`build_connect\*.ms14`；报告 `build_connect\*_report.txt`；中间件/脚本 `build_connect\_mf\fix\`。

### 10.7 外观：“短引线”是真实导线：connector 要离引脚 18+ 单位（2026-12-18 追加）

**踩的坑**：以为 test.ms14 的 stub 是零长线，于是把 connector 直接放在引脚端点上，只留 connector 符号内部那根
5 单位小线段。结果图上就是“引脚旁边一堆小点”，看不到短引线（用户两次指出）。
回看 test.ms14：42 根 connector stub 里只有 1 根是零长；其余长度是 18（17 根）、27（6 根）、45（7 根）、54（7 根），
方向沿引脚向外（水平 27 根 + 竖直 4 根），`CIITLinkComp/Points` 是 2 个点。即：**connector 符号离引脚一段距离，用真实导线连过去**。

同时 template connector（connect.ms14）的 `CIITPinSymbolComp` 是旋转 -90° 的，直接 clone 后内部引线是竖的、
菱形在斜上方；native test.ms14 里它是无旋转的：
- pin symbol 原点 = connector 端点 (-5, 0)，内部 `CODLineComp` 0→5 水平；
- 外菱形中心 = 端点 (-9, 0)，旋转 -45°（M00=0.7071, M01=-0.7071, M10=0.7071, M11=0.7071）；小内菱形同位置；
- 文本锚点 = 端点 (-7, -23)。

**修法**（`fix_conn_geometry.py` + `add_conn_lead.py`，都已并入 `make_connect_final.py`）：
1. `fix_conn_geometry.py`：按上面的 native 布局重排每个 connector 的内部 transform（只改几何）；
   root 先放在 (pin-5, pin)。
2. `add_conn_lead.py`：把每个 connector 的端点沿“引脚向外”方向挪 LEAD=18 单位，
   - 方向：该引脚所属器件的全部引脚坐标的包围盒中心 → 从中心指向引脚的主轴方向
     （单引脚器件如 Ground：用符号图形 bbox 中心，ground 的横线在引脚下方 → 方向向上）；
   - 移动 connector 端点 `CODPinComp` 的 CenterX/CenterY 到新位置，connector root 跟着设为 (new-5, new)；
   - 把 stub wire 的 `Points` 改成 2 个点：connector 端点 → 引脚端点（wire 的 Connect1/Connect2 不变）。
3. 之后照常新会话验证：`SimulationState=1` + report 分组与 wire 版一致（15/15）。
   改完导图能看到清楚的“引脚 → 短引线 → 菱形 connector → 网名标签”，与 test.ms14 同款。

### 10.8 “散落的小红点”= wire 版 junction hub 残迹（2026-12-18 追加）

wire 版（MultisimForge build）把多引脚网表示为：每网一个 junction hub 端点（常在 (0,0)），
其 ConnectList 列出该网全部引脚端点；每个引脚端点也带一个反指 hub 的 ConnectList 子项。
删掉导线后这些对象没人引用，但 Multisim 仍会渲染 → 图上散落小红点（每文件最多两三百个）。
另外 convert_to_conn.py 的端点模板取自 hub 端点，克隆出的 connector 端点也带着
残留 ConnectList 子项和指向旧 hub 位置的 Transformer-M20/M21。

修法（clean_conn_eps.py + strip_junction_eps.py，均并入 make_connect_final.py 末尾）：
1. connector 端点对象：清空 ConnectList 子项、删 6 个 Transformer-M*、Mobility=1、
   Pen-Style=5、Pen-Color=0（native 引脚端点形态）。
2. 删除所有“无 wire 引用且无 CIITPinConnectorComp ConnectList 引用”的 CODPinComp item。
3. 删除所有“无 wire NodeText 引用”的 CODNodeTextComp（Output 全为空的节点文本残迹）。
清理后新会话验证不变（15/15 state=1、分组一致），图面无孤立点。
