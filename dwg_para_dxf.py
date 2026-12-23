"""Converte a planta .dwg em .dxf (Linux, sem AutoCAD). O .dwg só é lido.

    python3 dwg_para_dxf.py planta.dwg [saida.dxf]

Usa o LibreDWG (pacote npm @mlightcad/libredwg-web; precisa do Node). No Windows não precisa disto:
no AutoCAD, File > Save As > AutoCAD 2018 DXF.
"""
import os
import subprocess
import sys

import ezdxf
from ezdxf import recover

PASTA = os.path.join(os.path.expanduser("~"), ".cache", "ava3_libredwg")
PACOTE = "@mlightcad/libredwg-web"
JS = """
import createModule from './node_modules/%s/wasm/libredwg-web.js'
import fs from 'fs'
const w = new URL('./node_modules/%s/wasm/libredwg-web.wasm', import.meta.url)
const m = await createModule({ wasmBinary: fs.readFileSync(w) })
m.FS.writeFile('a.dwg', new Uint8Array(fs.readFileSync(process.argv[2])))
const e = m.dwg_write_dxf('a.dwg', 'a.dxf')
if (e >= 128) { console.error('LibreDWG: erro ' + e); process.exit(1) }
fs.writeFileSync(process.argv[3], m.FS.readFile('a.dxf'))
""" % (PACOTE, PACOTE)


def converter(dwg, dxf):
    if not os.path.isdir(os.path.join(PASTA, "node_modules", PACOTE)):
        os.makedirs(PASTA, exist_ok=True)
        subprocess.run(["npm", "i", "--silent", "--prefix", PASTA, PACOTE], check=True)
    js = os.path.join(PASTA, "converter.mjs")
    open(js, "w").write(JS)
    subprocess.run(["node", js, os.path.abspath(dwg), os.path.abspath(dxf)], check=True)
    doc, aud = recover.readfile(dxf)
    if doc.dxfversion < "AC1032":
        doc.dxfversion = "AC1032"
    doc.saveas(dxf)
    return ezdxf.readfile(dxf), aud


if __name__ == "__main__":
    origem = sys.argv[1]
    destino = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(origem)[0] + ".dxf"
    d, aud = converter(origem, destino)
    print(f"{len(d.modelspace())} entidades, {len(aud.errors)} erros sem conserto. Salvo: {destino}")
