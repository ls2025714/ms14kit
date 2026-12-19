# ms14kit

Multisim 14 `.ms14` 文件的小工具箱 —— 从「图 3-7 动态扫描显示电路（显示 5656）」的实战里总结出来的脚本与踩坑记录。

`.ms14` 是压缩的 XML。用 lxml 直接读改再写回，会踩好几处格式坑（轻则网表对但仿真挂，重则 report 崩溃）。这个仓库把**能用的做法**和**坑**一起留下来。

## 目录

```
scripts/
  fix_newlines_any.py   lxml 编辑后，恢复被压成空格的属性换行（SimState 等）★关键
  fix_subckt_any.py     恢复被空白折叠弄坏的 SUBCKT 文本
  report_any.py         用 Multisim COM 出网表报告 (netlist report)
  simcheck_any.py       跑一次仿真，读 SimulationState
  verify_fig37.py       对图 3-7 的网表报告做断言
skills/
  ms14-connect-style/   ★connect 风格转换技能（一键 wire→connect，含验证脚本，可装进 agent 的 skills 目录）
docs/
  PITFALLS.md           .ms14 格式的坑（必读）
  REBUILD_WORKFLOW.md   用 MultisimForge 重建整份电路（真零件 harvest + 数据库模型文本 + 自测，2026-12-17）
examples/
  fig37_5656/           成品例子：动态扫描显示 5656（.ms14 + 说明）
```

## connect 风格转换（2026-12-18/19）

把 wire 版 `.ms14` 一键转成 test.ms14 那种 connect 风格（每脚一个同名 CVirtualConnector + 18 单位真实短引线、
无引脚间长线、同名并网），并新会话实测（state=1 + netlist 分组=wire 基线）：

```powershell
python skills\ms14-connect-style\scripts\make_connect_final.py <build.ms14> <out.ms14>
python skills\ms14-connect-style\scripts\verify_one.py <out.ms14> <report.txt>
```

也可把 `skills/ms14-connect-style/` 整个目录拷进 `~/.cursor/skills/` 作为 agent skill 使用（SKILL.md 有完整流程与坑）。
机制细节见 `docs/PITFALLS.md` §10（端点池必须 ReferencedComponents、stub 不能带 NetModifier、vcc_net 改名、
孤立 junction 点清除等）。

## 环境

- Windows + Multisim 14.3（COM 自动化只支持 Windows）
- Python 3.12（32 位）+ `pip install multisim-mcp pywin32 lxml`
- Node.js + `npm install electronics-workbench-decoder`（它提供 `ewd` / `ewe` 两个 CLI）

## 基本流程

```powershell
# 1) 解码：.ms14 -> .xml
node ewd.js foo.ms14                      # 生成 foo.ms14.xml

# 2) 用 lxml 改 XML（改线、改参数…）

# 3) 修文本（★ 两步都要，否则仿真可能不跑）
python scripts\fix_subckt_any.py foo.ms14.xml
python scripts\fix_newlines_any.py orig.ms14.xml foo.ms14.xml

# 4) 编码：.xml -> .ms14
node ewe.js foo.ms14.xml --format multisim

# 5) 验证
python scripts\report_any.py foo.ms14 rep.txt
python scripts\verify_fig37.py rep.txt
python scripts\simcheck_any.py foo.ms14
```

## 踩坑速览（详细见 docs/PITFALLS.md）

- lxml 会把**属性值里的换行压成空格**：`SimState`（12 万字节）被压坏 → 网表正常、**仿真就是起不来**（state 0）→ 用 `fix_newlines_any.py` 恢复。
- lxml 会把 SUBCKT 文本的空白折叠 → 模型坏 → 用 `fix_subckt_any.py` 按原表的 norm 值恢复。
- **不要改 CiNode 的 Ports 列表** → netlist report 直接崩（heap corruption）→ 要改连接就删旧 wire + 建新端点、新 wire。
- connector 标号风格（同名 CVirtualConnector 自动互连）：克隆 `CiComponent + CVirtualConnector + CiPort` 三件套，重新分配 ID/PortID，同名即可。**真正生效的硬条件（2026-12-18 实测，15/15）见 docs/PITFALLS.md §10**：connector 端点必须放进 `CODComposite/ReferencedComponents`、必须有 stub 线、stub 线不能带原导线的 NetModifier。
- 克隆元件别忘了：`CiCircuit/Components` 加引用、`CiComponent/Ports` 里的 CiID 也要换成新 CiPort 的、InstanceID 要唯一。
- netlist report 的 “Component” 列是显示名，可能对不上 LocalName（U6 写成 U4、S3 写成 S1）——认连接关系，别认名字。

## License

MIT

## 另一条路：MultisimForge 重建（2026-12-17）

老 .ms14 用 XML 手术修不动时（VCCPWR 不供 5V、输入悬空、模型文本被压平…），
直接拿 **harvest 来的真零件**（`multisimforge parts harvest sample.ms14`）+
**数据库原版模型文本**（74163N 壳 + 74LS160/161 文本）重新 `multisimforge build`。
14 个实验（D1–D7、A2–A8）的完整流程、spec 语法、验证方法、踩坑表：
见 [docs/REBUILD_WORKFLOW.md](docs/REBUILD_WORKFLOW.md)。
