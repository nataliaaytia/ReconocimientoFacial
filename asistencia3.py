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
from datetime import datetime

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
            database="asistencia", 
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
        ctk.CTkButton(self.sidebar_frame, text="Registrar Materia", command=self.show_materia_view, **btn_style).grid(row=3, column=0, pady=5, padx=20, sticky="ew")
        ctk.CTkButton(self.sidebar_frame, text="Inscribir a Materia", command=self.show_enrollment_view, **btn_style).grid(row=4, column=0, pady=5, padx=20, sticky="ew")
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
        
        ctk.CTkLabel(self.content_frame, text="Crear Nueva Materia", font=("Helvetica", 24, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(20, 10), padx=40, anchor="w")
        
        container = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=20)
        container.pack(pady=10, padx=40, fill="both", expand=True)
        
        form = ctk.CTkFrame(container, fg_color="transparent")
        form.place(relx=0.5, rely=0.5, anchor="center")
        
        self.mat_siglas = tk.StringVar()
        self.mat_nombre = tk.StringVar()
        self.mat_docente = tk.StringVar()
        self.mat_horario = tk.StringVar()
        
        campos = [
            ("Siglas de Materia:", self.mat_siglas), 
            ("Nombre de la Materia:", self.mat_nombre), 
            ("Docente Titular:", self.mat_docente), 
            ("Horario:", self.mat_horario)
        ]
        
        for i, (txt, var) in enumerate(campos):
            ctk.CTkLabel(form, text=txt, font=("Helvetica", 12, "bold")).grid(row=i*2, column=0, sticky="w", pady=(10,0))
            ctk.CTkEntry(form, textvariable=var, width=350, height=35).grid(row=i*2+1, column=0, pady=(0,10))
            
        ctk.CTkButton(form, text="Guardar Materia", command=self.guardar_materia, fg_color=COLOR_ACENTO_FUERTE, width=350, height=45).grid(row=8, column=0, pady=(20,0))

    def guardar_materia(self):
        siglas = self.mat_siglas.get().strip().upper()
        nombre = self.mat_nombre.get().strip()
        docente = self.mat_docente.get().strip()
        horario = self.mat_horario.get().strip()
        
        if not siglas or not nombre or not docente or not horario: 
            messagebox.showwarning("Error", "Completa todos los campos.")
            return
            
        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "INSERT INTO materias_v3 (siglas, nombre_materia, docente, horario) VALUES (%s, %s, %s, %s)", 
                    (siglas, nombre, docente, horario)
                )
                conn.commit()
                messagebox.showinfo("Exito", "Materia registrada correctamente.")
                self.show_dashboard_view()
            except psycopg2.errors.UniqueViolation: 
                conn.rollback()
                messagebox.showerror("Error", "Ya existe una materia con esas siglas.")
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
            messagebox.showerror("Error de Cámara", "No se detectó cámara web. Revisa los permisos de privacidad.")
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
            messagebox.showinfo("Completado", "Estudiante registrado correctamente en la base de datos.")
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
            
            cursor.execute("SELECT id_materia, siglas, nombre_materia FROM materias_v3 ORDER BY nombre_materia")
            for row in cursor.fetchall(): 
                display_materia = f"{row[1]} - {row[2]}"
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
            id_materia = self.m_dict[self.mat_sel.get()]
            
            conn = conectar_bd()
            if conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO inscripciones_v3 (id_alumno, id_materia) VALUES (%s, %s)", 
                    (id_alumno, id_materia)
                )
                conn.commit()
                conn.close()
                messagebox.showinfo("Exito", "Alumno inscrito correctamente.")
                self.show_dashboard_view()
        except psycopg2.errors.UniqueViolation:
            messagebox.showerror("Aviso", "El alumno ya estaba inscrito en esta materia.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un problema: {e}")

    def show_attendance_view(self):
        self.clear_content()
        self.current_view = "attendance"
        
        conn = conectar_bd()
        cursos = []
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT siglas, nombre_materia FROM materias_v3 ORDER BY nombre_materia")
            cursos = [f"{c[0]} - {c[1]}" for c in cursor.fetchall()]
            conn.close()

        config = ctk.CTkFrame(self.content_frame, fg_color=COLOR_CARD, corner_radius=15)
        config.pack(fill="x", padx=40, pady=20)
        
        self.combo_cursos = ctk.CTkComboBox(config, values=cursos if cursos else ["Ninguno"], width=300)
        self.combo_cursos.pack(side="left", padx=20, pady=15)
        
        ctk.CTkButton(config, text="Cargar Lista de Curso", command=self.preparar_asistencia, fg_color=COLOR_ACENTO_FUERTE).pack(side="left", padx=10)
        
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
        
        self.tree_att.tag_configure("falta", background="#FAD7D4")
        self.tree_att.tag_configure("presente", background="#CDE0C9")

    def preparar_asistencia(self):
        curso_str = self.combo_cursos.get()
        if not curso_str or curso_str == "Ninguno": 
            return

        sigla = curso_str.split(" - ")[0].strip()
        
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
                JOIN materias_v3 m ON i.id_materia = m.id_materia 
                WHERE m.siglas = %s
            """
            cursor.execute(query, (sigla,))
            
            for row in cursor.fetchall():
                row_id = self.tree_att.insert("", "end", values=(f"[FALTA] {row[1]}",), tags=("falta",))
                self.estudiantes_totales_curso[row[0]] = {
                    "nombre": row[1], 
                    "row_id": row_id, 
                    "estado": "FALTA"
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
                        color = (0, 255, 0) 
                        
                        if data["estado"] == "FALTA":
                            data["estado"] = "PRESENTE"
                            self.tree_att.item(data["row_id"], values=(f"[PRESENTE] {data['nombre']}",), tags=("presente",))
                            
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
                    "INSERT INTO asistencia_logs_v3 (id_estudiante, nombre, curso, fecha_hora, estado) VALUES (%s, %s, %s, %s, %s)", 
                    (id_est, info["nombre"], curso, ahora, info["estado"])
                )
            conn.commit()
            conn.close()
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
            cursor.execute("SELECT siglas, nombre_materia FROM materias_v3 ORDER BY nombre_materia")
            cursos_filtro.extend([f"{c[0]} - {c[1]}" for c in cursor.fetchall()])
            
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
        
        ctk.CTkButton(filter_frame, text="CSV", command=self.exportar_csv, fg_color=COLOR_TEXTO_NORMAL, width=80).pack(side="right", padx=10)

        self.stats_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        self.stats_frame.pack(fill="x", padx=40, pady=(0, 10))

        self.lbl_total = ctk.CTkLabel(self.stats_frame, text="Total Registros: 0", font=("Helvetica", 14, "bold"))
        self.lbl_total.pack(side="left", padx=20)

        self.lbl_presentes = ctk.CTkLabel(self.stats_frame, text="Presentes: 0", font=("Helvetica", 14, "bold"), text_color="#27AE60")
        self.lbl_presentes.pack(side="left", padx=20)

        self.lbl_faltas = ctk.CTkLabel(self.stats_frame, text="Faltas: 0", font=("Helvetica", 14, "bold"), text_color="#E74C3C")
        self.lbl_faltas.pack(side="left", padx=20)

        self.lbl_porcentaje = ctk.CTkLabel(self.stats_frame, text="Asistencia: 0%", font=("Helvetica", 14, "bold"), text_color=COLOR_ACENTO_FUERTE)
        self.lbl_porcentaje.pack(side="left", padx=20)

        self.tree_rep = ttk.Treeview(self.content_frame, columns=("Fecha", "Nombre", "Materia", "Estado"), show="headings")
        for col, titulo in zip(("Fecha", "Nombre", "Materia", "Estado"), ("Fecha y Hora", "Estudiante", "Materia / Curso", "Estado")): 
            self.tree_rep.heading(col, text=titulo)
            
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
            query = "SELECT fecha_hora, nombre, curso, estado FROM asistencia_logs_v3 WHERE 1=1"
            parametros = []

            if curso_seleccionado != "Todos":
                query += " AND curso = %s"
                parametros.append(curso_seleccionado)
            
            if nombre_buscado != "Todos":
                query += " AND nombre = %s"
                parametros.append(nombre_buscado)

            if fecha_seleccionada != "Todas":
                query += " AND CAST(fecha_hora AS DATE) = CAST(%s AS DATE)"
                parametros.append(fecha_seleccionada)

            query += " ORDER BY fecha_hora DESC"

            cursor.execute(query, tuple(parametros))
            
            total = 0
            presentes = 0
            faltas = 0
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
                else:
                    faltas += 1

            conn.close()

            self.lbl_total.configure(text=f"Total Registros: {total}")
            self.lbl_presentes.configure(text=f"Presentes: {presentes}")
            self.lbl_faltas.configure(text=f"Faltas: {faltas}")
            
            porcentaje = (presentes / total * 100) if total > 0 else 0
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