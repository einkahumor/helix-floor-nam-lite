"""Global Settings: type, default, min and max of a setting id, from the firmware's limits function.

Emulates the main program's limits fill 0x2814ea2c (stock 3.80.0) for one id at a time, in a small
Thumb interpreter over Capstone that handles just the instructions that function uses. Read-only.

    globals_limits.py <id...> [-t]      (-t traces each instruction)

Type 1 is a switch (bool), 2 an int, 3 a float. An id whose limits are filled elsewhere (the I/O
store, ids 150-164) returns ('call', target, r0) instead; globals_table.py reads those from the
HD2_AppDSP0/1 model parameters.
"""
import sys, struct
from _common import STOCK, main_image
import capstone
from capstone import arm as A
im = main_image(STOCK)
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB); md.detail = True
M32 = 0xffffffff
def u32(a): return struct.unpack('<I', im.rd(a, 4))[0]
def u16(a): return struct.unpack('<H', im.rd(a, 2))[0]
def u8(a): return im.rd(a, 1)[0]

def limits(ident, trace=False):
    R = {i: 0 for i in range(16)}; S = {}
    STR = 0x70000000; mem = {}
    R[0] = STR; mem[STR + 4] = ident
    R[13] = 0x7fff0000; R[14] = 0xdead0000
    fl = dict(n=0, z=0, c=0, v=0)
    stack = {}
    pc = 0x2814ea2c
    def rg(r):
        n = md.reg_name(r)
        if n in ('pc',): return None
        if n[0] in 'sd' and n[1:].isdigit(): return n
        return {'sb':9,'sl':10,'fp':11,'ip':12,'sp':13,'lr':14}.get(n, None) if not n[1:].isdigit() else int(n[1:])
    def val(op, ins):
        if op.type == A.ARM_OP_IMM: return op.imm & M32
        r = rg(op.reg)
        v = R[r]
        if op.shift.type == A.ARM_SFT_LSL: v = (v << op.shift.value) & M32
        return v
    def addr(op, ins):
        base = (ins.address + 4) & ~3 if md.reg_name(op.mem.base) == 'pc' else R[rg(op.mem.base)]
        a = base + op.mem.disp
        if op.mem.index: a += R[rg(op.mem.index)] << (op.shift.value if op.shift.type else 0)
        return a & M32
    def rdm(a, n):
        if STR <= a < STR + 0x100 or a >= 0x7f000000:
            src = mem if a < 0x7f000000 else stack
            return sum((src.get(a + k, 0) if n == 4 and k == 0 and a in src else 0) for k in range(1)) if n == 4 else src.get(a, 0)
        return {1: u8, 2: u16, 4: u32}[n](a)
    def cond(cc):
        n, z, c, v = fl['n'], fl['z'], fl['c'], fl['v']
        return {A.ARM_CC_AL: True, A.ARM_CC_INVALID: True, A.ARM_CC_EQ: z, A.ARM_CC_NE: not z,
                A.ARM_CC_HS: c, A.ARM_CC_LO: not c, A.ARM_CC_MI: n, A.ARM_CC_PL: not n,
                A.ARM_CC_HI: c and not z, A.ARM_CC_LS: (not c) or z, A.ARM_CC_GE: n == v,
                A.ARM_CC_LT: n != v, A.ARM_CC_GT: (not z) and n == v, A.ARM_CC_LE: z or n != v}[cc]
    def setfl(a, b):
        r = (a - b) & M32
        fl['n'] = r >> 31; fl['z'] = int(r == 0); fl['c'] = int(a >= b)
        sa, sb, sr = a >> 31, b >> 31, r >> 31
        fl['v'] = int(sa != sb and sr != sa)
    it_conds = []
    for step in range(400):
        ins = next(md.disasm(im.rd(pc, 4), pc, 1))
        m = ins.mnemonic.split('.')[0]; ops = ins.operands
        nxt = pc + ins.size
        if trace: print(f"{pc:08x} {ins.mnemonic} {ins.op_str}")
        cc = ins.cc
        if it_conds:
            cc = it_conds.pop(0)
        if m == 'it':
            # build condition list
            first = ins.op_str.strip()
            names = {'eq':A.ARM_CC_EQ,'ne':A.ARM_CC_NE,'hs':A.ARM_CC_HS,'cs':A.ARM_CC_HS,'lo':A.ARM_CC_LO,'cc':A.ARM_CC_LO,'mi':A.ARM_CC_MI,'pl':A.ARM_CC_PL,'hi':A.ARM_CC_HI,'ls':A.ARM_CC_LS,'ge':A.ARM_CC_GE,'lt':A.ARM_CC_LT,'gt':A.ARM_CC_GT,'le':A.ARM_CC_LE}
            inv = {A.ARM_CC_EQ:A.ARM_CC_NE,A.ARM_CC_NE:A.ARM_CC_EQ,A.ARM_CC_HS:A.ARM_CC_LO,A.ARM_CC_LO:A.ARM_CC_HS,A.ARM_CC_MI:A.ARM_CC_PL,A.ARM_CC_PL:A.ARM_CC_MI,A.ARM_CC_HI:A.ARM_CC_LS,A.ARM_CC_LS:A.ARM_CC_HI,A.ARM_CC_GE:A.ARM_CC_LT,A.ARM_CC_LT:A.ARM_CC_GE,A.ARM_CC_GT:A.ARM_CC_LE,A.ARM_CC_LE:A.ARM_CC_GT}
            c0 = names[first]
            it_conds = [c0] + [c0 if ch == 't' else inv[c0] for ch in ins.mnemonic[2:]]
            pc = nxt; continue
        if not cond(cc) and m not in ('cbz', 'cbnz'):
            pc = nxt; continue
        if m in ('mov', 'movs', 'movw', 'mvn', 'mvns'):
            v = val(ops[1], ins)
            if m.startswith('mvn'): v = ~v & M32
            R[rg(ops[0].reg)] = v
        elif m == 'movt':
            r = rg(ops[0].reg); R[r] = (R[r] & 0xffff) | (ops[1].imm << 16)
        elif m in ('cmp',):
            setfl(R[rg(ops[0].reg)], val(ops[1], ins))
        elif m in ('sub', 'subs', 'add', 'adds'):
            a = R[rg(ops[1].reg)] if len(ops) == 3 else R[rg(ops[0].reg)]
            b = val(ops[-1], ins)
            if m.startswith('sub'):
                if m == 'subs': setfl(a, b)
                R[rg(ops[0].reg)] = (a - b) & M32
            else:
                R[rg(ops[0].reg)] = (a + b) & M32
        elif m == 'adr':
            R[rg(ops[0].reg)] = ((pc + 4) & ~3) + ops[1].imm
        elif m in ('str', 'strb', 'strh'):
            a = addr(ops[1], ins); v = R[rg(ops[0].reg)]
            mem[a] = v & {'str': M32, 'strb': 0xff, 'strh': 0xffff}[m]
        elif m == 'vstr':
            a = addr(ops[1], ins); mem[a] = ('f', S.get(md.reg_name(ops[0].reg), 0))
        elif m == 'vmov':
            d = md.reg_name(ops[0].reg)
            if ops[1].type == A.ARM_OP_FP: S[d] = ops[1].fp
            elif ops[1].type == A.ARM_OP_IMM: S[d] = struct.unpack('<f', struct.pack('<I', ops[1].imm & M32))[0]
            else:
                s = md.reg_name(ops[1].reg)
                if d.startswith('s') and not s.startswith('s'):
                    S[d] = struct.unpack('<f', struct.pack('<I', R[rg(ops[1].reg)]))[0]
                else: S[d] = S.get(s, 0)
        elif m == 'vldr':
            a = addr(ops[1], ins); S[md.reg_name(ops[0].reg)] = struct.unpack('<f', im.rd(a, 4))[0]
        elif m in ('ldr', 'ldrb', 'ldrh'):
            a = addr(ops[1], ins); n = {'ldr': 4, 'ldrb': 1, 'ldrh': 2}[m]
            if STR <= a < STR + 0x100: v = mem.get(a, 0)
            else: v = {1: u8, 2: u16, 4: u32}[n](a)
            if md.reg_name(ops[0].reg) == 'pc': pc = v & ~1; continue
            R[rg(ops[0].reg)] = v
        elif m in ('tbh', 'tbb'):
            base = ins.address + 4; idx = R[rg(ops[0].mem.index)]
            off = u16(base + 2 * idx) if m == 'tbh' else u8(base + idx)
            pc = base + 2 * off; continue
        elif m == 'b' or (m[:1] == 'b' and m[1:] in ('eq','ne','hs','cs','lo','cc','mi','pl','hi','ls','ge','lt','gt','le')):
            pc = ops[0].imm; continue
        elif m in ('cbz', 'cbnz'):
            z = R[rg(ops[0].reg)] == 0
            pc = ops[1].imm if (z if m == 'cbz' else not z) else nxt; continue
        elif m == 'push':
            pass
        elif m == 'pop':
            names = [md.reg_name(o.reg) for o in ops]
            if 'pc' in names: break
        elif m == 'bx' and md.reg_name(ops[0].reg) == 'lr':
            break
        elif m in ('bl', 'blx'):
            if mem.get(STR + 8) is None: return ('call', hex(ops[0].imm), R[0])
            R[0] = 0   # struct already filled: the call is a side effect, skip it
        elif m in ('uxtb', 'uxth'):
            R[rg(ops[0].reg)] = R[rg(ops[1].reg)] & (0xff if m == 'uxtb' else 0xffff)
        elif m == 'nop':
            pass
        else:
            raise RuntimeError(f"unhandled {pc:08x} {ins.mnemonic} {ins.op_str}")
        pc = nxt
    else:
        raise RuntimeError("no return")
    def fld(t, v):
        if isinstance(v, tuple): return round(v[1], 4)
        t = mem.get(STR + t, 0); x = mem.get(STR + v, 0)
        if x is None: return None
        if t in (2,) and x >= 0x80000000: x -= 1 << 32
        if t == 3 and not isinstance(x, tuple): x = round(struct.unpack('<f', struct.pack('<I', x))[0], 4)
        return x
    def get(t, v):
        x = mem.get(STR + v, 0)
        if isinstance(x, tuple): return round(x[1], 4)
        tt = mem.get(STR + t, 0)
        if tt == 2 and x >= 0x80000000: x -= 1 << 32
        if tt == 3: x = round(struct.unpack('<f', struct.pack('<I', x))[0], 4)
        return x
    return dict(ret=R[0], type=mem.get(STR + 8), default=get(8, 0xc), min=get(0x10, 0x14), max=get(0x18, 0x1c), x20=(mem.get(STR+0x20), get(0x20, 0x24)))

if __name__ == '__main__':
    for a in sys.argv[1:]:
        if a == '-t': continue
        i = int(a, 0)
        print(i, limits(i, trace='-t' in sys.argv))
