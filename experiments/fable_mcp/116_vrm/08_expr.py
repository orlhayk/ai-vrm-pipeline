# 依頼116 段6: VRM の表情の設定。顔の部品_VRM の形のキーを、表情の名前へつなぐ。
import bpy
ARMN='候補6_骨_106'; FACE='顔の部品_VRM'
EXP={'blink':{'blink_P':1,'blink_M':1},'blink_left':{'blink_P':1},'blink_right':{'blink_M':1},
     'aa':{'aa':1},'ih':{'ih':1},'ou':{'ou':1},'ee':{'ee':1},'oh':{'oh':1},
     'happy':{'smile_P':1,'smile_M':1,'nikkori':1,'brow_up':0.6},
     'angry':{'brow_angry':1},'sad':{'brow_sad':1},'relaxed':{'jito_P':1,'jito_M':1},
     'surprised':{'wide_P':1,'wide_M':1,'brow_up':1},
     'look_up':{'lookUp':1},'look_down':{'lookDown':1},'look_left':{'lookLeft':1},'look_right':{'lookRight':1}}
def set_expr():
    arm=bpy.data.objects[ARMN]; v=arm.data.vrm_addon_extension.vrm1; ex=v.expressions.preset
    for name,binds in EXP.items():
        e=getattr(ex,name); e.morph_target_binds.clear()
        for k,w in binds.items():
            cam=name.split('_')[0]+''.join(w.capitalize() for w in name.split('_')[1:])   # 命令の方は blinkLeft の書き方
            bpy.ops.vrm.add_vrm1_expression_morph_target_bind(armature_object_name=ARMN,expression_name=cam)
            b=e.morph_target_binds[-1]; b.node.mesh_object_name=FACE; b.index=k; b.weight=w
    for name in ('blink','blink_left','blink_right','aa','ih','ou','ee','oh','happy','relaxed','surprised'):
        getattr(ex,name).is_binary=True    # 板の入れかえは途中の形が無いので、0か1かで切りかえる（修正15番）
    v.look_at.type='expression'
    for r in (v.look_at.range_map_horizontal_inner,v.look_at.range_map_horizontal_outer,v.look_at.range_map_vertical_down,v.look_at.range_map_vertical_up):
        r.input_max_value=25.0; r.output_scale=0.6   # 黒目は上を切った絵なので、動かしすぎると切れ目が見える
    head=arm.data.bones['head']
    return {n:len(getattr(ex,n).morph_target_binds) for n in EXP}
