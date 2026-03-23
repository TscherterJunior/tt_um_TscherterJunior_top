# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from cocotb.triggers import ReadWrite


import random
import math

def generate_gcd_test_cases(num_cases=256, min_val=1, max_val=255):
    test_cases = set()

    # 1 and small numbers
    for i in range(1, 6):
        for j in range(1, 6):
            test_cases.add((i, j))

    # Powers of 2
    powers_of_2 = [2**i for i in range(1, 9) if 2**i <= max_val]
    for a in powers_of_2:
        for b in powers_of_2:
            test_cases.add((a, b))

    # Prime numbers
    def primes_upto(n):
        sieve = [True] * (n+1)
        sieve[0:2] = [False, False]
        for i in range(2, int(n**0.5)+1):
            if sieve[i]:
                sieve[i*i:n+1:i] = [False]*len(range(i*i, n+1, i))
        return [p for p, is_prime in enumerate(sieve) if is_prime]

    primes = [p for p in primes_upto(max_val) if p >= 2]
    for _ in range(10):
        a, b = random.sample(primes, 2)
        test_cases.add((a, b))

    while len(test_cases) < num_cases:
        # Numbers with common factors
        if random.choice([True, False]):
            factor = random.randint(2, 12)
            a = factor * random.randint(1, 20)
            b = factor * random.randint(1, 20)
            a, b = min(a, max_val), min(b, max_val)
            test_cases.add((a, b))

        # Random coprime numbers
        else:
            a = random.randint(min_val, max_val)
            b = random.randint(min_val, max_val)
            if math.gcd(a, b) == 1:
                test_cases.add((a, b))

    return sorted(test_cases)

def split_byte(x, p):
    x &= 0xFF
    p = (p & 1) << 3
    return ((x >> 7) << 4) | p | ((x >> 4) & 7), ((x >> 3 & 1) << 4) | p | (x & 7)

def signed_overflow_add(a, b):
    r = (a + b) & 0xFF
    return ((a ^ r) & (b ^ r) & 0x80) != 0

def signed_overflow_sub(a, b):
    r = (a - b) & 0xFF
    return ((a ^ b) & (a ^ r) & 0x80) != 0

# -----------------------------------------------------------------------------------
# Tests all instructions in isolation
# -----------------------------------------------------------------------------------



# Opcode , alu operation, flag 1, flag 0
alu_ops = [
    [0b0010_0001, lambda x,y : (x+y) % 256, lambda x,y : (x + y) % 256 < x,                 signed_overflow_add     , "ADD"],
    [0b0011_0001, lambda x,y : (x-y) % 256, lambda x,y : not x >= y,                        signed_overflow_sub     , "SUB"],

    [0b0111_0001, lambda x,y : x ^ y,       lambda x,y : bin(x ^ y).count("1") % 2 == 0,    lambda x,y : not x ^ y  , "XOR"],
    [0b1100_0001, lambda x,y : x & y,       lambda x,y : bin(x & y).count("1") % 2 == 0,    lambda x,y : not x & y  , "AND"],
    [0b1101_0001, lambda x,y : x | y,       lambda x,y : bin(x | y).count("1") % 2 == 0,    lambda x,y : not x | y  , "OR"],

    [0b1110_0001, lambda x,y : (x << y) & 0b1111_1111,      lambda x,y : (x << y) & 0b1000_0000 != 0,       lambda x,y : not (x << y) & 0b1111_1111 , "SLL"],
    [0b1111_0001, lambda x,y : (x >> y) & 0b1111_1111,      lambda x,y : (x >> y) & 0b1000_0000 != 0,       lambda x,y : not (x >> y) & 0b1111_1111 , "SRL"],
]

async def bruteforce_alu_op(dut, op):
    dut._log.info(f"Running Brutforce of instruction: {op[4]}")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    await ReadWrite()
    
    assert dut.uio_oe.value == 0b1111_1111
    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0000

    # set address
    dut.ui_in.value = 0b1010_0000

    await ReadWrite()
    assert dut.uio_oe.value == 0b1111_1111
    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0000

    await step()

    assert dut.uo_out.value == 0b0010_0000
    assert dut.uio_out.value == 0b0000_0000

    dut.ui_in.value = 0b1010_0101

    await step()

    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0001

    dut.ui_in.value = 0b1001_0010

    await step()

    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_010
    

    for i in range(256):

        #print("Working on iteration: ", i, end="\r")
        
        for j in range(256):

            dut.ui_in.value = 0b1010_0010
            await step()
            dut.ui_in.value = i
            await step()

            dut.ui_in.value = 0b1010_1010
            await step()
            dut.ui_in.value = j
            await step()

            dut.ui_in.value = op[0]
            await step()

            dut.ui_in.value = 0b1011_0010
            await step()
            dut.ui_in.value = 0b0000_0000

            assert dut.uio_out.value == 0b1010_0101
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0100_0001

            await step()

            assert dut.uio_out.value == op[1](i,j)
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0110_0001
            assert bool(int(dut.uo_out.value) & 0b0000_0100) == op[3](i,j)
            assert bool(int(dut.uo_out.value) & 0b0000_1000) == op[2](i,j)

            #well[(int(dut.uo_out.value) & 0b0000_0100) >> 2 | ((int(dut.uo_out.value) & 0b0000_1000) >> 2)] = (i,j) if not well[(int(dut.uo_out.value) & 0b0000_0100) >> 2 | ((int(dut.uo_out.value) & 0b0000_1000) >> 2)] else well[(int(dut.uo_out.value) & 0b0000_0100) >> 2 | ((int(dut.uo_out.value) & 0b0000_1000) >> 2)]

            await step(2)
            #break
        #break

    #print(well)
    await step()

    dut._log.info(f"End of Brutforce of instruction: {op[4]}")

async def setflags(dut, flags):

    #combs = [(0, 0), (1, 127), (1, 255), (128, 128)]
    combs = [(0, 0), (1, 255), (1, 127), (128, 128)]

    idx = flags[0] | (flags[1] << 1)

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    dut.ui_in.value = 0b1010_0010
    await step()
    dut.ui_in.value = combs[idx][0]
    await step()


    dut.ui_in.value = 0b1010_1010
    await step()
    dut.ui_in.value = combs[idx][1]
    await step()

    dut.ui_in.value = 0b0010_0001
    await step()

    #assert bool(int(dut.uo_out.value) & 0b0000_0100) == flags[0]
    #assert bool(int(dut.uo_out.value) & 0b0000_1000) == flags[1]

    assert bool(int(dut.uo_out.value) & 0b0000_0100) == flags[1]
    assert bool(int(dut.uo_out.value) & 0b0000_1000) == flags[0]

#@cocotb.test()
async def ALU_test(dut):
    for x in alu_ops:
        await bruteforce_alu_op(dut,x)

#@cocotb.test()
async def add_imediate_test(dut):
    dut._log.info(f"Running Brutforce of instruction: ADD Imediate")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    await ReadWrite()
    
    assert dut.uio_oe.value == 0b1111_1111
    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0000

    # set address
    dut.ui_in.value = 0b1010_0000

    await ReadWrite()
    assert dut.uio_oe.value == 0b1111_1111
    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0000

    await step()

    assert dut.uo_out.value == 0b0010_0000
    assert dut.uio_out.value == 0b0000_0000

    dut.ui_in.value = 0b1010_0101

    await step()

    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_0001

    dut.ui_in.value = 0b1001_0010

    await step()

    assert dut.uo_out.value == 0b0000_0010
    assert dut.uio_out.value == 0b0000_010
    

    for i in range(256):

        #print("Working on iteration: ", i, end="\r")
        
        for j in range(16):

            dut.ui_in.value = 0b1010_0010
            await step()
            dut.ui_in.value = i
            await step()

            dut.ui_in.value = 0b1010_1010
            await step()
            dut.ui_in.value = i
            await step()

            dut.ui_in.value = ((j & (0b1000)) << 1) | (j & (0b0111))
            await step()

            dut.ui_in.value = 0b1011_0010
            await step()
            dut.ui_in.value = 0b0000_0000

            assert dut.uio_out.value == 0b1010_0101
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0100_0001

            await step()

            assert dut.uio_out.value == (lambda x,y : (x+y) % 256)(i,j)
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0110_0001
            assert bool(int(dut.uo_out.value) & 0b0000_0100) == signed_overflow_add(i,j)
            assert bool(int(dut.uo_out.value) & 0b0000_1000) == (lambda x,y : (x + y) % 256 < x)(i,j)

            #well[(int(dut.uo_out.value) & 0b0000_0100) >> 2 | (int(dut.uo_out.value) & 0b0000_1000 >> 2)] = True

            await step(2)

            dut.ui_in.value = ((j & (0b1000)) << 1) | (j & (0b0111)) | (0b1000)
            await step()

            dut.ui_in.value = 0b1011_1010
            await step()
            dut.ui_in.value = 0b0000_0000

            assert dut.uio_out.value == 0b1010_0101
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0100_0001

            await step()

            assert dut.uio_out.value == (lambda x,y : (x+y) % 256)(i,j)
            assert int(dut.uo_out.value) & 0b1110_0011 == 0b0110_0001
            assert bool(int(dut.uo_out.value) & 0b0000_0100) == signed_overflow_add(i,j)
            assert bool(int(dut.uo_out.value) & 0b0000_1000) == (lambda x,y : (x + y) % 256 < x)(i,j)

            await step(2)
            #break
        #break


    await step()
    #print(well)

    dut._log.info(f"End of Brutforce of instruction: Add Imediate")

#@cocotb.test()
async def decide(dut):
    dut._log.info(f"Testing Decide Op")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    await ReadWrite()

    try:
        for i in range(16):
            for j in range(4):

                #print("i: ",i, " j: ",j)

                # Set flags
                await setflags(dut, [[False, False], [False, True], [True, False], [True, True]][j])

                dut.ui_in.value = 0b0100_0000 | i
                await step()

                expected = False

                if(j == 0 and i & 0b1000): expected = True
                elif(j == 1  and i & 0b0100) : expected = True
                elif(j == 2  and i & 0b0010) : expected = True
                elif(j == 3  and i & 0b0001) : expected = True

                assert bool(int(dut.uo_out.value) & 0b0000_0100) == expected
                assert bool(int(dut.uo_out.value) & 0b0000_1000) == expected
    finally:
        await step()

#@cocotb.test()
async def compare(dut):
    dut._log.info(f"Testing Compare Op")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    await ReadWrite()

    try:
        for i in range(255):

            #print("Working on iteration: ", i, end="\r")

            for j in range(255):
                for k in range(8):

                    #print(i, j, k)

                    dut.ui_in.value = 0b1010_0010
                    await step()
                    dut.ui_in.value = i
                    await step()

                    dut.ui_in.value = 0b1010_1010
                    await step()
                    dut.ui_in.value = j
                    await step()

                    sufix = (k & 0b0011) | ((k & 0b0100) << 1)

                    dut.ui_in.value = 0b0101_0000 | sufix

                    await step()

                    a = i & 0xFF
                    b = j & 0xFF

                    sa = a if a < 128 else a - 256
                    sb = b if b < 128 else b - 256

                    instruction = sufix

                    signed_expected = False
                    unsigned_expected = False

                    if(not sufix & 0b1000):
                        b,sb = 0, 0

                    if(a > b and sufix & 0b0010): unsigned_expected = True
                    if(sa > sb and sufix & 0b0010): signed_expected = True

                    if(a == b and sufix & 0b0001): unsigned_expected,signed_expected = True, True

                    assert bool(int(dut.uo_out.value) & 0b0000_0100) == unsigned_expected
                    assert bool(int(dut.uo_out.value) & 0b0000_1000) == signed_expected
    finally:
        await step()

#@cocotb.test()
async def mem_load_store(dut):
    dut._log.info(f"Testing Memory Store and Load Ops")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    async def full_imediate(im, d = dut):
        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = 0b0111_0000                         # zero acc0
        await step()

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = 0b0111_1001                         # zero acc1
        await step()

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = 0b0000_1100                         # acc1 = 4
        await step()

        uper,lower = split_byte(im,0)                       # the imediates we use

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = uper                                # acc0 = upper
        await step()

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = 0b1110_0001                         # acc0 << acc1
        await step()

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = lower                               # acc0 += lower
        await step()

        assert int(d.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
        d.ui_in.value = 0b0100_0000                          # clear flags for convenience sake
        await step()


    await ReadWrite()

    try: 
        for i in range(2,8):
            for j in range(256):

                #print("Using register: ", i," Working on iteration: ", j, end="\r")

                for k in range(256):
                    # construct address in acc 0 using addi/shift
                    # move address to address reg
                    # load form memory into acc01 using address
                    # write to memory from acc01 using address

                    await full_imediate(j)

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1001_0000 | i       # move to reg
                    await step()

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1010_0000 | i        # load to acc0 using reg as address
                    await step()                    

                    assert dut.uo_out.value == 0b0010_0000  # load state
                    assert dut.uio_out.value == j           # check address
                    dut.ui_in.value = k                     # value
                    await step()

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1011_0000 | i        # store from acc0 using reg as address
                    await step()           

                    assert dut.uo_out.value == 0b0100_0001  # store address
                    assert dut.uio_out.value == j           # correct address
                    await step()                                        

                    assert dut.uo_out.value == 0b0110_0001  # store data
                    assert dut.uio_out.value == k           # correct data
                    await step()                  

                    # also do it for acc 0
                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1010_1000 | i        # load to acc1 using reg as address
                    await step()                    

                    assert dut.uo_out.value == 0b0010_0000  # load state
                    assert dut.uio_out.value == j           # check address
                    dut.ui_in.value = k                     # value
                    await step()

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1011_1000 | i        # store from acc1 using reg as address
                    await step()           

                    assert dut.uo_out.value == 0b0100_0001  # store address
                    assert dut.uio_out.value == j           # correct address
                    await step()                                        

                    assert dut.uo_out.value == 0b0110_0001  # store data
                    assert dut.uio_out.value == k           # correct data
                    await step()       


        for i in range(0,1):
            for j in range(256):

                #print("Using register: ", i," Working on iteration: ", j, end="\r")

                # construct address in acc 0 using addi/shift
                # move address to address reg
                # load form memory into acc01 using address
                # write to memory from acc01 using address

                await full_imediate(j)

                # assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                # dut.ui_in.value = 0b1001_0000 | i       # move to reg
                # await step()

                assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                dut.ui_in.value = 0b1010_0000 | i        # load to acc0 using reg as address
                await step()                    

                assert dut.uo_out.value == 0b0010_0000  # load state
                assert dut.uio_out.value == j           # check address
                dut.ui_in.value = j                     # value
                await step()

                assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                dut.ui_in.value = 0b1011_0000 | i        # store from acc0 using reg as address
                await step()           

                assert dut.uo_out.value == 0b0100_0001  # store address
                assert dut.uio_out.value == j           # correct address
                await step()                                        

                assert dut.uo_out.value == 0b0110_0001  # store data
                assert dut.uio_out.value == j           # correct data
                await step()                  

                # also do it for acc 0
                await full_imediate(j)

                assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                dut.ui_in.value = 0b1001_0000 | i       # move to reg
                await step()


                assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                dut.ui_in.value = 0b1010_1000 | i        # load to acc1 using reg as address
                await step()                    

                assert dut.uo_out.value == 0b0010_0000  # load state
                assert dut.uio_out.value == j           # check address
                dut.ui_in.value = j                     # value
                await step()

                assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                dut.ui_in.value = 0b1011_1000 | i        # store from acc1 using reg as address
                await step()           

                assert dut.uo_out.value == 0b0100_0001  # store address
                assert dut.uio_out.value == j           # correct address
                await step()                                        

                assert dut.uo_out.value == 0b0110_0001  # store data
                assert dut.uio_out.value == j           # correct data
                await step()
    
    finally:
        await step()

#@cocotb.test()
async def reg_load_strore(dut):
    dut._log.info(f"Testing Register Store and Load Ops")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    try:
        for i in range(2):
            for j in range(256):

                dut.ui_in.value = 0b1010_0010 | (i << 3)
                await step()
                dut.ui_in.value = j
                await step()

                for k in range(8):
                    if (k == i): continue

                    dut.ui_in.value = 0b1001_0000 | (i << 3) | k
                    await step()

                    dut.ui_in.value = 0b0111_0000 | (i << 3)                         # zero acc0
                    await step()

                    assert int(dut.uo_out.value) & 0b1111_0011 == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b0100_0000                          # clear flags for convenience sake
                    await step()                    

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1011_0000 | (i << 3)        # store from acc1 using reg as address
                    await step()           

                    assert dut.uo_out.value == 0b0100_0001  # store address
                    await step()                                        

                    assert dut.uo_out.value == 0b0110_0001  # store data
                    assert dut.uio_out.value == 0           # correct data
                    await step()

                    dut.ui_in.value = 0b1000_0000 | (i << 3) | k
                    await step()

                    assert dut.uo_out.value == 0b0000_0010  # instruction fetch
                    dut.ui_in.value = 0b1011_0000 | (i << 3)        # store from acc1 using reg as address
                    await step()           

                    assert dut.uo_out.value == 0b0100_0001  # store address
                    await step()                                        

                    assert dut.uo_out.value == 0b0110_0001  # store data
                    assert dut.uio_out.value == j           # correct data
                    await step()

    finally:
        await step()

#@cocotb.test()
async def ip_roundtiro(dut):
    dut._log.info(f"Testing Instruction Pointer Wraparound")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    try:
        dut.ui_in.value = 0b0000_0000
        for i in range(256*4):
            assert dut.uo_out.value == 0b0000_0010
            assert dut.uio_out.value == i % 256
            await step()

    finally:
        await step()

#@cocotb.test()
async def jump_unpaged(dut):
    dut._log.info(f"Testing Unpaged Jumps")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    expected_ip = 0

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    try:
        for i in range(7):
            for j in range(256):

                #print("Using register: ", i," Working on iteration: ", j, end="\r")

                for k in range(256):
                    # set flags to 11
                    # load j into acc0
                    # load k into acc1
                    # move acc0 into reg7
                    # move acc1 into regi
                    # jump to j = acc0 = reg7
                    # jump to k = acc1 = regi
                    # set flags to 00
                    # don't jump to j = acc0 = reg7

                    # DCD 1111
                    assert dut.uo_out.value == 0b0000_0010 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b0100_1111
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    # LDM 0 111
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b1010_0111
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    assert dut.uo_out.value == 0b0010_1100 
                    #assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = j
                    await step()

                    # LDM 1 111
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b1010_1111
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    assert dut.uo_out.value == 0b0010_1100 
                    #assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = k
                    await step()

                    # STR 0 111
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b1001_0111
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    # STR 1 i
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b1001_1000 | i
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    # Jmp 0 7
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b0110_0111
                    await step()
                    expected_ip = j

                    # Jmp 0 i
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b0110_0000 | i
                    await step()
                    expected_ip = k

                    # DCD 0000
                    assert dut.uo_out.value == 0b0000_1110 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b0100_0000
                    await step()
                    expected_ip = (expected_ip + 1) % 256

                    # Jmp 0 7
                    assert dut.uo_out.value == 0b0000_0010 
                    assert dut.uio_out.value == expected_ip
                    dut.ui_in.value = 0b0110_0111
                    await step()
                    expected_ip = (expected_ip + 1) % 256



    finally:
        await step()

#@cocotb.test()
async def jump_paged(dut):
    dut._log.info(f"Testing Unpaged Jumps")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    expected_ip = 0

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    try:
        # set flags to 11
        # jump paged to reg7 reg7
        # set flags to 00
        # don't jum paged to reg7 reg7
        # acc0 += 1
        # set flags to 00
        # move acc0 to reg7
        for i in range(256*2):

            # DCD 1111
            assert dut.uo_out.value == 0b0000_0010 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0100_1111
            await step()
            expected_ip = (expected_ip + 1) % 256     

            # jmp 1 reg7            
            assert dut.uo_out.value == 0b0000_1110 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0110_1111
            await step()
            expected_ip = i  % 256    

            assert dut.uo_out.value == 0b1000_1111
            assert dut.uio_out.value == 0b1111_1111
            await step()

            assert dut.uo_out.value == 0b1010_1111
            assert dut.uio_out.value == expected_ip
            await step()

            # DCD 0000
            assert dut.uo_out.value == 0b0000_1110 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0100_0000
            await step()
            expected_ip = (expected_ip + 1) % 256

            # jmp 1 reg7            
            assert dut.uo_out.value == 0b0000_0010 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0110_1111
            await step()
            expected_ip = (expected_ip + 1) % 256

            # addi 0 0001   
            assert dut.uo_out.value == 0b0000_0010 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0000_0001
            await step()
            expected_ip = (expected_ip + 1) % 256    

            # DCD 0000
            #assert dut.uo_out.value == 0b0000_1110 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b0100_0000
            await step()
            expected_ip = (expected_ip + 1) % 256 

            # str 0 7 
            assert dut.uo_out.value == 0b0000_0010 
            assert dut.uio_out.value == expected_ip
            dut.ui_in.value = 0b1001_0111
            await step()
            expected_ip = (expected_ip + 1) % 256              
               
    finally:
        await step()

# ------------------------------------------------------------------------------------
# Run programs
# ------------------------------------------------------------------------------------

async def run_prog(dut, inst_mem, data_mem, mmio_stream = [], prog_name = "Stuff", runtime_bound = 100_000, disasembly = [[]]):
    dut._log.info(f"Running program {prog_name}")

    # Set the clock period to 10 us (100 KHz)
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())

    # Reset
    dut._log.info("Reset CPU")
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1

    dut._log.info("Start of test")
    # We will load the acc value from virtmem

    async def step(num = 1,d = dut):
        await ClockCycles(d.clk, num)
        await ReadWrite()
        assert dut.uio_oe.value == 0b1111_1111

    inst_page = 0
    data_page = 0

    mmio_idx  = 0
    cycle = 0

    for i in range(runtime_bound):
        cpu_status = int(dut.uo_out.value)

        cpu_state = (cpu_status >> 5) & 0b0111
        cpu_flags = [bool(cpu_status & 0b0100), bool(cpu_status & 0b1000)]

        en_instr = bool(cpu_status & 0b0010)
        en_write = bool(cpu_status & 0b0001)

        address = dut.uio_out.value

        if en_instr:
            if not en_write:
                #print(inst_page, int(address))
                instr_val = inst_mem[inst_page][address]
                # Print both machine code and disassembly
                try:
                    disasm_str = disasembly[inst_page][address]
                except IndexError:
                    disasm_str = "<unknown>"
                #dut._log.info(f"[Cycle {cycle}] FETCH: Inst Page={inst_page}, Addr={address}, Flags={cpu_flags}, "
                #            f"Instr=0b{(instr_val >> 4):04b}_{instr_val & 0xF:04b} ({disasm_str})")
                dut.ui_in.value = instr_val
                await step()
                cycle += 1
            else:
                assert address == 0xFF
                await step()
                data = dut.uio_out.value
                # dut._log.info(f"[Cycle {cycle-1}] INST PAGE SWITCH: old={inst_page} -> new={data}")
                inst_page = data
                await step()
        else:
            if not en_write:
                if address == 254:
                    # dut._log.info(f"[Cycle {cycle-1}] MMIO READ: returning {mmio_stream[mmio_idx]} at MMIO idx={mmio_idx}")
                    dut.ui_in.value = mmio_stream[mmio_idx]
                    mmio_idx += 1
                else:
                    # dut._log.info(f"[Cycle {cycle-1}] DATA READ: Page={data_page}, Addr={address}, Value={data_mem[data_page][address]}")
                    dut.ui_in.value = data_mem[data_page][address]
                await step()
            else:
                await step()
                data = dut.uio_out.value
                if address == 0xFF:
                    # dut._log.info(f"[Cycle {cycle-1}] DATA PAGE SWITCH: old={data_page} -> new={data}")
                    data_page = data
                elif address == 254:
                    # dut._log.info(f"[Cycle {cycle-1}] HALT / RETURN DATA: {data}")
                    return data
                else:
                    # dut._log.info(f"[Cycle {cycle-1}] DATA WRITE: Page={data_page}, Addr={address}, Value={data}")
                    data_mem[data_page][address] = data
                await step()

    assert False, "Runtime Bound Exceeded"

    







@cocotb.test()
async def Euclids_Algo(dut):

    asm = [[
    # ===== prelude: load addresses into R3–R7 =====
    "XOR A0, R0",
    "LDM A1, R0",
    "STR A1, R3",

    "ADI A0, 1",
    "LDM A1, R0",
    "STR A1, R4",

    "ADI A0, 1",
    "LDM A1, R0",
    "STR A1, R5",

    "ADI A0, 1",
    "LDM A1, R0",
    "STR A1, R6",

    "ADI A0, 1",
    "LDM A1, R0",
    "STR A1, R7",

    # ===== start ===== 15
    "LDM A0, R3",
    "LDM A1, R3",

    # ===== loop ===== 17
    "CMP 0b1001",
    "JMP 0, R5",

    "CMP 0b1010",
    "JMP 0, R6",

    "XOR A0, R1",
    "XOR A1, R0",
    "XOR A0, R1",

    # ===== noswap ===== 24
    "SUB A0, R1",
    "DCD 0b1111",

    "JMP 0, R7",

    # ===== out ===== 27
    "STM A0, R3"
    ]]
    
    inst_mem = [[
    0b0111_0000,
    0b1010_1000,
    0b1001_1011,
    0b0000_0001,
    0b1010_1000,
    0b1001_1100,
    0b0000_0001,
    0b1010_1000,
    0b1001_1101,
    0b0000_0001,
    0b1010_1000,
    0b1001_1110,
    0b0000_0001,
    0b1010_1000,
    0b1001_1111,
    0b1010_0011,
    0b1010_1011,
    0b0101_1001,
    0b0110_0101,
    0b0101_1010,
    0b0110_0110,
    0b0111_0001,
    0b0111_1000,
    0b0111_0001,
    0b0011_0001,
    0b0100_1111,
    0b0110_0111,
    0b1011_0011,
    ]] 

    #            R3   R4  R5  R6, R7
    data_mem = [[254, 42, 27, 24, 17 ]]

    out = await run_prog(dut, inst_mem, data_mem, mmio_stream= [7*3*5, 7*9*2], prog_name="Euclids Algo", disasembly=asm)
    assert out == 7*3

    out = await run_prog(dut, inst_mem, data_mem, mmio_stream= [7*9*2,7*3*5], prog_name="Euclids Algo", disasembly=asm)
    assert out == 7*3
    
    out = await run_prog(dut, inst_mem, data_mem, mmio_stream= [128,4], prog_name="Euclids Algo", disasembly=asm)
    assert out == 4
    
    def gcd(a, b):
        while b != 0:
            a, b = b, a % b
        return a

    test_cases = generate_gcd_test_cases()

    for t in test_cases:
        if(t[0] == 0 or t[1] == 0): continue
        out = await run_prog(dut, inst_mem, data_mem, mmio_stream= t, prog_name="Euclids Algo", disasembly=asm, runtime_bound=256*30)
        assert out == gcd(t[0], t[1])