# 图 3-7 动态扫描显示电路（5656）示例

`DynamicScan_5656_fig37.ms14` —— Multisim 14.3 文件，打开后按 Run 可看到四位共阴数码管动态扫描显示 **5656**。

## 电路要点

- 1× 74LS138（位选）、1× 74LS153（数据选择）、1× CD4511（BCD→七段）、4 只共阴数码管、8 个开关、2 个时钟、7 只 200Ω 限流电阻
- connector 标号风格：同名 CVirtualConnector 互连（a~g、A1/A2、S01~S08、O1~O4）
- 时钟：V1 0.2Hz、V2 0.4Hz（故意放慢便于观察）
- 4511：DA←1Y、DB←2Y，**DC→VCC**、DD→0（0101=5 / 0110=6）
- 153 数据：1C0~1C3←S01~S04、2C0~2C3←S05~S08；开关 S3、S5、S6、S8 的 “Value” 设成 1（逻辑 0）
- (A,B)=00→5，01→6，10→5，11→6 → 5656

## 验证

```powershell
python scripts\report_any.py examples\fig37_5656\DynamicScan_5656_fig37.ms14 rep.txt
python scripts\verify_fig37.py rep.txt     # 逐项 PASS
python scripts\simcheck_any.py examples\fig37_5656\DynamicScan_5656_fig37.ms14
```
