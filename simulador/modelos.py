import math
import random
import threading
import time

from . import estado
from .config import (
    CARRIL,
    CELDA,
    CICLO,
    DIST_ALTO,
    MARGEN,
    SUBPASOS,
    TIEMPO_CALLE,
    VERDE,
    direccion,
)


class Semaforo(threading.Thread):
    # Hilo que cambia el color
    def __init__(self, pos, duraciones):
        super().__init__(daemon=True)
        self.pos = pos
        self.duraciones = duraciones
        self.cond = threading.Condition()
        self.indice = random.randrange(3)
        self.estado = CICLO[self.indice]
        self.item = None

    def run(self):
        estado.dormir(random.uniform(0.1, 1.0))  # Desfase inicial
        while estado.corriendo:
            estado.dormir(self.duraciones[self.estado])
            with self.cond:
                self.indice = (self.indice + 1) % 3
                self.estado = CICLO[self.indice]
                self.cond.notify_all()

    def esperar_verde(self):
        with self.cond:
            while (self.estado != VERDE or estado.pausado) and estado.corriendo:
                self.cond.wait(0.1)


class Interseccion:
    def __init__(self, pos, semaforo=None):
        self.pos = pos
        self.semaforo = semaforo
        self.mutex = threading.Lock()

        # Métricas
        self.vehiculos_esperando = 0
        self.cruces = 0
        self.pico_espera = 0
        self.espera_acumulada = 0.0
        self.choques_evitados = 0
        self.lock_congest = threading.Lock()
        self.texto = None

        # Verificación de exclusión mutua
        self.ocupantes = 0
        self.colisiones = 0

    def entrar(self, veh):
        veh.estado = "esperando"
        with self.lock_congest:
            self.vehiculos_esperando += 1
            if self.vehiculos_esperando > self.pico_espera:
                self.pico_espera = self.vehiculos_esperando
        tiempo_espera = estado.tiempo
        choque_registrado = False

        while estado.corriendo:
            if self.semaforo:
                self.semaforo.esperar_verde()

            while estado.pausado and estado.corriendo:
                time.sleep(0.1)

            adquirido = self.mutex.acquire(blocking=False)
            if not adquirido:
                if not choque_registrado:
                    with self.lock_congest:
                        self.choques_evitados += 1
                    choque_registrado = True
                adquirido = self.mutex.acquire(timeout=0.05)

            if adquirido:
                if not self.semaforo or self.semaforo.estado == VERDE:
                    veh.estado = "cruzando"
                    espera_actual = estado.tiempo - tiempo_espera
                    with self.lock_congest:
                        self.vehiculos_esperando -= 1
                        self.cruces += 1
                        self.espera_acumulada += espera_actual
                        self.ocupantes += 1
                        if self.ocupantes > 1:
                            self.colisiones += 1
                    veh.tiempo_perdido += espera_actual
                    return True
                self.mutex.release()
        return False

    def salir(self, veh):
        with self.lock_congest:
            self.ocupantes -= 1
        self.mutex.release()
        veh.estado = "viajando"


class Vehiculo(threading.Thread):
    def __init__(self, vid, ruta, intersecciones):
        super().__init__(daemon=True)
        self.id = vid
        self.ruta = ruta
        self.intersecciones = intersecciones

        self.x, self.y = self.coord_pixel(ruta[0])
        self.estado = "viajando"
        self.item = None

        # Métricas individuales
        self.tiempo_inicio = 0.0
        self.tiempo_fin = 0.0
        self.tiempo_total = 0.0
        self.tiempo_perdido = 0.0
        self.posicion_llegada = 0

    @staticmethod
    def coord_pixel(pos):
        return MARGEN + pos[1] * CELDA, MARGEN + pos[0] * CELDA

    def punto(self, pos, direc, d=0):
        x, y = self.coord_pixel(pos)
        dx, dy = direc
        return x - dy * CARRIL + dx * d, y + dx * CARRIL + dy * d

    def mover(self, destino):
        x0, y0 = self.x, self.y
        x1, y1 = destino
        dist = math.hypot(x1 - x0, y1 - y0)
        pasos = max(1, round(SUBPASOS * dist / CELDA))
        for k in range(1, pasos + 1):
            f = k / pasos
            self.x = x0 + (x1 - x0) * f
            self.y = y0 + (y1 - y0) * f
            estado.dormir(TIEMPO_CALLE * dist / CELDA / pasos)

    def cruzar(self, pos, salida):
        inter = self.intersecciones[pos]
        if not inter.entrar(self):
            return False
        self.mover(salida)
        inter.salir(self)
        return True

    def run(self):
        self.tiempo_inicio = estado.tiempo
        ruta = self.ruta
        self.x, self.y = self.punto(ruta[0], direccion(ruta[0], ruta[1]))

        if not self.cruzar(ruta[0], self.punto(ruta[0], direccion(ruta[0], ruta[1]), DIST_ALTO)):
            return

        for i in range(1, len(ruta)):
            if not estado.corriendo:
                return

            d = direccion(ruta[i - 1], ruta[i])
            self.mover(self.punto(ruta[i], d, -DIST_ALTO))

            if i == len(ruta) - 1:
                salida = self.punto(ruta[i], d)
            else:
                salida = self.punto(ruta[i], direccion(ruta[i], ruta[i + 1]), DIST_ALTO)

            if not self.cruzar(ruta[i], salida):
                return

        self.estado = "llegado"
        self.tiempo_fin = estado.tiempo
        self.tiempo_total = self.tiempo_fin - self.tiempo_inicio
        with estado.lock_llegada:
            estado.orden_llegada.append(self)
            self.posicion_llegada = len(estado.orden_llegada)