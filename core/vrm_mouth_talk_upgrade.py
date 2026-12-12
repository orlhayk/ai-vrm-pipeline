#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VRM 1.0 口位置アライメント修正 ＆ 半開き（5母音 *_half）表情追加アップグレーダ
原因:
  06_face_bake.py / 07_face_build.py で口プレートを焼いた際、ふつう口(ω)の中心(y=251/588)に対し
  開口母音(あ/い/う/え/お)が下方向のみに大きく伸び(y=307〜403/588、最大+152px=約11mm下)、
  固定あごメッシュ上で「喋るたびに口があご先へワープし、肌マスク下端からはみ出す」不具合が発生していた。
  また isBinary=true の全開1段階のみだったため、発声の立ち上がり・余韻・短い音節の「半開き口」が存在しなかった。

本スクリプトの処理（Blender不要・GLBバイナリ無劣化パッチ）:
  1. V_口_ふつう(ω)の肌楕円と V_口_あ 上半分の無地肌から、継ぎ目ゼロの無地肌パッチを復元。
  2. 全開5母音 (aa, ih, ou, ee, oh) を ω の解剖学的中心(y≈258〜263px)へ再配置し、肌マスク内へ100%収める。
  3. 半開き5母音 (aa_half, ih_half, ou_half, ee_half, oh_half) のテクスチャ・MToon材質・プリミティブ・
     モーフターゲットを新規追加し、VRMC_vrm.expressions.custom に登録する。
"""
from __future__ import annotations

import copy
import io
import json
import shutil
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image


def parse_glb(path: Path) -> tuple[dict, bytearray]:
    raw = path.read_bytes()
    magic, ver, total_len = struct.unpack_from("<4sII", raw, 0)
    assert magic == b"glTF" and ver == 2
    j_len, j_type = struct.unpack_from("<I4s", raw, 12)
    assert j_type == b"JSON"
    gltf = json.loads(raw[20 : 20 + j_len].decode("utf-8"))
    b_off = 20 + j_len
    b_len, b_type = struct.unpack_from("<I4s", raw, b_off)
    assert b_type == b"BIN\x00"
    bin_buf = bytearray(raw[b_off + 8 : b_off + 8 + b_len])
    return gltf, bin_buf


def write_glb(path: Path, gltf: dict, bin_buf: bytearray) -> None:
    j_bytes = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    while len(j_bytes) % 4 != 0:
        j_bytes += b" "
    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)
    total_len = 12 + 8 + len(j_bytes) + 8 + len(bin_buf)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(j_bytes), b"JSON"))
        f.write(j_bytes)
        f.write(struct.pack("<I4s", len(bin_buf), b"BIN\x00"))
        f.write(bin_buf)


def append_buffer_view(gltf: dict, bin_buf: bytearray, data: bytes, target: int | None = None) -> int:
    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)
    offset = len(bin_buf)
    bin_buf.extend(data)
    bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
    if target is not None:
        bv["target"] = target
    gltf["bufferViews"].append(bv)
    return len(gltf["bufferViews"]) - 1


def append_vec3_accessor(gltf: dict, bin_buf: bytearray, vecs: list[tuple[float, float, float]]) -> int:
    raw = b"".join(struct.pack("<fff", *v) for v in vecs)
    bv_idx = append_buffer_view(gltf, bin_buf, raw)
    xs = [v[0] for v in vecs]
    ys = [v[1] for v in vecs]
    zs = [v[2] for v in vecs]
    acc = {
        "bufferView": bv_idx,
        "componentType": 5126,
        "count": len(vecs),
        "type": "VEC3",
        "min": [min(xs), min(ys), min(zs)],
        "max": [max(xs), max(ys), max(zs)],
    }
    gltf["accessors"].append(acc)
    return len(gltf["accessors"]) - 1


def read_vec3_accessor(gltf: dict, bin_buf: bytearray, acc_idx: int) -> list[tuple[float, float, float]]:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    return [struct.unpack_from("<fff", bin_buf, offset + i * stride) for i in range(acc["count"])]


def build_clean_skin_and_mouths(images_by_mat: dict[str, Image.Image]) -> tuple[dict[str, bytes], dict[str, bytes]]:
    im_neu = images_by_mat["V_口_ふつう"]
    im_aa = images_by_mat["V_口_あ"]
    a_neu = np.array(im_neu, dtype=np.float32)
    a_aa = np.array(im_aa, dtype=np.float32)
    H, W, _ = a_neu.shape

    # Seamless clean skin reconstruction:
    # Above y=214 im_aa has pure un-stroked upper lip skin; below y=308 im_neu has pure lower chin skin (below ω under-shadow).
    clean = a_neu.copy()
    clean[:214] = a_aa[:214]
    y0, y1 = 214, 308
    for y in range(y0, y1):
        t = (y - y0) / float(y1 - y0)
        # Smooth cubic hermite vertical blend across clean skin + slight horizontal cheek anchor so zero horizontal band!
        s = t * t * (3.0 - 2.0 * t)
        v_blend = (1.0 - s) * a_aa[y0, :, :3] + s * a_neu[y1, :, :3]
        clean[y, 180:714, :3] = v_blend[180:714]
    clean[:, :, 3] = a_neu[:, :, 3]
    im_clean = Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8), "RGBA")

    skin_ref = clean[235, W // 2, :3]

    def render_mouth(im_src: Image.Image, scale_x: float, scale_y: float, target_cy: int) -> bytes:
        arr = np.array(im_src, dtype=np.float32)
        rgb = arr[:, :, :3]
        sa = arr[:, :, 3]
        diff = np.max(np.abs(rgb - skin_ref), axis=2)

        roi = np.zeros((H, W), dtype=bool)
        roi[210:535, 250:645] = True
        strength = np.clip((diff - 11.5) / 17.5, 0.0, 1.0) * np.clip((sa - 35.0) / 180.0, 0.0, 1.0)
        mask = np.zeros((H, W), dtype=np.float32)
        mask[roi] = strength[roi]

        m_im = Image.fromarray(np.clip(mask * 255, 0, 255).astype(np.uint8), "L")
        bbox = m_im.point(lambda v: 255 if v > 30 else 0).getbbox()
        assert bbox is not None
        bx0, by0, bx1, by1 = bbox
        pad = 8
        bx0, by0 = max(0, bx0 - pad), max(0, by0 - pad)
        bx1, by1 = min(W, bx1 + pad), min(H, by1 + pad)

        crop_rgb = arr[by0:by1, bx0:bx1, :3].copy()
        crop_a = (mask[by0:by1, bx0:bx1] * 255.0).copy()
        decal = Image.fromarray(
            np.dstack([np.clip(crop_rgb, 0, 255).astype(np.uint8), np.clip(crop_a, 0, 255).astype(np.uint8)]),
            "RGBA",
        )
        nw = max(4, int(round(decal.width * scale_x)))
        nh = max(4, int(round(decal.height * scale_y)))
        decal_s = decal.resize((nw, nh), Image.Resampling.LANCZOS)

        out = im_clean.copy()
        px0 = int(round(W / 2 - nw / 2))
        py0 = int(round(target_cy - nh / 2))
        out.alpha_composite(decal_s, (px0, py0))
        out_arr = np.array(out)
        out_arr[:, :, 3] = np.minimum(out_arr[:, :, 3], a_neu[:, :, 3].astype(np.uint8))

        buf = io.BytesIO()
        Image.fromarray(out_arr, "RGBA").save(buf, format="PNG", optimize=True)
        return buf.getvalue()

    # ω center is y=251.4.
    # Full vowels open naturally around y=260..263 (within ~0.8mm of ω!), 100% inside skin oval, with clear mobile readability.
    full_pngs = {
        "V_口_あ": render_mouth(images_by_mat["V_口_あ"], 0.96, 0.80, 263),
        "V_口_い": render_mouth(images_by_mat["V_口_い"], 0.96, 0.92, 259),
        "V_口_う": render_mouth(images_by_mat["V_口_う"], 0.95, 0.88, 260),
        "V_口_え": render_mouth(images_by_mat["V_口_え"], 0.95, 0.82, 262),
        "V_口_お": render_mouth(images_by_mat["V_口_お"], 0.95, 0.84, 262),
    }
    # Half-open (半開き) vowels: distinct ~46% intermediate opening centered at y=256..257!
    half_pngs = {
        "aa_half": render_mouth(images_by_mat["V_口_あ"], 0.72, 0.43, 257),
        "ih_half": render_mouth(images_by_mat["V_口_い"], 0.78, 0.54, 256),
        "ou_half": render_mouth(images_by_mat["V_口_う"], 0.72, 0.52, 257),
        "ee_half": render_mouth(images_by_mat["V_口_え"], 0.74, 0.46, 257),
        "oh_half": render_mouth(images_by_mat["V_口_お"], 0.72, 0.48, 257),
    }
    return full_pngs, half_pngs


def upgrade_vrm(vrm_path: Path) -> dict:
    gltf, bin_buf = parse_glb(vrm_path)
    face_mesh_idx = None
    for idx, m in enumerate(gltf["meshes"]):
        if "顔の部品_VRM" in m.get("name", ""):
            face_mesh_idx = idx
            break
    assert face_mesh_idx is not None, "顔の部品_VRM mesh not found"
    face_mesh = gltf["meshes"][face_mesh_idx]
    face_node_idx = next(i for i, n in enumerate(gltf["nodes"]) if n.get("mesh") == face_mesh_idx)

    t_names = face_mesh.get("extras", {}).get("targetNames")
    if not t_names:
        t_names = face_mesh["primitives"][0]["extras"]["targetNames"]

    if "aa_half" in t_names:
        return {"status": "already_upgraded_updating_textures_only"}

    mats = gltf["materials"]
    texs = gltf["textures"]
    imgs = gltf["images"]

    # Locate mouth primitives
    prim_by_mat: dict[str, int] = {}
    images_by_mat: dict[str, Image.Image] = {}
    for pi, prim in enumerate(face_mesh["primitives"]):
        mname = mats[prim["material"]].get("name", "")
        if mname.startswith("V_口_"):
            prim_by_mat[mname] = pi
            ti = mats[prim["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            bv = gltf["bufferViews"][imgs[texs[ti]["source"]]["bufferView"]]
            raw = bytes(bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]])
            images_by_mat[mname] = Image.open(io.BytesIO(raw)).convert("RGBA")

    full_pngs, half_pngs = build_clean_skin_and_mouths(images_by_mat)

    # 1. Replace full vowel PNG bufferViews with re-centered textures
    for mname, png_bytes in full_pngs.items():
        pi = prim_by_mat[mname]
        mat = mats[face_mesh["primitives"][pi]["material"]]
        img_obj = imgs[texs[mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]
        new_bv = append_buffer_view(gltf, bin_buf, png_bytes)
        img_obj["bufferView"] = new_bv
        img_obj["mimeType"] = "image/png"

    # 2. Prepare zero delta accessor & hide/show delta accessors matching V_口_あ (prim 15) and V_口_ふつう (prim 14)
    p_neu = face_mesh["primitives"][prim_by_mat["V_口_ふつう"]]
    p_nik = face_mesh["primitives"][prim_by_mat["V_口_にっこり"]]
    p_aa = face_mesh["primitives"][prim_by_mat["V_口_あ"]]
    v_count = gltf["accessors"][p_aa["attributes"]["POSITION"]]["count"]

    # Reuse exact delta accessors from target[8] ('aa'):
    # - on V_口_ふつう: target[8]['POSITION'] pushes V_口_ふつう back behind face
    # - on V_口_にっこり: target[8]['POSITION'] pushes V_口_にっこり back behind face
    # - on V_口_あ: target[8]['POSITION'] pulls hidden mouth plate forward in front of face!
    # - on any non-active prim: zero delta accessor!
    neu_hide_pos_acc = p_neu["targets"][8]["POSITION"]
    nik_hide_pos_acc = p_nik["targets"][8]["POSITION"]
    plate_show_pos_acc = p_aa["targets"][8]["POSITION"]
    zero_pos_acc = append_vec3_accessor(gltf, bin_buf, [(0.0, 0.0, 0.0)] * v_count)

    # For existing primitives (may have different vertex counts!), build a zero-delta accessor cache by vertex count
    zero_acc_by_count: dict[int, int] = {v_count: zero_pos_acc}
    def get_zero_acc(cnt: int) -> int:
        if cnt not in zero_acc_by_count:
            zero_acc_by_count[cnt] = append_vec3_accessor(gltf, bin_buf, [(0.0, 0.0, 0.0)] * cnt)
        return zero_acc_by_count[cnt]

    half_keys = ["aa_half", "ih_half", "ou_half", "ee_half", "oh_half"]
    half_jp = {"aa_half": "V_口_あ_半", "ih_half": "V_口_い_半", "ou_half": "V_口_う_半", "ee_half": "V_口_え_半", "oh_half": "V_口_お_半"}

    old_num_targets = len(t_names)
    new_target_indices: dict[str, int] = {}
    for hk in half_keys:
        t_names.append(hk)
        new_target_indices[hk] = len(t_names) - 1

    # Sync targetNames across mesh.extras and all existing primitives.extras
    if "extras" not in face_mesh:
        face_mesh["extras"] = {}
    face_mesh["extras"]["targetNames"] = list(t_names)

    # Append the 5 new morph target slots to every EXISTING primitive in face_mesh
    for pi, prim in enumerate(face_mesh["primitives"]):
        if "extras" in prim and "targetNames" in prim["extras"]:
            prim["extras"]["targetNames"] = list(t_names)
        cnt = gltf["accessors"][prim["attributes"]["POSITION"]]["count"]
        z_acc = get_zero_acc(cnt)
        for hk in half_keys:
            if pi == prim_by_mat["V_口_ふつう"]:
                prim["targets"].append({"POSITION": neu_hide_pos_acc})
            elif pi == prim_by_mat["V_口_にっこり"]:
                prim["targets"].append({"POSITION": nik_hide_pos_acc})
            else:
                prim["targets"].append({"POSITION": z_acc})

    # 3. Create 5 new materials, textures, images, and primitives for V_口_*_半
    base_mouth_mat = mats[p_aa["material"]]
    base_sampler = texs[base_mouth_mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]].get("sampler", 0)

    for hk in half_keys:
        png_bytes = half_pngs[hk]
        bv_idx = append_buffer_view(gltf, bin_buf, png_bytes)
        imgs.append({"bufferView": bv_idx, "mimeType": "image/png", "name": half_jp[hk]})
        img_idx = len(imgs) - 1
        texs.append({"sampler": base_sampler, "source": img_idx})
        tex_idx = len(texs) - 1

        new_mat = copy.deepcopy(base_mouth_mat)
        new_mat["name"] = half_jp[hk]
        new_mat["pbrMetallicRoughness"]["baseColorTexture"]["index"] = tex_idx
        ext_mtoon = new_mat.get("extensions", {}).get("VRMC_materials_mtoon", {})
        if "shadeMultiplyTexture" in ext_mtoon:
            ext_mtoon["shadeMultiplyTexture"]["index"] = tex_idx
        mats.append(new_mat)
        mat_idx = len(mats) - 1

        # Clone geometry attributes (POSITION, NORMAL, TEXCOORD_0, JOINTS_0, WEIGHTS_0, indices) from V_口_あ (hidden in Basis!)
        new_prim = {
            "attributes": copy.deepcopy(p_aa["attributes"]),
            "indices": p_aa["indices"],
            "material": mat_idx,
            "mode": p_aa.get("mode", 4),
            "targets": [],
            "extras": {"targetNames": list(t_names)},
        }
        my_ti = new_target_indices[hk]
        for ti in range(len(t_names)):
            if ti == my_ti:
                new_prim["targets"].append({"POSITION": plate_show_pos_acc})
            else:
                new_prim["targets"].append({"POSITION": zero_pos_acc})
        face_mesh["primitives"].append(new_prim)

    # 4. Bind aa_half..oh_half in VRMC_vrm.expressions.custom
    vrm_ext = gltf["extensions"]["VRMC_vrm"]
    if "custom" not in vrm_ext["expressions"]:
        vrm_ext["expressions"]["custom"] = {}
    for hk in half_keys:
        vrm_ext["expressions"]["custom"][hk] = {
            "isBinary": True,
            "morphTargetBinds": [{"index": new_target_indices[hk], "node": face_node_idx, "weight": 1.0}],
            "overrideBlink": "none",
            "overrideLookAt": "none",
            "overrideMouth": "none",
        }

    gltf["Buffer"] if "Buffer" in gltf else None
    gltf["buffers"][0]["byteLength"] = len(bin_buf)
    write_glb(vrm_path, gltf, bin_buf)
    return {
        "status": "upgraded",
        "path": str(vrm_path),
        "new_custom_expressions": half_keys,
        "total_primitives_on_face": len(face_mesh["primitives"]),
        "total_morph_targets": len(t_names),
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    bak = Path(str(target) + ".bak-20261213-mouth")
    if not bak.exists():
        shutil.copy2(target, bak)
    res = upgrade_vrm(target)
    print(json.dumps(res, ensure_ascii=False))
