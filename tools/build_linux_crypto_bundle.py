#!/usr/bin/env python3
"""Download a Debian 13 crypto dependency/source closure without installing it.

Uses isolated APT configuration, lists, cache, locks and an empty package status.
No live package sources, installed packages or network settings are modified.
"""
import argparse,hashlib,json,re,subprocess,os
from pathlib import Path

PACKAGES=('gnupg','gpgv','openssl','ca-certificates','coreutils')

def build(directory,architecture):
    if os.geteuid()==0:raise RuntimeError('Run the isolated downloader as an ordinary user')
    if architecture not in ('arm64','amd64'):raise ValueError('Unsupported package architecture')
    directory=Path(directory).resolve();workspace=(Path.home()/'.cache/dataark').resolve()
    if not directory.is_relative_to(workspace) or directory==workspace:raise ValueError('Output must be below ~/.cache/dataark')
    directory.mkdir(parents=True,exist_ok=True)
    keyring=Path('/usr/share/keyrings/debian-archive-keyring.gpg')
    if not keyring.is_file():raise RuntimeError('Installed Debian archive keyring is required')
    for name in ('lists/partial','archives/partial','sources'):(directory/name).mkdir(parents=True,exist_ok=True)
    status=directory/'empty-status';status.write_text('')
    sources=directory/'sources.list'
    sources.write_text(''.join('deb'+kind+' [arch='+architecture+' signed-by='+str(keyring)+'] '+url+' '+suite+' main\n' for kind in ('','-src') for url,suite in [('https://deb.debian.org/debian','trixie'),('https://deb.debian.org/debian','trixie-updates'),('https://security.debian.org/debian-security','trixie-security')]))
    options=[]
    for key,value in {'Dir::Etc::sourcelist':sources,'Dir::Etc::sourceparts':'-','Dir::State::lists':directory/'lists','Dir::State::status':status,'Dir::Cache::archives':directory/'archives','Dir::Cache::pkgcache':directory/'pkgcache.bin','Dir::Cache::srcpkgcache':directory/'srcpkgcache.bin','APT::Architecture':architecture,'APT::Architectures':architecture,'APT::Get::AllowUnauthenticated':'false','Acquire::AllowInsecureRepositories':'false','Acquire::Retries':'1'}.items():options+=['-o',str(key)+'='+str(value)]
    def apt(*args,cwd=directory):
        result=subprocess.run(['apt-get',*options,*args],cwd=cwd,check=True,capture_output=True,text=True,timeout=900)
        with (directory/'acquisition.log').open('a') as log:log.write(result.stdout+result.stderr)
        return result.stdout
    print('Verifying isolated Debian '+architecture+' repository metadata',flush=True)
    apt('update')
    print('Downloading complete binary dependency closure',flush=True)
    apt('--download-only','--assume-yes','--no-install-recommends','install',*PACKAGES)
    binaries=[];source_versions=set()
    for path in sorted((directory/'archives').glob('*.deb')):
        fields={key:subprocess.check_output(['dpkg-deb','-f',str(path),key],text=True).strip() for key in ('Package','Version','Architecture','Source')}
        source=fields['Source'] or fields['Package'];match=re.fullmatch(r'([^ ]+)(?: \(([^)]+)\))?',source)
        if not match:raise ValueError('Invalid source package metadata')
        source_versions.add((match[1],match[2] or fields['Version']))
        binaries.append({**fields,'file':'archives/'+path.name,'bytes':path.stat().st_size,'sha256':hashlib.file_digest(path.open('rb'),'sha256').hexdigest()})
    if not binaries:raise RuntimeError('No dependency packages downloaded')
    for number,(name,version) in enumerate(sorted(source_versions),1):
        print('Corresponding source '+str(number)+'/'+str(len(source_versions))+': '+name,flush=True)
        apt('--download-only','--assume-yes','--only-source','source',name+'='+version,cwd=directory/'sources')
    records=[]
    for folder in ('sources','lists'):
        for path in sorted((directory/folder).iterdir()):
            if path.is_file() and path.name!='lock':records.append({'file':str(path.relative_to(directory)),'bytes':path.stat().st_size,'sha256':hashlib.file_digest(path.open('rb'),'sha256').hexdigest()})
    result={'schema':1,'distribution':'Debian 13 trixie','architecture':architecture,'requested_packages':list(PACKAGES),'binary_packages':binaries,'source_and_repository_files':records,'verification':'APT authenticated InRelease and index hashes; no insecure/expiry checks disabled','live_package_state_modified':False,'clean_offline_install_test':'outstanding'}
    (directory/'bundle.json').write_text(json.dumps(result,indent=2)+'\n')
    (directory/'README.txt').write_text('Debian 13 '+architecture+' offline cryptographic packages\n\nThis directory contains an authenticated package dependency closure, corresponding source and repository verification metadata. It has not yet passed a clean offline installation test and must not be advertised as a verified client installer. No packages were installed on the build host. Package copyright/license files remain inside each .deb; matching source is in sources/. Never install packages for another distribution release or CPU architecture.\n')
    print('Acquired '+str(len(binaries))+' binary packages and matching sources; clean offline installation is still required.',flush=True)
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path);parser.add_argument('--architecture',choices=('arm64','amd64'),required=True);args=parser.parse_args();build(args.output,args.architecture)
