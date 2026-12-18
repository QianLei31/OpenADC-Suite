"""Static CMOS/TG modulo-7 pointer and barrel rotation, with no ideal logic."""
def build_dwa(emit,mos):
    emit('.subckt xor2 a b y vdd vss\nXA a ab vdd vss inv\nXB b bb vdd vss inv\nXT0 b raw ab a vdd vss tgsmall\nXT1 bb raw a ab vdd vss tgsmall\nXY raw y vdd vss buf\n.ends xor2')
    emit('.subckt mux2 a b s sb y vdd vss\nX0 a y sb s vdd vss tgsmall\nX1 b y s sb vdd vss tgsmall\n.ends mux2')
    emit('.subckt dff0 d clk clkb rst q qb vdd vss')
    emit('XM d m clkb clk vdd vss tgsmall\nXMI m mb vdd vss inv\nXMF mb mq vdd vss inv\nXMFB mq m clk clkb vdd vss tgsmall')
    emit('XS mq s clk clkb vdd vss tgsmall\nXSI s qb vdd vss inv\nXSF qb q vdd vss inv\nXSFB q s clkb clk vdd vss tgsmall')
    emit(mos('XRM','m','rst','vss','vss','n',16))
    emit(mos('XRS','s','rst','vss','vss','n',16));emit('.ends dff0')
    emit('.subckt fa a b ci s co vdd vss\nXX1 a b x vdd vss xor2\nXX2 x ci s vdd vss xor2\nXA1 a b u vdd vss and2\nXA2 x ci v vdd vss and2\nXO u v co vdd vss or2\n.ends fa')
    pins=' '.join(f'q{j}' for j in range(1,8))
    outs=' '.join(f'd{j} db{j}' for j in range(1,8))
    emit(f'.subckt dwa7 vdd vss clk clkb rst b2 b1 b0 {pins} {outs}')
    # The pointer updates at the next sample phase using the preceding code.
    # At integration it is fixed while the newly latched code is rotated.
    emit('XF0 p0 b0 vss s0 c1 vdd vss fa\nXF1 p1 b1 c1 s1 c2 vdd vss fa\nXF2 p2 b2 c2 s2 s3 vdd vss fa')
    emit('XA7 s0 s1 t7 vdd vss and2\nXB7 t7 s2 low7 vdd vss and2\nXC7 low7 s3 ge vdd vss or2')
    emit('XX0 s0 ge n0 vdd vss xor2\nXCA s0 ge ca vdd vss and2\nXX1 s1 ca n1 vdd vss xor2\nXCB s1 ca cb vdd vss and2\nXX2 s2 cb n2 vdd vss xor2')
    for bit in range(3):emit(f'XD{bit} n{bit} clk clkb rst p{bit} pb{bit} vdd vss dff0')
    prior=[f'q{j}' for j in range(1,8)]
    for bit,shift in enumerate([1,2,4]):
        nodes=[f'r{bit}_{i}' for i in range(7)]
        for i,node in enumerate(nodes):emit(f'XM{bit}_{i} {prior[i]} {prior[(i-shift)%7]} p{bit} pb{bit} {node} vdd vss mux2')
        prior=nodes
    for i,node in enumerate(prior,1):
        emit(f'XBUF{i} {node} d{i} vdd vss buf\nXINV{i} d{i} db{i} vdd vss inv')
    emit('.ends dwa7')
