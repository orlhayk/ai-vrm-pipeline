"""顔係が97で実際に撮った髪なしの両目と同じカメラ。"""
from importlib import import_module
import numpy as np,json
from PIL import Image,ImageDraw
R=import_module('99_vrm_shots');v=R.Viewer(R.C.VRM);root=R.C.ROOT
folder=R.C.ART/'97_shots'
pg=Image.new('RGB',(760,6*111+32),'white');draw=ImageDraw.Draw(pg)
draw.text((12,5),'左　97 Blender　／　右　99 VRM CPU　・　同じ正射影　・　髪なし',font=R.FONT,fill='black')
for row,(key,p,a) in enumerate((('happy',30,0),('happy',50,0),('happy',100,0),('angry',50,45),('angry',100,45),('blink',95,0))):
    jp={'angry':'じと目','happy':'笑い目','blink':'まばたき'}[key];view='正面' if a==0 else '45度'
    ref=Image.open(folder/f'97_X_髪なし_{view}_両目_{jp}_{p:03}.png')
    new=v.photo(v.pose({key:p/100}),a,eye_crop=True)[0]
    for j,im in enumerate((ref,new)):
        im=im.crop((0,75,1040,330)).resize((376,92),Image.Resampling.LANCZOS)
        pg.paste(im,(380*j,49+row*111))
    draw.text((5,32+row*111),f'{jp} {p}%　{view}',font=R.FONT,fill='black')
pg.save(root/'99_目の比較.jpg',quality=94)
