"""Gera um PNG de conferência de um DXF (somente leitura).

Uso: python3 render_png.py [saida.png] [x1 y1 x2 y2]          (do saida/casa_teste.dxf)
     python3 render_png.py casas/minha_casa.json [saida.png]     (do saida/minha_casa.dxf)
     python3 render_png.py --dxf outro.dxf saida.png [x1 y1 x2 y2]
Coordenadas em cm do desenho. Sem janela: a prancha inteira.
"""
import os
import sys

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration, ColorPolicy
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import fontes_fixas  # noqa: F401  (mesmas fontes em qualquer PC)

import casa
from casa_layout import OUT, SAIDA


def render(doc, out, janela=(0, 0, 2580, 1785), largura_pol=24.0, dpi=100):
    x1, y1, x2, y2 = janela
    fig = plt.figure(figsize=(largura_pol, largura_pol * (y2 - y1) / (x2 - x1)), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE,
                        lineweight_scaling=0.5)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(
        doc.modelspace(), finalize=False)
    ax.set_aspect("equal")
    ax.set_xlim(x1, x2)
    ax.set_ylim(y1, y2)
    ax.axis("off")
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print("PNG:", out)


def main():
    args = [a for a in sys.argv[1:] if not a.lower().endswith(".json")]
    path = OUT
    if "--dxf" in args:
        k = args.index("--dxf")
        path = args.pop(k + 1)
        args.pop(k)
    out = args[0] if args else os.path.join(SAIDA, f"{casa.SLUG}_preview.png")
    janela = tuple(map(float, args[1:5])) if len(args) >= 5 else (0, 0, 2580, 1785)
    render(ezdxf.readfile(path), out, janela)


if __name__ == "__main__":
    main()
