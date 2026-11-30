#!/usr/bin/env python3
"""Package a tested, authenticated Debian crypto snapshot and matching sources."""
import argparse,gzip,hashlib,json,tarfile
from pathlib import Path

INSTALL=r'''#!/bin/sh
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
case "${1:---check}" in --check|--install) ;; *) echo 'Use --check or --install'; exit 2;; esac
. /etc/os-release
test "${ID:-}" = debian && test "${VERSION_CODENAME:-}" = trixie || { echo 'This bundle requires Debian 13 (trixie).'; exit 2; }
test "$(dpkg --print-architecture)" = "$(cat "$bundle/architecture")" || { echo 'CPU architecture does not match this bundle.'; exit 2; }
(cd "$bundle" && sha256sum --quiet -c SHA256SUMS)
echo 'Bundle checksums and Debian/CPU target verified.'
test "${1:---check}" = --install || exit 0
test "$(id -u)" = 0 || { echo 'Run sudo ./install-offline.sh --install to install.'; exit 2; }
temporary=$(mktemp -d)
trap 'rm -rf -- "$temporary"' EXIT HUP INT TERM
mkdir -p "$temporary/archives/partial"
for package in "$bundle"/archives/*.deb; do ln -s "$package" "$temporary/archives/"; done
DEBIAN_FRONTEND=noninteractive apt-get -o Dir::Cache::archives="$temporary/archives" -o Dir::State::lists="$bundle/lists" -o Dir::Etc::sourcelist="$bundle/sources.list" -o Dir::Etc::sourceparts=- --no-download --assume-yes --no-install-recommends install gnupg gpgv openssl ca-certificates coreutils
echo 'Offline cryptographic packages installed. Existing system repository configuration was not changed.'
'''

def package(directory,output,test_log):
    directory=Path(directory);output=Path(output);config=json.loads((directory/'bundle.json').read_text());architecture=config['architecture']
    if architecture not in ('arm64','amd64'):raise ValueError('Unexpected bundle architecture')
    label='ARM64' if architecture=='arm64' else 'AMD64'
    if 'PASS clean Debian '+label+' offline installation and signing/verification' not in Path(test_log).read_text():raise ValueError('Passing clean offline test evidence required')
    config['clean_offline_install_test']={'passed':True,'image':'debian:trixie-slim','image_digest':'sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0','network':'none','checks':['complete package installation','disposable signing key generation','signing','verification']}
    (directory/'bundle.json').write_text(json.dumps(config,indent=2)+'\n')
    (directory/'architecture').write_text(architecture+'\n')
    (directory/'install-offline.sh').write_text(INSTALL);(directory/'install-offline.sh').chmod(0o755)
    (directory/'README.txt').write_text('Debian 13 '+architecture+' offline OpenPGP and cryptographic tools\n\nExtract this archive on the matching Debian 13 system. Run ./install-offline.sh --check to verify target and file hashes. To install, run sudo ./install-offline.sh --install. The default is check-only. Installation uses the complete local package cache with downloads prohibited and does not replace system repository configuration. It may install or upgrade the listed cryptographic packages and required dependencies.\n\nThis is a frozen package snapshot acquired on 2026-11-29, not an operating-system image. Both acquisition and clean installation were verified: signed Debian repository metadata during acquisition, then installation and signing/verification in a clean network-disabled Debian container. It is not a claim of testing every physical computer or all of its existing customizations.\n\narchives/ contains native packages. sources/ contains the corresponding source packages. lists/ and sources.list retain repository verification context. bundle.json records versions and SHA-256 values. Package copyright/license notices are included in their .deb files and source archives; full common license texts are under licenses/. Keep source and notices with any redistribution.\n\nGenerate and keep your own private keys on private storage. No real user keys or credentials are included. The accompanying Ark OpenPGP guide covers encryption, signatures, backup, restoration and revocation.\n')
    licenses=directory/'licenses';licenses.mkdir(exist_ok=True)
    for name in ('GPL-2','GPL-3','LGPL-2.1','LGPL-3','Apache-2.0'):
        original=Path('/usr/share/common-licenses')/name
        if original.is_file():(licenses/name).write_bytes(original.read_bytes())
    names=['README.txt','bundle.json','architecture','install-offline.sh','sources.list']
    for folder in ('archives','sources','lists','licenses'):
        names += [p.relative_to(directory).as_posix() for p in (directory/folder).rglob('*') if p.is_file() and p.name!='lock' and 'partial' not in p.relative_to(directory).parts]
    for record in config['binary_packages']+config['source_and_repository_files']:
        path=directory/record['file']
        if path.is_symlink() or path.stat().st_size!=record['bytes'] or hashlib.file_digest(path.open('rb'),'sha256').hexdigest()!=record['sha256']:raise ValueError('Acquired package metadata changed: '+record['file'])
    checksum=''.join(hashlib.file_digest((directory/name).open('rb'),'sha256').hexdigest()+'  '+name+'\n' for name in sorted(names))
    (directory/'SHA256SUMS').write_text(checksum);names.append('SHA256SUMS')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=1,mtime=0) as compressed,tarfile.open(fileobj=compressed,mode='w|') as archive:
        for name in sorted(names):
            path=directory/name
            if path.is_symlink():raise ValueError('Symlink in package')
            info=tarfile.TarInfo(name);info.size=path.stat().st_size;info.mode=0o755 if name=='install-offline.sh' else 0o644;info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
            with path.open('rb') as stream:archive.addfile(info,stream)
    result={'file':output.name,'bytes':output.stat().st_size,'sha256':hashlib.file_digest(output.open('rb'),'sha256').hexdigest(),'architecture':architecture,'binary_packages':len(config['binary_packages']),'files':len(names),'clean_offline_test':'passed'}
    output.with_suffix(output.suffix+'.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True);return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--test-log',type=Path,required=True);args=parser.parse_args();package(args.directory,args.output,args.test_log)
