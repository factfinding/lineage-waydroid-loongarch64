from pathlib import Path
import json,collections
b=Path(__file__).parent;p=b/'COVERAGE.json';c=json.loads(p.read_text())
complete={
'TranslateBranchImmediate':'B/BL; relocatable SSA X30=PC+4 for link branches',
'TranslateBranchRegister':'BR/BLR/RET; original target kept live before LR publication; live cache dispatch and pending-signal exit',
'TranslateDataProcessingTwoSource':'LSLV/LSRV/ASRV/RORV and W/X UDIV/SDIV, zero divisor and signed overflow defined',
'TranslateIntegerUnary':'W/X RBIT/REV16/REV32/REV/CLZ/CLS where architecturally allocated',
'TranslateMultiplyAddSubLong':'SMADDL/SMSUBL/UMADDL/UMSUBL and multiply-long aliases',
'TranslateSmulh':'signed 64x64 high half',
'TranslateUmulh':'unsigned 64x64 high half',
'TranslateUmull':'UMULL alias via unsigned multiply-long',
'TranslatePcRelativeAddress':'ADR/ADRP, page derived at execution after relocation',
'TranslateLoadStorePair':'integer LDP/STP/LDPSW, including supported writeback; additionally LDNP/STNP; reject constrained-unpredictable overlaps/duplicate load targets'
}
partial={
'TranslateLoadLiteral':'integer W/X/LDRSW and literal PRFM covered; SIMD literal forms pending',
'TranslateLoadStoreIndexed':'ordinary integer unscaled/pre/post-index covered with pre-access fault snapshots; SIMD forms and other effects pending',
'TranslateLoadStoreRegisterOffset':'ordinary signed/unsigned integer forms covered; SIMD forms pending',
'TranslateLoadStoreUnsignedImmediate':'ordinary signed/unsigned integer forms covered; SIMD/prefetch forms pending',
'TranslateGeekbenchInteger':'MRS/MSR NZCV and DSB covered; CRC, other system/SIMD forms in this legacy dispatch family pending',
'TranslateSystemBoundary':'ISB covered as ordered effect; syscall, IC IVAU and other runtime/helper boundaries pending'
}
for row in c['entries']:
 n=row['legacy_entry']
 if n in complete:row.update(new_backend='implemented',scope=complete[n])
 if n in partial:row.update(new_backend='partial',scope=partial[n])
c['last_validation']={'candidate':'native23','semantic_version':9,'scope_change':'Integer division/long/high multiply/unary/PC addresses; indexed writeback/pairs/literals; direct/indirect calls/returns; barriers/NZCV access. Full backend still incomplete.','full_new_backend_coverage':False}
for row in c['other_coverage']:
 if row['family']=='ordinary integer memory':row['scope']='unsigned/signed 1/2/4/8-byte scalar and pair/literal accesses; scaled/unscaled/index/pre/post forms; excludes SIMD, atomics/exclusives, MTE, most prefetch forms'
 if row['family']=='control':row['scope']='B/BL/BR/BLR/RET, CBZ/CBNZ/B.cond/TBZ/TBNZ; helper/syscall/cache-maintenance and full guest/host reentry pending'
c['other_coverage'].append({'family':'ordered barriers and system flags','status':'implemented subset','scope':'DMB/DSB->DBAR0, ISB->IBAR0 with explicit effect tokens; MRS/MSR NZCV SSA; does not claim atomics/exclusive or full memory-model validation'})
p.write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n');print(collections.Counter(x['new_backend'] for x in c['entries']))
