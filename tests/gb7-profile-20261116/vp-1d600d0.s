 1d600d0:      	prfm	pldl1keep, [x26]
 1d600d4:      	prfm	pldl1keep, [x26, #0x40]
 1d600d8:      	prfm	pldl1keep, [x10]
 1d600dc:      	prfm	pldl1keep, [x10, #0x40]
 1d600e0:      	prfm	pldl1keep, [x9]
 1d600e4:      	ldr	x11, [sp, #0xe8]
 1d600e8:      	mov	w12, wzr
 1d600ec:      	prfm	pldl1keep, [x9, #0x40]
 1d600f0:      	prfm	pldl1keep, [x8]
 1d600f4:      	cmp	x11, #0x4
 1d600f8:      	prfm	pldl1keep, [x8, #0x40]
 1d600fc:      	b.lo	0x1d60430 <_ZNSt6__ndk115basic_stringbufIcNS_11char_traitsIcEENS_9allocatorIcEEED2Ev+0x52604>
 1d60100:      	movi	v21.2d, #0000000000000000
 1d60104:      	movi	v23.2d, #0000000000000000
 1d60108:      	lsl	x13, x24, #2
 1d6010c:      	movi	v22.2d, #0000000000000000
 1d60110:      	movi	v20.2d, #0000000000000000
 1d60114:      	lsl	x14, x27, #2
 1d60118:      	movi	v19.2d, #0000000000000000
 1d6011c:      	movi	v18.2d, #0000000000000000
 1d60120:      	lsl	x15, x15, #2
 1d60124:      	movi	v17.2d, #0000000000000000
 1d60128:      	movi	v16.2d, #0000000000000000
 1d6012c:      	add	x11, sp, #0x240
 1d60130:      	movi	v7.2d, #0000000000000000
 1d60134:      	movi	v6.2d, #0000000000000000
 1d60138:      	movi	v5.2d, #0000000000000000
 1d6013c:      	movi	v4.2d, #0000000000000000
 1d60140:      	movi	v3.2d, #0000000000000000
 1d60144:      	movi	v2.2d, #0000000000000000
 1d60148:      	movi	v1.2d, #0000000000000000
 1d6014c:      	movi	v0.2d, #0000000000000000
 1d60150:      	ldp	q28, q29, [x11]
 1d60154:      	add	w12, w12, #0x4
 1d60158:      	ldr	q25, [x28], #0x10
 1d6015c:      	ldr	q24, [x23]
 1d60160:      	ldr	q27, [x19]
 1d60164:      	ldr	q26, [x25]
 1d60168:      	cmp	w12, w21
 1d6016c:      	fmla	v21.4s, v28.4s, v25.s[0]
 1d60170:      	fmla	v19.4s, v28.4s, v24.s[0]
 1d60174:      	add	x23, x23, x13
 1d60178:      	fmla	v7.4s, v28.4s, v27.s[0]
 1d6017c:      	fmla	v3.4s, v28.4s, v26.s[0]
 1d60180:      	add	x19, x19, x14
 1d60184:      	fmla	v23.4s, v29.4s, v25.s[0]
 1d60188:      	fmla	v18.4s, v29.4s, v24.s[0]
 1d6018c:      	add	x25, x25, x15
 1d60190:      	fmla	v6.4s, v29.4s, v27.s[0]
 1d60194:      	fmla	v2.4s, v29.4s, v26.s[0]
 1d60198:      	ldp	q28, q29, [x11, #0x20]
 1d6019c:      	fmla	v22.4s, v28.4s, v25.s[0]
 1d601a0:      	fmla	v17.4s, v28.4s, v24.s[0]
 1d601a4:      	fmla	v5.4s, v28.4s, v27.s[0]
 1d601a8:      	fmla	v1.4s, v28.4s, v26.s[0]
 1d601ac:      	fmla	v20.4s, v29.4s, v25.s[0]
 1d601b0:      	fmla	v16.4s, v29.4s, v24.s[0]
 1d601b4:      	fmla	v4.4s, v29.4s, v27.s[0]
 1d601b8:      	fmla	v0.4s, v29.4s, v26.s[0]
 1d601bc:      	ldp	q28, q29, [x11, #0x40]
 1d601c0:      	fmla	v21.4s, v28.4s, v25.s[1]
 1d601c4:      	fmla	v19.4s, v28.4s, v24.s[1]
 1d601c8:      	fmla	v7.4s, v28.4s, v27.s[1]
 1d601cc:      	fmla	v3.4s, v28.4s, v26.s[1]
 1d601d0:      	fmla	v23.4s, v29.4s, v25.s[1]
 1d601d4:      	fmla	v18.4s, v29.4s, v24.s[1]
 1d601d8:      	fmla	v6.4s, v29.4s, v27.s[1]
 1d601dc:      	fmla	v2.4s, v29.4s, v26.s[1]
 1d601e0:      	ldp	q28, q29, [x11, #0x60]
 1d601e4:      	fmla	v22.4s, v28.4s, v25.s[1]
 1d601e8:      	fmla	v17.4s, v28.4s, v24.s[1]
 1d601ec:      	fmla	v5.4s, v28.4s, v27.s[1]
 1d601f0:      	fmla	v1.4s, v28.4s, v26.s[1]
 1d601f4:      	fmla	v20.4s, v29.4s, v25.s[1]
 1d601f8:      	fmla	v16.4s, v29.4s, v24.s[1]
 1d601fc:      	fmla	v4.4s, v29.4s, v27.s[1]
 1d60200:      	fmla	v0.4s, v29.4s, v26.s[1]
 1d60204:      	ldp	q28, q29, [x11, #0x80]
 1d60208:      	fmla	v21.4s, v28.4s, v25.s[2]
 1d6020c:      	fmla	v19.4s, v28.4s, v24.s[2]
 1d60210:      	fmla	v7.4s, v28.4s, v27.s[2]
 1d60214:      	fmla	v3.4s, v28.4s, v26.s[2]
 1d60218:      	fmla	v23.4s, v29.4s, v25.s[2]
 1d6021c:      	fmla	v18.4s, v29.4s, v24.s[2]
 1d60220:      	fmla	v6.4s, v29.4s, v27.s[2]
 1d60224:      	fmla	v2.4s, v29.4s, v26.s[2]
 1d60228:      	ldp	q28, q29, [x11, #0xa0]
 1d6022c:      	fmla	v22.4s, v28.4s, v25.s[2]
 1d60230:      	fmla	v17.4s, v28.4s, v24.s[2]
 1d60234:      	fmla	v5.4s, v28.4s, v27.s[2]
 1d60238:      	fmla	v1.4s, v28.4s, v26.s[2]
 1d6023c:      	fmla	v20.4s, v29.4s, v25.s[2]
 1d60240:      	fmla	v16.4s, v29.4s, v24.s[2]
 1d60244:      	fmla	v4.4s, v29.4s, v27.s[2]
 1d60248:      	fmla	v0.4s, v29.4s, v26.s[2]
 1d6024c:      	ldp	q28, q29, [x11, #0xc0]
 1d60250:      	fmla	v21.4s, v28.4s, v25.s[3]
 1d60254:      	fmla	v19.4s, v28.4s, v24.s[3]
 1d60258:      	fmla	v7.4s, v28.4s, v27.s[3]
 1d6025c:      	fmla	v3.4s, v28.4s, v26.s[3]
 1d60260:      	fmla	v23.4s, v29.4s, v25.s[3]
 1d60264:      	fmla	v18.4s, v29.4s, v24.s[3]
 1d60268:      	fmla	v6.4s, v29.4s, v27.s[3]
 1d6026c:      	fmla	v2.4s, v29.4s, v26.s[3]
 1d60270:      	ldp	q28, q29, [x11, #0xe0]
 1d60274:      	add	x11, x11, #0x100
 1d60278:      	fmla	v22.4s, v28.4s, v25.s[3]
 1d6027c:      	fmla	v17.4s, v28.4s, v24.s[3]
 1d60280:      	fmla	v5.4s, v28.4s, v27.s[3]
 1d60284:      	fmla	v1.4s, v28.4s, v26.s[3]
 1d60288:      	fmla	v20.4s, v29.4s, v25.s[3]
 1d6028c:      	fmla	v16.4s, v29.4s, v24.s[3]
 1d60290:      	fmla	v4.4s, v29.4s, v27.s[3]
 1d60294:      	fmla	v0.4s, v29.4s, v26.s[3]
 1d60298:      	b.lt	0x1d60150 <_ZNSt6__ndk115basic_stringbufIcNS_11char_traitsIcEENS_9allocatorIcEEED2Ev+0x52324>
 1d6029c:      	ldr	x13, [sp, #0x100]
 1d602a0:      	subs	w12, w13, w12
 1d602a4:      	b.ls	0x1d6030c <_ZNSt6__ndk115basic_stringbufIcNS_11char_traitsIcEENS_9allocatorIcEEED2Ev+0x524e0>
 1d602a8:      	ld1r	{ v24.4s }, [x28], #4
 1d602ac:      	subs	w12, w12, #0x1
 1d602b0:      	ld1r	{ v25.4s }, [x23], #4
 1d602b4:      	ld1r	{ v26.4s }, [x19], #4
 1d602b8:      	ld1r	{ v27.4s }, [x25], #4
 1d602bc:      	ldp	q28, q29, [x11]
 1d602c0:      	fmla	v21.4s, v28.4s, v24.4s
 1d602c4:      	fmla	v19.4s, v28.4s, v25.4s
 1d602c8:      	fmla	v7.4s, v28.4s, v26.4s
 1d602cc:      	fmla	v3.4s, v28.4s, v27.4s
