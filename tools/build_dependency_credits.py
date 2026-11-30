"""Build offline credits from installed Python package metadata and notices."""
from importlib import metadata
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import html
import json
import re
import shutil


def build(root):
    destination=root/'app/static/assets/vendor/python';destination.mkdir(parents=True,exist_ok=True)
    rows=[]
    for dist in sorted(metadata.distributions(),key=lambda d:d.metadata.get('Name','').lower()):
        name=dist.metadata.get('Name','unknown');slug=re.sub('[^a-z0-9-]','-',name.lower())
        license=dist.metadata.get('License-Expression')
        if not license:
            license=next((c.rsplit(' :: ',1)[-1] for c in dist.metadata.get_all('Classifier',[]) if c.startswith('License ::') and 'Approved' not in c.rsplit(' :: ',1)[-1]),None)
        if not license:
            value=dist.metadata.get('License','')
            license=value if 0<len(value)<100 else 'See original package notices'
        notices=[]
        for file in dist.files or []:
            path=Path(str(file))
            if not any(p.endswith('.dist-info') for p in path.parts):continue
            if not re.match(r'(?i)^(license|notice|copying)',path.name):continue
            index=next(i for i,piece in enumerate(path.parts) if piece.endswith('.dist-info'))
            relative=Path(*path.parts[index+1:]);target=destination/slug/relative
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(dist.locate_file(file),target);notices.append(slug+'/'+relative.as_posix())
        rows.append({'name':dist.metadata.get('Name',name),'version':dist.version,'license':license,'notices':notices})
    (destination/'index.json').write_text(json.dumps(rows,indent=2)+'\n')
    from tools.publish_docs import markdown_to_html
    lines=['# Python dependencies and original notices','','[Credits and licenses](/docs/40-Legal/Licenses.html)','','| Package | Installed version | License metadata | Original notices |','| --- | --- | --- | --- |']
    for row in rows:
        links=', '.join('['+Path(name).name+'](/assets/vendor/python/'+name+')' for name in row['notices']) or 'See installed package metadata'
        lines.append('| '+row['name']+' | '+row['version']+' | '+row['license'].replace('|','/')+' | '+links+' |')
    (destination/'index.html').write_text(markdown_to_html('\n'.join(lines)),encoding='utf-8')
    return rows


if __name__=='__main__':
    rows=build(Path(__file__).resolve().parents[1]);print('Retained notices for',len(rows),'installed Python packages')
