from r7geometry import *
def load7(name='crease_measurements'):
 t=pd.read_csv(E/(name+'.csv'),low_memory=False);z=np.load(E/'ordered_coordinates.npz')
 return t,z['p'],z['q']
