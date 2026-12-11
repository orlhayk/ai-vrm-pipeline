# 候補6 v2 用: MCP専用のBlenderを起こす時に読ませる。アドオンを有効にして、9876番でサーバーを始める。
# 使い方: open -n -g -a /Applications/Blender.app --args --python <このファイル>
import bpy, addon_utils

def _start():
    try:
        addon_utils.enable("blender_mcp_addon", default_set=False, persistent=False)
        r = bpy.ops.blendermcp.start_server()
        print("BlenderMCP start_server:", r)
    except Exception as e:
        print("BlenderMCP start failed:", repr(e))
        return 2.0
    return None

bpy.app.timers.register(_start, first_interval=2.0)
