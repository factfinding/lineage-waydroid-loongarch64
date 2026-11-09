from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector39-oracle.py').read_text();a=s.index(' for(unsigned op=0;');z=s.index(' register U x0',a);s=s[:a]+s[z:]
s=s.replace('352','2248').replace('360','2248').replace('Vector39','Vector42').replace('+65536','')
s=s.replace("'byte_lane_comparisons':65536*16,",'')
# No byte-exhaustive table for widening operations; only the complete ARM result table is used.
(b/'generate-vector42-oracle.py').write_text(s);(b/'start-vector42-oracle.py').write_text((b/'start-vector39-oracle.py').read_text().replace('39','42'))
