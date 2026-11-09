from pathlib import Path
import json,re,datetime
b=Path(__file__).parent;e=b/'evidence'
for name in ['native9-foundation','native9-full','cross-exec-native9','large-aot-native9','workloads-native9','perf-native9','perf-decimal-native9']:
 assert (e/(name+'.exit')).read_text().strip()=='0',name
full=(e/'native9-full.log').read_text();passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1])
work=json.loads((e/'workloads-native9.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
g=json.loads((b/'ACTIVATION_GATES.json').read_text())
g['current_candidate_validation']={'candidate':'native9','build':'passed','full_suite':{'passed':passed,'skipped':skipped},'focused_suite':29,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; mixed-backend timing, not dynamic native coverage','product_images':'product2 passed; not installed','blocker':None}
g['regression_tests']={'candidate':'native9','passed':passed,'skipped':skipped,'focused_tests':29,'full_new_backend_coverage':False}
g['gates']['native_integer_cfg_memory_spills']='initial and expanded pure integer subsets passed native/interpreter/reference and native9 full regression; full integer and flags coverage pending'
g['gates']['native_fault_and_async_signal_recovery']='native9 real indexed/signed fault, spills, pending exit and two mapped-AOT tests pass; full guest delivery, sigreturn, nesting and reentry pending'
g['gates']['cross_application_correctness_and_performance']='pending real applications and coverage. Eight synthetic ARM workloads correct; native9 off/on timing in evidence/workloads-native9.json.'
g['last_installed_verification']=installed
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
perf=json.loads((e/'perf-native9.json').read_text());decimal=json.loads((e/'perf-decimal-native9.json').read_text())
for results in [perf,decimal]:
 for row in results['rows']:
  fields=[line.split(',') for line in row['perf_raw'].splitlines() if ',instructions:u,' in line]
  assert len(fields)==1 and float(fields[0][4])==100.0
summary={'time':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds'),'candidate':'native9','candidate_sha256':g['private_candidate_sha256'],'full':{'passed':passed,'skipped':skipped},'focused':29,'installed':installed,'workloads':work['summary'],'deployed':False,'perf':perf['summary'],'decimal_recheck':decimal['summary']}
(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(summary,indent=2,ensure_ascii=False))
