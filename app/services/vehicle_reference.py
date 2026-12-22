"""Local VIN photo reading and explicitly requested NHTSA identification.

No photograph leaves the Ark. Nothing is persisted here. Finder links are
manufacturer selection pages, never a claim that a particular PDF applies.
"""
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError

FINDERS = Path(__file__).resolve().parents[2]/'deploy/reference/vehicle-manual-finders.json'
VIN_PATTERN = r'[A-HJ-NPR-Z0-9]{17}'


def normalize_vin(value):
    if not isinstance(value,str) or len(value)>80:raise ValueError('Enter the complete 17-character VIN.')
    vin=re.sub(r'[\s-]','',value.upper())
    if not re.fullmatch(VIN_PATTERN,vin):raise ValueError('Enter 17 VIN characters; VINs do not contain I, O or Q. Check the photo rather than guessing.')
    return vin


def candidates(text):
    found=[]
    for line in text.upper().splitlines():
        # A whole contiguous VIN or a spaced VIN following its label; never
        # substitute lookalike letters or join unrelated lines.
        values=re.findall(r'(?<![A-Z0-9])('+VIN_PATTERN+r')(?![A-Z0-9])',line)
        match=re.search(r'\bVIN\s*[:#.-]?\s*(.*)',line)
        if match:
            compact=re.sub(r'[\s-]','',match[1])
            if re.fullmatch(VIN_PATTERN,compact):values.append(compact)
        for value in values:
            if value not in found:found.append(value)
    return found[:12]


def normalized_photo(data):
    from PIL import Image, ImageOps, UnidentifiedImageError
    if len(data)>12*1024**2:raise ValueError('Choose a JPEG or PNG up to 12 MiB.')
    try:
        with Image.open(io.BytesIO(data)) as original:
            if original.format not in ('JPEG','PNG') or original.width*original.height>20_000_000:raise ValueError('Choose a JPEG or PNG up to 20 megapixels.')
            image=ImageOps.exif_transpose(original).convert('RGB');image.thumbnail((2400,2400))
            clean=Image.new('RGB',image.size,'white');clean.paste(image)
            return clean
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError):raise ValueError('Choose a readable JPEG or PNG label photo.') from None


def photo(data):
    image=normalized_photo(data)
    available=bool(shutil.which('tesseract'));raw=''
    message='Check every VIN character against the photo before looking it up.'
    if available:
        with tempfile.TemporaryDirectory(prefix='dataark-vin-') as folder:
            path=Path(folder)/'label.png';image.save(path)
            try:raw=subprocess.check_output(['tesseract',str(path),'stdout','--psm','6'],stderr=subprocess.DEVNULL,timeout=25,env={**os.environ,'OMP_THREAD_LIMIT':'1'}).decode('utf-8',errors='replace')[:8000]
            except (OSError,subprocess.SubprocessError):message='Photo reading failed. Enter the VIN or year, make and model manually.'
    else:message='Photo reading is not installed on this host. Enter the VIN or year, make and model manually.'
    return {'ocr_available':available,'text':raw,'candidates':candidates(raw),'message':message}


def finders():
    value=json.loads(FINDERS.read_text())
    if value.get('schema')!=1 or not isinstance(value.get('makers'),list):raise ValueError('Vehicle manual finder configuration is invalid.')
    from urllib.parse import urlsplit
    seen=set()
    for item in value['makers']:
        if set(item)!={'make','aliases','url','instructions'} or not isinstance(item['aliases'],list):raise ValueError('Vehicle manual finder configuration is invalid.')
        for key in ['make','url','instructions']:
            if not isinstance(item[key],str) or not item[key] or len(item[key])>1500:raise ValueError('Vehicle manual finder configuration is invalid.')
        u=urlsplit(item['url'])
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment or u.port not in (None,443):raise ValueError('Vehicle manual finder must use an official HTTPS page.')
        for alias in [item['make'],*item['aliases']]:
            if not isinstance(alias,str) or not alias.strip() or len(alias)>100 or alias.casefold() in seen:raise ValueError('Vehicle manual finder aliases must be unique.')
            seen.add(alias.casefold())
    return value['makers']


def manual_finder(make):
    if not isinstance(make,str) or len(make)>300:raise ValueError('Enter a manufacturer.')
    for item in finders():
        if make.strip().casefold() in [x.casefold() for x in [item['make'],*item['aliases']]]:
            return {**item,'kind':'manufacturer_manual_finder'}
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


def decode(vin,year=''):
    vin=normalize_vin(vin)
    if not isinstance(year,(str,int)) or isinstance(year,bool):raise ValueError('Enter a four-digit model year or leave it blank.')
    year=str(year).strip()
    if year and (not re.fullmatch(r'\d{4}',year) or not 1980<=int(year)<=2100):raise ValueError('Enter a model year from 1980 to 2100, or leave it blank.')
    url='https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/'+vin+'?format=json'+('&modelyear='+year if year else '')
    try:
        with build_opener(NoRedirect()).open(Request(url,headers={'Accept':'application/json'}),timeout=15) as response:
            raw=response.read(128*1024+1)
            if len(raw)>128*1024:raise ValueError()
            value=json.loads(raw)
        results=value.get('Results')
        if not isinstance(results,list) or len(results)!=1 or not isinstance(results[0],dict):raise ValueError()
        row=results[0]
        def field(key):
            v=row.get(key) or ''
            if not isinstance(v,str) or len(v)>300:raise ValueError()
            return v.strip()
        make,model,model_year=field('Make'),field('Model'),field('ModelYear')
        if model_year and not re.fullmatch(r'\d{4}',model_year):raise ValueError()
        complete=bool(make and model and model_year and field('ErrorCode')=='0')
    except (OSError,URLError,ValueError,TypeError,AttributeError):
        raise ValueError('NHTSA identification is unavailable or returned an unreadable response. Retry later, or enter year, make and model manually. No equipment has been saved.') from None
    return {'vin':vin,'make':make,'model':model,'year':model_year,'complete':complete,'message':('NHTSA returned these details. Confirm them against the vehicle before saving.' if complete else 'NHTSA could not fully identify this VIN. Check every character and review or enter the vehicle details manually.'),'finder':manual_finder(make)}
