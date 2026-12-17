import ctypes
import heapq
import sys
from pathlib import Path

from .config import permitido

# Se carga una librería compilada externamente usando OpenMP
if sys.platform == "win32":
    ruta_lib = r"C:\Users\carlo\OneDrive\Desktop\IA\Algortimos_Meta\rutas_omp.dll"
    LIB_RUTAS = ctypes.CDLL(ruta_lib, winmode=0)
elif sys.platform == "darwin":
    LIB_RUTAS = ctypes.CDLL(str(Path(__file__).resolve().parent.parent / "rutas_omp.dylib"))
else:
    LIB_RUTAS = ctypes.CDLL(str(Path(__file__).resolve().parent.parent / "rutas_omp.so"))

# Tipos de los argumentos y valor de retorno
LIB_RUTAS.calcular_rutas_omp.argtypes = [
    ctypes.c_int,
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(ctypes.c_int),
]
LIB_RUTAS.calcular_rutas_omp.restype = None


def astar(n, inicio, meta):
    h = lambda p: abs(p[0] - meta[0]) + abs(p[1] - meta[1])
    abiertos = [(h(inicio), 0, inicio)]
    g = {inicio: 0}
    padre = {}
    cerrados = set()

    while abiertos:
        _, costo, act = heapq.heappop(abiertos)
        if act in cerrados:
            continue
        if act == meta:
            ruta = [act]
            while act in padre:
                act = padre[act]
                ruta.append(act)
            return ruta[::-1]
        cerrados.add(act)
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            vec = (act[0] + dr, act[1] + dc)
            if 0 <= vec[0] <= n and 0 <= vec[1] <= n and permitido(act, vec, n):
                nuevo = costo + 1
                if nuevo < g.get(vec, float("inf")):
                    g[vec] = nuevo
                    padre[vec] = act
                    heapq.heappush(abiertos, (nuevo + h(vec), nuevo, vec))
    return None