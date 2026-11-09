from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector39-oracle.py').read_text().replace('352','128').replace('360','132').replace('op<8','op<4').replace('(16+op)*4','(4+op)*4').replace('Vector39','Vector41').replace('65536','32768')
(b/'generate-vector41-oracle.py').write_text(s);(b/'start-vector41-oracle.py').write_text((b/'start-vector39-oracle.py').read_text().replace('39','41'))
