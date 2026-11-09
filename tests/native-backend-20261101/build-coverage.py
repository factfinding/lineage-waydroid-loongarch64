from pathlib import Path
import json,re,hashlib
b=Path(__file__).parent
p=b/'source/lite_translator/arm64_to_loongarch64/lite_translate_region.cc';s=p.read_text()
start=s.index('  bool Translate(uint32_t insn, GuestAddr pc) {');end=s.index('\n  bool TranslateMoveWide',start)
called=sorted(set(re.findall(r'\b(Translate\w+)\(',s[start:end])))
covered={
'TranslateAddSubExtendedRegister':('implemented','ADD/SUB/ADDS/SUBS, all extensions and legal shifts'),
'TranslateAdc':('implemented','ADC/SBC/ADCS/SBCS, carry and overflow extremes'),
'TranslateConditionalSelect':('implemented','CSEL/CSINC/CSINV/CSNEG, all 16 conditions'),
'TranslateConditionalCompare':('implemented','CCMP/CCMN register/immediate, all conditions and fallback NZCV'),
'TranslateConditionalBranch':('implemented','B.cond, all conditions; BC.cond unsupported'),
'TranslateTestAndBranch':('implemented','TBZ/TBNZ, all bit positions'),
'TranslateCompareAndBranch':('implemented','CBZ/CBNZ'),
'TranslateBranchImmediate':('partial','B supported; BL/call boundary pending'),
'TranslateMoveWide':('implemented','MOVN/Z/K; W/X, ZR, partial insert'),
'TranslateAddSubImmediate':('implemented','ADD/SUB/ADDS/SUBS W/X, SP/ZR'),
'TranslateAddSubShiftedRegister':('implemented','ADD/SUB/ADDS/SUBS LSL/LSR/ASR'),
'TranslateLogicalShiftedRegister':('implemented','AND/ORR/EOR/BIC/ORN/EON/ANDS/BICS'),
'TranslateLogicalImmediate':('implemented','AND/ORR/EOR/ANDS'),
'TranslateBitfieldExtract':('implemented','SBFM/BFM/UBFM and aliases, wrapping and nonwrapping'),
'TranslateExtract':('implemented','EXTR W/X and rotate alias'),
'TranslateDataProcessingTwoSource':('partial','variable LSL/LSR/ASR/ROR; division pending'),
'TranslateMultiplyAddSub':('implemented','MADD/MSUB W/X; long/high multiplication pending in other entries'),
}
entries=[]
for name in called:
 m=re.search(r'\b(?:bool|void) '+name+r'\(',s)
 status,scope=covered.get(name,('pending','No new-backend lowering claimed'))
 entries.append({'legacy_entry':name,'source_line':s[:m.start()].count('\n')+1 if m else None,'new_backend':status,'scope':scope})
out={'baseline':'Current Lite source method-dispatch inventory; not an ISA opcode count or dynamic coverage percentage. Inline dispatch and interpreter-only behavior require separate audit. Implemented entries still await full backend integration gates.',
'legacy_source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'entries':entries,
'other_coverage':[{'family':'ordinary integer memory','status':'implemented subset','scope':'unsigned/signed 1/2/4/8-byte loads, stores; unsigned/unscaled/register-index offsets incl UXTW/SXTW/SXTX/LSL; excludes writeback/pairs/literals/atomic/exclusive/order/prefetch'}, {'family':'control','status':'partial','scope':'B/CBZ/CBNZ/B.cond/TBZ/TBNZ; indirect and calls/returns pending'}, {'family':'signals','status':'partial','scope':'private native page-fault/pending tests only; guest delivery, sigreturn, nested/reentry pending'}]}
(b/'COVERAGE.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
counts={st:sum(e['new_backend']==st for e in entries) for st in ['implemented','partial','pending']}
print('Legacy dispatch entries:',len(entries),counts)
