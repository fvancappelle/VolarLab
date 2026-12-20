import unittest
import numpy as np
from heart75 import score, views
from curve_validation import models

class Review(unittest.TestCase):
 def test_views(self):
    a=np.full((928,880),128,np.uint8)
    self.assertEqual(set(views(a)),{'gray','contrast','flat'})
 def test_paths(self):
    p=np.column_stack([np.arange(100),np.zeros(100)])
    self.assertEqual(score([p,p,p])['status'],'Consistent')
    self.assertEqual(score([p,p,None])['status'],'Insufficient coverage')
    self.assertEqual(score([p,p,p+[0,12]])['status'],'Check divergence')
 def test_arc(self):
    s=np.linspace(0,1.3,41)
    for result in models(np.c_[np.sin(s),np.cos(s)]):
        self.assertLess(result['circle'],1e-6)
