import unittest
from tools.network_totals import accumulate
class Totals(unittest.TestCase):
 def test_deltas_reboot_reset_and_absence(self):
  s={};self.assertEqual(accumulate(s,{'a':100},'b','now')['bytes']['a'],0)
  self.assertEqual(accumulate(s,{'a':150},'b','later')['bytes']['a'],50)
  self.assertEqual(accumulate(s,{'a':20},'c','reboot')['bytes']['a'],70)
  self.assertEqual(accumulate(s,{},'c','gone')['bytes']['a'],70)
  self.assertEqual(accumulate(s,{'a':90},'c','back')['bytes']['a'],70)
  self.assertEqual(accumulate(s,{'a':10},'c','reset')['bytes']['a'],80)
if __name__=='__main__':unittest.main()
