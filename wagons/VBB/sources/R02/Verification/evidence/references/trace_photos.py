import json
import numpy as np
from pathlib import Path
from PIL import Image
P=Path(__file__).parent
im=Image.open(P/'VBA_200260_Westbury_20061030.jpg')
corners=np.array([[129,378],[903,337],[902,562],[132,570]],float)
dst=np.array([[0,0],[1000,0],[1000,300],[0,300]],float)
A=[];b=[]
for (x,y),(u,v) in zip(corners,dst):
 A.append([x,y,1,0,0,0,-u*x,-u*y]);b.append(u)
 A.append([0,0,0,x,y,1,-v*x,-v*y]);b.append(v)
H=np.append(np.linalg.solve(np.array(A),b),1).reshape(3,3)
I=np.linalg.inv(H);I=I/I[2,2]
out=im.transform((1001,301),Image.Transform.PERSPECTIVE,I.flatten()[:8],Image.Resampling.BICUBIC)
out.save(P/'200260_rectified_analysis.png')
pts=np.array([[275,643],[769,644],[195,475],[301,470],[408,466],[195,521],[301,517],[408,512],[493,353],[495,561],[881,450],[881,491]],float)
t=np.c_[pts,np.ones(len(pts))]@H.T;t=t[:,:2]/t[:,2,None]
sx=83/(t[1,0]-t[0,0]);sy=(6*12+6.5)/3/300
print('rectified image points:',t.tolist());print('scale_x_oo',sx,'scale_z_oo',sy,'side_span_oo',sx*1000)
for n,a in zip(['axleL','axleR','handle1top','handle2top','handle3top','handle1bottom','handle2bottom','handle3bottom','seamtop','seambottom','RHtop','RHbottom'],t):print(n,[a[0]*sx,(300-a[1])*sy])
data={'source':'https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-chwkp8c/A','photo':'VBA200260, Westbury, 30 October 2006, Martyn Read archive','photo_size_px':[1280,960],'source_quadrilateral_px':corners.tolist(),'method':'Planar perspective rectification of side doors. Horizontal scale from projected axle centres at known 20 ft 9 in wheelbase; vertical scale from known 6 ft 6.5 in doorway height. Axle centres lie off door plane, so x-derived envelope is approximate. Do not use this photo to override diagram principal dimensions.','axle_centres_px':[[275,643],[769,644]],'wheelbase_model_mm':83,'doorway_height_model_mm':26.1666666667,'rectified_scale_x_mm_per_px':float(sx),'rectified_scale_z_mm_per_px':float(sy),'inferred_door_span_mm':float(sx*1000),'target_photo_tolerance_model_mm':1.0,'perspective_matrix':H.tolist(),'feature_points_rectified_px':t.tolist()}
(P/'trace_200260.json').write_text(json.dumps(data,indent=2))
