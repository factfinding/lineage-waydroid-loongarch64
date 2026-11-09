from pathlib import Path
import subprocess,struct,os,json,hashlib
B=Path('/home/noctis/aosp-la64/logs/vulkan-render-20261025')
tool=B/'tools/root/usr/bin/astcenc'
env=dict(os.environ,LD_LIBRARY_PATH=str(B/'tools/root/usr/lib/x86_64-linux-gnu'))
def tga_read(p):
    s=p.read_bytes();ident,cmap,kind=struct.unpack_from('<BBB',s)
    w,h,bits,flags=struct.unpack_from('<HHBB',s,12)
    assert cmap==0 and bits in [24,32] and kind in [2,10]
    stride=bits//8;i=18+ident;pixels=[]
    while len(pixels)<w*h:
        run=s[i] if kind==10 else 0;i+=kind==10
        n=(run&127)+1
        if run&128:vals=[s[i:i+stride]]*n;i+=stride
        else:vals=[s[i+j*stride:i+(j+1)*stride] for j in range(n)];i+=n*stride
        pixels.extend(bytes([v[2],v[1],v[0],v[3] if stride==4 else 255]) for v in vals)
    rows=[b''.join(pixels[y*w:(y+1)*w]) for y in range(h)]
    if not flags&32:rows.reverse()
    assert not flags&16
    return b''.join(rows)
header=[];manifest={}
for block,large in [(b,k) for b in [4,6,8] for k in [False,True]]:
    for lod in [0,1]:
        n=(257>>lod) if large else (8>>lod);h=(259>>lod) if large else n
        tag=('large' if large else 'real')+str(block)
        name=f'{tag}-mip{lod}';f=B/(name+'.tga')
        data=bytearray(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,n,h,32,0x28))
        for y in range(h):
            for x in range(n):
                r=(x*31+y*17+lod*79)%256;g=(x*x*11+y*29+lod*37)%256;b=((x^y)*41+lod*19)%256;a=64+(x*13+y*23)%192
                data.extend([b,g,r,a])
        f.write_bytes(data)
        astc=B/(name+'.astc');dec=B/(name+'-decoded.tga')
        subprocess.run([str(tool),'-cl',str(f),str(astc),f'{block}x{block}','-thorough','-j','2'],env=env,capture_output=True,check=True)
        subprocess.run([str(tool),'-dl',str(astc),str(dec)],env=env,capture_output=True,check=True)
        for suffix,data in [('compressed',astc.read_bytes()[16:]),('reference',tga_read(dec))]:
            symbol=f'{tag}_{lod}_{suffix}'
            header.append('static const unsigned char '+symbol+'[] = {'+','.join(str(v) for v in data)+'};')
        manifest[name]={'input_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'astc_sha256':hashlib.sha256(astc.read_bytes()).hexdigest(),'reference_sha256':hashlib.sha256(tga_read(dec)).hexdigest()}
(B/'fixtures.h').write_text('\n'.join(header))
(B/'fixtures.json').write_text(json.dumps(manifest,indent=2))
print('Generated nonconstant ASTC 4x4/6x6/8x8 fixtures and Arm CPU decoder references')
