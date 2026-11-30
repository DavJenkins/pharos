import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import publisher_link_repair as repair
from app.services.manifest import atomic_write

class PublisherRelocation(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        folder=self.root/'deploy/reference';folder.mkdir(parents=True)
        self.old='https://www.coreknowledge.org/wp-content/uploads/2021/05/CKSci_G4U6_old_SR.pdf'
        self.new='https://www.coreknowledge.org/wp-content/uploads/2021/05/CKSci_G4U6_SR-new.pdf'
        self.page='https://www.coreknowledge.org/free-resource/cksci-unit-6-human-respiration-and-circulation/'
        self.row={'id':'ck-1234567890123456','publisher':'Core Knowledge Foundation','url':self.old,'contexts':[{'unit':'CKSci Unit 6: Human Respiration and Circulation','grades':['4'],'roles':['Student material'],'source_page':self.page}]}
        self.catalogue=folder/'curriculum-catalogue.json';self.catalogue.write_text(json.dumps({'records':[self.row]}))
        self.asset={'id':'curriculum-'+self.row['id'],'relative_path':'curriculum/book.pdf'}

    def discover(self,links,validator=None):
        page=''.join('<a href="'+link+'">PDF</a>' for link in links).encode()
        def fetch(url,limit):return page if url==self.page else b'%PDF-verified-fixture'
        return repair.discover(self.asset,self.old,self.root,fetch,validator or (lambda data,rule:{'pages':52,'license':'fixture'}))

    def test_unique_correct_component_and_grade(self):
        result=self.discover([self.new,self.new,self.new.replace('_SR-','_TG-'),self.new.replace('G4U6','G5U6'),'https://elsewhere.example/CKSci_G4U6_SR-new.pdf'])
        self.assertEqual(result['url'],self.new);self.assertEqual(result['pages'],52)

    def test_ambiguous_replacements_require_review(self):
        with self.assertRaisesRegex(ValueError,'unique'):self.discover([self.new,self.new.replace('new','other')])

    def test_no_cross_host_or_non_pdf_candidates(self):
        for url in ['http://www.coreknowledge.org/CKSci_G4U6_SR.pdf','https://evil.example/CKSci_G4U6_SR.pdf',self.new+'.exe','//127.0.0.1/CKSci_G4U6_SR.pdf']:
            with self.subTest(url=url),self.assertRaises(ValueError):self.discover([url])

    def test_document_validation_failure_never_proposes_link(self):
        def reject(data,rule):raise ValueError('Wrong grade or missing license')
        with self.assertRaisesRegex(ValueError,'Wrong grade'):self.discover([self.new],reject)

    def test_unsupported_shared_or_nonpublisher_recipe_is_not_guessed(self):
        self.row['contexts'].append(self.row['contexts'][0]);self.catalogue.write_text(json.dumps({'records':[self.row]}))
        with self.assertRaisesRegex(ValueError,'Shared'):self.discover([self.new])
        self.assertIsNone(repair.recipe({'id':'unrelated-document'},self.root))

    def test_multi_file_failure_restores_every_original(self):
        one=self.root/'one';two=self.root/'two';one.write_bytes(b'old one');two.write_bytes(b'old two');journal=self.root/'private/current.json';failed=[False]
        def write(path,data):
            if path==two and data==b'new two' and not failed[0]:failed[0]=True;raise OSError('injected write failure')
            atomic_write(path,data)
        with patch('app.services.manifest.atomic_write',side_effect=write):
            with self.assertRaisesRegex(OSError,'injected'):repair.commit({one:b'new one',two:b'new two'},journal)
        self.assertEqual(one.read_bytes(),b'old one');self.assertEqual(two.read_bytes(),b'old two');self.assertEqual(json.loads(journal.read_text())['state'],'rolled_back')

    def test_successful_commit_preserves_private_checkpoint(self):
        target=self.root/'config';target.write_bytes(b'old');journal=self.root/'private/current.json'
        repair.commit({target:b'new'},journal);self.assertEqual(target.read_bytes(),b'new')
        self.assertEqual(json.loads(journal.read_text())['state'],'committed');self.assertEqual((journal.parent/'0.before').read_bytes(),b'old')

    def test_recovery_rejects_unapproved_target(self):
        target=self.root/'config';target.write_bytes(b'old');journal=self.root/'private/current.json';repair.commit({target:b'new'},journal)
        record=json.loads(journal.read_text());record['state']='prepared';journal.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError,'Invalid'):repair.recover(journal,set())
        self.assertEqual(target.read_bytes(),b'new')
