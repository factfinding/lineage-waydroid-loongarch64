from pathlib import Path
import subprocess,json,os,zipfile
b=Path('/home/noctis/aosp-la64/logs/vulkan-20261025');base=b.parent.parent;root=base/'lineage-waydroid-23.2';sdk=base/'android-sdk';bt=sdk/'build-tools/36.1.0';jdk=root/'prebuilts/jdk/jdk21/linux-x86';env=os.environ.copy();env['JAVA_HOME']=str(jdk);env['PATH']=str(jdk/'bin')+':'+env['PATH'];android=sdk/'platforms/android-36/android.jar';ndk=sdk/'ndk/28.0.13004108'
def run(cmd):subprocess.run(list(map(str,cmd)),check=True,env=env)
(b/'classes').mkdir(exist_ok=True);(b/'dex').mkdir(exist_ok=True)
run([jdk/'bin/javac','-source','8','-target','8','-classpath',android,'-d',b/'classes',b/'MainActivity.java'])
run([bt/'d8','--lib',android,'--output',b/'dex',*list((b/'classes').rglob('*.class'))])
key=b/'test-key.jks'
if not key.exists():run([jdk/'bin/keytool','-genkeypair','-keystore',key,'-storepass','android','-keypass','android','-alias','test','-dname','CN=Vulkan Probe','-keyalg','RSA','-validity','365'])
for abi,arch in [('loongarch64','la64'),('arm64-v8a','arm64')]:
 lib=b/('libvkprobe-'+arch+'.so')
 if arch=='la64':
  cmd=json.loads((b/'probe-la64-command.json').read_text());cmd=[x for x in cmd if x not in ['-fPIE','-pie','-Wl,--dynamic-linker=/system/bin/linker64']];cmd=[x.replace('/crtbegin_dynamic/','/crtbegin_so/').replace('/crtbegin_dynamic.o','/crtbegin_so.o').replace('/crtend_android/','/crtend_so/').replace('/crtend_android.o','/crtend_so.o').replace(str(b/'probe-la64'),str(lib)) for x in cmd];cmd+=['-fPIC','-shared','-DPROBE_JNI','-llog']
 else:cmd=[ndk/'toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android29-clang','-std=c11','-O2','-fPIC','-shared','-Wall','-Wextra','-Werror','-DPROBE_JNI',b/'probe.c','-lvulkan','-landroid','-llog','-o',lib]
 run(cmd)
 manifest=b/('AndroidManifest-'+arch+'.xml');manifest.write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.example.vulkanprobe.'+arch+'"><uses-sdk android:minSdkVersion="29" android:targetSdkVersion="28"/><application android:label="Vulkan Probe '+arch+'" android:debuggable="true" android:extractNativeLibs="true"><activity android:name="org.example.vulkanprobe.MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
 apk=b/('probe-'+arch+'-unsigned.apk');run([bt/'aapt2','link','-I',android,'--manifest',manifest,'-o',apk])
 with zipfile.ZipFile(apk,'a',compression=zipfile.ZIP_DEFLATED) as z:z.write(b/'dex/classes.dex','classes.dex');z.write(lib,'lib/'+abi+'/libvkprobe.so')
 aligned=b/('probe-'+arch+'-aligned.apk');run([bt/'zipalign','-f','4',apk,aligned]);run([bt/'apksigner','sign','--ks',key,'--ks-pass','pass:android','--out',b/('probe-'+arch+'.apk'),aligned])
 print('built',arch)
