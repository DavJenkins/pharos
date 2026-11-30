"""Package only verified public offering payloads for offline recovery/cache use."""
import argparse,json,zipfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.dej_offerings import validate,verified

def package(config,content,output):
 files=validate(config)
 for name,item in files.items():
  if not verified(content/name,item):raise ValueError('Missing or mismatched offering payload: '+name)
 output.parent.mkdir(parents=True,exist_ok=True);partial=output.with_suffix(output.suffix+'.partial')
 with zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED) as archive:
  archive.writestr('offering-registry.json',json.dumps(config,indent=2)+'\n')
  archive.writestr('README.txt','DEJ Software offline content cache\nExtract into an empty folder. On an Ark using the matching registry, run:\nsudo python3 /opt/dataark/tools/install_communication.py --cache /path/to/extracted-folder\nEvery payload is verified before activation. This cache includes no host credentials, setup identities or personal library files.\n')
  for name in files:archive.write(content/name,name)
 partial.replace(output);return len(files)

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--content',type=Path,default=Path('/mnt/storage'));parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 config=json.loads((Path(__file__).resolve().parents[1]/'deploy/reference/communication.json').read_text())
 print('Packaged',package(config,args.content,args.output),'verified public payloads:',args.output)
