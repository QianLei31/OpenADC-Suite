# r4 实现与验证门槛

**当前结果：六个 OA 单元已创建；首个静态保持/初值恢复条件失败，后级未执行。见 [静态失败报告](STAGE1_R4_STATIC_FAILURE.md)。下文的状态和尺寸是该失败版本的设计目标，不是通过结论。**

按最新裁定采用路线 1；原 `STAGE1_R4_STATE_PRECHECK.md` 中“等待结构裁定”的状态已结束。r3、v5、PDK 保留。

本版基于 [Razavi Fig. 11(a)](https://www.seas.ucla.edu/brweb/papers/Journals/BR_SSCM_1_2021.pdf#page=6)，同步启动主栅下拉、Z 上拉和 CBOOT 下极板复位，衬底最后释放。以下是建单元前的连接、状态约束及初始尺寸依据，**不是仿真通过声明**。

| 原图 | r4 器件 | D/G/S/B（隔离端另列） | W/L，µm |
|---|---|---|---:|
| M1 | MS0…MS10 | 各高段底板 / GBOOT / VIN / BODYWELL；HVBN=AVDD | 合计136/0.6，逐位沿用 |
| M2 | M2_LINK | GBOOT / Z / BTOP / BTOP；HVBN=BTOP | 4/0.5 |
| M3 | M3_BOTTOM | VIN / GBOOT / BBOT / BBOT；HVBN=AVDD | 2/0.6 |
| M4 | M4_RESET | CAS / GD18 / VLO / VLO；HVBN=AVDD | 24/0.6 |
| M5 | M5_CHARGE | BTOP / GBOOT / VBST / BTOP；HVBN=BTOP | 8/0.5 |
| M6 | M6_BRESET | BBOT / PHIB / AGND / AGND | 2/0.6 |
| M8 | M8_CAS | GBOOT / VREF / CAS / CAS；HVBN=AVDD | 64/0.6 |
| Ma | Ma_START | Z / PHI / BBOT / BBOT；HVBN=AVDD | 1/0.6 |
| Mb | Mb_PULLUP | Z / PHI / AVDD / AVDD | 2/0.5 |
| Mc | Mc_KEEP | Z / GBOOT / BBOT / BBOT；HVBN=AVDD | 2/0.6 |

所有隔离 NMOS 的 PSUB=AGND；隔离 PMOS 的 PEPI、PSUB=AGND。M2、M5 的体和隔离阱均接 BTOP。Mb 按裁定上拉至 **AVDD**。

体跟踪管 `MBODY_TRACK` 为 4/0.6 的隔离 NMOS，D=VIN、G=GBOOT、S=B=BODYWELL。仅在预跟踪期，另用 4/0.5 的隔离 PMOS 将 BODYWELL 预置到 VIN；该管体/HVBN 接 VIN，避免升栅时体仍在地。其在保持期关闭，体复位管为 16/0.5 NMOS。

| 状态 | M2 / M3 | M4/M8 | M5 / M6 | Ma / Mb / Mc | 主栅、体及电容目标 |
|---|---|---|---|---|---|
| 保持/预充 | OFF / OFF | 下拉导通 | ON / ON | OFF / ON / OFF | GBOOT≈VLO<0.3 V，BODYWELL≈BBOT≈0，BTOP≈VBST，Z≈AVDD |
| 预跟踪 | 尚未自举 | 保持主栅低 | 继续预充 | 保持配置 | 先撤 BR，再预跟踪高段底板及 BODYWELL；GBOOT≤5.5 V |
| 自举建立 | ON / ON | 释放 | 转 OFF / OFF | 启动 / OFF / ON | 底板及体已接近 VIN 后，GBOOT、BTOP 上升；检查全部 Vgb/Vgd |
| 跟踪 | ON / ON | OFF | OFF / OFF | 启动支路可能弱导通 / OFF / ON | BBOT≈BODYWELL≈VIN，GBOOT≈BTOP≈VIN+4.0…4.5 V |
| 协同关断 | 逐渐 OFF / 随 GBOOT 自然关闭 | 同沿开始下拉 | 逐渐 ON / 同沿复位 | OFF / 同沿上拉 / 随 GBOOT 关闭 | 逐时刻要求 GBOOT−BTOP≤0.3 V、BTOP−GBOOT≤5.5 V，且四种 MOS 端子差≤5.5 V |
| 体释放 | OFF / OFF | 保持下拉 | ON / ON | OFF / ON / OFF | 仅在实测 GBOOT<0.3 V 后允许 BR 生效；否则本版本验证失败 |

三路驱动均从同一 BOOT18 沿出发。GD18 是真实 1.8 V CMOS 缓冲的反相信号，PHI/PHIB 是真实 1.8→5 V 电平转换输出。保留实际路径延迟，**不把它们当作理想同时到达**。M4 用 1.8 V 栅驱动来限制放电电流，M8 负责中点保护；M6 与 M3 先选同宽，避免 r3 中下极板强复位而主栅弱下拉的巨大失衡。最终强弱是否合适由全角逐时刻检查决定，失败后不做尺寸扫描。

BR 由 `ACQB AND delayed(PHIB)` 生成，延迟为 PDK 高阻多晶硅 22 kΩ、MOM 0.22 pF 与真实缓冲，名义 RC=4.84 ns。ACQ 上升立即禁止 BR，预跟踪路径另有逻辑传播延迟。该固定延迟**只有在所有检查角都满足“BR 生效时 GBOOT<0.3 V，且体复位在转换前完成”后才成立**。INIT18 可在启动时放电延迟电容；错误初值释放测试明确记录延迟电容的初值与 INIT18 条件。

电源与电荷依据：

- VBST 改成 AVDD 供电、VCM 作高阻比较基准的 PMOS LDO，标称 4.4 V；删除 r3 的源跟随器。误差放大器、输出管和反馈电阻均为 PDK 器件。VBST 只供自举预充，时钟逻辑不再加载此节点。
- 时钟采用真实电阻/去耦产生的 VHI/VLO 轨，空载约为 0.98×AVDD、0.02×AVDD。VLO 有 100 pF 去耦，VHI 有 20 pF；真实负载后的电压和毛刺必须检查。M4 下拉到 VLO 而非负向过冲易超限的零伏目标，要求实际保持栅压仍<0.3 V。
- [PDK 主开关栅电荷表](../output/stage1r4/qg_main_bank.json)：11 个原生器件、总宽136 µm、L=0.6 µm，D=S=B 固定 VIN、HVBN=5.5 V，栅在10 ns内从0扫至VIN+4.4 V；TT/SS/FF、27 °C。积分栅端电流，最大 **2.0367 pC**，等效平均栅电容约 **220–237 fF**。这是器件负载表征，输入与栅激励为理想源，不是采样性能证据。
- 还需加入 M3、Mc、体跟踪管、M5 栅电荷以及 M2/M8 漏端寄生。因此本版先保留 **10 pF/侧** CBOOT，不能仅凭主开关宽度就缩到1–2 pF。按主栅2.04 pC加约0.5 pC的初始辅助寄生预留，名义压降约0.25 V；这是预选估算，完整路径必须由原生 CBOOT 在实际切换中的电压/电荷变化复核。
- 共用 VBST 去耦为 **400 pF**，即双侧总 CBOOT 的20倍；以两侧各2.54 pC估算的单拍电压变化约12.7 mV，保留给反馈及过程变化的余量。每拍实测跌落仍必须≤50 mV，调压环稳定性不能由此估算替代。

验证按门槛推进：新 OA 单元导出及参数核对 → 静态保持与错误初值释放 → TT/SS/FF×AVDD三档×VIN三档、满幅反转的切换检查 → 1024点电荷SDR、2048点以上噪声及带宽/步长收敛、钳位、功耗。所有前级失败均停止后级测试并报告。
