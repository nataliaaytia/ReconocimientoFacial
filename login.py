import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import psycopg2
import subprocess
import sys
import os

COLOR_FONDO_PRINCIPAL = "#ffffff"        
COLOR_ACENTO_FUERTE = "#68B2A0"     
COLOR_TEXTO_NORMAL = "#2C6975"      
COLOR_CARD = "#f8f9fa"  

MASTER_KEY = "workshopxfa"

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

class LoginApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Login - Sistema UCB")
        self.geometry("500x600")
        self.configure(fg_color=COLOR_FONDO_PRINCIPAL)
        
        self.eval('tk::PlaceWindow . center')
        self.crear_interfaz()

    def crear_interfaz(self):
        login_card = ctk.CTkFrame(self, fg_color=COLOR_CARD, corner_radius=20, width=400, height=520)
        login_card.place(relx=0.5, rely=0.5, anchor="center")
        login_card.pack_propagate(False)

        ctk.CTkLabel(login_card, text="SISTEMA BIOMÉTRICO", font=("Helvetica", 20, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(50, 30))
        
        self.var_user = tk.StringVar()
        self.var_pass = tk.StringVar()

        ctk.CTkLabel(login_card, text="Usuario:", font=("Helvetica", 13, "bold")).pack(anchor="w", padx=50)
        ctk.CTkEntry(login_card, textvariable=self.var_user, width=300, height=40).pack(pady=(5, 20))

        ctk.CTkLabel(login_card, text="Contraseña:", font=("Helvetica", 13, "bold")).pack(anchor="w", padx=50)
        ctk.CTkEntry(login_card, textvariable=self.var_pass, width=300, height=40, show="*").pack(pady=(5, 40))

        ctk.CTkButton(login_card, text="INGRESAR", command=self.procesar_login, 
                      fg_color=COLOR_ACENTO_FUERTE, height=45, width=300, font=("Helvetica", 14, "bold")).pack(pady=(0, 15))

        ctk.CTkButton(login_card, text="Registrar Nuevo Admin", command=self.abrir_ventana_registro,
                      fg_color="transparent", text_color=COLOR_TEXTO_NORMAL, hover_color="#e0e0e0", 
                      font=("Helvetica", 13, "underline")).pack()

    def procesar_login(self):
        u = self.var_user.get().strip()
        p = self.var_pass.get().strip()

        if not u or not p:
            messagebox.showwarning("Aviso", "Por favor ingresa usuario y contraseña.")
            return

        conn = conectar_bd()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM usuarios_v3 WHERE usuario = %s AND password = %s", (u, p))
            usuario_encontrado = cursor.fetchone()
            conn.close()

            if usuario_encontrado:
                self.iniciar_app_principal()
            else:
                messagebox.showerror("Acceso Denegado", "Usuario o contraseña incorrectos")

    def abrir_ventana_registro(self):
        """Oculta el login y abre el registro"""
        self.withdraw()
        
        self.reg_window = ctk.CTkToplevel(self)
        self.reg_window.title("Registrar Administrador")
        self.reg_window.geometry("400x480")
        self.reg_window.configure(fg_color=COLOR_FONDO_PRINCIPAL)

        self.reg_window.protocol("WM_DELETE_WINDOW", self.cerrar_registro_y_volver)
        
        self.reg_window.focus_force()

        ctk.CTkLabel(self.reg_window, text="NUEVO ADMINISTRADOR", font=("Helvetica", 18, "bold"), text_color=COLOR_TEXTO_NORMAL).pack(pady=(30, 20))

        self.var_reg_user = tk.StringVar()
        self.var_reg_pass = tk.StringVar()
        self.var_reg_key = tk.StringVar()

        ctk.CTkLabel(self.reg_window, text="Nuevo Usuario:", font=("Helvetica", 12, "bold")).pack(anchor="w", padx=50)
        ctk.CTkEntry(self.reg_window, textvariable=self.var_reg_user, width=300, height=35).pack(pady=(5, 15))

        ctk.CTkLabel(self.reg_window, text="Nueva Contraseña:", font=("Helvetica", 12, "bold")).pack(anchor="w", padx=50)
        ctk.CTkEntry(self.reg_window, textvariable=self.var_reg_pass, width=300, height=35, show="*").pack(pady=(5, 15))

        ctk.CTkLabel(self.reg_window, text="Master Key de Autorización:", font=("Helvetica", 12, "bold")).pack(anchor="w", padx=50)
        ctk.CTkEntry(self.reg_window, textvariable=self.var_reg_key, width=300, height=35, show="*").pack(pady=(5, 25))

        ctk.CTkButton(self.reg_window, text="Confirmar Registro", command=self.procesar_registro, 
                    fg_color=COLOR_ACENTO_FUERTE, width=300, height=45, font=("Helvetica", 14, "bold")).pack()

    def cerrar_registro_y_volver(self):
        """Cierra el registro y vuelve a mostrar el login"""
        self.reg_window.destroy()
        self.deiconify()

    def procesar_registro(self):
        u = self.var_reg_user.get().strip()
        p = self.var_reg_pass.get().strip()
        k = self.var_reg_key.get().strip()

        if not u or not p or not k:
            messagebox.showwarning("Aviso", "Completa todos los campos.")
            self.reg_window.focus_force()
            return
        
        if k != MASTER_KEY:
            messagebox.showerror("Sin permisos", "Master Key incorrecta.")
            self.reg_window.focus_force()
            return
        
        conn = conectar_bd()
        if conn:
            try:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO usuarios_v3 (usuario, password) VALUES (%s, %s)", (u, p))
                conn.commit()
                
                messagebox.showinfo("Éxito", f"Admin '{u}' creado.\nYa puedes iniciar sesión.")
                
                self.cerrar_registro_y_volver()
                
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                messagebox.showerror("Error", "El usuario ya existe.")
                self.reg_window.focus_force()
            except Exception as e:
                conn.rollback()
                messagebox.showerror("Error", f"Error: {e}")
                self.reg_window.focus_force()
            finally:
                conn.close()

    def iniciar_app_principal(self):
        self.destroy()
        ruta_app = os.path.join(os.path.dirname(__file__), "asistencia3.py")
        subprocess.Popen([sys.executable, ruta_app])

if __name__ == "__main__":
    ctk.set_appearance_mode("Light")
    app = LoginApp()
    app.mainloop()