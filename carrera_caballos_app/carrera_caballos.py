import random
import tkinter as tk
from tkinter import ttk
from pathlib import Path

try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None

PALOS = ["Oros", "Copas", "Espadas", "Bastos"]
VALORES = [1, 2, 3, 4, 5, 6, 7, 10, 11, 12]


def crear_baraja():
    return [(v, p) for p in PALOS for v in VALORES]


def nombre_carta(carta):
    v, p = carta
    nombres = {1: "As", 10: "Sota", 11: "Caballo", 12: "Rey"}
    return f"{nombres.get(v, str(v))} de {p}"


class CarreraCaballosApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Carrera de Caballos - Baraja Espanola")
        self.root.geometry("900x500")

        self.longitud_pista = tk.IntVar(value=7)
        self.delay = tk.IntVar(value=500)

        self.running = False
        self.carrera_finalizada = False
        self.animating = False
        self.anim_token = 0
        self.explosion_token = 0
        self.explosion_info = None
        self.explosion_frames = []
        self.explosion_cache = {}
        self.carta_actual = "Carta actual: -"
        self.horse_images = {}
        self.horse_sources = {}

        self.build_ui()
        self.cargar_imagenes_caballos()
        self.cargar_explosion()
        self.reiniciar()

    def cargar_imagenes_caballos(self):
        base = Path(__file__).resolve().parent
        extensiones = {".png", ".jpg", ".jpeg"}
        archivos = sorted(
            [
                p
                for p in base.iterdir()
                if p.is_file() and p.suffix.lower() in extensiones
            ],
            key=lambda p: p.name.lower(),
        )

        self.horse_sources = {}
        for i, palo in enumerate(PALOS):
            if i < len(archivos):
                self.horse_sources[palo] = archivos[i]
            else:
                self.horse_sources[palo] = None

    def cargar_explosion(self):
        base = Path(__file__).resolve().parent
        candidatos = ["explosion.gif", "kboom.gif"]
        gif_path = None
        for nombre in candidatos:
            p = base / nombre
            if p.exists():
                gif_path = p
                break
        if gif_path is None:
            gifs = sorted(base.glob("*.gif"), key=lambda p: p.name.lower())
            gif_path = gifs[0] if gifs else None

        self.explosion_frames = []
        self.explosion_cache = {}
        if gif_path is None:
            return

        try:
            if Image is not None and ImageTk is not None:
                with Image.open(gif_path) as gif:
                    i = 0
                    while True:
                        try:
                            gif.seek(i)
                        except EOFError:
                            break
                        frame = gif.convert("RGBA").copy()
                        self.explosion_frames.append(frame)
                        i += 1
            else:
                i = 0
                while True:
                    try:
                        frame = tk.PhotoImage(file=str(gif_path), format=f"gif -index {i}")
                    except tk.TclError:
                        break
                    self.explosion_frames.append(frame)
                    i += 1
        except Exception:
            self.explosion_frames = []

    def build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Etapas:").pack(side="left")
        ttk.Spinbox(
            top, from_=5, to=15, textvariable=self.longitud_pista, width=5
        ).pack(side="left", padx=5)

        ttk.Label(top, text="Velocidad(ms):").pack(side="left", padx=(20, 0))
        ttk.Spinbox(top, from_=100, to=2000, textvariable=self.delay, width=7).pack(
            side="left"
        )

        self.btn_automatico = ttk.Button(top, text="Automatico", command=self.iniciar_automatico)
        self.btn_automatico.pack(side="left", padx=10)
        self.btn_manual = ttk.Button(top, text="Sacar carta", command=self.sacar_carta_manual)
        self.btn_manual.pack(side="left", padx=5)
        ttk.Button(top, text="Reiniciar", command=self.reiniciar).pack(side="left")

        self.canvas = tk.Canvas(self.root, bg="#cfecc2")
        self.canvas.pack(fill="both", expand=True, padx=10, pady=10)

        self.log = tk.Text(self.root, height=6)
        self.log.pack(fill="x", padx=10, pady=(0, 10))

    def reiniciar(self):
        self.running = False
        self.carrera_finalizada = False
        self.animating = False
        self.anim_token += 1
        self.explosion_token += 1
        self.explosion_info = None
        self.btn_automatico.config(state="normal")
        self.btn_manual.config(state="normal")

        self.baraja = crear_baraja()
        random.shuffle(self.baraja)

        self.pos = {p: 0 for p in PALOS}
        self.render_pos = {p: 0.0 for p in PALOS}
        self.etapa_destapada = 0
        self.carta_actual = "Carta actual: -"
        self.penalizaciones = [
            random.choice(self.baraja) for _ in range(self.longitud_pista.get())
        ]

        self.canvas.delete("all")
        self.draw()

        self.log.delete("1.0", "end")
        self.log.insert("end", "Juego reiniciado\n")

    def iniciar_automatico(self):
        if self.carrera_finalizada:
            self.log.insert(
                "end", "La carrera ya termino. Presiona Reiniciar para empezar otra.\n"
            )
            self.log.see("end")
            return

        if self.running:
            return

        self.running = True
        self.btn_automatico.config(state="disabled")
        self.btn_manual.config(state="disabled")
        self.step_auto()

    def sacar_carta_manual(self):
        if self.carrera_finalizada:
            self.log.insert(
                "end", "La carrera ya termino. Presiona Reiniciar para empezar otra.\n"
            )
            self.log.see("end")
            return

        if self.running or self.animating:
            return

        self.ejecutar_turno(continuar_auto=False)

    def finalizar_carrera(self):
        self.running = False
        self.carrera_finalizada = True
        self.btn_automatico.config(state="disabled")
        self.btn_manual.config(state="disabled")

    def step_auto(self):
        if not self.running or self.animating:
            return
        self.ejecutar_turno(continuar_auto=True)

    def ejecutar_turno(self, continuar_auto):
        if self.animating:
            return

        if not self.baraja:
            self.log.insert("end", "Se acabo el mazo\n")
            self.finalizar_carrera()
            return

        pos_anterior = self.render_pos.copy()

        carta = self.baraja.pop()
        palo = carta[1]
        self.carta_actual = f"Carta actual: {nombre_carta(carta)}"

        self.pos[palo] += 1
        self.log.insert("end", f"Sale {nombre_carta(carta)} -> Avanza {palo}\n")
        self.log.see("end")

        etapa = min(self.pos.values())

        # Cada etapa se destapa una sola vez, al llegar todos por primera vez.
        if etapa > self.etapa_destapada and etapa <= len(self.penalizaciones):
            self.etapa_destapada = etapa
            penal = self.penalizaciones[etapa - 1][1]
            self.pos[penal] = max(0, self.pos[penal] - 1)
            self.log.insert("end", f"Penalizacion etapa {etapa}: retrocede {penal}\n")
            self.activar_explosion(penal)

        ganador = None
        for p in PALOS:
            if self.pos[p] >= self.longitud_pista.get():
                ganador = p

        pos_objetivo = {p: float(self.pos[p]) for p in PALOS}

        def despues_animacion():
            if ganador:
                self.log.insert("end", f"\nGANADOR: {ganador}\n")
                self.finalizar_carrera()
                return

            if not self.running:
                return

            if continuar_auto:
                duracion_anim = max(120, min(350, int(self.delay.get() * 0.7)))
                pausa = max(20, self.delay.get() - duracion_anim)
                self.root.after(pausa, self.step_auto)

        self.animar_hacia(pos_anterior, pos_objetivo, despues_animacion)

    def draw(self):
        self.canvas.delete("all")

        width = self.canvas.winfo_width() or 800
        height = self.canvas.winfo_height() or 400

        spacing = height / (len(PALOS) + 1)
        step = width / (self.longitud_pista.get() + 2)

        for i, p in enumerate(PALOS):
            y = spacing * (i + 1)

            self.canvas.create_text(50, y, text=p, font=("Arial", 12, "bold"))

            x = 100 + self.render_pos.get(p, float(self.pos[p])) * step
            img = self.obtener_imagen_palo(p, int(step * 0.6), int(spacing * 0.65))
            if img:
                self.canvas.create_image(x, y, image=img)
            else:
                self.canvas.create_rectangle(x - 10, y - 10, x + 10, y + 10, fill="black")

            for s in range(self.longitud_pista.get()):
                gx = 100 + s * step
                self.canvas.create_line(gx, y - 15, gx, y + 15, fill="#cccccc")

        if self.explosion_info:
            palo = self.explosion_info["palo"]
            frame_idx = self.explosion_info["frame"]
            if palo in PALOS:
                y = spacing * (PALOS.index(palo) + 1)
                x = 100 + self.render_pos.get(palo, float(self.pos[palo])) * step
                exp_img = self.obtener_explosion_frame(frame_idx, int(step * 1.0), int(spacing * 0.9))
                if exp_img:
                    self.canvas.create_image(x, y, image=exp_img)

        self.canvas.create_text(
            width / 2,
            height - 18,
            text=self.carta_actual,
            font=("Arial", 12, "bold"),
            fill="#1f3d1f",
        )

    def obtener_imagen_palo(self, palo, max_w, max_h):
        path = self.horse_sources.get(palo)
        if not path:
            return None

        max_w = max(24, max_w)
        max_h = max(24, max_h)
        cache_key = (palo, max_w, max_h)
        if cache_key in self.horse_images:
            return self.horse_images[cache_key]

        try:
            if Image is not None and ImageTk is not None:
                img = Image.open(path)
                img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                photo = ImageTk.PhotoImage(img)
            else:
                photo = tk.PhotoImage(file=str(path))
                w, h = photo.width(), photo.height()
                if w > 0 and h > 0:
                    factor = max((w + max_w - 1) // max_w, (h + max_h - 1) // max_h, 1)
                    if factor > 1:
                        photo = photo.subsample(factor, factor)
        except Exception:
            return None

        self.horse_images[cache_key] = photo
        return photo

    def obtener_explosion_frame(self, idx, max_w, max_h):
        if not self.explosion_frames:
            return None
        if idx < 0 or idx >= len(self.explosion_frames):
            return None

        max_w = max(28, max_w)
        max_h = max(28, max_h)
        cache_key = (idx, max_w, max_h)
        if cache_key in self.explosion_cache:
            return self.explosion_cache[cache_key]

        frame = self.explosion_frames[idx]
        try:
            if Image is not None and ImageTk is not None and hasattr(frame, "copy"):
                img = frame.copy()
                img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)
            else:
                photo = frame
        except Exception:
            return None

        self.explosion_cache[cache_key] = photo
        return photo

    def activar_explosion(self, palo):
        if not self.explosion_frames:
            return

        self.explosion_token += 1
        token = self.explosion_token
        self.explosion_info = {"palo": palo, "frame": 0}

        # Avanza el GIF en paralelo a la animacion de los caballos.
        def tick():
            if token != self.explosion_token:
                return
            if not self.explosion_info:
                return

            self.explosion_info["frame"] += 1
            if self.explosion_info["frame"] >= len(self.explosion_frames):
                self.explosion_info = None
                self.draw()
                return

            self.draw()
            self.root.after(45, tick)

        self.draw()
        self.root.after(45, tick)

    def animar_hacia(self, origen, destino, on_done):
        self.animating = True
        self.anim_token += 1
        token = self.anim_token

        duracion = max(120, min(350, int(self.delay.get() * 0.7)))
        frame_ms = 16
        frames = max(6, duracion // frame_ms)

        def frame(i):
            if token != self.anim_token:
                return

            t = i / frames
            # Smoothstep para suavizar inicio y final de cada desplazamiento.
            eased = t * t * (3 - 2 * t)
            for palo in PALOS:
                ini = float(origen[palo])
                fin = float(destino[palo])
                self.render_pos[palo] = ini + (fin - ini) * eased

            self.draw()

            if i < frames:
                self.root.after(frame_ms, lambda: frame(i + 1))
                return

            self.animating = False
            on_done()

        frame(0)


def main():
    root = tk.Tk()
    app = CarreraCaballosApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
