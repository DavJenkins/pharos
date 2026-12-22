import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
from fastapi import FastAPI
from app.services import vehicle_reference as v,personal_reference as refs
from app.routers import personal_reference as routes
from test_personal_reference import ASGIClient
import test_personal_reference as reference_tests

VIN='1HGCM82633A004352'
class VehicleTests(unittest.TestCase):
    def test_normalization_and_ocr_candidates_do_not_guess(self):
        self.assertEqual(v.normalize_vin('1hgcm82633a004352'),VIN)
        for invalid in ['1HGCM82633AO04352',VIN+'3','https://example.com','',None]:
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):v.normalize_vin(invalid)
        self.assertEqual(v.candidates('VIN: 1HGCM82633A004352\nVIN: 1 H G C M 8 2 6 3 3 A 0 0 4 3 5 2\n1HGCM82633AO04352'),[VIN])
        self.assertEqual(v.candidates('1HGCM8263\n3A004352'),[])

    def test_photo_local_ocr_and_manual_fallback(self):
        from PIL import Image
        out=io.BytesIO();Image.new('RGB',(800,100),'white').save(out,'PNG')
        with patch.object(v.shutil,'which',return_value='/usr/bin/tesseract'),patch.object(v.subprocess,'check_output',return_value=('VIN: '+VIN).encode()) as run:
            result=v.photo(out.getvalue());self.assertEqual(result['candidates'],[VIN]);self.assertEqual(run.call_args.kwargs['timeout'],25)
        with patch.object(v.shutil,'which',return_value=None):self.assertFalse(v.photo(out.getvalue())['ocr_available'])
        with self.assertRaises(ValueError):v.photo(b'%PDF-bad')
        with self.assertRaises(ValueError):v.photo(b'x'*(12*1024**2+1))

    def test_real_tesseract_reads_synthetic_vin(self):
        if not v.shutil.which('tesseract'):self.skipTest('Tesseract is not installed on this test host')
        from PIL import Image,ImageDraw,ImageFont
        image=Image.new('RGB',(1400,180),'white')
        ImageDraw.Draw(image).text((30,40),'VIN: '+VIN,font=ImageFont.truetype('DejaVuSansMono.ttf',58),fill='black')
        data=io.BytesIO();image.save(data,'PNG')
        self.assertIn(VIN,v.photo(data.getvalue())['candidates'])

    def decode(self,row):
        response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps({'Results':[row]}).encode()
        opener=MagicMock();opener.open.return_value=response
        with patch.object(v,'build_opener',return_value=opener):result=v.decode(VIN,'2003')
        req=opener.open.call_args.args[0];self.assertEqual(req.full_url,'https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/'+VIN+'?format=json&modelyear=2003')
        return result

    def test_decode_and_partial_results_are_not_manual_matches(self):
        result=self.decode({'Make':'HONDA','Model':'Accord','ModelYear':'2003','ErrorCode':'0'})
        self.assertTrue(result['complete']);self.assertEqual(result['finder']['kind'],'manufacturer_manual_finder');self.assertNotIn(VIN,result['finder']['url'])
        self.assertFalse(self.decode({'Make':'HONDA','Model':'','ModelYear':'2003','ErrorCode':'1'})['complete'])

    def test_bad_responses_are_bounded_and_do_not_expose_vin(self):
        for body in [b'<html>blocked</html>',b'x'*(128*1024+1),b'{"Results":[]}',b'{"Results":[{"Make":4}]}']:
            response=MagicMock();response.__enter__.return_value.read.return_value=body
            with patch.object(v,'build_opener') as build:
                build.return_value.open.return_value=response
                with self.assertRaises(ValueError) as error:v.decode(VIN)
                self.assertNotIn(VIN,str(error.exception));self.assertEqual(response.__enter__.return_value.read.call_args.args,(128*1024+1,))
        with patch.object(v,'build_opener') as build:
            build.return_value.open.side_effect=TimeoutError()
            with self.assertRaisesRegex(ValueError,'unavailable'):v.decode(VIN)
        with patch.object(v,'build_opener') as build:
            with self.assertRaises(ValueError):v.decode(VIN,'2003&redirect=evil')
            build.assert_not_called()

    def test_registry_and_no_unknown_make_guess(self):
        self.assertIn('honda.com',v.manual_finder('Honda')['url']);self.assertIsNone(v.manual_finder('Unknown'))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'finders.json';path.write_text(json.dumps({'schema':1,'makers':[{'make':'Bad','aliases':[],'url':'http://example.com','instructions':'Bad'}]}))
            with patch.object(v,'FINDERS',path),self.assertRaises(ValueError):v.finders()

    def test_routes_require_caretaker_and_validate_origin(self):
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=False),patch.object(v,'decode') as decode:
            self.assertEqual(client.post('/personal-reference/vehicle-lookup',json={'vin':VIN}).status_code,401);decode.assert_not_called()
        with patch.object(routes,'authorized',return_value=True),patch.object(v,'decode',return_value={'vin':VIN}) as decode:
            self.assertEqual(client.post('/personal-reference/vehicle-lookup',headers={'origin':'http://evil.example'},json={'vin':VIN}).status_code,403)
            self.assertEqual(client.post('/personal-reference/vehicle-lookup',json={'vin':VIN,'url':'http://evil'}).status_code,400)
            result=client.post('/personal-reference/vehicle-lookup',json={'vin':VIN});self.assertEqual(result.status_code,200);self.assertEqual(result.headers['cache-control'],'no-store');decode.assert_called_once_with(VIN,'')
            self.assertEqual(client.post('/personal-reference/vehicle-photo',content=b'bad',headers={'content-type':'text/html'}).status_code,415)

class VehiclePersistenceTests(unittest.TestCase):
    setUp=reference_tests.PersonalReferenceTests.setUp
    tearDown=reference_tests.PersonalReferenceTests.tearDown
    approve=reference_tests.PersonalReferenceTests.approve
    def test_vehicle_backup_roundtrip_includes_vin_and_photo(self):
        self.config['products'][0].update(type='vehicle',category='Personal',vin=VIN,year='2003')
        self.approve()
        from PIL import Image
        photo=io.BytesIO();Image.new('RGB',(100,100),'white').save(photo,'PNG')
        with patch.object(refs.shutil,'which',return_value=None):refs.label_photo('freezer',photo.getvalue(),False)
        backup=self.root/'vehicle.zip';refs.backup(backup)
        with patch.object(refs,'STORE',self.root/'restored'):
            refs.initialize();refs.restore(backup)
            data=refs.snapshot();self.assertEqual(data['products'][0]['vin'],VIN);self.assertTrue(any(d['kind']=='Equipment label photo' and d['available'] for d in data['documents']))
