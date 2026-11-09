from pathlib import Path
import subprocess,json,struct
b=Path('/home/noctis/aosp-la64/logs/vulkan-20261025');root=b.parent.parent/'lineage-waydroid-23.2';ndk=b.parent.parent/'android-sdk/ndk/28.0.13004108'
subprocess.run([str(ndk/'shader-tools/linux-x86_64/glslc'),str(b/'compute.comp'),'-o',str(b/'shader.spv')],check=True)
s=(b/'shader.spv').read_bytes();(b/'shader.h').write_text('static const uint32_t shader[] = {'+','.join(hex(x[0]) for x in struct.iter_unpack('<I',s))+'};\n')
cmd=json.loads((b.parent/'helper-gpu-identity-20260926/probe-build-command.json').read_text());cmd=[x.replace('/home/noctis/aosp-la64/lineage-waydroid-loongarch64/tests/gpu-identity/probe.c',str(b/'probe.c')).replace('/home/noctis/aosp-la64/logs/helper-gpu-identity-20260926/candidate/probe',str(b/'probe-la64')).replace('-lEGL','-lvulkan').replace('-lGLESv2','-landroid') for x in cmd]
subprocess.run(cmd,check=True);(b/'probe-la64-command.json').write_text(json.dumps(cmd,indent=2))
cmd=[str(ndk/'toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android29-clang'),'-std=c11','-O2','-Wall','-Wextra','-Werror',str(b/'probe.c'),'-lvulkan','-landroid','-o',str(b/'probe-arm64')];subprocess.run(cmd,check=True);(b/'probe-arm64-command.json').write_text(json.dumps(cmd,indent=2))
print('Both standalone probes compiled')
