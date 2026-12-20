import unittest
from geometry import np,measure,circle

class Geometry(unittest.TestCase):
    def arc(self,span):
        t=np.linspace(0,span,31)
        return np.c_[120+70*np.cos(t),250+70*np.sin(t)]
    def test_exact(self):
        p=self.arc(np.pi/2)
        m=measure(dict(k='Life',p=p))
        np.testing.assert_allclose(circle(p),[120,250,70],atol=1e-6)
        self.assertAlmostEqual(m['coverage'],90)
        self.assertAlmostEqual(m['arc'],35*np.pi)
        self.assertFalse(m['unstable'])
    def test_outlier(self):
        p=self.arc(3)
        p[7]+=40
        self.assertLess(abs(circle(p)[2]-70),2)
    def test_shallow(self):
        self.assertTrue(measure(dict(k='Head',p=self.arc(.2)))['unstable'])
    def test_linear(self):
        self.assertTrue(measure(dict(k='Heart',p=[[1,1],[2,2],[3,3]]))['unstable'])
    def test_basic(self):
        self.assertEqual(measure(dict(k='Width',p=[[0,0],[3,4]]))['length'],5)
        self.assertEqual(measure(dict(k='Angle',p=[[1,0],[0,0],[0,1]]))['angle'],90)
        self.assertAlmostEqual(measure(dict(k='Ellipse',p=[[0,0],[10,20]]))['area'],50*np.pi)
    def test_alternatives(self):
        for k in ['Sine','Spline','Parabola']:
            self.assertTrue(measure(dict(k=k,p=self.arc(2)))['fitLength']>0)
