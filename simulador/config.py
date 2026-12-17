import re

# Constantes de la simulación
VERDE, AMARILLO, ROJO = "VERDE", "AMARILLO", "ROJO"
CICLO = [VERDE, AMARILLO, ROJO]

# Estados lógicos a colores de tkinter
COLOR_LUZ = {VERDE: "green", AMARILLO: "yellow", ROJO: "red"}
COLOR_VEH = {"viajando": "blue", "esperando": "orange", "cruzando": "purple", "llegado": "gray"}

# Parámetros del canvas y tiempos
TIEMPO_CALLE = 0.5              # tiempo base para cruzar una cuadra
SUBPASOS = 10
MIN_VEH, MAX_VEH = 20, 200
CELDA = 40                      # Tamaño de la cuadra
MARGEN = 100                    # Margen alrededor de la cuadricula
CARRIL = 6                      # Grosor del carril
ANCHO_CALLE = 2 * CARRIL + 10
DIST_ALTO = 16                  # Distancia antes de la intersección donde se frena
RADIO_LUZ = 7                   # Tamaño del semáforo

# Nombres de las calles
CALLESH = ["Tuna", "Melon", "Sandia", "Platano", "Naranja", "Mango", "Papaya", "Limon", "Higo", "Piña", "Coco", "Kiwi", "Fresa"]
CALLESV = ["Roble", "Pino", "Nogal", "Sauce", "Abedul", "Cedro", "Arce", "Fresno", "Olmo", "Manzano", "Naranjo", "Jacaranda", "Castaño"]

def nombre_h(r):
    return CALLESH[r] if r < len(CALLESH) else f"Calle H{r + 1}"

def nombre_v(c):
    return CALLESV[c] if c < len(CALLESV) else f"Calle V{c + 1}"

def sentido(i, n):
    # Retorna 0 para calles de doble sentido
    # Retorna 1 o -1 para calles de un solo sentido.
    if i in (0, n) or i % 2 == 0:
        return 0
    return 1 if i % 4 == 1 else -1

def permitido(a, b, n):
    dr, dc = b[0] - a[0], b[1] - a[1]
    return sentido(a[0], n) in (0, dc) if dr == 0 else sentido(a[1], n) in (0, dr)

def direccion(a, b):
    return b[1] - a[1], b[0] - a[0]  # Vector de dirección entre dos nodos

def parsear_coordenadas(texto, n):
    pares = [(int(f), int(c)) for f, c in re.findall(r"(\d+)\s*,\s*(\d+)", texto)]
    return [(f, c) for f, c in pares if 0 <= f <= n and 0 <= c <= n]