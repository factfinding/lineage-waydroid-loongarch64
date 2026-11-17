
gap.bin:     file format binary


Disassembly of section .data:

00007ffc19469e00 <.data>:
    7ffc19469e00:	2c030169 	vld         	$vr9, $a7, 192
    7ffc19469e04:	2c03416a 	vld         	$vr10, $a7, 208
    7ffc19469e08:	2c03816b 	vld         	$vr11, $a7, 224
    7ffc19469e0c:	2a840172 	ld.wu       	$t6, $a7, 256
    7ffc19469e10:	2a842173 	ld.wu       	$t7, $a7, 264
    7ffc19469e14:	00d75a4c 	bstrpick.d  	$t0, $t6, 0x17, 0x16
    7ffc19469e18:	0041058c 	slli.d      	$t0, $t0, 0x1
    7ffc19469e1c:	02c1e00d 	li.d        	$t1, 120
    7ffc19469e20:	001931ad 	srl.d       	$t1, $t1, $t0
    7ffc19469e24:	03400dad 	andi        	$t1, $t1, 0x3
    7ffc19469e28:	004121ad 	slli.d      	$t1, $t1, 0x8
    7ffc19469e2c:	0114c80c 	movfcsr2gr  	$t0, $fcsr0
    7ffc19469e30:	034c7d8c 	andi        	$t0, $t0, 0x31f
    7ffc19469e34:	58000d8d 	beq         	$t0, $t1, 12	# 0x7ffc19469e40
    7ffc19469e38:	03800000 	li.w        	$zero, 0x0
    7ffc19469e3c:	0114c1a0 	movgr2fcsr  	$fcsr0, $t1
    7ffc19469e40:	7127318c 	vxor.v      	$vr12, $vr12, $vr12
    7ffc19469e44:	7126a520 	vor.v       	$vr0, $vr9, $vr9
    7ffc19469e48:	0114b80c 	movfr2gr.d  	$t0, $fa0
    7ffc19469e4c:	00df018c 	bstrpick.d  	$t0, $t0, 0x1f, 0x0
    7ffc19469e50:	7126a940 	vor.v       	$vr0, $vr10, $vr10
    7ffc19469e54:	0114b80d 	movfr2gr.d  	$t1, $fa0
    7ffc19469e58:	00df01ad 	bstrpick.d  	$t1, $t1, 0x1f, 0x0
    7ffc19469e5c:	7126ad60 	vor.v       	$vr0, $vr11, $vr11
    7ffc19469e60:	0114b80e 	movfr2gr.d  	$t2, $fa0
    7ffc19469e64:	00df01ce 	bstrpick.d  	$t2, $t2, 0x1f, 0x0
    7ffc19469e68:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc19469e6c:	40002de0 	beqz        	$t3, 44	# 0x7ffc19469e98
    7ffc19469e70:	03800000 	li.w        	$zero, 0x0
    7ffc19469e74:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc19469e78:	400021e0 	beqz        	$t3, 32	# 0x7ffc19469e98
    7ffc19469e7c:	03800000 	li.w        	$zero, 0x0
    7ffc19469e80:	14010010 	lu12i.w     	$t4, 2048
    7ffc19469e84:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc19469e98
    7ffc19469e88:	03800000 	li.w        	$zero, 0x0
    7ffc19469e8c:	03820273 	ori         	$t7, $t7, 0x80
    7ffc19469e90:	00457d8c 	srli.d      	$t0, $t0, 0x1f
    7ffc19469e94:	00417d8c 	slli.d      	$t0, $t0, 0x1f
    7ffc19469e98:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc19469e9c:	40002de0 	beqz        	$t3, 44	# 0x7ffc19469ec8
    7ffc19469ea0:	03800000 	li.w        	$zero, 0x0
    7ffc19469ea4:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc19469ea8:	400021e0 	beqz        	$t3, 32	# 0x7ffc19469ec8
    7ffc19469eac:	03800000 	li.w        	$zero, 0x0
    7ffc19469eb0:	14010010 	lu12i.w     	$t4, 2048
    7ffc19469eb4:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc19469ec8
    7ffc19469eb8:	03800000 	li.w        	$zero, 0x0
    7ffc19469ebc:	03820273 	ori         	$t7, $t7, 0x80
    7ffc19469ec0:	00457dad 	srli.d      	$t1, $t1, 0x1f
    7ffc19469ec4:	00417dad 	slli.d      	$t1, $t1, 0x1f
    7ffc19469ec8:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc19469ecc:	40002de0 	beqz        	$t3, 44	# 0x7ffc19469ef8
    7ffc19469ed0:	03800000 	li.w        	$zero, 0x0
    7ffc19469ed4:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc19469ed8:	400021e0 	beqz        	$t3, 32	# 0x7ffc19469ef8
    7ffc19469edc:	03800000 	li.w        	$zero, 0x0
    7ffc19469ee0:	14010010 	lu12i.w     	$t4, 2048
    7ffc19469ee4:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc19469ef8
    7ffc19469ee8:	03800000 	li.w        	$zero, 0x0
    7ffc19469eec:	03820273 	ori         	$t7, $t7, 0x80
    7ffc19469ef0:	00457dce 	srli.d      	$t2, $t2, 0x1f
    7ffc19469ef4:	00417dce 	slli.d      	$t2, $t2, 0x1f
    7ffc19469ef8:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc19469efc:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc19469f00:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc19469f38
    7ffc19469f04:	03800000 	li.w        	$zero, 0x0
    7ffc19469f08:	00d659cf 	bstrpick.d  	$t3, $t2, 0x16, 0x16
    7ffc19469f0c:	44002de0 	bnez        	$t3, 44	# 0x7ffc19469f38
    7ffc19469f10:	03800000 	li.w        	$zero, 0x0
    7ffc19469f14:	03800673 	ori         	$t7, $t7, 0x1
    7ffc19469f18:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc19469f1c:	400011e0 	beqz        	$t3, 16	# 0x7ffc19469f2c
    7ffc19469f20:	03800000 	li.w        	$zero, 0x0
    7ffc19469f24:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc19469f28:	50000c00 	b           	12	# 0x7ffc19469f34
    7ffc19469f2c:	1400800f 	lu12i.w     	$t3, 1024
    7ffc19469f30:	00153dcc 	or          	$t0, $t2, $t3
    7ffc19469f34:	50026800 	b           	616	# 0x7ffc1946a19c
    7ffc19469f38:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc19469f3c:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc19469f40:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc19469f78
    7ffc19469f44:	03800000 	li.w        	$zero, 0x0
    7ffc19469f48:	00d6598f 	bstrpick.d  	$t3, $t0, 0x16, 0x16
    7ffc19469f4c:	44002de0 	bnez        	$t3, 44	# 0x7ffc19469f78
    7ffc19469f50:	03800000 	li.w        	$zero, 0x0
    7ffc19469f54:	03800673 	ori         	$t7, $t7, 0x1
    7ffc19469f58:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc19469f5c:	400011e0 	beqz        	$t3, 16	# 0x7ffc19469f6c
    7ffc19469f60:	03800000 	li.w        	$zero, 0x0
    7ffc19469f64:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc19469f68:	50000c00 	b           	12	# 0x7ffc19469f74
    7ffc19469f6c:	1400800f 	lu12i.w     	$t3, 1024
    7ffc19469f70:	00153d8c 	or          	$t0, $t0, $t3
    7ffc19469f74:	50022800 	b           	552	# 0x7ffc1946a19c
    7ffc19469f78:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc19469f7c:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc19469f80:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc19469fb8
    7ffc19469f84:	03800000 	li.w        	$zero, 0x0
    7ffc19469f88:	00d659af 	bstrpick.d  	$t3, $t1, 0x16, 0x16
    7ffc19469f8c:	44002de0 	bnez        	$t3, 44	# 0x7ffc19469fb8
    7ffc19469f90:	03800000 	li.w        	$zero, 0x0
    7ffc19469f94:	03800673 	ori         	$t7, $t7, 0x1
    7ffc19469f98:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc19469f9c:	400011e0 	beqz        	$t3, 16	# 0x7ffc19469fac
    7ffc19469fa0:	03800000 	li.w        	$zero, 0x0
    7ffc19469fa4:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc19469fa8:	50000c00 	b           	12	# 0x7ffc19469fb4
    7ffc19469fac:	1400800f 	lu12i.w     	$t3, 1024
    7ffc19469fb0:	00153dac 	or          	$t0, $t1, $t3
    7ffc19469fb4:	5001e800 	b           	488	# 0x7ffc1946a19c
    7ffc19469fb8:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc19469fbc:	14ff0011 	lu12i.w     	$t5, 522240
    7ffc19469fc0:	6c00422f 	bgeu        	$t5, $t3, 64	# 0x7ffc1946a000
    7ffc19469fc4:	03800000 	li.w        	$zero, 0x0
    7ffc19469fc8:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc19469fcc:	00de01b0 	bstrpick.d  	$t4, $t1, 0x1e, 0x0
    7ffc19469fd0:	440015e0 	bnez        	$t3, 20	# 0x7ffc19469fe4
    7ffc19469fd4:	03800000 	li.w        	$zero, 0x0
    7ffc19469fd8:	58001e11 	beq         	$t4, $t5, 28	# 0x7ffc19469ff4
    7ffc19469fdc:	03800000 	li.w        	$zero, 0x0
    7ffc19469fe0:	50002000 	b           	32	# 0x7ffc1946a000
    7ffc19469fe4:	44001e00 	bnez        	$t4, 28	# 0x7ffc1946a000
    7ffc19469fe8:	03800000 	li.w        	$zero, 0x0
    7ffc19469fec:	5c0015f1 	bne         	$t3, $t5, 20	# 0x7ffc1946a000
    7ffc19469ff0:	03800000 	li.w        	$zero, 0x0
    7ffc19469ff4:	03800673 	ori         	$t7, $t7, 0x1
    7ffc19469ff8:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc19469ffc:	5001a000 	b           	416	# 0x7ffc1946a19c
    7ffc1946a000:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc1946a004:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a008:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a030
    7ffc1946a00c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a010:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a014:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a024
    7ffc1946a018:	03800000 	li.w        	$zero, 0x0
    7ffc1946a01c:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a020:	50000c00 	b           	12	# 0x7ffc1946a02c
    7ffc1946a024:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a028:	00153dcc 	or          	$t0, $t2, $t3
    7ffc1946a02c:	50017000 	b           	368	# 0x7ffc1946a19c
    7ffc1946a030:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a034:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a038:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a060
    7ffc1946a03c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a040:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a044:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a054
    7ffc1946a048:	03800000 	li.w        	$zero, 0x0
    7ffc1946a04c:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a050:	50000c00 	b           	12	# 0x7ffc1946a05c
    7ffc1946a054:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a058:	00153d8c 	or          	$t0, $t0, $t3
    7ffc1946a05c:	50014000 	b           	320	# 0x7ffc1946a19c
    7ffc1946a060:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc1946a064:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a068:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a090
    7ffc1946a06c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a070:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a074:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a084
    7ffc1946a078:	03800000 	li.w        	$zero, 0x0
    7ffc1946a07c:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a080:	50000c00 	b           	12	# 0x7ffc1946a08c
    7ffc1946a084:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a088:	00153dac 	or          	$t0, $t1, $t3
    7ffc1946a08c:	50011000 	b           	272	# 0x7ffc1946a19c
    7ffc1946a090:	0114a580 	movgr2fr.w  	$fa0, $t0
    7ffc1946a094:	0114a5a1 	movgr2fr.w  	$fa1, $t1
    7ffc1946a098:	0114a5c2 	movgr2fr.w  	$fa2, $t2
    7ffc1946a09c:	0114aa6f 	movgr2fr.d  	$ft7, $t7
    7ffc1946a0a0:	08110400 	fmadd.s     	$fa0, $fa0, $fa1, $fa2
    7ffc1946a0a4:	0114c80f 	movfcsr2gr  	$t3, $fcsr0
    7ffc1946a0a8:	000051ef 	bitrev.w    	$t3, $t3
    7ffc1946a0ac:	00c70def 	bstrpick.d  	$t3, $t3, 0x7, 0x3
    7ffc1946a0b0:	00153e73 	or          	$t7, $t7, $t3
    7ffc1946a0b4:	0114a9f0 	movgr2fr.d  	$ft8, $t3
    7ffc1946a0b8:	0114b80f 	movfr2gr.d  	$t3, $fa0
    7ffc1946a0bc:	00de01ef 	bstrpick.d  	$t3, $t3, 0x1e, 0x0
    7ffc1946a0c0:	14010010 	lu12i.w     	$t4, 2048
    7ffc1946a0c4:	6800ba0f 	bltu        	$t4, $t3, 184	# 0x7ffc1946a17c
    7ffc1946a0c8:	03800000 	li.w        	$zero, 0x0
    7ffc1946a0cc:	68005df0 	bltu        	$t3, $t4, 92	# 0x7ffc1946a128
    7ffc1946a0d0:	03800000 	li.w        	$zero, 0x0
    7ffc1946a0d4:	0114ba0f 	movfr2gr.d  	$t3, $ft8
    7ffc1946a0d8:	034041ef 	andi        	$t3, $t3, 0x10
    7ffc1946a0dc:	4000a1e0 	beqz        	$t3, 160	# 0x7ffc1946a17c
    7ffc1946a0e0:	03800000 	li.w        	$zero, 0x0
    7ffc1946a0e4:	7126800d 	vor.v       	$vr13, $vr0, $vr0
    7ffc1946a0e8:	0114c80f 	movfcsr2gr  	$t3, $fcsr0
    7ffc1946a0ec:	0114a9ee 	movgr2fr.d  	$ft6, $t3
    7ffc1946a0f0:	02c4000f 	li.d        	$t3, 256
    7ffc1946a0f4:	0114c1e0 	movgr2fcsr  	$fcsr0, $t3
    7ffc1946a0f8:	0114a580 	movgr2fr.w  	$fa0, $t0
    7ffc1946a0fc:	0114a5a1 	movgr2fr.w  	$fa1, $t1
    7ffc1946a100:	0114a5c2 	movgr2fr.w  	$fa2, $t2
    7ffc1946a104:	08110400 	fmadd.s     	$fa0, $fa0, $fa1, $fa2
    7ffc1946a108:	0114b80f 	movfr2gr.d  	$t3, $fa0
    7ffc1946a10c:	00de01ef 	bstrpick.d  	$t3, $t3, 0x1e, 0x0
    7ffc1946a110:	0114b9d1 	movfr2gr.d  	$t5, $ft6
    7ffc1946a114:	0114c220 	movgr2fcsr  	$fcsr0, $t5
    7ffc1946a118:	7126b5a0 	vor.v       	$vr0, $vr13, $vr13
    7ffc1946a11c:	6c0061f0 	bgeu        	$t3, $t4, 96	# 0x7ffc1946a17c
    7ffc1946a120:	03800000 	li.w        	$zero, 0x0
    7ffc1946a124:	50001c00 	b           	28	# 0x7ffc1946a140
    7ffc1946a128:	440019e0 	bnez        	$t3, 24	# 0x7ffc1946a140
    7ffc1946a12c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a130:	0114ba0f 	movfr2gr.d  	$t3, $ft8
    7ffc1946a134:	034021ef 	andi        	$t3, $t3, 0x8
    7ffc1946a138:	400045e0 	beqz        	$t3, 68	# 0x7ffc1946a17c
    7ffc1946a13c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a140:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc1946a144:	400025e0 	beqz        	$t3, 36	# 0x7ffc1946a168
    7ffc1946a148:	03800000 	li.w        	$zero, 0x0
    7ffc1946a14c:	0114b9f3 	movfr2gr.d  	$t7, $ft7
    7ffc1946a150:	03802273 	ori         	$t7, $t7, 0x8
    7ffc1946a154:	0114b80f 	movfr2gr.d  	$t3, $fa0
    7ffc1946a158:	00df7def 	bstrpick.d  	$t3, $t3, 0x1f, 0x1f
    7ffc1946a15c:	00417def 	slli.d      	$t3, $t3, 0x1f
    7ffc1946a160:	0114a5e0 	movgr2fr.w  	$fa0, $t3
    7ffc1946a164:	50001800 	b           	24	# 0x7ffc1946a17c
    7ffc1946a168:	0114ba0f 	movfr2gr.d  	$t3, $ft8
    7ffc1946a16c:	034041ef 	andi        	$t3, $t3, 0x10
    7ffc1946a170:	40000de0 	beqz        	$t3, 12	# 0x7ffc1946a17c
    7ffc1946a174:	03800000 	li.w        	$zero, 0x0
    7ffc1946a178:	03802273 	ori         	$t7, $t7, 0x8
    7ffc1946a17c:	0114b80c 	movfr2gr.d  	$t0, $fa0
    7ffc1946a180:	00df018c 	bstrpick.d  	$t0, $t0, 0x1f, 0x0
    7ffc1946a184:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a188:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a18c:	6c00120f 	bgeu        	$t4, $t3, 16	# 0x7ffc1946a19c
    7ffc1946a190:	03800000 	li.w        	$zero, 0x0
    7ffc1946a194:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a198:	50000400 	b           	4	# 0x7ffc1946a19c
    7ffc1946a19c:	72ebe18c 	vinsgr2vr.w 	$vr12, $t0, 0x0
    7ffc1946a1a0:	728e9120 	vbsrl.v     	$vr0, $vr9, 0x4
    7ffc1946a1a4:	0114b80c 	movfr2gr.d  	$t0, $fa0
    7ffc1946a1a8:	00df018c 	bstrpick.d  	$t0, $t0, 0x1f, 0x0
    7ffc1946a1ac:	7126a940 	vor.v       	$vr0, $vr10, $vr10
    7ffc1946a1b0:	0114b80d 	movfr2gr.d  	$t1, $fa0
    7ffc1946a1b4:	00df01ad 	bstrpick.d  	$t1, $t1, 0x1f, 0x0
    7ffc1946a1b8:	728e9160 	vbsrl.v     	$vr0, $vr11, 0x4
    7ffc1946a1bc:	0114b80e 	movfr2gr.d  	$t2, $fa0
    7ffc1946a1c0:	00df01ce 	bstrpick.d  	$t2, $t2, 0x1f, 0x0
    7ffc1946a1c4:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc1946a1c8:	40002de0 	beqz        	$t3, 44	# 0x7ffc1946a1f4
    7ffc1946a1cc:	03800000 	li.w        	$zero, 0x0
    7ffc1946a1d0:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a1d4:	400021e0 	beqz        	$t3, 32	# 0x7ffc1946a1f4
    7ffc1946a1d8:	03800000 	li.w        	$zero, 0x0
    7ffc1946a1dc:	14010010 	lu12i.w     	$t4, 2048
    7ffc1946a1e0:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc1946a1f4
    7ffc1946a1e4:	03800000 	li.w        	$zero, 0x0
    7ffc1946a1e8:	03820273 	ori         	$t7, $t7, 0x80
    7ffc1946a1ec:	00457d8c 	srli.d      	$t0, $t0, 0x1f
    7ffc1946a1f0:	00417d8c 	slli.d      	$t0, $t0, 0x1f
    7ffc1946a1f4:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc1946a1f8:	40002de0 	beqz        	$t3, 44	# 0x7ffc1946a224
    7ffc1946a1fc:	03800000 	li.w        	$zero, 0x0
    7ffc1946a200:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc1946a204:	400021e0 	beqz        	$t3, 32	# 0x7ffc1946a224
    7ffc1946a208:	03800000 	li.w        	$zero, 0x0
    7ffc1946a20c:	14010010 	lu12i.w     	$t4, 2048
    7ffc1946a210:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc1946a224
    7ffc1946a214:	03800000 	li.w        	$zero, 0x0
    7ffc1946a218:	03820273 	ori         	$t7, $t7, 0x80
    7ffc1946a21c:	00457dad 	srli.d      	$t1, $t1, 0x1f
    7ffc1946a220:	00417dad 	slli.d      	$t1, $t1, 0x1f
    7ffc1946a224:	00d8624f 	bstrpick.d  	$t3, $t6, 0x18, 0x18
    7ffc1946a228:	40002de0 	beqz        	$t3, 44	# 0x7ffc1946a254
    7ffc1946a22c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a230:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc1946a234:	400021e0 	beqz        	$t3, 32	# 0x7ffc1946a254
    7ffc1946a238:	03800000 	li.w        	$zero, 0x0
    7ffc1946a23c:	14010010 	lu12i.w     	$t4, 2048
    7ffc1946a240:	6c0015f0 	bgeu        	$t3, $t4, 20	# 0x7ffc1946a254
    7ffc1946a244:	03800000 	li.w        	$zero, 0x0
    7ffc1946a248:	03820273 	ori         	$t7, $t7, 0x80
    7ffc1946a24c:	00457dce 	srli.d      	$t2, $t2, 0x1f
    7ffc1946a250:	00417dce 	slli.d      	$t2, $t2, 0x1f
    7ffc1946a254:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc1946a258:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a25c:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc1946a294
    7ffc1946a260:	03800000 	li.w        	$zero, 0x0
    7ffc1946a264:	00d659cf 	bstrpick.d  	$t3, $t2, 0x16, 0x16
    7ffc1946a268:	44002de0 	bnez        	$t3, 44	# 0x7ffc1946a294
    7ffc1946a26c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a270:	03800673 	ori         	$t7, $t7, 0x1
    7ffc1946a274:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a278:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a288
    7ffc1946a27c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a280:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a284:	50000c00 	b           	12	# 0x7ffc1946a290
    7ffc1946a288:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a28c:	00153dcc 	or          	$t0, $t2, $t3
    7ffc1946a290:	50026800 	b           	616	# 0x7ffc1946a4f8
    7ffc1946a294:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a298:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a29c:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc1946a2d4
    7ffc1946a2a0:	03800000 	li.w        	$zero, 0x0
    7ffc1946a2a4:	00d6598f 	bstrpick.d  	$t3, $t0, 0x16, 0x16
    7ffc1946a2a8:	44002de0 	bnez        	$t3, 44	# 0x7ffc1946a2d4
    7ffc1946a2ac:	03800000 	li.w        	$zero, 0x0
    7ffc1946a2b0:	03800673 	ori         	$t7, $t7, 0x1
    7ffc1946a2b4:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a2b8:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a2c8
    7ffc1946a2bc:	03800000 	li.w        	$zero, 0x0
    7ffc1946a2c0:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a2c4:	50000c00 	b           	12	# 0x7ffc1946a2d0
    7ffc1946a2c8:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a2cc:	00153d8c 	or          	$t0, $t0, $t3
    7ffc1946a2d0:	50022800 	b           	552	# 0x7ffc1946a4f8
    7ffc1946a2d4:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc1946a2d8:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a2dc:	6c003a0f 	bgeu        	$t4, $t3, 56	# 0x7ffc1946a314
    7ffc1946a2e0:	03800000 	li.w        	$zero, 0x0
    7ffc1946a2e4:	00d659af 	bstrpick.d  	$t3, $t1, 0x16, 0x16
    7ffc1946a2e8:	44002de0 	bnez        	$t3, 44	# 0x7ffc1946a314
    7ffc1946a2ec:	03800000 	li.w        	$zero, 0x0
    7ffc1946a2f0:	03800673 	ori         	$t7, $t7, 0x1
    7ffc1946a2f4:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a2f8:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a308
    7ffc1946a2fc:	03800000 	li.w        	$zero, 0x0
    7ffc1946a300:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a304:	50000c00 	b           	12	# 0x7ffc1946a310
    7ffc1946a308:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a30c:	00153dac 	or          	$t0, $t1, $t3
    7ffc1946a310:	5001e800 	b           	488	# 0x7ffc1946a4f8
    7ffc1946a314:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc1946a318:	14ff0011 	lu12i.w     	$t5, 522240
    7ffc1946a31c:	6c00422f 	bgeu        	$t5, $t3, 64	# 0x7ffc1946a35c
    7ffc1946a320:	03800000 	li.w        	$zero, 0x0
    7ffc1946a324:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a328:	00de01b0 	bstrpick.d  	$t4, $t1, 0x1e, 0x0
    7ffc1946a32c:	440015e0 	bnez        	$t3, 20	# 0x7ffc1946a340
    7ffc1946a330:	03800000 	li.w        	$zero, 0x0
    7ffc1946a334:	58001e11 	beq         	$t4, $t5, 28	# 0x7ffc1946a350
    7ffc1946a338:	03800000 	li.w        	$zero, 0x0
    7ffc1946a33c:	50002000 	b           	32	# 0x7ffc1946a35c
    7ffc1946a340:	44001e00 	bnez        	$t4, 28	# 0x7ffc1946a35c
    7ffc1946a344:	03800000 	li.w        	$zero, 0x0
    7ffc1946a348:	5c0015f1 	bne         	$t3, $t5, 20	# 0x7ffc1946a35c
    7ffc1946a34c:	03800000 	li.w        	$zero, 0x0
    7ffc1946a350:	03800673 	ori         	$t7, $t7, 0x1
    7ffc1946a354:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a358:	5001a000 	b           	416	# 0x7ffc1946a4f8
    7ffc1946a35c:	00de01cf 	bstrpick.d  	$t3, $t2, 0x1e, 0x0
    7ffc1946a360:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a364:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a38c
    7ffc1946a368:	03800000 	li.w        	$zero, 0x0
    7ffc1946a36c:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a370:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a380
    7ffc1946a374:	03800000 	li.w        	$zero, 0x0
    7ffc1946a378:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a37c:	50000c00 	b           	12	# 0x7ffc1946a388
    7ffc1946a380:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a384:	00153dcc 	or          	$t0, $t2, $t3
    7ffc1946a388:	50017000 	b           	368	# 0x7ffc1946a4f8
    7ffc1946a38c:	00de018f 	bstrpick.d  	$t3, $t0, 0x1e, 0x0
    7ffc1946a390:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a394:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a3bc
    7ffc1946a398:	03800000 	li.w        	$zero, 0x0
    7ffc1946a39c:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a3a0:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a3b0
    7ffc1946a3a4:	03800000 	li.w        	$zero, 0x0
    7ffc1946a3a8:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a3ac:	50000c00 	b           	12	# 0x7ffc1946a3b8
    7ffc1946a3b0:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a3b4:	00153d8c 	or          	$t0, $t0, $t3
    7ffc1946a3b8:	50014000 	b           	320	# 0x7ffc1946a4f8
    7ffc1946a3bc:	00de01af 	bstrpick.d  	$t3, $t1, 0x1e, 0x0
    7ffc1946a3c0:	14ff0010 	lu12i.w     	$t4, 522240
    7ffc1946a3c4:	6c002a0f 	bgeu        	$t4, $t3, 40	# 0x7ffc1946a3ec
    7ffc1946a3c8:	03800000 	li.w        	$zero, 0x0
    7ffc1946a3cc:	00d9664f 	bstrpick.d  	$t3, $t6, 0x19, 0x19
    7ffc1946a3d0:	400011e0 	beqz        	$t3, 16	# 0x7ffc1946a3e0
    7ffc1946a3d4:	03800000 	li.w        	$zero, 0x0
    7ffc1946a3d8:	14ff800c 	lu12i.w     	$t0, 523264
    7ffc1946a3dc:	50000c00 	b           	12	# 0x7ffc1946a3e8
    7ffc1946a3e0:	1400800f 	lu12i.w     	$t3, 1024
    7ffc1946a3e4:	00153dac 	or          	$t0, $t1, $t3
    7ffc1946a3e8:	50011000 	b           	272	# 0x7ffc1946a4f8
    7ffc1946a3ec:	0114a580 	movgr2fr.w  	$fa0, $t0
    7ffc1946a3f0:	0114a5a1 	movgr2fr.w  	$fa1, $t1
    7ffc1946a3f4:	0114a5c2 	movgr2fr.w  	$fa2, $t2
    7ffc1946a3f8:	0114aa6f 	movgr2fr.d  	$ft7, $t7
    7ffc1946a3fc:	08110400 	fmadd.s     	$fa0, $fa0, $fa1, $fa2
    7ffc1946a400:	0114c80f 	movfcsr2gr  	$t3, $fcsr0
    7ffc1946a404:	000051ef 	bitrev.w    	$t3, $t3
    7ffc1946a408:	00c70def 	bstrpick.d  	$t3, $t3, 0x7, 0x3
    7ffc1946a40c:	00153e73 	or          	$t7, $t7, $t3
    7ffc1946a410:	0114a9f0 	movgr2fr.d  	$ft8, $t3
    7ffc1946a414:	0114b80f 	movfr2gr.d  	$t3, $fa0
    7ffc1946a418:	00de01ef 	bstrpick.d  	$t3, $t3, 0x1e, 0x0
    7ffc1946a41c:	14010010 	lu12i.w     	$t4, 2048
    7ffc1946a420:	6800ba0f 	bltu        	$t4, $t3, 184	# 0x7ffc1946a4d8
