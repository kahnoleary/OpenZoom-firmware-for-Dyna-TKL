#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A small Cortex-M3 simulator for the renderer's code: runs functions of an ELF file from its disassembly and counts cycles.

The cycles follow the tables of the Cortex-M3 Technical Reference Manual (DDI 0337H, 3.3) for memory that never waits. Where the manual gives a range:
a taken branch 3 (2 to 4), a division by its quotient (2 to 12), a long product 4 (3 to 5). They are CALCULATED cycles, not the module's. `bus` counts the
accesses if code and data came through one port.

`port` is the forecast for this module. Its RAM has one port for code and data (measured with the tournament, 2026-12-25: another RAM for the data changes
nothing), a load or store holds it for PORT cycles, and the instructions behind it have to wait once the few that were fetched ahead are used up."""
import re
import subprocess

CC = {"eq": "Z", "ne": "not Z", "cs": "C", "hs": "C", "cc": "not C", "lo": "not C", "mi": "N", "pl": "not N", "vs": "V", "vc": "not V", "hi": "C and not Z",
      "ls": "not C or Z", "ge": "N==V", "lt": "N!=V", "gt": "not Z and N==V", "le": "Z or N!=V"}
REG = {**{"r%d" % i: i for i in range(16)}, "sb": 9, "sl": 10, "fp": 11, "ip": 12, "sp": 13, "lr": 14, "pc": 15}
M = 0xFFFFFFFF
BASE = ("ldrsh ldrsb ldrh ldrb ldrd ldmia ldmdb ldm ldr strh strb strd stmia stmdb stm str push pop umull smull umlal smlal mul mla mls udiv sdiv ubfx sbfx bfi bfc "
        "uxth uxtb sxth sxtb clz rbit rev16 rev movw movt mov mvn addw add adc subw sub sbc rsb and orr orn eor bic lsl lsr asr ror cmp cmn tst teq nop bkpt cbz cbnz blx bl bx b "
        "tbb tbh it usat dsb isb dmb mrs msr cpsid cpsie").split()


PORT, AHEAD, REFILL = 2, 6, 2  # fetched ahead: at most 6 halfwords; there after a jump: 2


class Stop(Exception):
    pass


class Sim:
    def __init__(self, elf, objdump="arm-none-eabi-objdump", skip=()):
        """skip: sections to leave out, where two share an address"""
        self.now, self.io, self.hooks = 0, None, {}  # cycles since the start; io(address, value or None) answers for the registers; hooks: address -> function
        run = lambda *a: subprocess.run([objdump, *a, elf], capture_output=True, text=True, check=True).stdout
        self.sym, self.mem, self.code = {}, {}, {}
        for line in run("-t").splitlines():
            f = line.split()
            if len(f) > 4 and re.fullmatch("[0-9a-f]{8}", f[0]):
                self.sym[f[-1]] = int(f[0], 16)
        self.base, self.ram = 0x10000000, bytearray(0x1040000)
        off = False
        for line in run("-s").splitlines():
            off = line.split()[3].rstrip(":") in skip if line.startswith("Contents of section") else off
            if off:
                continue
            m = re.match(r" ([0-9a-f]{8}) ((?:[0-9a-f]{2,8} ?){1,4}) ", line)
            if m and int(m[1], 16) >= self.base:
                b, at = bytes.fromhex(m[2].replace(" ", "")), int(m[1], 16) - self.base
                self.ram[at:at + len(b)] = b
        self.text = {}
        for line in run("-d").splitlines():
            off = line.split()[3].rstrip(":") in skip if line.startswith("Disassembly of section") else off
            if off:
                continue
            m = re.match(r"\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(\S+)\s*([^@;<]*)", line)
            if m and m[3] != ".word" and m[3] != ".short":
                self.text[int(m[1], 16)] = (len(m[2].replace(" ", "")) // 2, m[3], m[4].strip())
        self.cond, self.fn = {}, {}
        for a, (n, op, _) in self.text.items():  # which condition an IT gives to what follows
            m = re.fullmatch("i(t[te]{0,3})", op)
            if m:
                c, p = self.text[a][2], a + n
                for k in m[1]:
                    self.cond[p] = c if k == "t" else {"eq": "ne", "ne": "eq", "cs": "cc", "hs": "lo", "cc": "cs", "lo": "hs", "mi": "pl", "pl": "mi", "vs": "vc", "vc": "vs", "hi": "ls",
                                                       "ls": "hi", "ge": "lt", "lt": "ge", "gt": "le", "le": "gt"}[c]
                    p += self.text[p][0]
        self.R, self.F = [0] * 16, {"N": 0, "Z": 0, "C": 0, "V": 0}
        self.hits = {}

    def rd(self, a, n):
        a -= self.base
        if a < 0 or a + n > len(self.ram):
            if self.io:
                return self.io(a + self.base, None)
            raise RuntimeError("read at %08x, pc %08x" % (a + self.base, self.R[15]))
        return int.from_bytes(self.ram[a:a + n], "little")

    def wr(self, a, v, n):
        a -= self.base
        if a < 0 or a + n > len(self.ram):
            if self.io:
                return self.io(a + self.base, v)
            raise RuntimeError("write at %08x, pc %08x" % (a + self.base, self.R[15]))
        self.ram[a:a + n] = (v & ((1 << 8 * n) - 1)).to_bytes(n, "little")

    # ---- each instruction becomes a Python function: returns the next address
    def make(self, at):
        size, op, args = self.text[at]
        nxt, full = at + size, op
        cond = self.cond.get(at)
        name = op.split(".")[0]
        if name.startswith("neg"):  # rsb with 0
            name, args = "rsb" + name[3:], args + ", #0"
        if not cond:
            m = re.fullmatch("b(" + "|".join(CC) + ")", name)
            if m and name != "bls" or name == "bls":
                cond, name = name[1:], "b"
        base = next((b for b in BASE if name == b or name == b + "s" or cond and name in (b + cond, b + "s" + cond, b + cond + "s")), None)
        if re.fullmatch("it[te]*", name):
            base = "it"
        if base is None:
            raise RuntimeError("unknown instruction %s %s at %x" % (op, args, at))
        rest = name[len(base):]
        flags = "s" in rest.replace(cond or "", "", 1) if base not in ("cmp", "cmn", "tst", "teq") else True
        L, a = [], [x.strip() for x in re.split(r",(?![^\[{]*[\]}])", args)] if args else []
        r = lambda x: "R[%d]" % REG[x] if x != "pc" else "%d" % (at + 4 & ~3)
        P = lambda s: L.append(s)
        meta = {"kind": "alu", "cyc": 1, "dst": None, "addr": set(), "size": size, "data": 0}

        def shifted(k):  # the last operand, from a[k] on, into y; the shifter's carry into k_
            x = a[k]
            if x.startswith("#"):
                P("y=%d" % (int(x[1:], 0) & M))
                P("k_=C")
                return
            sh = a[k + 1].split() if len(a) > k + 1 else None
            if not sh:
                P("y=%s;k_=C" % r(x))
                return
            shift(sh[0], r(x), sh[1])

        def shift(kind, x, by):
            n = by[1:] if by.startswith("#") else "(%s&255)" % r(by)
            P("x_=%s;n_=%s" % (x, n))
            if kind == "lsl":
                P("k_=(x_>>(32-n_)&1) if 0<n_<33 else (C if n_==0 else 0);y=x_<<n_&M if n_<32 else 0")
            elif kind == "lsr":
                P("k_=(x_>>(n_-1)&1) if n_ else C;y=x_>>n_")
            elif kind == "asr":
                P("x_=x_-(x_>>31<<32);k_=(x_>>(n_-1)&1) if n_ else C;y=x_>>min(n_,31)&M")
            elif kind == "ror":
                P("n_&=31;y=(x_>>n_|x_<<(32-n_))&M;k_=y>>31")
            else:
                raise RuntimeError("shift " + kind)

        def put(d, v="y"):
            meta["dst"] = REG[d]
            P("%s=%s" % ("R[%d]" % REG[d], v))

        def nz(c="k_"):
            if flags:
                P("N=y>>31;Z=y==0")
                if c:
                    P("C=%s" % c)

        def address(x):  # [rn, ...] -> address in e, and what is written back
            m = re.match(r"\[([^\]]*)\](!?)$", x)
            in_, wb = [z.strip() for z in m[1].split(",")], m[2]
            meta["addr"] = {REG[z] for z in in_ if z in REG}
            if len(in_) == 1:
                P("e=%s" % r(in_[0]))
            elif in_[1].startswith("#"):
                P("e=%s+%d&M" % (r(in_[0]), int(in_[1][1:], 0)))
            else:
                P("e=%s+(%s<<%s)&M" % (r(in_[0]), r(in_[1]), in_[2].split("#")[1] if len(in_) > 2 else 0))
                meta["reg"] = 1
            return in_[0], wb

        dst = (a[:1] or [None])[0]
        two = lambda: a if len(a) > 2 and not re.match("(lsl|lsr|asr|ror) ", a[2]) else [a[0]] + a  # op rd, rm = op rd, rd, rm
        if base in ("nop", "dsb", "isb", "dmb", "msr", "cpsid", "cpsie"):
            pass
        elif base == "mrs":
            put(a[0], "0")
        elif base == "it":
            meta["kind"] = "it"
        elif base in ("add", "addw", "sub", "subw", "rsb", "adc", "sbc", "cmp", "cmn"):
            if base in ("cmp", "cmn"):
                shifted(1)
                P("x=%s" % r(a[0]))
            else:
                a = two()
                shifted(2)
                P("x=%s" % r(a[1]))
            kind = {"addw": "add", "subw": "sub", "cmp": "sub", "cmn": "add"}.get(base, base)
            if kind == "rsb":
                P("x,y=y,x")
            if kind in ("sub", "rsb", "sbc"):
                P("y^=M")
            P("s=x+y+%s" % {"add": "0", "adc": "C", "sbc": "C"}.get(kind, "1"))
            if flags:
                P("z=s&M;N=z>>31;Z=z==0;C=s>>32;V=((x^z)&(y^z))>>31")
            if base not in ("cmp", "cmn"):
                put(a[0], "s&M")
        elif base in ("and", "orr", "orn", "eor", "bic", "tst", "teq"):
            if base in ("tst", "teq"):
                shifted(1)
                P("x=%s" % r(a[0]))
            else:
                a = two()
                shifted(2)
                P("x=%s" % r(a[1]))
            P("y=" + {"and": "x&y", "tst": "x&y", "orr": "x|y", "orn": "x|(y^M)", "eor": "x^y", "teq": "x^y", "bic": "x&~y"}[base])
            nz()
            if base not in ("tst", "teq"):
                put(a[0])
        elif base in ("mov", "mvn", "movw"):
            shifted(1)
            if base == "mvn":
                P("y^=M")
            nz()
            put(dst)
        elif base == "movt":
            put(dst, "%s&0xFFFF|%d" % (r(dst), int(a[1][1:], 0) << 16))
        elif base in ("lsl", "lsr", "asr", "ror"):
            a = a if len(a) > 2 else [a[0]] + a
            shift(base, r(a[1]), a[2])
            nz()
            put(a[0])
        elif base == "mul":
            a = a if len(a) > 2 else [a[0]] + a
            P("y=%s*%s&M" % (r(a[1]), r(a[2])))
            nz(None)
            put(a[0])
        elif base in ("mla", "mls"):
            meta["cyc"] = 2
            put(dst, "(%s%s%s*%s)&M" % (r(a[3]), "+" if base == "mla" else "-", r(a[1]), r(a[2])))
        elif base in ("umull", "smull", "umlal", "smlal"):
            meta["cyc"] = 4 if base[1:] == "mull" else 6
            sg = "(%s-(%s>>31<<32))" if base[0] == "s" else "(%s+0*%s)"
            P("s=%s*%s" % (sg % (r(a[2]), r(a[2])), sg % (r(a[3]), r(a[3]))))
            if base[2:] == "lal":
                P("s+=%s<<32|%s" % (r(a[1]), r(a[0])))
            P("%s=s&M;%s=s>>32&M" % (r(a[0]), r(a[1])))
        elif base in ("udiv", "sdiv"):
            a = a if len(a) > 2 else [a[0]] + a
            P("x=%s;y=%s" % (r(a[1]), r(a[2])))
            if base == "sdiv":
                P("x-=x>>31<<32;y-=y>>31<<32")
            P("q=(abs(x)//abs(y)) if y else 0;S.extra=min(12,2+q.bit_length()//3)")
            put(a[0], "(-q if (x<0)!=(y<0) else q)&M")
            meta["cyc"] = 0
        elif base in ("ubfx", "sbfx"):
            lo, w = int(a[2][1:], 0), int(a[3][1:], 0)
            P("y=%s>>%d&%d" % (r(a[1]), lo, (1 << w) - 1))
            if base == "sbfx":
                P("y=(y-(y>>%d<<%d))&M" % (w - 1, w))
            put(dst)
        elif base in ("bfi", "bfc"):
            k = 1 if base == "bfc" else 2
            lo, w = int(a[k][1:], 0), int(a[k + 1][1:], 0)
            m_ = ((1 << w) - 1) << lo
            put(dst, "%s&%d|%s" % (r(dst), ~m_ & M, "0" if base == "bfc" else "(%s<<%d&%d)" % (r(a[1]), lo, m_)))
        elif base in ("uxth", "uxtb", "sxth", "sxtb"):
            w = 16 if base[3] == "h" else 8
            if len(a) > 2:
                shifted(1)
            else:
                P("y=%s" % r(a[-1]))
            P("y&=%d" % ((1 << w) - 1))
            if base[0] == "s":
                P("y=(y-(y>>%d<<%d))&M" % (w - 1, w))
            put(dst)
        elif base == "clz":
            put(dst, "32-%s.bit_length()" % r(a[1]))
        elif base == "usat":
            shifted(2)
            put(dst, "0 if y>>31 else min(y,%d)" % ((1 << int(a[1][1:], 0)) - 1))
        elif base in ("rev", "rev16", "rbit"):
            P("y=%s" % r(a[1]))
            put(dst, {"rev": "int.from_bytes(y.to_bytes(4,'little'),'big')", "rev16": "((y&0xFF00FF)<<8|y>>8&0xFF00FF)", "rbit": "int('{:032b}'.format(y)[::-1],2)"}[base])
        elif base in ("ldr", "ldrh", "ldrb", "ldrsh", "ldrsb", "str", "strh", "strb", "ldrd", "strd"):
            pair, load = base.endswith("d") and base != "ld", base[0] == "l"
            k = 2 if pair else 1
            n = 4 if base in ("ldr", "str") or pair else 2 if base[-1] == "h" else 1
            if not a[k].startswith("["):  # a literal: objdump gives its address
                P("e=%d" % int(a[k], 16))
                rn, wb = "pc", ""
            else:
                rn, wb = address(a[k])
            if len(a) > k + 1:
                P("w_=e+%d&M" % int(a[k + 1][1:], 0))
            elif wb:
                P("w_=e")
            if load:
                P("y=S.rd(e,%d)" % n)
                if base[3:4] == "s":
                    P("y=(y-(y>>%d<<%d))&M" % (8 * n - 1, 8 * n))
                if pair:
                    P("y2=S.rd(e+4,4)")
            else:
                P("S.wr(e,%s,%d)" % (r(a[0]), n))
                if pair:
                    P("S.wr(e+4,%s,4)" % r(a[1]))
            post = len(a) > k + 1 or wb
            if post:
                P("R[%d]=w_" % REG[rn])
            if load:
                if a[0] == "pc":
                    P("return y&~1")
                else:
                    put(a[0])
                if pair:
                    P("R[%d]=y2" % REG[a[1]])
            meta.update(kind="pair" if pair else ("ldr" if load else "str"), cyc=3 if pair else 2 if load else (2 if meta.get("reg") else 1), data=2 if pair else 1, back=bool(post))
        elif base in ("push", "pop", "ldm", "ldmia", "ldmdb", "stm", "stmia", "stmdb"):
            regs, lst = [], a[-1].strip("{}").split(",")
            for z in lst:
                z = z.strip()
                if "-" in z:
                    p, q = z.split("-")
                    regs += range(REG[p], REG[q] + 1)
                else:
                    regs.append(REG[z])
            load = base[0] in "l" or base == "pop"
            rn, wb = (13, 1) if base in ("push", "pop") else (REG[a[0].rstrip("!")], a[0].endswith("!"))
            down = base in ("push", "stmdb", "ldmdb")
            P("e=R[%d]%s" % (rn, "-%d" % (4 * len(regs)) if down else ""))
            P("w_=e%s" % ("" if down else "+%d" % (4 * len(regs))))
            for i, q in enumerate(sorted(regs)):
                P(("t%d=S.rd(e+%d,4)" % (i, 4 * i)) if load else "S.wr(e+%d,R[%d],4)" % (4 * i, q))
            if wb:
                P("R[%d]=w_&M" % rn)
            jump = None
            for i, q in enumerate(sorted(regs)):
                if load:
                    if q == 15:
                        jump = i
                    else:
                        P("R[%d]=t%d" % (q, i))
            meta.update(kind="many", cyc=1 + len(regs), data=len(regs))
            if jump is not None:
                P("return t%d&~1" % jump)
        elif base in ("tbb", "tbh"):  # a table of jumps behind the instruction
            wide = base == "tbh"
            meta.update(kind="branch", data=1)
            P("return %d+2*S.rd(%d+%s%s,%d)" % (at + 4, at + 4, r(a[0].strip("[]").split(",")[1].strip()), "*2" if wide else "", 1 + wide))
        elif base in ("b", "bl", "bx", "blx", "cbz", "cbnz"):
            meta["kind"] = "branch"
            if base in ("bl", "blx"):
                P("R[14]=%d" % (nxt | 1))
            to = r(a[0]) + "&~1" if a[-1] in REG else str(int(a[-1], 16))
            if base in ("cbz", "cbnz"):
                P("if %s%s0: return %s" % (r(a[0]), "==" if base == "cbz" else "!=", to))
            else:
                P("return " + to)
        else:
            raise RuntimeError("no rule for %s %s" % (op, args))
        names = "N,Z,C,V"
        body = [";".join("%s=F['%s']" % (f, f) for f in "NZCV")]
        inner = []
        writes = flags and base not in ("b", "bl", "bx", "cbz", "cbnz")
        for s in L:
            inner.append(s)
        if writes:
            inner.append(";".join("F['%s']=int(%s)" % (f, f) for f in "NZCV"))
        if dst == "pc" and base in ("mov", "add"):
            inner.append("return R[15]&~1")
            meta["kind"] = "branch"
        if cond and base != "it":
            body.append("if %s:" % CC[cond])
            body += ["  " + s for s in inner] or ["  pass"]
            body.append("else: S.skip=1")
        else:
            body += inner
        body.append("return %d" % nxt)
        env = {"R": self.R, "F": self.F, "S": self, "M": M}
        exec("def f():\n " + "\n ".join(body), env)
        return env["f"], meta, nxt

    def call(self, name, *args, sp=0x1103F000, limit=3000000):
        """-> r0. self.cycles, self.bus and self.count hold what it took; self.hits the cycles by address."""
        R = self.R
        for i, v in enumerate(args[:4]):
            R[i] = v & M
        sp -= 4 * max(0, len(args) - 4)
        for i, v in enumerate(args[4:]):
            self.wr(sp + 4 * i, v, 4)
        R[13], R[14] = sp, 0xFFFFFFFF
        pc = self.sym[name] & ~1 if isinstance(name, str) else name
        cyc = bus = n = half = 0
        last = None  # the load before
        ahead, wait, owe = REFILL, 0, 0  # halfwords fetched, cycles lost, port cycles still taken by data
        prev16 = 0
        hits = self.hits
        fn = self.fn
        while pc != 0xFFFFFFFE:
            if pc in self.hooks:
                self.hooks[pc]()
                pc = R[14] & ~1
                continue
            if pc not in fn:
                fn[pc] = self.make(pc)
            f, meta, nxt = fn[pc]
            R[15], self.skip, self.extra = pc, 0, 0
            to = f()
            k, c = meta["kind"], meta["cyc"] + self.extra
            if self.skip:
                c, k = 1, "alu"
            elif k == "ldr" or k == "str":
                if last is not None and last not in meta["addr"]:
                    c -= 1 if c > 1 else 0
                bus += 1
            elif k == "it":
                c = 0 if prev16 else 1
            else:
                bus += meta["data"]
            last = meta["dst"] if k == "ldr" and not meta.get("back") and not self.skip else None
            if to != nxt:
                c += 2 if k == "branch" else 3
            prev16 = meta["size"] == 2
            need = meta["size"] // 2
            while ahead < need:  # nothing to do before the instruction is there
                wait += 1
                if owe:
                    owe -= 1
                else:
                    ahead += 2
            ahead -= need
            owe += PORT * (meta["data"] if not self.skip else 0)
            for _ in range(c):
                if owe:
                    owe -= 1
                elif ahead <= AHEAD - 2:
                    ahead += 2
            if to != nxt:
                ahead = REFILL
            half += meta["size"] // 2
            cyc += c
            self.now += c
            hits[pc] = hits.get(pc, 0) + c
            n += 1
            if n > limit:
                raise RuntimeError("it does not end")
            pc = to
        self.cycles, self.bus, self.count, self.port = cyc, bus + (half + 1) // 2, n, cyc + wait
        return R[0]
