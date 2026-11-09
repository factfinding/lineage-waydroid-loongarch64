from pathlib import Path
import subprocess,json,struct,hashlib
B=Path('/home/noctis/aosp-la64/logs/vulkan-render-20261025')
N=Path('/home/noctis/aosp-la64/android-sdk/ndk/28.0.13004108')
headers=[]
for f,var in [('scene.vert','vert'),('scene.frag','frag'),('skin.comp','comp')]:
    out=B/(f+'.spv')
    subprocess.run([str(N/'shader-tools/linux-x86_64/glslc'),'--target-env=vulkan1.1','-O',str(B/f),'-o',str(out)],check=True)
    headers.append('static const uint32_t '+var+'[] = {'+','.join(hex(x[0]) for x in struct.iter_unpack('<I',out.read_bytes()))+'};')
(B/'shaders.h').write_text('\n'.join(headers))
for arch in ['la64','arm64']:
    cmd=json.loads(Path('/home/noctis/aosp-la64/logs/vulkan-20261025/probe-'+arch+'-command.json').read_text())
    cmd=[x.replace('/logs/vulkan-20261025/probe.c','/logs/vulkan-render-20261025/render.c').replace('/logs/vulkan-20261025/probe-'+arch,'/logs/vulkan-render-20261025/render-'+arch) for x in cmd]
    subprocess.run(cmd,check=True)
    (B/('build-'+arch+'.json')).write_text(json.dumps(cmd,indent=2))
print(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in B.iterdir() if p.suffix in ['.c','.vert','.frag','.comp','.spv'] or p.name.startswith('render-')},indent=2))
