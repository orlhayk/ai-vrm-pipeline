"""司令役のMCPで exec(open(絶対パス).read())。別プロセスで91の保存データを読み、GLBを作る。"""
from pathlib import Path
import subprocess

root92 = Path('./work/mcp_workspace/92_astra_export')
python92 = Path('./work/project/.venv/bin/python')
subprocess.run([str(python92), '-B', str(root92/'92_glb_writer.py')], cwd=root92, check=True, timeout=120)
