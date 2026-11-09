from pathlib import Path
import itertools,json,re,collections,time
b=Path('/home/noctis/backend-performance-20261103/focused1');counts=collections.Counter();examples=[];lines=0
with (b/'masks.txt').open() as f:
 for line in itertools.islice(f,12000):
  lines+=1
  if 'syscalls:sys_enter_rt_sigprocmask:' in line:
   m=re.search(r'^(.*?)\s+(\d+) \[.*?how: (0x[0-9a-f]+), nset: (0x[0-9a-f]+), oset: (0x[0-9a-f]+), sigsetsize: (0x[0-9a-f]+)',line)
   if m:counts[(m[1],m[3],m[4],m[6])]+=1
  if len(examples)<44:examples.append(line)
(b/'masks-excerpt.txt').write_text(''.join(examples))
out={'scope':'first 12000 lines of partially decoded trace; not unbiased time sample','decoded_lines':lines,'records':[{'thread':k[0],'how':k[1],'nset':k[2],'sigsetsize':k[3],'count':v} for k,v in counts.items()],'data_bytes':(b/'masks.data').stat().st_size,'decoded_bytes':(b/'masks.txt').stat().st_size,'limits':'tracepoint -c8192 did not limit recording as expected; high observer overhead; perf script timed out after30s. Use solely to confirm call arguments/path, never for FPS or percentages.'}
(b/'masks-summary.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
