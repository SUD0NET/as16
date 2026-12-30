# SPDX-FileCopyrightText: © 2025 Project Template Contributors
# SPDX-License-Identifier: Apache-2.0
import os
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge
from cocotb_tools.runner import get_results, get_runner

NOP = 0xE000  # predicate is never true

async def reset(dut, data=NOP):
    dut.datain.value = data
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1  # released away from sampling edge

@cocotb.test()
async def test_noop_counts(dut):
    """Data bus held at NOP (the bench test): address just counts."""
    cocotb.start_soon(Clock(dut.clk, 40, "ns").start())  # 25 MHz
    await reset(dut)
    for expected in range(300):
        assert int(dut.address.value) == expected
        assert int(dut.rnw.value) == 1
        assert int(dut.data_oe.value) == 0
        assert int(dut.dirs_ok.value) == 1
        await FallingEdge(dut.clk)

def build_program():
    words = []
    def emit(*w):
        words.extend(w)
    emit(0xD001, 0x1234)  # LD  r1,#1234
    emit(0xD002, 0x1111)  # LD  r2,#1111
    emit(0xC121)          # ADD r1,r2	-> 2345
    emit(0xD701, 0x0100)  # STO r1,[0100]
    emit(0xD803, 0x0100)  # LD  r3,[0100]
    emit(0xD403, 0xFFFF)  # XOR r3,#FFFF	-> DCBA
    emit(0xD703, 0x0101)  # STO r3,[0101]
    emit(0xD203, 0x00FF)  # AND r3,#00FF	-> 00BA
    emit(0xD303, 0x8000)  # OR  r3,#8000	-> 80BA
    emit(0xC534)          # ROR r4,r3	-> 405D
    emit(0xD704, 0x0102)  # STO r4,[0102]
    emit(0xD005, 0xFFFF)  # LD  r5,#FFFF
    emit(0xD105, 0x0001)  # ADD r5,#1	-> 0, carry set
    emit(0xD606, 0x0000)  # ADC r6,#0	-> 0001
    emit(0xD706, 0x0103)  # STO r6,[0103]
    emit(0xD007, 0x0003)  # LD  r7,#3
    loop = len(words)
    emit(0xD108, 0x0002)  # ADD r8,#2
    emit(0xD107, 0xFFFF)  # ADD r7,#-1
    emit(0xB00F, loop)    # if not zero: LD pc,#loop
    emit(0xD708, 0x0104)  # STO r8,[0104]    -> 0006
    halt = len(words)
    emit(0xD00F, halt)    # LD  pc,#halt
    return words, halt

@cocotb.test()
async def test_program(dut):
    """Loads, stores, ALU ops, carry and conditional loop."""
    words, halt = build_program()
    mem = dict(enumerate(words))
    writes = []
    cocotb.start_soon(Clock(dut.clk, 40, "ns").start())
    await reset(dut, mem[0])
    # memory model: act mid-cycle, when address and rnw are stable
    for _ in range(600):
        addr = int(dut.address.value)
        if int(dut.rnw.value):
            assert int(dut.data_oe.value) == 0, "CPU drives bus during read"
            dut.datain.value = mem.get(addr, NOP)
        else:
            assert int(dut.data_oe.value) == 0xFFFF, "data pins off during write"
            mem[addr] = int(dut.dataout.value)
            writes.append((addr, mem[addr]))
        await FallingEdge(dut.clk)
    expected = [(0x100, 0x2345), (0x101, 0xDCBA), (0x102, 0x405D),
                (0x103, 0x0001), (0x104, 0x0006)]
    assert writes == expected, [(hex(a), hex(d)) for a, d in writes]
    assert halt <= int(dut.address.value) <= halt + 2, "not in the halt loop"

if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    src = here.parent / "src"
    runner = get_runner(os.getenv("SIM", "icarus"))
    runner.build(
        sources=[here / "tb_as16.v", src / "chip_core.sv", src / "as16.v"],
        hdl_toplevel="tb_as16",
        build_args=["-g2012"] if os.getenv("SIM", "icarus") == "icarus" else [],
        build_dir=here / "sim_build_as16",
        timescale=("1ns", "1ps"),
        always=True,
    )
    xml = runner.test(hdl_toplevel="tb_as16", test_module="test_as16",
                      build_dir=here / "sim_build_as16", test_dir=here)
    total, failed = get_results(xml)
    sys.exit(1 if failed or not total else 0)