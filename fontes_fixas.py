"""Mesmas fontes em qualquer PC: importar antes de medir ou desenhar texto.

O ezdxf usa as fontes instaladas no computador e, quando o estilo do texto não diz a fonte (o "01/04" do
carimbo do AVA3), pega qualquer uma delas. Por isso a medida mudava de um PC para outro, e no Windows do
Arthur o texto passava da borda do carimbo e a prancha não saía (01/01/2027). Aqui só valem as da pasta fontes/.
"""
import pathlib

from ezdxf.fonts import fonts
from ezdxf.fonts.font_manager import get_shape_file_font_face, get_ttf_font_face

LEITOR = {".ttf": get_ttf_font_face, ".lff": get_shape_file_font_face}
_fm = fonts.font_manager
_fm.clear()                         # só na memória do programa: não mexe nas fontes do PC
_fm._match_cache.clear()            # o clear() não apaga as escolhas já feitas com as fontes do PC
for _arq in sorted((pathlib.Path(__file__).resolve().parent / "fontes").iterdir()):     # ordem igual em todo PC
    if _arq.suffix in LEITOR:
        _fm._font_cache.add_entry(_arq, LEITOR[_arq.suffix](_arq))
