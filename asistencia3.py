import face_recognition
import cv2
import numpy as np
import psycopg2
import pickle
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import customtkinter as ctk 
from PIL import Image
import os
import uuid
import csv
from datetime import datetime, timedelta
import json

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

COLOR_FONDO_PRINCIPAL = "#ffffff"
COLOR_BARRA_LATERAL = "#E0ECDE"    
COLOR_ACENTO_FUERTE = "#68B2A0"     
COLOR_TEXTO_NORMAL = "#2C6975"
COLOR_BOTON_HOVER = "#CDE0C9"      
COLOR_CARD = "#f8f9fa"             

def conectar_bd():
    try:
        return psycopg2.connect(
            host="localhost",
            database="asistencia3",
            user="postgres",
            password="postgres"
        )
    except Exception as e:
        messagebox.showerror("Error de BD", f"No se pudo conectar a la base de datos:\n{e}")
        return None

class AppAsistencia(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Sistema UCB - Control Biometrico")
        self.geometry("1250x750")
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.logo_path = "logoucb.png"
        self.logo_image = None
        if os.path.exists(self.logo_path):
            img = Image.open(self.logo_path)
            self.logo_image = ctk.CTkImage(light_image=img, size=(120, 120))
            self.logo_caratula = ctk.CTkImage(light_image=img, size=(250, 250))

        self.cap = None
        self.current_view = None
        
        self.frame_skip_counter = 0
        self.last_results = []

        self.estudiantes_totales_curso = {}
        self.encodings_conocidos = []
        self.ids_conocidos = []

        self.crear_barra_lateral()
        self.crear_area_contenido()
        self.show_dashboard_view()

        self.clase_notificada = None
        self.after(5000, self.verificar_clases_global)

    def crear_barra_lateral(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=260, corner_radius=0, fg_color=COLOR_BARRA_LATERAL)
        self.sidebar_frame.grid(row=0, column=0, rowspan=4, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(8, weight=1) 

        if self.logo_image:
            ctk.CTkLabel(self.sidebar_frame, image=self.logo_image, text="").grid(row=0, column=0, pady=(30, 20))

        btn_style = {
            "font": ("Helvetica", 14, "bold"), 
            "anchor": "w", 
            "height": 45, 
            "corner_radius": 10, 
            "fg_color": "transparent", 
            "text_color": COLOR_TEXTO_NORMAL, 
            "hover_color": COLOR_BOTON_HOVER
        }
        
        ctk.CTkButton(self.sidebar_frame, text="Inicio", command=self.show_dashboard_view, **btn_style).grid(row=1, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Registrar Alumno", command=self.show_registration_view, **btn_style).grid(row=2, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Registrar Paralelo", command=self.show_materia_view, **btn_style).grid(row=3, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Inscribir a Paralelo", command=self.show_enrollment_view, **btn_style).grid(row=4, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Pasar Lista", command=self.show_attendance_view, **btn_style).grid(row=5, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Reportes / CSV", command=self.show_reports_view, **btn_style).grid(row=6, column=0, pady=5, padx=20, sticky="ew")

        ctk.CTkButton(self.sidebar_frame, text="Salir", command=self.on_closing, fg_color="#FAD7D4", text_color="#E74C3C", hover_color="#F5B7B1").grid(row=9, column=0, pady=30, padx=20, sticky="ew")

    def crear_area_contenido(self):
        self.content_frame = ctk.CTkFrame(self, fg_color=COLOR_FONDO_PRINCIPAL, corner_radius=0)
        self.content_frame.grid(row=0, column=1, padx=0, pady=0, sticky="nsew")
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

    def clear_content(self):
        if self.cap:
            self.cap.release()
            self.cap = None
        for widget in self.content_frame.winfo_children(): 
            widget.destroy()

    def verificar_clases_global(self):
        if self.current_view == "attendance":
            self.after(30000, self.verificar_clases_global)
            return

        now = datetime.now()
        dias_map = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes", 5: "Sábado", 6: "Domingo"}
        hoy_str = dias_map[now.weekday()]

        conn = conectar_bd()
        if not conn: 
            self.after(30000, self.verificar_clases_global)
            return
        
        cursor = conn.cursor()
        query = """
            SELECT p.id_paralelo, m.siglas, m.nombre_materia, p.nombre_paralelo, p.horario 
            FROM paralelos_v3 p
            JOIN materias_v3 m ON p.siglas_materia = m.siglas
        """
        cursor.execute(query)
        paralelos = cursor.fetchall()

        clase_activa_encontrada = None
        nombre_clase_mostrar = ""

        for row in paralelos:
            id_par, siglas, nom_mat, nom_par, horario_json = row
            if not horario_json: continue
            
            try:
                horarios = json.loads(horario_json)
                for h in horarios:
                    if h["dia"] == hoy_str:
                        hora, minuto = map(int, h["inicio"].split(':'))
                        inicio_dt = now.replace(hour=hora, minute=minuto, second=0, microsecond=0)
                        
                        limite_temprano = inicio_dt - timedelta(minutes=10)
                        limite_tarde = inicio_dt + timedelta(minutes=10)
                        
                        if limite_temprano <= now <= limite_tarde:
                            nombre_temp = f"{siglas} - {nom_mat} (Paralelo {nom_par})"

                            cursor.execute(
                                "SELECT COUNT(*) FROM asistencia_logs_v3 WHERE curso = %s AND CAST(fecha_hora AS DATE) = %s",
                                (nombre_temp, now.date())
                            )
                            if cursor.fetchone()[0] == 0:
                                clase_activa_encontrada = f"{id_par}_{inicio_dt.strftime('%H%M')}"
                                nombre_clase_mostrar = nombre_temp
                                break
            except Exception:
                pass
            if clase_activa_encontrada: break

        conn.close()

        if clase_activa_encontrada and self.clase_notificada != clase_activa_encontrada:
            self.clase_notificada = clase_activa_encontrada
            
            respuesta = messagebox.askyesno(
                "¡Clase Detectada!", 
                f"Es hora de la clase:\n{nombre_clase_mostrar}\n\n¿Deseas ir a la ventana de asistencia e iniciar el control automático?"
            )
            
            if respuesta:
                self.show_attendance_view()

        self.after(30000, self.verificar_clases_global)

    def show_dashboard_view(self):
        self.clear_content()
        self.current_view = "dashboard"
        
        caratula_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        caratula_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        if hasattr(self, 'logo_caratula'): 
            ctk.CTkLabel(caratula_frame, image=self.logo_caratula, text="").pack(pady=20)
            
        ctk.CTkLabel(caratula_frame, text="BIENVENIDO AL SISTEMA", font=("Helvetica", 30, "bold"), text_color=COLOR_TEXTO_NORMAL).pack()
        ctk.CTkLabel(caratula_frame, text="CONTROL DE ASISTENCIA BIOMETRICO", font=("Helvetica", 18), text_color=COLOR_ACENTO_FUERTE).pack(pady=(0, 40))

    def show_materia_view(self):
        self.clear_content()
        self.current_view = "materia"
        
        ctk.CTkLabel(self.content_frame, text="Abrir Nuevo Paralelo", font=("Helvetica", 24, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(20, 10), padx=40, anchor="w")
        
        container = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=20)
        container.pack(pady=10, padx=40, fill="both", expand=True)

        conn = conectar_bd()
        self.dict_materias = {}
        materias_list = []
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT siglas, nombre_materia FROM materias_v3 ORDER BY nombre_materia")
            for row in cursor.fetchall():
                display = f"{row[0]} - {row[1]}"
                materias_list.append(display)
                self.dict_materias[display] = row[0] 
            conn.close()

        if not materias_list:
            messagebox.showwarning("Aviso", "Primero debes registrar Materias en la base de datos.")
            self.show_dashboard_view()
            return
        
        form_top = ctk.CTkFrame(container, fg_color="transparent")
        form_top.pack(pady=(20, 10), padx=40, fill="x")
        
        self.par_materia = tk.StringVar(value=materias_list[0])
        self.par_nombre = tk.StringVar()
        self.par_docente = tk.StringVar()
        
        ctk.CTkLabel(form_top, text="Materia Base:", font=("Helvetica", 12, "bold")).grid(row=0, column=0, sticky="w", padx=10)
        ctk.CTkComboBox(form_top, values=materias_list, variable=self.par_materia, width=250).grid(row=1, column=0, padx=10, pady=(0,15))

        ctk.CTkLabel(form_top, text="Identificador de Paralelo (Ej. A, B, 1):", font=("Helvetica", 12, "bold")).grid(row=0, column=1, sticky="w", padx=10)
        ctk.CTkEntry(form_top, textvariable=self.par_nombre, width=250).grid(row=1, column=1, padx=10, pady=(0,15))

        ctk.CTkLabel(form_top, text="Docente Titular:", font=("Helvetica", 12, "bold")).grid(row=2, column=0, sticky="w", padx=10)
        ctk.CTkEntry(form_top, textvariable=self.par_docente, width=250).grid(row=3, column=0, padx=10, pady=(0,15))

        ctk.CTkLabel(form_top, text="Sesiones por semana:", font=("Helvetica", 12, "bold")).grid(row=2, column=1, sticky="w", padx=10)
        combo_sesiones = ctk.CTkComboBox(form_top, values=["1", "2", "3", "4"], command=self.generar_campos_horario, width=250)
        combo_sesiones.grid(row=3, column=1, padx=10, pady=(0,15))
        combo_sesiones.set("1") 

        self.frame_sesiones = ctk.CTkFrame(container, fg_color="transparent")
        self.frame_sesiones.pack(pady=10, padx=40, fill="both", expand=True)
        
        ctk.CTkButton(container, text="Guardar Paralelo y Horario", command=self.guardar_paralelo, fg_color=COLOR_ACENTO_FUERTE, width=300, height=45).pack(pady=(10, 20))

        self.session_vars = []
        self.generar_campos_horario("1")

    def generar_campos_horario(self, choice):
        for widget in self.frame_sesiones.winfo_children():
            widget.destroy()
        self.session_vars.clear()

        num_sesiones = int(choice)
        dias_semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

        self.frame_sesiones.grid_columnconfigure((0, 1), weight=1)

        for i in range(num_sesiones):
            card = ctk.CTkFrame(self.frame_sesiones, corner_radius=10, fg_color=COLOR_BARRA_LATERAL)
            
            if num_sesiones == 1:
                card.grid(row=0, column=0, columnspan=2, pady=10, padx=100, sticky="ew")
            else:
                row = i // 2
                col = i % 2
                card.grid(row=row, column=col, pady=10, padx=10, sticky="ew")

            ctk.CTkLabel(card, text=f"Sesión {i+1}", font=("Helvetica", 14, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(10, 5))

            var_dia = tk.StringVar(value=dias_semana[0])
            var_inicio = tk.StringVar()
            var_fin = tk.StringVar()
            
            self.session_vars.append({
                "dia": var_dia,
                "inicio": var_inicio,
                "fin": var_fin
            })

            campos_frame = ctk.CTkFrame(card, fg_color="transparent")
            campos_frame.pack(pady=5, padx=20, fill="x")

            ctk.CTkLabel(campos_frame, text="Día:").grid(row=0, column=0, sticky="w", pady=2)
            ctk.CTkComboBox(campos_frame, values=dias_semana, variable=var_dia, width=120).grid(row=0, column=1, padx=10, pady=2)

            ctk.CTkLabel(campos_frame, text="Entrada (HH:MM):").grid(row=1, column=0, sticky="w", pady=2)
            ctk.CTkEntry(campos_frame, textvariable=var_inicio, width=120, placeholder_text="08:00").grid(row=1, column=1, padx=10, pady=2)

            ctk.CTkLabel(campos_frame, text="Salida (HH:MM):").grid(row=2, column=0, sticky="w", pady=2)
            ctk.CTkEntry(campos_frame, textvariable=var_fin, width=120, placeholder_text="10:00").grid(row=2, column=1, padx=10, pady=2)

    def guardar_paralelo(self):
        siglas = self.dict_materias.get(self.par_materia.get()) 
        paralelo = self.par_nombre.get().strip().upper()
        docente = self.par_docente.get().strip()
        
        if not siglas or not paralelo or not docente: 
            messagebox.showwarning("Error", "Completa los datos de Materia, Paralelo y Docente.")
            return

        horario_lista = []
        for i, variables in enumerate(self.session_vars):
            dia = variables["dia"].get()
            inicio = variables["inicio"].get().strip()
            fin = variables["fin"].get().strip()

            if not inicio or not fin:
                messagebox.showwarning("Error", f"Completa las horas de entrada y salida de la Sesión {i+1}.")
                return
            
            horario_lista.append({
                "dia": dia,
                "inicio": inicio,
                "fin": fin
            })

        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO paralelos_v3 (siglas_materia, nombre_paralelo, docente, horario) VALUES (%s, %s, %s, %s)", 
                    (siglas, paralelo, docente, json.dumps(horario_lista))
                )
                conn.commit()
                messagebox.showinfo("Exito", "Paralelo registrado correctamente con sus horarios.")
                self.show_dashboard_view()
            except psycopg2.errors.UniqueViolation: 
                conn.rollback()
                messagebox.showerror("Error", f"El Paralelo '{paralelo}' ya existe para esta materia.")
            except Exception as e:
                conn.rollback()
                messagebox.showerror("Error DB", f"Ocurrió un error: {e}")
            finally:
                conn.close()

    def show_registration_view(self):
        self.clear_content()
        self.current_view = "registration"
        self.encodings_capturados = []
        self.id_registro = tk.StringVar(value=str(uuid.uuid4().hex[:8].upper()))
        self.nombre_registro = tk.StringVar()
        
        ctk.CTkLabel(self.content_frame, text="Registro Biometrico de Alumno", font=("Helvetica", 24, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(30, 10), padx=40, anchor="w")
        
        container = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=20)
        container.pack(pady=10, padx=40, fill="both", expand=True)
        
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(side="left", padx=40, pady=40, fill="y")

        ctk.CTkLabel(form, text="Nombre Completo", font=("Helvetica", 12, "bold")).pack(anchor="w")
        ctk.CTkEntry(form, textvariable=self.nombre_registro, width=250).pack(pady=(5, 25))
        
        self.btn_capturar = ctk.CTkButton(form, text="Iniciar Camara", command=self.iniciar_captura_registro, fg_color=COLOR_ACENTO_FUERTE)
        self.btn_capturar.pack(pady=10, fill="x")
        
        self.progress_label = ctk.CTkLabel(form, text="Fotos tomadas: 0/5", font=("Helvetica", 14, "bold"))
        self.progress_label.pack()

        self.explicar_label = ctk.CTkLabel(form, text="Gira la cabeza lentamente arriba, abajo y a los lados", font=("Helvetica", 14, "bold"))
        self.explicar_label.pack()

        self.camera_label_reg = ctk.CTkLabel(container, text="Esperando inicio...", width=640, height=480, fg_color="black", corner_radius=15)
        self.camera_label_reg.pack(side="right", padx=40, pady=40)

    def iniciar_captura_registro(self):
        if not self.nombre_registro.get(): 
            messagebox.showwarning("Faltan datos", "Escribe el nombre del estudiante.")
            return
            
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(1)
            
        if not self.cap.isOpened():
            messagebox.showerror("Error de Cámara", "No se detectó una cámara. Revisa los permisos de privacidad.")
            return
            
        self.update_registration_loop()

    def update_registration_loop(self):
        if self.current_view != "registration" or self.cap is None: 
            return
            
        ret, frame = self.cap.read()
        if not ret: 
            self.camera_label_reg.after(10, self.update_registration_loop)
            return
            
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        faces = face_recognition.face_locations(rgb)
        
        for (top, right, bottom, left) in faces:
            cv2.rectangle(rgb, (left, top), (right, bottom), (255, 165, 0), 2)
            
        if len(faces) == 1 and len(self.encodings_capturados) < 5:
            enc = face_recognition.face_encodings(rgb, faces)[0]
            if not self.encodings_capturados or np.min(face_recognition.face_distance(self.encodings_capturados, enc)) > 0.3:
                self.encodings_capturados.append(enc)
                self.progress_label.configure(text=f"Fotos tomadas: {len(self.encodings_capturados)}/5")
                
        if len(self.encodings_capturados) == 5:
            self.guardar_nuevo_estudiante()
            return
            
        img = Image.fromarray(rgb)
        ctk_img = ctk.CTkImage(light_image=img, size=(640, 480))
        self.camera_label_reg.configure(image=ctk_img, text="") 
        self.camera_label_reg.after(10, self.update_registration_loop)

    def guardar_nuevo_estudiante(self):
        enc_bytes = pickle.dumps(self.encodings_capturados)
        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO alumnos_v3 (id_alumno, nombre, encodings) VALUES (%s, %s, %s)", 
                (self.id_registro.get(), self.nombre_registro.get(), psycopg2.Binary(enc_bytes))
            )
            conn.commit()
            conn.close()
            messagebox.showinfo("Completado", "Estudiante registrado correctamente.")
            self.show_dashboard_view()

    def show_enrollment_view(self):
        self.clear_content()
        self.current_view = "enrollment"
        
        ctk.CTkLabel(self.content_frame, text="Inscripcion de Alumnos", font=("Helvetica", 24, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=30)
        
        container = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=20)
        container.pack(pady=10, padx=40, fill="both", expand=True)
        
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.place(relx=0.5, rely=0.5, anchor="center")
        
        conn = conectar_bd()
        alumnos_list = []
        materias_list = []
        self.m_dict = {}
        
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id_alumno, nombre FROM alumnos_v3 ORDER BY nombre")
            alumnos_list = [f"{row[1]} ({row[0]})" for row in cursor.fetchall()]
            
            query_cursos = """
                SELECT p.id_paralelo, m.siglas, m.nombre_materia, p.nombre_paralelo 
                FROM paralelos_v3 p
                JOIN materias_v3 m ON p.siglas_materia = m.siglas
                ORDER BY m.nombre_materia, p.nombre_paralelo
            """
            cursor.execute(query_cursos)
            for row in cursor.fetchall(): 
                display_materia = f"{row[1]} - {row[2]} (Paralelo {row[3]})"
                materias_list.append(display_materia)
                self.m_dict[display_materia] = row[0] 
            conn.close()

        self.alum_sel = tk.StringVar(value=alumnos_list[0] if alumnos_list else "No hay alumnos")
        self.mat_sel = tk.StringVar(value=materias_list[0] if materias_list else "No hay materias")
        
        ctk.CTkLabel(form, text="Seleccionar Alumno:").pack(anchor="w")
        ctk.CTkComboBox(form, values=alumnos_list if alumnos_list else [""], variable=self.alum_sel, width=400).pack(pady=10)
        
        ctk.CTkLabel(form, text="Seleccionar Materia:").pack(anchor="w")
        ctk.CTkComboBox(form, values=materias_list if materias_list else [""], variable=self.mat_sel, width=400).pack(pady=10)
        
        ctk.CTkButton(form, text="Confirmar Inscripcion", command=self.ejecutar_inscripcion, fg_color=COLOR_ACENTO_FUERTE, width=400).pack(pady=20)

    def ejecutar_inscripcion(self):
        try:
            id_alumno = self.alum_sel.get().split("(")[-1].strip(")")
            id_paralelo = self.m_dict[self.mat_sel.get()] 
            
            conn = conectar_bd()
            if conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO inscripciones_v3 (id_alumno, id_paralelo) VALUES (%s, %s)", 
                    (id_alumno, id_paralelo)
                )
                conn.commit()
                conn.close()
                messagebox.showinfo("Exito", "Alumno inscrito correctamente.")
                self.show_dashboard_view()
        except psycopg2.errors.UniqueViolation:
            messagebox.showerror("Aviso", "El alumno ya estaba inscrito en este paralelo.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un problema: {e}")

    def show_attendance_view(self):
        self.clear_content()
        self.current_view = "attendance"
        self.modo_automatico = False 
        
        conn = conectar_bd()
        cursos = []
        if conn:
            cursor = conn.cursor()
            query_cursos = """
                SELECT m.siglas, m.nombre_materia, p.nombre_paralelo 
                FROM paralelos_v3 p
                JOIN materias_v3 m ON p.siglas_materia = m.siglas
                ORDER BY m.nombre_materia, p.nombre_paralelo
            """
            cursor.execute(query_cursos)
            cursos = [f"{c[0]} - {c[1]} (Paralelo {c[2]})" for c in cursor.fetchall()]
            conn.close()

        config = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=15)
        config.pack(fill="x", padx=40, pady=20)

        ctk.CTkLabel(config, text="Clase Manual (Opcional):", font=("Helvetica", 12, "bold")).pack(side="left", padx=(20, 5))
        
        self.combo_cursos = ctk.CTkComboBox(config, values=cursos if cursos else ["Ninguno"], width=250)
        self.combo_cursos.pack(side="left", padx=10)
        
        ctk.CTkButton(config, text="Iniciar Manualmente", command=self.preparar_asistencia, fg_color=COLOR_ACENTO_FUERTE).pack(side="left", padx=10)
        
        self.btn_save_att = ctk.CTkButton(config, text="Finalizar y Guardar", command=self.finalizar_asistencia, fg_color="#E74C3C")
        self.btn_save_att.pack(side="right", padx=20)
        self.btn_save_att.configure(state="disabled")

        body = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=40, pady=10)
        
        self.camera_label_att = ctk.CTkLabel(body, text="Esperando inicio...", width=600, height=450, fg_color="black", corner_radius=15)
        self.camera_label_att.pack(side="left", fill="both", expand=True)

        list_container = ctk.CTkFrame(body, width=300, fg_color=COLOR_CARD, corner_radius=15)
        list_container.pack(side="right", fill="y", padx=(20, 0))
        
        style = ttk.Style()
        style.configure("Custom.Treeview", rowheight=30, font=("Helvetica", 10))
        self.tree_att = ttk.Treeview(list_container, columns=("Estado"), show="headings", style="Custom.Treeview")
        self.tree_att.heading("Estado", text="Estado de Alumnos")
        self.tree_att.column("Estado", width=250)
        self.tree_att.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.tree_att.tag_configure("ausente", background="#FAD7D4")
        self.tree_att.tag_configure("presente", background="#CDE0C9")
        self.tree_att.tag_configure("atraso", background="#FCF3CF") 

        self.after(200, self.iniciar_asistencia_automatica)

    def iniciar_asistencia_automatica(self):
        now = datetime.now()
        dias_map = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes", 5: "Sábado", 6: "Domingo"}
        hoy_str = dias_map[now.weekday()]

        conn = conectar_bd()
        if not conn: return
        cursor = conn.cursor()
        
        query = """
            SELECT p.id_paralelo, m.siglas, m.nombre_materia, p.nombre_paralelo, p.horario 
            FROM paralelos_v3 p
            JOIN materias_v3 m ON p.siglas_materia = m.siglas
        """
        cursor.execute(query)
        paralelos = cursor.fetchall()

        clase_encontrada = None
        id_clase_actual = None 
        
        for row in paralelos:
            id_par, siglas, nom_mat, nom_par, horario_json = row
            if not horario_json: continue
            
            try:
                horarios = json.loads(horario_json)
                for h in horarios:
                    if h["dia"] == hoy_str:
                        inicio_str = h["inicio"]
                        hora, minuto = map(int, inicio_str.split(':'))
                        inicio_dt = now.replace(hour=hora, minute=minuto, second=0, microsecond=0)
                        
                        limite_temprano = inicio_dt - timedelta(minutes=10)
                        limite_tarde = inicio_dt + timedelta(minutes=10)
                        
                        if limite_temprano <= now <= limite_tarde:
                            nombre_temp = f"{siglas} - {nom_mat} (Paralelo {nom_par})"
                            
                            cursor.execute(
                                "SELECT COUNT(*) FROM asistencia_logs_v3 WHERE curso = %s AND CAST(fecha_hora AS DATE) = %s",
                                (nombre_temp, now.date())
                            )
                            if cursor.fetchone()[0] == 0:
                                clase_encontrada = nombre_temp
                                self.clase_inicio_dt = inicio_dt
                                self.clase_limite_tarde = limite_tarde
                                self.modo_automatico = True
                                id_clase_actual = f"{id_par}_{inicio_dt.strftime('%H%M')}"
                                break
            except Exception as e:
                pass
                
            if clase_encontrada: break
            
        conn.close()

        if clase_encontrada:
            self.combo_cursos.set(clase_encontrada)
            self.preparar_asistencia()
            
            if self.clase_notificada != id_clase_actual:
                messagebox.showinfo("Clase Detectada", f"Se detectó la materia:\n{clase_encontrada}\n\nIniciando control de asistencia automático...")
                self.clase_notificada = id_clase_actual 
        else:
            self.modo_automatico = False

    def preparar_asistencia(self):
        curso_str = self.combo_cursos.get()
        if not curso_str or curso_str == "Ninguno": 
            return

        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            hoy = datetime.now().date()
            cursor.execute(
                "SELECT COUNT(*) FROM asistencia_logs_v3 WHERE curso = %s AND CAST(fecha_hora AS DATE) = %s",
                (curso_str, hoy)
            )
            ya_registrada = cursor.fetchone()[0]
            conn.close()

            if ya_registrada > 0:
                messagebox.showwarning(
                    "Asistencia Cerrada", 
                    f"La asistencia para:\n{curso_str}\n\nYa fue finalizada y guardada el día de hoy. Por protocolos de seguridad, la lista no puede volverse a abrir."
                )
                self.modo_automatico = False 
                return

        sigla = curso_str.split(" - ")[0].strip()
        paralelo = curso_str.split("(Paralelo ")[-1].strip(")")
        
        for item in self.tree_att.get_children(): 
            self.tree_att.delete(item)
            
        self.estudiantes_totales_curso = {}
        self.encodings_conocidos = []
        self.ids_conocidos = []
        
        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            query = """
                SELECT a.id_alumno, a.nombre, a.encodings 
                FROM alumnos_v3 a 
                JOIN inscripciones_v3 i ON a.id_alumno = i.id_alumno 
                JOIN paralelos_v3 p ON i.id_paralelo = p.id_paralelo 
                JOIN materias_v3 m ON p.siglas_materia = m.siglas 
                WHERE m.siglas = %s AND p.nombre_paralelo = %s
            """
            cursor.execute(query, (sigla, paralelo))
            
            for row in cursor.fetchall():
                row_id = self.tree_att.insert("", "end", values=(f"[AUSENTE] {row[1]}",), tags=("ausente",))
                self.estudiantes_totales_curso[row[0]] = {
                    "nombre": row[1], 
                    "row_id": row_id, 
                    "estado": "AUSENTE"
                }
                
                for enc in pickle.loads(bytes(row[2])): 
                    self.encodings_conocidos.append(enc)
                    self.ids_conocidos.append(row[0])
            conn.close()
        
        self.btn_save_att.configure(state="normal")
        
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(1)
            
        if not self.cap.isOpened():
            messagebox.showerror("Error de Cámara", "No se detectó cámara web. Revisa los permisos de privacidad.")
            return
            
        self.update_attendance_loop()

    def update_attendance_loop(self):
        if self.current_view != "attendance" or self.cap is None: 
            return
            
        ret, frame = self.cap.read()
        if not ret: 
            self.camera_label_att.after(10, self.update_attendance_loop)
            return

        estado_asignar = "PRESENTE"
        if hasattr(self, 'modo_automatico') and self.modo_automatico:
            now = datetime.now()
            if now > self.clase_limite_tarde:
                messagebox.showinfo("Tiempo agotado", "El tiempo de tolerancia terminó.\nLa cámara se apagará y la asistencia se guardará automáticamente.")
                self.finalizar_asistencia()
                return
            elif now >= self.clase_inicio_dt:
                estado_asignar = "ATRASO"

        rgb_full = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        self.frame_skip_counter += 1
        if self.frame_skip_counter % 3 == 0:
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            
            face_locs = face_recognition.face_locations(rgb_small)
            face_encs = face_recognition.face_encodings(rgb_small, face_locs)
            
            self.last_results = []
            for face_encoding, face_loc in zip(face_encs, face_locs):
                matches = face_recognition.compare_faces(self.encodings_conocidos, face_encoding, tolerance=0.5)
                name = "Desconocido"
                color = (255, 0, 0) 
                
                if True in matches:
                    idx = np.argmin(face_recognition.face_distance(self.encodings_conocidos, face_encoding))
                    id_detectado = self.ids_conocidos[idx]
                    
                    if id_detectado in self.estudiantes_totales_curso:
                        data = self.estudiantes_totales_curso[id_detectado]
                        name = data["nombre"]
                        color = (0, 255, 0) if estado_asignar == "PRESENTE" else (255, 165, 0) 
                        
                        if data["estado"] == "AUSENTE":
                            data["estado"] = estado_asignar
                            
                            if estado_asignar == "PRESENTE":
                                self.tree_att.item(data["row_id"], values=(f"[PRESENTE] {data['nombre']}",), tags=("presente",))
                            else:
                                self.tree_att.item(data["row_id"], values=(f"[ATRASO] {data['nombre']}",), tags=("atraso",))
                            
                self.last_results.append((face_loc, name, color))

        for (loc, name, color) in self.last_results:
            top, right, bottom, left = [c * 4 for c in loc]
            cv2.rectangle(rgb_full, (left, top), (right, bottom), color, 2)
            cv2.putText(rgb_full, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        img = Image.fromarray(rgb_full)
        ctk_img = ctk.CTkImage(light_image=img, size=(600, 450))
        self.camera_label_att.configure(image=ctk_img, text="")
        self.camera_label_att.after(10, self.update_attendance_loop)

    def finalizar_asistencia(self):
        curso = self.combo_cursos.get()
        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            ahora = datetime.now()
            for id_est, info in self.estudiantes_totales_curso.items():
                cursor.execute(
                    "INSERT INTO asistencia_logs_v3 (id_estudiante, curso, fecha_hora, estado) VALUES (%s, %s, %s, %s)", 
                    (id_est, curso, ahora, info["estado"])
                )
            conn.commit()
            conn.close()
            
            if not (hasattr(self, 'modo_automatico') and self.modo_automatico and datetime.now() > getattr(self, 'clase_limite_tarde', datetime.max)):
                messagebox.showinfo("Completado", "Asistencia guardada correctamente.")
                
            self.show_dashboard_view()

    def show_reports_view(self):
        self.clear_content()
        self.current_view = "reports"
        
        ctk.CTkLabel(self.content_frame, text="Reportes de Asistencia", font=("Helvetica", 24, "bold")).pack(pady=(20, 10))
        
        filter_frame = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=10)
        filter_frame.pack(fill="x", padx=40, pady=10)
        
        conn = conectar_bd()
        cursos_filtro = ["Todos"]
        estudiantes_filtro = ["Todos"]
        fechas_filtro = ["Todas"]
        
        if conn:
            cursor = conn.cursor()
            query_cursos = """
                SELECT m.siglas, m.nombre_materia, p.nombre_paralelo 
                FROM paralelos_v3 p
                JOIN materias_v3 m ON p.siglas_materia = m.siglas
                ORDER BY m.nombre_materia, p.nombre_paralelo
            """
            cursor.execute(query_cursos)
            cursos_filtro.extend([f"{c[0]} - {c[1]} (Paralelo {c[2]})" for c in cursor.fetchall()])
            
            cursor.execute("SELECT nombre FROM alumnos_v3 ORDER BY nombre")
            estudiantes_filtro.extend([row[0] for row in cursor.fetchall()])
            
            cursor.execute("SELECT DISTINCT CAST(fecha_hora AS DATE) FROM asistencia_logs_v3 ORDER BY CAST(fecha_hora AS DATE) DESC")
            fechas_filtro.extend([str(row[0]) for row in cursor.fetchall()])
            conn.close()

        self.var_filtro_curso = tk.StringVar(value="Todos")
        self.var_filtro_nombre = tk.StringVar(value="Todos")
        self.var_filtro_fecha = tk.StringVar(value="Todas")

        ctk.CTkLabel(filter_frame, text="Curso:").pack(side="left", padx=(10, 5), pady=15)
        ctk.CTkComboBox(filter_frame, values=cursos_filtro, variable=self.var_filtro_curso, width=150).pack(side="left", padx=5)
        
        ctk.CTkLabel(filter_frame, text="Estudiante:").pack(side="left", padx=(10, 5))
        ctk.CTkComboBox(filter_frame, values=estudiantes_filtro, variable=self.var_filtro_nombre, width=150).pack(side="left", padx=5)

        ctk.CTkLabel(filter_frame, text="Fecha:").pack(side="left", padx=(10, 5))
        ctk.CTkComboBox(filter_frame, values=fechas_filtro, variable=self.var_filtro_fecha, width=120).pack(side="left", padx=5)
        
        ctk.CTkButton(filter_frame, text="Buscar", command=self.cargar_datos_reportes, fg_color=COLOR_ACENTO_FUERTE, width=80).pack(side="left", padx=(10, 5))
        
        ctk.CTkButton(filter_frame, text="Exportar CSV", command=self.exportar_csv, fg_color=COLOR_TEXTO_NORMAL, width=80).pack(side="right", padx=10)

        self.stats_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        self.stats_frame.pack(fill="x", padx=40, pady=(0, 10))

        self.lbl_total = ctk.CTkLabel(self.stats_frame, text="Total Registros: 0", font=("Helvetica", 14, "bold"))
        self.lbl_total.pack(side="left", padx=20)

        self.lbl_presentes = ctk.CTkLabel(self.stats_frame, text="Presentes: 0", font=("Helvetica", 14, "bold"), text_color="#27AE60")
        self.lbl_presentes.pack(side="left", padx=20)

        self.lbl_ausentes = ctk.CTkLabel(self.stats_frame, text="Ausentes: 0", font=("Helvetica", 14, "bold"), text_color="#E74C3C")
        self.lbl_ausentes.pack(side="left", padx=20)
        
        self.lbl_atrasos = ctk.CTkLabel(self.stats_frame, text="Atrasos: 0", font=("Helvetica", 14, "bold"), text_color="#F39C12")
        self.lbl_atrasos.pack(side="left", padx=20)

        self.lbl_porcentaje = ctk.CTkLabel(self.stats_frame, text="Asistencia: 0%", font=("Helvetica", 14, "bold"), text_color=COLOR_ACENTO_FUERTE)
        self.lbl_porcentaje.pack(side="left", padx=20)

        self.tree_rep = ttk.Treeview(self.content_frame, columns=("Fecha", "Nombre", "Materia", "Estado"), show="headings")
        for col, titulo in zip(("Fecha", "Nombre", "Materia", "Estado"), ("Fecha y Hora", "Estudiante", "Materia / Curso", "Estado")): 
            self.tree_rep.heading(col, text=titulo)
        
        self.tree_rep.column("Fecha", width=140, minwidth=140)
        self.tree_rep.column("Nombre", width=220, minwidth=200)
        self.tree_rep.column("Materia", width=380, minwidth=350) 
        self.tree_rep.column("Estado", width=100, minwidth=100)

        self.tree_rep.pack(fill="both", expand=True, padx=40, pady=10)

        self.tree_rep.tag_configure("session_0", background="#ffffff")
        self.tree_rep.tag_configure("session_1", background="#E0ECDE")
        
        self.cargar_datos_reportes()

    def cargar_datos_reportes(self):
        for item in self.tree_rep.get_children():
            self.tree_rep.delete(item)

        curso_seleccionado = self.var_filtro_curso.get()
        nombre_buscado = self.var_filtro_nombre.get()
        fecha_seleccionada = self.var_filtro_fecha.get()

        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            query = """
                SELECT l.fecha_hora, a.nombre, l.curso, l.estado 
                FROM asistencia_logs_v3 l
                JOIN alumnos_v3 a ON l.id_estudiante = a.id_alumno
                WHERE 1=1
            """
            parametros = []

            if curso_seleccionado != "Todos":
                query += " AND l.curso = %s"
                parametros.append(curso_seleccionado)
            
            if nombre_buscado != "Todos":
                query += " AND a.nombre = %s"
                parametros.append(nombre_buscado)

            if fecha_seleccionada != "Todas":
                query += " AND CAST(l.fecha_hora AS DATE) = CAST(%s AS DATE)"
                parametros.append(fecha_seleccionada)

            query += " ORDER BY l.fecha_hora DESC"

            cursor.execute(query, tuple(parametros))
            
            total = 0
            presentes = 0
            ausentes = 0
            atrasos = 0
            current_session = None
            color_toggle = 0

            for row in cursor.fetchall(): 
                session_str = row[0].strftime("%Y-%m-%d %H:%M")
                if session_str != current_session:
                    current_session = session_str
                    color_toggle = 1 - color_toggle

                estado = str(row[3]).upper()
                self.tree_rep.insert("", "end", values=(session_str, row[1], row[2], estado), tags=(f"session_{color_toggle}",))
                
                total += 1
                if estado == "PRESENTE":
                    presentes += 1
                elif estado == "ATRASO":
                    atrasos += 1
                else:
                    ausentes += 1

            conn.close()

            self.lbl_total.configure(text=f"Total Registros: {total}")
            self.lbl_presentes.configure(text=f"Presentes: {presentes}")
            self.lbl_ausentes.configure(text=f"Ausentes: {ausentes}")
            self.lbl_atrasos.configure(text=f"Atrasos: {atrasos}")
            
            porcentaje = ((presentes + atrasos) / total * 100) if total > 0 else 0
            self.lbl_porcentaje.configure(text=f"Asistencia: {porcentaje:.1f}%")

    def exportar_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if path:
            try:
                with open(path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(["Fecha", "Nombre", "Curso", "Estado"])
                    for item in self.tree_rep.get_children(): 
                        writer.writerow(self.tree_rep.item(item)['values'])
                messagebox.showinfo("Exportacion Exitosa", "El archivo fue guardado correctamente.")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo guardar: {e}")

    def on_closing(self):
        if self.cap: 
            self.cap.release()
        self.destroy()

if __name__ == "__main__":
    app = AppAsistencia()
    app.mainloop()