#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Build pinned LLVM workloads for Android LA64 and ARM64 with one Clang.

Read tests/native-translation-bench/README.md. No device access or product edits.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
REVISION = '4c0824abd6755705b37248be0c83dc614154adbe'
SUBDIRS = ['cmake', 'tools', 'litsupport'] + [
    'MultiSource/Benchmarks/' + p for p in ['SciMark2-C', 'TSVC', 'Bullet', '7zip']]


def run(cmd, **kwargs):
    return subprocess.run([str(c) for c in cmd], check=True, **kwargs)


def link(src, dest):
    if not src.exists():
        raise FileNotFoundError(src)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink() and dest.resolve() == src.resolve():
        return
    dest.symlink_to(src)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--suite', type=Path, default=WORKSPACE / 'benchmark-workspace/llvm-test-suite')
    parser.add_argument('--scalar', action='store_true')
    parser.add_argument('--fp-contract', action='store_true',
                        help='build with -ffp-contract=fast (FMA/FMLA heavy code)')
    parser.add_argument('--jobs', type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 8:
        parser.error('--jobs must be between 1 and 8')
    output, suite = args.output.resolve(), args.suite.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if not suite.exists():
        run(['git', 'clone', '--filter=blob:none', '--no-checkout',
             'https://github.com/llvm/llvm-test-suite.git', suite])
        run(['git', '-C', suite, 'sparse-checkout', 'set', *SUBDIRS])
        run(['git', '-C', suite, 'checkout', '--detach', REVISION])
    revision = subprocess.check_output(['git', '-C', str(suite), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REVISION or subprocess.check_output(['git', '-C', str(suite), 'status', '--porcelain'], text=True).strip():
        raise RuntimeError('Use a clean checkout at the pinned llvm-test-suite revision')
    android = WORKSPACE / 'lineage-waydroid-23.2'
    clang = android / 'prebuilts/clang/host/linux-x86/clang-r563880c'
    ndk = WORKSPACE / 'android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/sysroot'
    intermediates = android / 'out/soong/.intermediates/bionic'
    metadata = {'llvm_suite_revision': revision, 'scalar': args.scalar, 'fp_contract': args.fp_contract,
                'compiler': subprocess.check_output([str(clang / 'bin/clang'), '--version'], text=True),
                'source': str(suite), 'commands': [], 'binaries': {}, 'adapter_sha256': {},
                'static_runtime_sha256': {}}
    for path in sorted((ROOT / 'tests/native-translation-bench').iterdir()):
        if path.is_file() and path.suffix in ['.c', '.cpp', '.txt']:
            metadata['adapter_sha256'][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for arch, triple, api in [('loongarch64', 'loongarch64-linux-android', '10000'),
                              ('aarch64', 'aarch64-linux-android', '35')]:
        sysroot = output / 'sysroots' / arch
        link(android / 'out/soong/ndk/sysroot/usr/include', sysroot / 'usr/include')
        lib = sysroot / 'usr/lib' / triple / api
        if arch == 'loongarch64':
            for name in ['libc', 'libm', 'libdl']:
                link(intermediates / name / name / 'android_loongarch64_shared_current' / (name + '.so'), lib / (name + '.so'))
            for name in ['crtbegin_dynamic', 'crtend_android']:
                link(intermediates / 'libc' / name / 'android_loongarch64' / (name + '.o'), lib / (name + '.o'))
        else:
            for src in (ndk / 'usr/lib' / triple / api).iterdir():
                if src.is_file():
                    link(src, lib / src.name)
        cxx = clang / 'android_libc++/ndk' / arch
        common = f'--target={triple}{api} --sysroot={sysroot} -B{lib} -isystem {sysroot}/usr/include/{triple} -fPIE'
        if arch == 'loongarch64':
            common += ' -march=loongarch64 -mabi=lp64d -mlsx -mno-lasx'
        else:
            common += ' -march=armv8-a -mno-outline-atomics'
        cpp = common + f' -nostdinc++ -isystem {cxx}/include/c++/v1 -isystem {clang}/include/c++/v1'
        archives = [cxx / 'lib/libc++_static.a', cxx / 'lib/libc++abi.a',
                    clang / 'runtimes_ndk_cxx' / arch / 'libunwind.a']
        for archive in archives:
            metadata['static_runtime_sha256'][str(archive)] = hashlib.sha256(archive.read_bytes()).hexdigest()
        toolchain = output / (arch + '.cmake')
        toolchain.write_text('\n'.join([
            'set(CMAKE_SYSTEM_NAME Linux)', f'set(CMAKE_SYSTEM_PROCESSOR {arch})',
            f'set(CMAKE_C_COMPILER "{clang}/bin/clang")',
            f'set(CMAKE_CXX_COMPILER "{clang}/bin/clang++")',
            f'set(CMAKE_AR "{clang}/bin/llvm-ar")',
            f'set(CMAKE_RANLIB "{clang}/bin/llvm-ranlib")',
            f'set(CMAKE_C_FLAGS_INIT "{common}")',
            f'set(CMAKE_CXX_FLAGS_INIT "{cpp}")',
            f'set(CMAKE_EXE_LINKER_FLAGS_INIT "-L{lib} -nostdlib++ -Wl,--build-id=sha1 -pie")',
            'set(CMAKE_CXX_STANDARD_LIBRARIES "-Wl,--start-group ' + ' '.join(map(str, archives)) + ' -Wl,--end-group -lm -ldl")',
        ]) + '\n')
        build = output / arch
        commands = [
            ['cmake', '-G', 'Ninja', '-S', ROOT / 'tests/native-translation-bench', '-B', build,
             '-DCMAKE_MAKE_PROGRAM=' + str(android / 'prebuilts/build-tools/linux-x86/bin/ninja'),
             '-DCMAKE_TOOLCHAIN_FILE=' + str(toolchain), '-DLLVM_SUITE=' + str(suite),
             '-DCMAKE_C_FLAGS=' + common, '-DCMAKE_CXX_FLAGS=' + cpp,
             '-DBENCH_SCALAR=' + ('ON' if args.scalar else 'OFF'),
             '-DBENCH_FP_CONTRACT=' + ('ON' if args.fp_contract else 'OFF'), '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'],
            ['cmake', '--build', build, '-j', args.jobs]]
        with (output / (arch + '-build.log')).open('w') as log:
            for cmd in commands:
                metadata['commands'].append(list(map(str, cmd)))
                print(shlex.join(map(str, cmd)), flush=True)
                try:
                    run(cmd, stdout=log, stderr=subprocess.STDOUT)
                except subprocess.CalledProcessError:
                    print((output / (arch + '-build.log')).read_text()[-12000:])
                    raise
        for binary in (build / 'bin').iterdir():
            metadata['binaries'][arch + '/' + binary.name] = hashlib.sha256(binary.read_bytes()).hexdigest()
        print(f'{arch}: built {len(list((build / "bin").iterdir()))} executables', flush=True)
    (output / 'build.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    main()
