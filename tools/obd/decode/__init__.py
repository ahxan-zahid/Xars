"""Decoder and learning tools for OBD data. Read-only, standard library only (python-OBD optional).

    from decode import describe, explain, analyse, decode_raw

describe(code, profile=None)    trouble code → meaning, causes, checks, stop-driving advice   (dtc.py)
explain(name, profile=None)     live reading → meaning, general vs car-specific range        (readings.py)
decode_raw(hex_text)            adapter reply bytes → value, with the maths shown            (raw.py)
analyse(csv_path, profile=None) one whole drive → findings                                   (drive.py)  
Lessons, glossary and quizzes: learn.py. HTTP glue for the web page: api.py.
"""

from .drive import analyse
from .dtc import describe
from .raw import decode_raw
from .readings import explain

__all__ = ["describe", "explain", "analyse", "decode_raw"]
