"""Reproduce the analytical homography for Hugh Llewelyn's VCA 200480 photo.

Input image: vca200480.jpg, 1600x1071, from
https://live.staticflickr.com/7886/32549294347_93036efd7e_h.jpg
Source page: https://www.flickr.com/photos/camperdown/32549294347/
Image and adapted output: CC BY-SA 2.0, Hugh Llewelyn.
This is a rough photographic measurement, not an orthographic survey.
"""
from pathlib import Path
import json
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
corners = np.array([[179,380],[1356,312],[1363,649],[174,616]], dtype=float)
normalised = np.array([[0,1],[1,1],[1,0],[0,0]], dtype=float)
matrix, target = [], []
for (x,y),(u,v) in zip(corners, normalised):
    matrix.extend([[x,y,1,0,0,0,-u*x,-u*y], [0,0,0,x,y,1,-v*x,-v*y]])
    target.extend([u,v])
transform = np.r_[np.linalg.solve(matrix,target),1].reshape(3,3)

def position(x,y):
    result = transform @ np.array([x,y,1.0])
    return result[:2]/result[2]

well_centres = [(424,530),(570,530),(682,530),(862,527)]
left = position(386,498)[0]
right = position(952,486)[0]
opening_width = 4876.0
measurements = []
for index, point in enumerate(well_centres,1):
    u,v = position(*point)
    fraction = (u-left)/(right-left)
    prototype_x = (fraction-0.5)*opening_width
    measurements.append(dict(well=index, pixel=list(point), u=float(u), v=float(v),
        opening_fraction=float(fraction), prototype_x_mm=float(prototype_x),
        model_x_mm=float(prototype_x/76.2)))

output = dict(source='Hugh Llewelyn, VCA No.200480, 15 September 2010',
    source_url='https://www.flickr.com/photos/camperdown/32549294347/',
    source_image='vca200480.jpg', source_pixels=[1600,1071],
    licence='CC BY-SA 2.0',
    corners_pixels=corners.tolist(), transform=transform.tolist(),
    calibrant='Original BR VC010A/D central doorway width 4876 mm',
    classification='Photographic estimates, lens and depth errors remain',
    conservative_x_uncertainty_prototype_mm=100, well_centres=measurements)
(ROOT/'vca_photo_trace.json').write_text(json.dumps(output,indent=2)+'\n')
np.savetxt(ROOT/'vca200480_homography.csv',transform,delimiter=',')

image = Image.open(ROOT/'vca200480.jpg')
inverse = np.linalg.inv(transform)
destination = np.array([[1/1600,0,0],[0,-1/380,1],[0,0,1]],float)
coefficients = inverse @ destination
coefficients /= coefficients[2,2]
rectified = image.transform((1600,380),Image.Transform.PERSPECTIVE,
    coefficients.ravel()[:8], Image.Resampling.BICUBIC)
rectified.save(ROOT/'vca200480_rectified.png')
print(json.dumps(output,indent=2))
