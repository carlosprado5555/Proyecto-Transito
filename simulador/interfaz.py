import ctypes
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import estado
from .config import (
    AMARILLO,
    ANCHO_CALLE,
    CARRIL,
    CELDA,
    COLOR_LUZ,
    COLOR_VEH,
    MARGEN,
    MAX_VEH,
    MIN_VEH,
    RADIO_LUZ,
    ROJO,
    VERDE,
    nombre_h,
    nombre_v,
    parsear_coordenadas,
    sentido,
)
from .modelos import Interseccion, Semaforo, Vehiculo
from .rutas import LIB_RUTAS, astar


class Simulador:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulador de Tráfico")
        self.root.protocol("WM_DELETE_WINDOW", self.cerrar)

        self.n = 12  # Tamaño de la cuadrícula, 12x12 calles
        self.nodos = [(r, c) for r in range(self.n + 1) for c in range(self.n + 1)]
        self.bordes = [(r, c) for r, c in self.nodos if r in (0, self.n) or c in (0, self.n)]
        self.num_vehiculos = 0
        self.reporte = False

        estado.tiempo = 0.0
        estado.orden_llegada.clear()

        self.mostrar_menu()

    def cerrar(self):
        estado.corriendo = False  # Detiene a todos los hilos
        self.root.destroy()

    def mostrar_menu(self):
        self.frame = tk.Frame(self.root, padx=20, pady=20)
        self.frame.pack()
        tk.Label(self.frame, text="Configuración del Simulador", font=("Arial", 14, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 10))

        self.vars = {
            "vehiculos": tk.StringVar(value="60"),
            "verde": tk.StringVar(value="5.0"),
            "amarillo": tk.StringVar(value="2.0"),
            "rojo": tk.StringVar(value="6.0"),
        }

        campos = [
            (f"Cantidad Vehículos ({MIN_VEH}-{MAX_VEH}):", "vehiculos"),
            ("Tiempo Verde (s):", "verde"),
            ("Tiempo Amarillo (s):", "amarillo"),
            ("Tiempo Rojo (s):", "rojo"),
        ]

        for i, (etiqueta, clave) in enumerate(campos, start=1):
            tk.Label(self.frame, text=etiqueta).grid(row=i, column=0, sticky="e", pady=2)
            tk.Entry(self.frame, textvariable=self.vars[clave], width=10).grid(row=i, column=1, sticky="w", pady=2)

        tk.Label(self.frame, text="Partidas (f,c; f,c) - solo en los bordes:").grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.txt_ini = tk.Text(self.frame, width=40, height=3)
        self.txt_ini.grid(row=6, column=0, columnspan=2)

        tk.Label(self.frame, text="Destinos (f,c; f,c):").grid(row=7, column=0, columnspan=2, sticky="w", pady=(5, 0))
        self.txt_dest = tk.Text(self.frame, width=40, height=3)
        self.txt_dest.grid(row=8, column=0, columnspan=2)

        botones = tk.Frame(self.frame)
        botones.grid(row=9, column=0, columnspan=2, pady=15)
        tk.Button(botones, text="Generar Aleatorios", command=self.generar_aleatorios).pack(side=tk.LEFT, padx=5)
        tk.Button(botones, text="Iniciar Simulación", bg="green", fg="white", command=self.iniciar_simulacion).pack(side=tk.LEFT, padx=5)

    def leer_num_vehiculos(self):
        try:
            num_veh = int(self.vars["vehiculos"].get())
        except ValueError:
            messagebox.showerror("Error", "Cantidad de vehículos inválida.")
            return None
        if not MIN_VEH <= num_veh <= MAX_VEH:
            messagebox.showerror("Error", f"La cantidad de vehículos debe estar entre {MIN_VEH} y {MAX_VEH}.")
            return None
        return num_veh

    def generar_aleatorios(self):
        num_veh = self.leer_num_vehiculos()
        if num_veh is None:
            return

        inicios, destinos = [], []
        for _ in range(num_veh):
            a, b = random.choice(self.bordes), random.choice(self.nodos)
            while a == b:
                b = random.choice(self.nodos)
            inicios.append(f"{a[0]},{a[1]}")
            destinos.append(f"{b[0]},{b[1]}")

        self.txt_ini.delete("1.0", tk.END)
        self.txt_ini.insert("1.0", "; ".join(inicios))
        self.txt_dest.delete("1.0", tk.END)
        self.txt_dest.insert("1.0", "; ".join(destinos))

    def iniciar_simulacion(self):
        num_veh = self.leer_num_vehiculos()
        if num_veh is None:
            return
        self.num_vehiculos = num_veh
        try:
            self.duraciones = {
                VERDE: float(self.vars["verde"].get()),
                AMARILLO: float(self.vars["amarillo"].get()),
                ROJO: float(self.vars["rojo"].get()),
            }
        except ValueError:
            messagebox.showerror("Error", "Revisa los valores numéricos.")
            return
        if any(d <= 0 for d in self.duraciones.values()):
            messagebox.showerror("Error", "Las duraciones deben ser mayores a 0.")
            return

        lista_ini = parsear_coordenadas(self.txt_ini.get("1.0", tk.END), self.n)
        lista_dest = parsear_coordenadas(self.txt_dest.get("1.0", tk.END), self.n)

        if not lista_ini or not lista_dest:
            messagebox.showinfo("Aviso", "Coordenadas vacías o inválidas.")
            return

        if any(p not in self.bordes for p in lista_ini):
            messagebox.showerror("Error", "Todos los puntos de partida deben estar en los bordes del mapa.")
            return

        pares = []
        for i in range(num_veh):
            a = lista_ini[i % len(lista_ini)]
            b = lista_dest[i % len(lista_dest)]
            if a == b:
                opciones = [d for d in lista_dest if d != a] or [p for p in self.nodos if p != a]
                b = random.choice(opciones)
            pares.append((a, b))

        # Paralelización del cálculo de rutas con OpenMP
        t0_omp = time.perf_counter()
        max_nodos = (self.n + 1) * (self.n + 1)
        inicio_r = (ctypes.c_int * num_veh)(*(a[0] for a, _ in pares))
        inicio_c = (ctypes.c_int * num_veh)(*(a[1] for a, _ in pares))
        destino_r = (ctypes.c_int * num_veh)(*(b[0] for _, b in pares))
        destino_c = (ctypes.c_int * num_veh)(*(b[1] for _, b in pares))
        longitudes = (ctypes.c_int * num_veh)()
        rutas_planas = (ctypes.c_int * (num_veh * max_nodos * 2))()

        LIB_RUTAS.calcular_rutas_omp(
            ctypes.c_int(self.n),
            ctypes.c_int(num_veh),
            inicio_r,
            inicio_c,
            destino_r,
            destino_c,
            longitudes,
            rutas_planas,
        )

        rutas = []
        for i in range(num_veh):
            cant = longitudes[i]
            if cant <= 0:
                rutas.append(None)
                continue
            base = i * max_nodos * 2
            ruta_i = [
                (rutas_planas[base + 2 * k], rutas_planas[base + 2 * k + 1])
                for k in range(cant)
            ]
            rutas.append(ruta_i)

        self.t_omp = time.perf_counter() - t0_omp

        t0_py = time.perf_counter()
        rutas_py = [astar(self.n, a, b) for a, b in pares]
        self.t_py = time.perf_counter() - t0_py

        self.diferencias = [(i, pares[i], rutas[i], rutas_py[i]) for i in range(num_veh) if rutas[i] != rutas_py[i]]

        print(f"A* paralelo: {self.t_omp * 1000:.3f} ms | A* secuencial: {self.t_py * 1000:.3f} ms | Diferencias: {len(self.diferencias)}")
        rutas = [r if r else rutas_py[i] for i, r in enumerate(rutas)]

        # Destruir menú y construir canvas de simulación
        self.frame.destroy()

        panel_control = tk.Frame(self.root, padx=10, pady=5)
        panel_control.pack(fill=tk.X)

        self.btn_pausa = tk.Button(panel_control, text="Pausar", font=("Arial", 10), command=self.toggle_pausa)
        self.btn_pausa.pack(side=tk.LEFT, padx=10)

        tk.Label(panel_control, text="Velocidad: ").pack(side=tk.LEFT)
        self.escala_vel = tk.Scale(panel_control, from_=0.5, to=4.0, resolution=0.5, orient=tk.HORIZONTAL, command=self.cambiar_velocidad)
        self.escala_vel.set(1.0)
        self.escala_vel.pack(side=tk.LEFT)
        lado = MARGEN * 2 + CELDA * self.n
        self.canvas = tk.Canvas(self.root, width=lado, height=lado)
        self.canvas.pack()

        self.dibujar_calles()

        # Construir la ciudad
        self.intersecciones = {}
        self.semaforos = []
        ejes = {round(i * self.n / 5) for i in range(1, 5)}

        for pos in self.nodos:
            r, c = pos
            sem = Semaforo(pos, self.duraciones) if r in ejes and c in ejes else None
            if sem:
                x = MARGEN + c * CELDA - sentido(c, self.n) * CARRIL
                y = MARGEN + r * CELDA + sentido(r, self.n) * CARRIL
                sem.item = self.canvas.create_oval(x - RADIO_LUZ, y - RADIO_LUZ, x + RADIO_LUZ, y + RADIO_LUZ, fill="gray", outline="black")
                self.semaforos.append(sem)
            inter = Interseccion(pos, sem)
            inter.item_texto = self.canvas.create_text(MARGEN + c * CELDA, MARGEN + r * CELDA - 12, text="", fill="red", font=("Arial", 9, "bold"))
            self.intersecciones[pos] = inter

        # Inicializar todos los vehículos
        self.vehiculos = [Vehiculo(i + 1, rutas[i], self.intersecciones) for i in range(num_veh)]
        for v in self.vehiculos:
            v.item = self.canvas.create_rectangle(0, 0, 0, 0, fill=COLOR_VEH["viajando"])

        threading.Thread(target=estado.hilo_reloj, daemon=True).start()
        for s in self.semaforos:
            s.start()
        for v in self.vehiculos:
            v.start()

        self.actualizar_vista()

    def toggle_pausa(self):
        estado.pausado = not estado.pausado
        self.btn_pausa.config(text="Reanudar" if estado.pausado else "Pausar")

    def cambiar_velocidad(self, valor):
        estado.velocidad = float(valor)

    def dibujar_calles(self):
        c, n = self.canvas, self.n
        lado = n * CELDA

        for i in range(n + 1):
            p, s = MARGEN + i * CELDA, sentido(i, n)
            ancho, d = (ANCHO_CALLE, 0) if s == 0 else (2 * CARRIL, s * CARRIL)
            c.create_line(MARGEN, p + d, MARGEN + lado, p + d, width=ancho, fill="gray", capstyle=tk.PROJECTING)
            c.create_line(p - d, MARGEN, p - d, MARGEN + lado, width=ancho, fill="gray", capstyle=tk.PROJECTING)

        flecha_h = {1: "→", -1: "←"}
        flecha_v = {1: "↓", -1: "↑"}
        fuente_flecha = ("Arial", 11)

        for i in range(n + 1):
            p, s = MARGEN + i * CELDA, sentido(i, n)
            d = s * CARRIL
            for j in range(n):
                a = MARGEN + j * CELDA + 14
                b = MARGEN + (j + 1) * CELDA - 14
                medio = (a + b) / 2
                if s == 0:
                    c.create_line(a, p, b, p, width=1, fill="white", dash=(4, 3))
                    c.create_line(p, a, p, b, width=1, fill="white", dash=(4, 3))
                else:
                    c.create_text(medio, p + d, text=flecha_h[s], fill="white", font=fuente_flecha)
                    c.create_text(p - d, medio, text=flecha_v[s], fill="white", font=fuente_flecha)
            c.create_text(MARGEN - 18, p, text=nombre_h(i), anchor="e", font=("Arial", 7))
            c.create_text(p, MARGEN - 40, text=nombre_v(i), anchor="s", angle=90, font=("Arial", 7))

    def actualizar_vista(self):
        if not estado.corriendo:
            return

        for v in self.vehiculos:
            if v.estado == "llegado":
                self.canvas.itemconfigure(v.item, state="hidden")
            else:
                self.canvas.coords(v.item, v.x - 4, v.y - 4, v.x + 4, v.y + 4)
                self.canvas.itemconfigure(v.item, fill=COLOR_VEH[v.estado])

        for s in self.semaforos:
            self.canvas.itemconfigure(s.item, fill=COLOR_LUZ[s.estado])

        for inter in self.intersecciones.values():
            if inter.vehiculos_esperando > 0:
                self.canvas.itemconfigure(inter.item_texto, text=str(inter.vehiculos_esperando))
            else:
                self.canvas.itemconfigure(inter.item_texto, text="")

        if len(estado.orden_llegada) == self.num_vehiculos and not self.reporte:
            self.mostrar_reporte()
            self.reporte = True

        self.root.after(40, self.actualizar_vista)

    def mostrar_reporte(self):
        ventana_reporte = tk.Toplevel(self.root)
        ventana_reporte.title("Resultados")
        ventana_reporte.geometry("720x780")

        lbl_titulo = tk.Label(ventana_reporte, text="Métricas", font=("Arial", 16))
        lbl_titulo.pack(pady=10)

        columnas = ("id", "orden", "t_total", "t_espera", "porcentaje")
        tree = ttk.Treeview(ventana_reporte, columns=columnas, show="headings", height=10)
        tree.heading("id", text="Vehículo")
        tree.heading("orden", text="Orden llegada")
        tree.heading("t_total", text="Tiempo viaje (s)")
        tree.heading("t_espera", text="Tiempo esperando (s)")
        tree.heading("porcentaje", text="% tiempo detenido")
        tree.column("id", width=80, anchor="center")
        tree.column("orden", width=100, anchor="center")
        tree.column("t_total", width=120, anchor="center")
        tree.column("t_espera", width=120, anchor="center")
        tree.column("porcentaje", width=100, anchor="center")

        tiempo_suma = 0.0
        for v in estado.orden_llegada:
            tiempo_viaje = v.tiempo_total
            t_espera = v.tiempo_perdido
            porcentaje_espera = (t_espera / tiempo_viaje * 100) if tiempo_viaje > 0 else 0
            tiempo_suma += tiempo_viaje
            tree.insert("", tk.END, values=(f"Vehículo {v.id}", v.posicion_llegada, f"{tiempo_viaje:.2f}", f"{t_espera:.2f}", f"{porcentaje_espera:.1f}%"))

        tree.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        primero = estado.orden_llegada[0]
        colisiones = sum(i.colisiones for i in self.intersecciones.values())
        evitados = sum(i.choques_evitados for i in self.intersecciones.values())
        promedio = tiempo_suma / len(estado.orden_llegada) if estado.orden_llegada else 0

        resumen = (
            f"Primer vehículo en llegar: #{primero.id} ({primero.tiempo_total:.2f} s)\n"
            f"OMP (C): {self.t_omp * 1000:.3f} ms | Python A*: {self.t_py * 1000:.3f} ms | Diferencias: {len(self.diferencias)}\n"
            f"Choques evitados: {evitados}\n"
            f"Colisiones detectadas en intersecciones: {colisiones}\n"
            f"Tiempo promedio global de viaje: {promedio:.2f} s"
        )
        tk.Label(ventana_reporte, text=resumen, justify=tk.LEFT).pack(anchor="w", padx=20)

        tk.Label(ventana_reporte, text="Intersecciones más congestionadas", font=("Arial", 16)).pack(pady=(10))

        columnas_inter = ("inter", "sem", "cruces", "pico", "espera", "choques")
        tree_intersecciones = ttk.Treeview(ventana_reporte, columns=columnas_inter, show="headings", height=8)
        tree_intersecciones.heading("inter", text="Intersección")
        tree_intersecciones.heading("sem", text="Semáforo")
        tree_intersecciones.heading("cruces", text="Cruces")
        tree_intersecciones.heading("pico", text="Pico en espera")
        tree_intersecciones.heading("espera", text="Espera acumulada (s)")
        tree_intersecciones.heading("choques", text="Choques evitados")
        tree_intersecciones.column("inter", width=150, anchor="center")
        tree_intersecciones.column("sem", width=80, anchor="center")
        tree_intersecciones.column("cruces", width=70, anchor="center")
        tree_intersecciones.column("pico", width=100, anchor="center")
        tree_intersecciones.column("espera", width=120, anchor="center")
        tree_intersecciones.column("choques", width=120, anchor="center")

        intersecciones_ordenadas = sorted(
            [inter for inter in self.intersecciones.values() if inter.cruces > 0],
            key=lambda x: (x.espera_acumulada, x.pico_espera, x.cruces),
            reverse=True,
        )

        for inter in intersecciones_ordenadas:
            r, c = inter.pos
            nombre_interseccion = f"{nombre_h(r)} y {nombre_v(c)}"
            tiene_semaforo = "Sí" if inter.semaforo else "No"
            tree_intersecciones.insert("", tk.END, values=(nombre_interseccion, tiene_semaforo, inter.cruces, inter.pico_espera, f"{inter.espera_acumulada:.2f}", inter.choques_evitados))

        tree_intersecciones.pack(fill=tk.BOTH, expand=True, padx=20, pady=(5, 15))