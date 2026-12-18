import sqlite3
import csv
import requests
import matplotlib.pyplot as plt
from colorama import Fore, Back, Style, init
from bs4 import BeautifulSoup
from prettytable import PrettyTable
import pandas as pd
import os
import sys
from datetime import datetime
import webbrowser
from fpdf import FPDF
import seaborn as sns

# Inicialización
init(autoreset=True)
DB_NAME = 'dbusb.db'
sns.set_theme(style="whitegrid")

class PDFReport(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, 'Reporte de Soluciones USB', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Página {self.page_no()}', 0, 0, 'C')

def crear_tablas():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Tabla principal de soluciones
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS soluciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        marca TEXT NOT NULL,
        capacidad TEXT,
        controlador TEXT NOT NULL,
        controller_number TEXT,
        flash_id_code TEXT,
        flash_ide_name TEXT,
        herramienta TEXT NOT NULL,
        fecha_agregado DATE DEFAULT CURRENT_DATE,
        observaciones TEXT,
        estado TEXT CHECK(estado IN ('Reparado', 'No reparado', 'En proceso')),
        vid TEXT,
        pid TEXT
    )''')
    
    # Tabla de herramientas
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS herramientas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT UNIQUE,
        version TEXT,
        descripcion TEXT,
        sistema_operativo TEXT
    )''')
    
    # Tabla de marcas
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS marcas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT UNIQUE,
        pais_origen TEXT,
        sitio_web TEXT,
        confiabilidad INTEGER CHECK(confiabilidad BETWEEN 1 AND 5)
    )''')
    
    # Insertar datos iniciales
    datos_iniciales(conn, cursor)
    
    conn.commit()
    conn.close()

def datos_iniciales(conn, cursor):
    # Insertar marcas comunes
    marcas = [
        ('SanDisk', 'USA', 'https://www.sandisk.com', 5),
        ('Kingston', 'USA', 'https://www.kingston.com', 4),
        ('Samsung', 'South Korea', 'https://www.samsung.com', 5),
        ('Toshiba', 'Japan', 'https://www.toshiba.com', 4),
        ('HP', 'USA', 'https://www.hp.com', 3),
        ('Verbatim', 'Japan', 'https://www.verbatim.com', 3),
        ('PNY', 'USA', 'https://www.pny.com', 3),
        ('Lexar', 'USA', 'https://www.lexar.com', 4),
        ('ADATA', 'Taiwan', 'https://www.adata.com', 3),
        ('Transcend', 'Taiwan', 'https://www.transcend-info.com', 4)
    ]
    cursor.executemany('INSERT OR IGNORE INTO marcas VALUES (NULL, ?, ?, ?, ?)', marcas)
    
    # Insertar herramientas comunes
    herramientas = [
        ('ChipGenius', 'v4.21', 'Identificador de chips USB', 'Windows'),
        ('Flash Drive Information Extractor', 'v8.0', 'Extrae información de memorias USB', 'Windows'),
        ('H2testw', '1.4', 'Verificador de capacidad real', 'Windows'),
        ('Phison MPALL', 'v5.03', 'Herramienta para controladores Phison', 'Windows'),
        ('SMI SM32Xtool', 'v2.5', 'Para controladores SMI', 'Windows'),
        ('AlcorMP', 'v18.03', 'Reparación Alcor Micro', 'Windows'),
        ('USBDeview', 'v2.86', 'Información de dispositivos USB', 'Windows'),
        ('RMPrepUSB', 'v2.1', 'Preparación y prueba de USB', 'Windows'),
        ('Check Flash', 'v1.14', 'Verificación y reparación', 'Windows'),
        ('HDD Low Level Format', 'v4.40', 'Formateo de bajo nivel', 'Windows')
    ]
    cursor.executemany('INSERT OR IGNORE INTO herramientas VALUES (NULL, ?, ?, ?, ?)', herramientas)
    
    # Insertar soluciones de ejemplo
    soluciones = [
        ('SanDisk', '32GB', 'Phison', 'PS2251-07', '98DE94937651', 'SanDisk SDTNPMCHEM-016G', 'Phison MPALL', 'Reparado'),
        ('Kingston', '64GB', 'SMI', 'SM3267AE', 'AD3A18030000', 'Toshiba TH58TEG7DDJTA20', 'SMI SM32Xtool', 'Reparado'),
        ('Samsung', '128GB', 'Samsung', 'KLUCG8J1ED', 'EC1A94D40000', 'Samsung KLUCG8J1ED', 'Samsung Formatter', 'En proceso'),
        ('Toshiba', '16GB', 'Toshiba', 'TC58NC6620', '983A98937651', 'Toshiba TC58NVG6D2GTA00', 'Toshiba Restore', 'Reparado'),
        ('HP', '8GB', 'Alcor', 'AU6989SN', 'C84A08030000', 'Micron MT29F64G08CFAAA', 'AlcorMP', 'No reparado')
    ]
    cursor.executemany('''
    INSERT INTO soluciones 
    (marca, capacidad, controlador, controller_number, flash_id_code, flash_ide_name, herramienta, estado)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', soluciones)

def mostrar_menu():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    
    # Encabezado con información del sistema
    header = f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} Base de datos de Reparaciones de Memorias USB v2.1 "
    header = header.center(terminal_width, ' ')
    print(header)
    
    # Estadísticas rápidas
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM soluciones")
    total_soluciones = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(DISTINCT marca) FROM soluciones")
    total_marcas = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(DISTINCT herramienta) FROM soluciones")
    total_herramientas = cursor.fetchone()[0]
    conn.close()
    
    stats = f"""
{Fore.YELLOW}{Style.BRIGHT}Estadísticas Rápidas:
{Fore.WHITE}• Soluciones registradas: {Fore.GREEN}{total_soluciones}
{Fore.WHITE}• Marcas diferentes: {Fore.GREEN}{total_marcas}
{Fore.WHITE}• Herramientas utilizadas: {Fore.GREEN}{total_herramientas}
"""
    print(stats)
    
    # Menú de opciones
    menu_items = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Agregar nueva solución",
        f"{Fore.CYAN}2. {Style.BRIGHT}Buscar soluciones",
        f"{Fore.CYAN}3. {Style.BRIGHT}Gestión de datos (Importar/Exportar)",
        f"{Fore.CYAN}4. {Style.BRIGHT}Reportes y estadísticas",
        f"{Fore.CYAN}5. {Style.BRIGHT}Administrar herramientas",
        f"{Fore.CYAN}6. {Style.BRIGHT}Administrar marcas",
        f"{Fore.RED}7. {Style.BRIGHT}Salir"
    ]
    
    print(f"{Fore.WHITE}{Back.BLUE} MENÚ PRINCIPAL ".center(terminal_width, '-'))
    for item in menu_items:
        print(f"│ {item}")
    print('-' * terminal_width)
    
    return input(f"{Fore.GREEN}Seleccione una opción: ")

def menu_buscar():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} BUSCAR SOLUCIONES ".center(terminal_width, ' '))
    
    opciones = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Por marca",
        f"{Fore.CYAN}2. {Style.BRIGHT}Por controlador",
        f"{Fore.CYAN}3. {Style.BRIGHT}Por flash ID",
        f"{Fore.CYAN}4. {Style.BRIGHT}Por herramienta",
        f"{Fore.CYAN}5. {Style.BRIGHT}Por estado",
        f"{Fore.CYAN}6. {Style.BRIGHT}Búsqueda avanzada",
        f"{Fore.RED}7. {Style.BRIGHT}Volver"
    ]
    
    for op in opciones:
        print(op)
    print('-' * terminal_width)
    
    opcion = input(f"{Fore.GREEN}Seleccione tipo de búsqueda: ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    if opcion == '1':
        # Buscar por marca
        cursor.execute("SELECT DISTINCT marca FROM soluciones ORDER BY marca")
        marcas = [m[0] for m in cursor.fetchall()]
        print(f"\n{Fore.YELLOW}Marcas disponibles: {', '.join(marcas)}")
        busqueda = input(f"\n{Fore.CYAN}Ingrese marca a buscar: ")
        cursor.execute('''
        SELECT * FROM soluciones 
        WHERE marca LIKE ? 
        ORDER BY marca, capacidad
        ''', (f'%{busqueda}%',))
        
    elif opcion == '2':
        # Buscar por controlador
        cursor.execute("SELECT DISTINCT controlador FROM soluciones ORDER BY controlador")
        controladores = [c[0] for c in cursor.fetchall()]
        print(f"\n{Fore.YELLOW}Controladores disponibles: {', '.join(controladores)}")
        busqueda = input(f"\n{Fore.CYAN}Ingrese controlador a buscar: ")
        cursor.execute('''
        SELECT * FROM soluciones 
        WHERE controlador LIKE ? 
        ORDER BY controlador, controller_number
        ''', (f'%{busqueda}%',))
        
    elif opcion == '3':
        # Buscar por flash ID
        busqueda = input(f"\n{Fore.CYAN}Ingrese código Flash ID (completo o parcial): ")
        cursor.execute('''
        SELECT * FROM soluciones 
        WHERE flash_id_code LIKE ? 
        ORDER BY flash_id_code
        ''', (f'%{busqueda}%',))
        
    elif opcion == '4':
        # Buscar por herramienta
        cursor.execute("SELECT nombre FROM herramientas ORDER BY nombre")
        herramientas = [h[0] for h in cursor.fetchall()]
        print(f"\n{Fore.YELLOW}Herramientas disponibles: {', '.join(herramientas)}")
        busqueda = input(f"\n{Fore.CYAN}Ingrese herramienta a buscar: ")
        cursor.execute('''
        SELECT * FROM soluciones 
        WHERE herramienta LIKE ? 
        ORDER BY herramienta
        ''', (f'%{busqueda}%',))
        
    elif opcion == '5':
        # Buscar por estado
        estados = ['Reparado', 'No reparado', 'En proceso']
        print(f"\n{Fore.YELLOW}Estados disponibles: {', '.join(estados)}")
        busqueda = input(f"\n{Fore.CYAN}Ingrese estado a buscar: ")
        cursor.execute('''
        SELECT * FROM soluciones 
        WHERE estado = ? 
        ORDER BY estado, marca
        ''', (busqueda,))
        
    elif opcion == '6':
        # Búsqueda avanzada
        print(f"\n{Fore.YELLOW}Búsqueda avanzada (deje en blanco los campos que no desee usar)")
        marca = input(f"{Fore.CYAN}Marca: ")
        controlador = input(f"{Fore.CYAN}Controlador: ")
        flash_id = input(f"{Fore.CYAN}Flash ID: ")
        herramienta = input(f"{Fore.CYAN}Herramienta: ")
        estado = input(f"{Fore.CYAN}Estado: ")
        
        query = "SELECT * FROM soluciones WHERE 1=1"
        params = []
        
        if marca:
            query += " AND marca LIKE ?"
            params.append(f'%{marca}%')
        if controlador:
            query += " AND controlador LIKE ?"
            params.append(f'%{controlador}%')
        if flash_id:
            query += " AND flash_id_code LIKE ?"
            params.append(f'%{flash_id}%')
        if herramienta:
            query += " AND herramienta LIKE ?"
            params.append(f'%{herramienta}%')
        if estado:
            query += " AND estado = ?"
            params.append(estado)
            
        query += " ORDER BY marca, controlador"
        cursor.execute(query, params)
        
    else:
        conn.close()
        return
    
    resultados = cursor.fetchall()
    conn.close()
    
    if resultados:
        mostrar_resultados(resultados, modo_completo=True)
    else:
        print(f"\n{Fore.YELLOW}No se encontraron resultados para la búsqueda.")
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def mostrar_resultados(resultados, modo_completo=False):
    if not resultados:
        print(f"\n{Fore.YELLOW}No se encontraron resultados.")
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    # Configurar tabla
    tabla = PrettyTable()
    tabla.field_names = [
        "ID", "Marca", "Capacidad", 
        "Controlador", "Flash ID", 
        "Herramienta", "Estado"
    ]
    tabla.align = "l"
    tabla.max_width = 15
    
    for res in resultados:
        # Formatear estado con colores
        estado = res[9]
        if estado == "Reparado":
            estado = f"{Fore.GREEN}{estado}"
        elif estado == "No reparado":
            estado = f"{Fore.RED}{estado}"
        else:
            estado = f"{Fore.YELLOW}{estado}"
        
        tabla.add_row([
            res[0], res[1], res[2], 
            f"{res[3]}\n{res[4]}", 
            f"{res[5][:8]}...\n{res[6][:12]}..." if res[6] else "N/A", 
            res[7], estado
        ])
    
    # Mostrar tabla
    print(f"\n{Fore.CYAN}{Style.BRIGHT}Resultados encontrados ({len(resultados)}):")
    print(f"{Fore.WHITE}{tabla}")
    
    # Opciones adicionales
    if modo_completo and len(resultados) > 0:
        print(f"\n{Fore.MAGENTA}{Style.BRIGHT}Opciones:")
        print(f"{Fore.CYAN}1. {Style.BRIGHT}Ver detalles completos")
        print(f"{Fore.CYAN}2. {Style.BRIGHT}Exportar a CSV")
        print(f"{Fore.CYAN}3. {Style.BRIGHT}Generar reporte PDF")
        print(f"{Fore.RED}4. {Style.BRIGHT}Volver")
        
        opcion = input(f"\n{Fore.GREEN}Seleccione una opción: ")
        
        if opcion == '1':
            ver_detalles_completos(resultados)
        elif opcion == '2':
            exportar_resultados_csv(resultados)
        elif opcion == '3':
            generar_reporte_pdf(resultados)
            
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def ver_detalles_completos(resultados):
    os.system('cls' if os.name == 'nt' else 'clear')
    
    # Mostrar lista compacta para selección
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} DETALLES COMPLETOS ")
    print(f"{Fore.YELLOW}Seleccione un registro para ver detalles completos:\n")
    
    for idx, res in enumerate(resultados, 1):
        print(f"{Fore.CYAN}{idx}. {res[1]} {res[2]} - {res[3]} ({res[9]})")
    
    print(f"\n{Fore.RED}0. Volver")
    
    try:
        seleccion = int(input(f"\n{Fore.GREEN}Ingrese número de registro: "))
        if seleccion == 0:
            return
        elif 1 <= seleccion <= len(resultados):
            registro = resultados[seleccion-1]
            
            # Mostrar detalles completos
            print(f"\n{Fore.YELLOW}{Style.BRIGHT}Detalles completos del registro {seleccion}:")
            print(f"{Fore.CYAN}Marca: {Fore.WHITE}{registro[1]}")
            print(f"{Fore.CYAN}Capacidad: {Fore.WHITE}{registro[2]}")
            print(f"{Fore.CYAN}Controlador: {Fore.WHITE}{registro[3]}")
            print(f"{Fore.CYAN}Número de controlador: {Fore.WHITE}{registro[4]}")
            print(f"{Fore.CYAN}Flash ID Code: {Fore.WHITE}{registro[5]}")
            print(f"{Fore.CYAN}Flash IDE Name: {Fore.WHITE}{registro[6]}")
            print(f"{Fore.CYAN}Herramienta: {Fore.GREEN}{registro[7]}")
            print(f"{Fore.CYAN}Estado: {Fore.GREEN if registro[9] == 'Reparado' else Fore.RED}{registro[9]}")
            print(f"{Fore.CYAN}Fecha agregado: {Fore.WHITE}{registro[8]}")
            
            if registro[10]:  # Observaciones
                print(f"\n{Fore.CYAN}Observaciones:\n{Fore.WHITE}{registro[10]}")
            
            input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
    except ValueError:
        pass

def exportar_resultados_csv(resultados):
    if not resultados:
        print(f"{Fore.RED}No hay resultados para exportar.")
        return
    
    nombre_archivo = input(f"\n{Fore.CYAN}Ingrese nombre del archivo CSV (sin extensión): ")
    nombre_archivo = f"{nombre_archivo.strip()}.csv"
    
    try:
        with open(nombre_archivo, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Escribir encabezados
            writer.writerow([
                'ID', 'Marca', 'Capacidad', 'Controlador', 'Controller Number',
                'Flash ID Code', 'Flash IDE Name', 'Herramienta', 'Fecha Agregado',
                'Estado', 'Observaciones'
            ])
            # Escribir datos
            writer.writerows(resultados)
        
        print(f"\n{Fore.GREEN}¡Datos exportados correctamente a {nombre_archivo}!")
    except Exception as e:
        print(f"\n{Fore.RED}Error al exportar: {str(e)}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def generar_reporte_pdf(resultados):
    if not resultados:
        print(f"{Fore.RED}No hay resultados para generar reporte.")
        return
    
    nombre_archivo = input(f"\n{Fore.CYAN}Ingrese nombre del archivo PDF (sin extensión): ")
    nombre_archivo = f"{nombre_archivo.strip()}.pdf"
    
    try:
        pdf = PDFReport()
        pdf.add_page()
        pdf.set_font('Arial', 'B', 16)
        pdf.cell(0, 10, 'Reporte de Soluciones USB', 0, 1, 'C')
        pdf.ln(10)
        
        pdf.set_font('Arial', '', 10)
        
        # Encabezados de la tabla
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(10, 10, 'ID', 1, 0, 'C', 1)
        pdf.cell(30, 10, 'Marca', 1, 0, 'C', 1)
        pdf.cell(25, 10, 'Capacidad', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Controlador', 1, 0, 'C', 1)
        pdf.cell(30, 10, 'Herramienta', 1, 0, 'C', 1)
        pdf.cell(25, 10, 'Estado', 1, 1, 'C', 1)
        
        # Datos de la tabla
        pdf.set_fill_color(255, 255, 255)
        for res in resultados:
            pdf.cell(10, 10, str(res[0]), 1)
            pdf.cell(30, 10, res[1], 1)
            pdf.cell(25, 10, res[2], 1)
            pdf.cell(40, 10, f"{res[3]}\n{res[4]}", 1)
            pdf.cell(30, 10, res[7], 1)
            
            # Color según estado
            if res[9] == "Reparado":
                pdf.set_text_color(0, 128, 0)
            elif res[9] == "No reparado":
                pdf.set_text_color(255, 0, 0)
            else:
                pdf.set_text_color(255, 165, 0)
                
            pdf.cell(25, 10, res[9], 1, 1)
            pdf.set_text_color(0, 0, 0)
        
        pdf.ln(10)
        pdf.set_font('Arial', 'I', 8)
        pdf.cell(0, 10, f'Reporte generado el {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 0, 0, 'C')
        
        pdf.output(nombre_archivo)
        print(f"\n{Fore.GREEN}¡Reporte PDF generado correctamente!")
        
        # Preguntar si desea abrir el PDF
        abrir = input(f"\n{Fore.CYAN}¿Desea abrir el archivo PDF ahora? (s/n): ").lower()
        if abrir == 's':
            webbrowser.open(nombre_archivo)
            
    except Exception as e:
        print(f"\n{Fore.RED}Error al generar PDF: {str(e)}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def agregar_solucion():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} AGREGAR NUEVA SOLUCIÓN ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Obtener marcas disponibles para sugerencias
    cursor.execute("SELECT nombre FROM marcas ORDER BY nombre")
    marcas = [m[0] for m in cursor.fetchall()]
    
    # Obtener herramientas disponibles para sugerencias
    cursor.execute("SELECT nombre FROM herramientas ORDER BY nombre")
    herramientas = [h[0] for h in cursor.fetchall()]
    
    print(f"\n{Fore.YELLOW}Marcas registradas: {', '.join(marcas)}")
    print(f"{Fore.YELLOW}Herramientas registradas: {', '.join(herramientas)}\n")
    
    # Solicitar datos
    marca = input(f"{Fore.CYAN}Marca del dispositivo: ")
    capacidad = input(f"{Fore.CYAN}Capacidad (ej: 32GB): ")
    controlador = input(f"{Fore.CYAN}Controlador (ej: Phison, SMI): ")
    controller_number = input(f"{Fore.CYAN}Número de controlador (ej: PS2251-07): ")
    flash_id_code = input(f"{Fore.CYAN}Flash ID Code: ")
    flash_ide_name = input(f"{Fore.CYAN}Flash IDE Name: ")
    herramienta = input(f"{Fore.CYAN}Herramienta de reparación: ")
    estado = input(f"{Fore.CYAN}Estado (Reparado/No reparado/En proceso): ").capitalize()
    observaciones = input(f"{Fore.CYAN}Observaciones (opcional): ")
    vid = input(f"{Fore.CYAN}VID (opcional): ")
    pid = input(f"{Fore.CYAN}PID (opcional): ")
    
    try:
        cursor.execute('''
        INSERT INTO soluciones 
        (marca, capacidad, controlador, controller_number, flash_id_code, 
         flash_ide_name, herramienta, estado, observaciones, vid, pid)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (marca, capacidad, controlador, controller_number, flash_id_code,
              flash_ide_name, herramienta, estado, observaciones, vid, pid))
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Solución agregada correctamente con ID: {cursor.lastrowid}!")
        
        # Preguntar si desea agregar una nueva marca o herramienta si no existen
        if marca not in marcas:
            agregar = input(f"\n{Fore.YELLOW}¿Desea agregar '{marca}' a las marcas registradas? (s/n): ").lower()
            if agregar == 's':
                pais = input(f"{Fore.CYAN}País de origen: ")
                sitio = input(f"{Fore.CYAN}Sitio web (opcional): ")
                confiabilidad = input(f"{Fore.CYAN}Confiabilidad (1-5): ")
                
                cursor.execute('''
                INSERT INTO marcas (nombre, pais_origen, sitio_web, confiabilidad)
                VALUES (?, ?, ?, ?)
                ''', (marca, pais, sitio if sitio else None, int(confiabilidad)))
                conn.commit()
                print(f"{Fore.GREEN}¡Marca agregada correctamente!")
        
        if herramienta not in herramientas:
            agregar = input(f"\n{Fore.YELLOW}¿Desea agregar '{herramienta}' a las herramientas registradas? (s/n): ").lower()
            if agregar == 's':
                version = input(f"{Fore.CYAN}Versión: ")
                descripcion = input(f"{Fore.CYAN}Descripción: ")
                so = input(f"{Fore.CYAN}Sistema operativo: ")
                
                cursor.execute('''
                INSERT INTO herramientas (nombre, version, descripcion, sistema_operativo)
                VALUES (?, ?, ?, ?)
                ''', (herramienta, version, descripcion, so))
                conn.commit()
                print(f"{Fore.GREEN}¡Herramienta agregada correctamente!")
                
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def gestion_datos():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} GESTIÓN DE DATOS ".center(terminal_width, ' '))
    
    opciones = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Importar desde CSV",
        f"{Fore.CYAN}2. {Style.BRIGHT}Exportar a CSV",
        f"{Fore.CYAN}3. {Style.BRIGHT}Exportar datos completos",
        f"{Fore.CYAN}4. {Style.BRIGHT}Respaldar base de datos",
        f"{Fore.RED}5. {Style.BRIGHT}Volver"
    ]
    
    for op in opciones:
        print(op)
    print('-' * terminal_width)
    
    opcion = input(f"\n{Fore.GREEN}Seleccione una opción: ")
    
    if opcion == '1':
        importar_desde_csv()
    elif opcion == '2':
        exportar_a_csv()
    elif opcion == '3':
        exportar_datos_completos()
    elif opcion == '4':
        respaldar_base_datos()

def importar_desde_csv():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} IMPORTAR DESDE CSV ")
    
    ruta = input(f"\n{Fore.CYAN}Ingrese ruta del archivo CSV: ")
    
    if not os.path.exists(ruta):
        print(f"{Fore.RED}El archivo no existe.")
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    total_importados = 0
    errores = 0
    
    try:
        with open(ruta, 'r', encoding='utf-8') as f:
            lector = csv.DictReader(f)
            for idx, fila in enumerate(lector, 1):
                try:
                    # Validar campos obligatorios
                    campos_requeridos = ['marca', 'controlador', 'herramienta', 'estado']
                    if not all(fila.get(campo) for campo in campos_requeridos):
                        print(f"{Fore.YELLOW}Fila {idx} omitida: Campos requeridos faltantes")
                        errores += 1
                        continue
                    
                    # Insertar solución
                    cursor.execute('''
                    INSERT INTO soluciones 
                    (marca, capacidad, controlador, controller_number, flash_id_code, 
                     flash_ide_name, herramienta, estado, observaciones, vid, pid)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        fila.get('marca'),
                        fila.get('capacidad', ''),
                        fila.get('controlador'),
                        fila.get('controller_number', ''),
                        fila.get('flash_id_code', ''),
                        fila.get('flash_ide_name', ''),
                        fila.get('herramienta'),
                        fila.get('estado'),
                        fila.get('observaciones', ''),
                        fila.get('vid', ''),
                        fila.get('pid', '')
                    ))
                    
                    total_importados += 1
                    
                    # Insertar marca si no existe
                    cursor.execute('''
                    INSERT OR IGNORE INTO marcas (nombre) 
                    VALUES (?)
                    ''', (fila.get('marca'),))
                    
                    # Insertar herramienta si no existe
                    cursor.execute('''
                    INSERT OR IGNORE INTO herramientas (nombre) 
                    VALUES (?)
                    ''', (fila.get('herramienta'),))
                    
                except Exception as e:
                    print(f"{Fore.RED}Error en fila {idx}: {str(e)}")
                    errores += 1
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Importación completada!")
        print(f"{Fore.WHITE}• Registros importados: {Fore.GREEN}{total_importados}")
        print(f"{Fore.WHITE}• Registros con errores: {Fore.RED}{errores}")
        
    except Exception as e:
        print(f"{Fore.RED}Error general: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def exportar_a_csv():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} EXPORTAR A CSV ")
    
    nombre_archivo = input(f"\n{Fore.CYAN}Ingrese nombre del archivo (sin extensión): ")
    nombre_archivo = f"{nombre_archivo.strip()}.csv"
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM soluciones")
        resultados = cursor.fetchall()
        
        with open(nombre_archivo, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Escribir encabezados
            writer.writerow([
                'ID', 'Marca', 'Capacidad', 'Controlador', 'Controller Number',
                'Flash ID Code', 'Flash IDE Name', 'Herramienta', 'Fecha Agregado',
                'Estado', 'Observaciones'
            ])
            # Escribir datos
            writer.writerows(resultados)
        
        print(f"\n{Fore.GREEN}¡Exportación completada! Registros exportados: {len(resultados)}")
        
    except Exception as e:
        print(f"{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def exportar_datos_completos():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} EXPORTAR DATOS COMPLETOS ")
    
    directorio = input(f"\n{Fore.CYAN}Ingrese directorio de destino: ")
    if not os.path.exists(directorio):
        os.makedirs(directorio)
    
    conn = sqlite3.connect(DB_NAME)
    
    try:
        # Exportar soluciones
        soluciones = pd.read_sql("SELECT * FROM soluciones", conn)
        soluciones.to_csv(os.path.join(directorio, 'soluciones.csv'), index=False, encoding='utf-8')
        
        # Exportar marcas
        marcas = pd.read_sql("SELECT * FROM marcas", conn)
        marcas.to_csv(os.path.join(directorio, 'marcas.csv'), index=False, encoding='utf-8')
        
        # Exportar herramientas
        herramientas = pd.read_sql("SELECT * FROM herramientas", conn)
        herramientas.to_csv(os.path.join(directorio, 'herramientas.csv'), index=False, encoding='utf-8')
        
        print(f"\n{Fore.GREEN}¡Datos exportados correctamente!")
        print(f"{Fore.WHITE}• Soluciones: {len(soluciones)} registros")
        print(f"{Fore.WHITE}• Marcas: {len(marcas)} registros")
        print(f"{Fore.WHITE}• Herramientas: {len(herramientas)} registros")
        
    except Exception as e:
        print(f"{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def respaldar_base_datos():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} RESPALDAR BASE DE DATOS ")
    
    directorio = input(f"\n{Fore.CYAN}Ingrese directorio de destino: ")
    if not os.path.exists(directorio):
        os.makedirs(directorio)
    
    fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_respaldo = f"dbusb_backup_{fecha}.db"
    ruta_completa = os.path.join(directorio, nombre_respaldo)
    
    try:
        # Crear una conexión a la base de datos original
        conn_origen = sqlite3.connect(DB_NAME)
        
        # Crear una conexión a la base de datos de respaldo
        conn_respaldo = sqlite3.connect(ruta_completa)
        
        # Copiar la base de datos
        conn_origen.backup(conn_respaldo)
        
        print(f"\n{Fore.GREEN}¡Respaldo creado correctamente!")
        print(f"{Fore.WHITE}Ruta: {ruta_completa}")
        
    except Exception as e:
        print(f"{Fore.RED}Error: {str(e)}")
    finally:
        conn_origen.close()
        conn_respaldo.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def reportes_estadisticas():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} REPORTES Y ESTADÍSTICAS ".center(terminal_width, ' '))
    
    opciones = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Estadísticas generales",
        f"{Fore.CYAN}2. {Style.BRIGHT}Gráfico de herramientas más usadas",
        f"{Fore.CYAN}3. {Style.BRIGHT}Gráfico de marcas más comunes",
        f"{Fore.CYAN}4. {Style.BRIGHT}Evolución temporal de soluciones",
        f"{Fore.CYAN}5. {Style.BRIGHT}Reporte de efectividad por herramienta",
        f"{Fore.CYAN}6. {Style.BRIGHT}Generar reporte completo PDF",
        f"{Fore.RED}7. {Style.BRIGHT}Volver"
    ]
    
    for op in opciones:
        print(op)
    print('-' * terminal_width)
    
    opcion = input(f"\n{Fore.GREEN}Seleccione una opción: ")
    
    if opcion == '1':
        mostrar_estadisticas_generales()
    elif opcion == '2':
        grafico_herramientas_populares()
    elif opcion == '3':
        grafico_marcas_comunes()
    elif opcion == '4':
        grafico_evolucion_temporal()
    elif opcion == '5':
        reporte_efectividad_herramientas()
    elif opcion == '6':
        generar_reporte_completo_pdf()

def mostrar_estadisticas_generales():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} ESTADÍSTICAS GENERALES ")
    
    conn = sqlite3.connect(DB_NAME)
    
    # Consultas para estadísticas
    total_soluciones = pd.read_sql("SELECT COUNT(*) as total FROM soluciones", conn).iloc[0,0]
    total_marcas = pd.read_sql("SELECT COUNT(DISTINCT marca) as total FROM soluciones", conn).iloc[0,0]
    total_herramientas = pd.read_sql("SELECT COUNT(DISTINCT herramienta) as total FROM soluciones", conn).iloc[0,0]
    
    estado_soluciones = pd.read_sql('''
    SELECT estado, COUNT(*) as cantidad, 
           ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM soluciones), 2) as porcentaje
    FROM soluciones 
    GROUP BY estado
    ''', conn)
    
    herramientas_top = pd.read_sql('''
    SELECT herramienta, COUNT(*) as cantidad
    FROM soluciones 
    GROUP BY herramienta 
    ORDER BY cantidad DESC 
    LIMIT 5
    ''', conn)
    
    marcas_top = pd.read_sql('''
    SELECT marca, COUNT(*) as cantidad
    FROM soluciones 
    GROUP BY marca 
    ORDER BY cantidad DESC 
    LIMIT 5
    ''', conn)
    
    conn.close()
    
    # Mostrar estadísticas
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}Resumen General:")
    print(f"{Fore.WHITE}• Total soluciones registradas: {Fore.GREEN}{total_soluciones}")
    print(f"{Fore.WHITE}• Marcas diferentes: {Fore.GREEN}{total_marcas}")
    print(f"{Fore.WHITE}• Herramientas utilizadas: {Fore.GREEN}{total_herramientas}")
    
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}Distribución por Estado:")
    for _, row in estado_soluciones.iterrows():
        color = Fore.GREEN if row['estado'] == 'Reparado' else Fore.RED if row['estado'] == 'No reparado' else Fore.YELLOW
        print(f"{Fore.WHITE}• {row['estado']}: {color}{row['cantidad']} ({row['porcentaje']}%)")
    
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}Top 5 Herramientas Más Usadas:")
    for _, row in herramientas_top.iterrows():
        print(f"{Fore.WHITE}• {row['herramienta']}: {Fore.CYAN}{row['cantidad']}")
    
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}Top 5 Marcas Más Comunes:")
    for _, row in marcas_top.iterrows():
        print(f"{Fore.WHITE}• {row['marca']}: {Fore.CYAN}{row['cantidad']}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def grafico_herramientas_populares():
    conn = sqlite3.connect(DB_NAME)
    herramientas = pd.read_sql('''
    SELECT herramienta, COUNT(*) as cantidad
    FROM soluciones 
    GROUP BY herramienta 
    ORDER BY cantidad DESC 
    LIMIT 10
    ''', conn)
    conn.close()
    
    plt.figure(figsize=(12, 6))
    sns.barplot(x='cantidad', y='herramienta', data=herramientas, palette='viridis')
    plt.title('Top 10 Herramientas Más Utilizadas')
    plt.xlabel('Número de Soluciones')
    plt.ylabel('Herramienta')
    plt.tight_layout()
    plt.show()

def grafico_marcas_comunes():
    conn = sqlite3.connect(DB_NAME)
    marcas = pd.read_sql('''
    SELECT marca, COUNT(*) as cantidad
    FROM soluciones 
    GROUP BY marca 
    ORDER BY cantidad DESC 
    LIMIT 10
    ''', conn)
    conn.close()
    
    plt.figure(figsize=(12, 6))
    sns.barplot(x='cantidad', y='marca', data=marcas, palette='rocket')
    plt.title('Top 10 Marcas Más Comunes')
    plt.xlabel('Número de Soluciones')
    plt.ylabel('Marca')
    plt.tight_layout()
    plt.show()

def grafico_evolucion_temporal():
    conn = sqlite3.connect(DB_NAME)
    evolucion = pd.read_sql('''
    SELECT strftime('%Y-%m', fecha_agregado) as mes, 
           COUNT(*) as cantidad,
           SUM(CASE WHEN estado = 'Reparado' THEN 1 ELSE 0 END) as reparados
    FROM soluciones 
    GROUP BY mes 
    ORDER BY mes
    ''', conn)
    conn.close()
    
    plt.figure(figsize=(12, 6))
    plt.plot(evolucion['mes'], evolucion['cantidad'], label='Total soluciones', marker='o')
    plt.plot(evolucion['mes'], evolucion['reparados'], label='Reparados exitosamente', marker='o')
    plt.title('Evolución Temporal de Soluciones')
    plt.xlabel('Mes')
    plt.ylabel('Número de Soluciones')
    plt.xticks(rotation=45)
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()

def reporte_efectividad_herramientas():
    conn = sqlite3.connect(DB_NAME)
    efectividad = pd.read_sql('''
    SELECT herramienta,
           COUNT(*) as total,
           SUM(CASE WHEN estado = 'Reparado' THEN 1 ELSE 0 END) as reparados,
           ROUND(SUM(CASE WHEN estado = 'Reparado' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) as porcentaje_exito
    FROM soluciones
    GROUP BY herramienta
    HAVING COUNT(*) >= 5
    ORDER BY porcentaje_exito DESC
    LIMIT 20
    ''', conn)
    conn.close()
    
    plt.figure(figsize=(12, 8))
    sns.barplot(x='porcentaje_exito', y='herramienta', data=efectividad, palette='coolwarm')
    plt.title('Efectividad de Herramientas (mínimo 5 casos)')
    plt.xlabel('Porcentaje de Éxito (%)')
    plt.ylabel('Herramienta')
    plt.xlim(0, 100)
    
    # Añadir etiquetas con el número total de casos
    for i, (_, row) in enumerate(efectividad.iterrows()):
        plt.text(row['porcentaje_exito'] + 1, i, f"n={row['total']}", va='center')
    
    plt.tight_layout()
    plt.show()

def generar_reporte_completo_pdf():
    nombre_archivo = input(f"\n{Fore.CYAN}Ingrese nombre del archivo PDF (sin extensión): ")
    nombre_archivo = f"{nombre_archivo.strip()}.pdf"
    
    try:
        # Obtener datos para el reporte
        conn = sqlite3.connect(DB_NAME)
        
        # Estadísticas generales
        total_soluciones = pd.read_sql("SELECT COUNT(*) as total FROM soluciones", conn).iloc[0,0]
        estado_soluciones = pd.read_sql('''
        SELECT estado, COUNT(*) as cantidad, 
               ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM soluciones), 2) as porcentaje
        FROM soluciones 
        GROUP BY estado
        ''', conn)
        
        # Top herramientas y marcas
        herramientas_top = pd.read_sql('''
        SELECT herramienta, COUNT(*) as cantidad
        FROM soluciones 
        GROUP BY herramienta 
        ORDER BY cantidad DESC 
        LIMIT 5
        ''', conn)
        
        marcas_top = pd.read_sql('''
        SELECT marca, COUNT(*) as cantidad
        FROM soluciones 
        GROUP BY marca 
        ORDER BY cantidad DESC 
        LIMIT 5
        ''', conn)
        
        # Últimas soluciones
        ultimas_soluciones = pd.read_sql('''
        SELECT marca, capacidad, controlador, herramienta, estado, fecha_agregado
        FROM soluciones 
        ORDER BY id DESC 
        LIMIT 10
        ''', conn)
        
        conn.close()
        
        # Crear PDF
        pdf = PDFReport()
        pdf.add_page()
        pdf.set_font('Arial', 'B', 16)
        pdf.cell(0, 10, 'Reporte Completo DBUSB', 0, 1, 'C')
        pdf.ln(10)
        
        # 1. Estadísticas generales
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(0, 10, '1. Estadísticas Generales', 0, 1)
        pdf.set_font('Arial', '', 10)
        
        pdf.cell(0, 10, f'Total de soluciones registradas: {total_soluciones}', 0, 1)
        pdf.ln(5)
        
        # Tabla de distribución por estado
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(60, 10, 'Estado', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Cantidad', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Porcentaje', 1, 1, 'C', 1)
        
        pdf.set_fill_color(255, 255, 255)
        for _, row in estado_soluciones.iterrows():
            pdf.cell(60, 10, row['estado'], 1)
            pdf.cell(40, 10, str(row['cantidad']), 1, 0, 'C')
            pdf.cell(40, 10, f"{row['porcentaje']}%", 1, 1, 'C')
        
        pdf.ln(10)
        
        # 2. Top herramientas y marcas
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(0, 10, '2. Herramientas y Marcas Principales', 0, 1)
        pdf.set_font('Arial', '', 10)
        
        # Tabla de herramientas top
        pdf.cell(0, 10, 'Top 5 Herramientas Más Utilizadas:', 0, 1)
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(100, 10, 'Herramienta', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Cantidad', 1, 1, 'C', 1)
        
        pdf.set_fill_color(255, 255, 255)
        for _, row in herramientas_top.iterrows():
            pdf.cell(100, 10, row['herramienta'], 1)
            pdf.cell(40, 10, str(row['cantidad']), 1, 1, 'C')
        
        pdf.ln(5)
        
        # Tabla de marcas top
        pdf.cell(0, 10, 'Top 5 Marcas Más Comunes:', 0, 1)
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(100, 10, 'Marca', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Cantidad', 1, 1, 'C', 1)
        
        pdf.set_fill_color(255, 255, 255)
        for _, row in marcas_top.iterrows():
            pdf.cell(100, 10, row['marca'], 1)
            pdf.cell(40, 10, str(row['cantidad']), 1, 1, 'C')
        
        pdf.ln(10)
        
        # 3. Últimas soluciones registradas
        pdf.set_font('Arial', 'B', 12)
        pdf.cell(0, 10, '3. Últimas Soluciones Registradas', 0, 1)
        pdf.set_font('Arial', '', 10)
        
        pdf.set_fill_color(200, 220, 255)
        pdf.cell(40, 10, 'Marca', 1, 0, 'C', 1)
        pdf.cell(30, 10, 'Capacidad', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Controlador', 1, 0, 'C', 1)
        pdf.cell(40, 10, 'Herramienta', 1, 0, 'C', 1)
        pdf.cell(30, 10, 'Estado', 1, 1, 'C', 1)
        
        pdf.set_fill_color(255, 255, 255)
        for _, row in ultimas_soluciones.iterrows():
            pdf.cell(40, 10, row['marca'], 1)
            pdf.cell(30, 10, row['capacidad'], 1)
            pdf.cell(40, 10, row['controlador'], 1)
            pdf.cell(40, 10, row['herramienta'], 1)
            
            # Color según estado
            if row['estado'] == "Reparado":
                pdf.set_text_color(0, 128, 0)
            elif row['estado'] == "No reparado":
                pdf.set_text_color(255, 0, 0)
            else:
                pdf.set_text_color(255, 165, 0)
                
            pdf.cell(30, 10, row['estado'], 1, 1, 'C')
            pdf.set_text_color(0, 0, 0)
        
        # Pie de página
        pdf.ln(10)
        pdf.set_font('Arial', 'I', 8)
        pdf.cell(0, 10, f'Reporte generado el {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 0, 0, 'C')
        
        pdf.output(nombre_archivo)
        print(f"\n{Fore.GREEN}¡Reporte PDF generado correctamente!")
        
        # Preguntar si desea abrir el PDF
        abrir = input(f"\n{Fore.CYAN}¿Desea abrir el archivo PDF ahora? (s/n): ").lower()
        if abrir == 's':
            webbrowser.open(nombre_archivo)
            
    except Exception as e:
        print(f"\n{Fore.RED}Error al generar PDF: {str(e)}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def menu_herramientas():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} ADMINISTRAR HERRAMIENTAS ".center(terminal_width, ' '))
    
    opciones = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Listar herramientas",
        f"{Fore.CYAN}2. {Style.BRIGHT}Agregar herramienta",
        f"{Fore.CYAN}3. {Style.BRIGHT}Buscar herramienta",
        f"{Fore.CYAN}4. {Style.BRIGHT}Actualizar herramienta",
        f"{Fore.RED}5. {Style.BRIGHT}Volver"
    ]
    
    for op in opciones:
        print(op)
    print('-' * terminal_width)
    
    opcion = input(f"\n{Fore.GREEN}Seleccione una opción: ")
    
    if opcion == '1':
        listar_herramientas()
    elif opcion == '2':
        agregar_herramienta()
    elif opcion == '3':
        buscar_herramienta()
    elif opcion == '4':
        actualizar_herramienta()

def listar_herramientas():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} LISTADO DE HERRAMIENTAS ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT h.nombre, h.version, h.sistema_operativo, 
           COUNT(s.id) as usos
    FROM herramientas h
    LEFT JOIN soluciones s ON h.nombre = s.herramienta
    GROUP BY h.nombre
    ORDER BY usos DESC
    ''')
    
    herramientas = cursor.fetchall()
    conn.close()
    
    if not herramientas:
        print(f"\n{Fore.YELLOW}No hay herramientas registradas.")
    else:
        tabla = PrettyTable()
        tabla.field_names = ["Nombre", "Versión", "Sistema Operativo", "Veces Usada"]
        tabla.align = "l"
        
        for h in herramientas:
            tabla.add_row([h[0], h[1], h[2], h[3]])
        
        print(f"\n{Fore.CYAN}Herramientas registradas ({len(herramientas)}):")
        print(f"{Fore.WHITE}{tabla}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def agregar_herramienta():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} AGREGAR NUEVA HERRAMIENTA ")
    
    nombre = input(f"\n{Fore.CYAN}Nombre de la herramienta: ")
    version = input(f"{Fore.CYAN}Versión: ")
    sistema = input(f"{Fore.CYAN}Sistema operativo: ")
    descripcion = input(f"{Fore.CYAN}Descripción (opcional): ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
        INSERT INTO herramientas 
        (nombre, version, sistema_operativo, descripcion)
        VALUES (?, ?, ?, ?)
        ''', (nombre, version, sistema, descripcion if descripcion else None))
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Herramienta agregada correctamente!")
    except sqlite3.IntegrityError:
        print(f"\n{Fore.RED}Error: Ya existe una herramienta con ese nombre.")
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def buscar_herramienta():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} BUSCAR HERRAMIENTA ")
    
    termino = input(f"\n{Fore.CYAN}Ingrese nombre o parte del nombre de la herramienta: ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT nombre, version, sistema_operativo, descripcion
    FROM herramientas
    WHERE nombre LIKE ?
    ORDER BY nombre
    ''', (f'%{termino}%',))
    
    herramientas = cursor.fetchall()
    conn.close()
    
    if not herramientas:
        print(f"\n{Fore.YELLOW}No se encontraron herramientas con ese criterio.")
    else:
        tabla = PrettyTable()
        tabla.field_names = ["Nombre", "Versión", "Sistema Operativo", "Descripción"]
        tabla.align = "l"
        tabla.max_width = 30
        
        for h in herramientas:
            desc = h[3] if h[3] else "Sin descripción"
            tabla.add_row([h[0], h[1], h[2], desc])
        
        print(f"\n{Fore.CYAN}Herramientas encontradas ({len(herramientas)}):")
        print(f"{Fore.WHITE}{tabla}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def actualizar_herramienta():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} ACTUALIZAR HERRAMIENTA ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Listar herramientas para selección
    cursor.execute("SELECT nombre FROM herramientas ORDER BY nombre")
    herramientas = [h[0] for h in cursor.fetchall()]
    
    if not herramientas:
        print(f"\n{Fore.YELLOW}No hay herramientas registradas.")
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    print(f"\n{Fore.YELLOW}Herramientas disponibles: {', '.join(herramientas)}")
    nombre = input(f"\n{Fore.CYAN}Ingrese nombre de la herramienta a actualizar: ")
    
    # Obtener datos actuales
    cursor.execute('''
    SELECT version, sistema_operativo, descripcion
    FROM herramientas
    WHERE nombre = ?
    ''', (nombre,))
    
    resultado = cursor.fetchone()
    
    if not resultado:
        print(f"\n{Fore.RED}No se encontró la herramienta especificada.")
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    version_actual, sistema_actual, desc_actual = resultado
    
    print(f"\n{Fore.YELLOW}Datos actuales:")
    print(f"{Fore.CYAN}Versión: {Fore.WHITE}{version_actual}")
    print(f"{Fore.CYAN}Sistema operativo: {Fore.WHITE}{sistema_actual}")
    print(f"{Fore.CYAN}Descripción: {Fore.WHITE}{desc_actual if desc_actual else 'Sin descripción'}")
    
    # Solicitar nuevos datos
    print(f"\n{Fore.YELLOW}Ingrese nuevos datos (deje en blanco para mantener el valor actual):")
    nueva_version = input(f"{Fore.CYAN}Nueva versión [{version_actual}]: ") or version_actual
    nuevo_sistema = input(f"{Fore.CYAN}Nuevo sistema operativo [{sistema_actual}]: ") or sistema_actual
    nueva_desc = input(f"{Fore.CYAN}Nueva descripción [{desc_actual if desc_actual else ''}]: ") or desc_actual
    
    try:
        cursor.execute('''
        UPDATE herramientas
        SET version = ?, sistema_operativo = ?, descripcion = ?
        WHERE nombre = ?
        ''', (nueva_version, nuevo_sistema, nueva_desc, nombre))
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Herramienta actualizada correctamente!")
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def menu_marcas():
    os.system('cls' if os.name == 'nt' else 'clear')
    terminal_width = os.get_terminal_size().columns
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} ADMINISTRAR MARCAS ".center(terminal_width, ' '))
    
    opciones = [
        f"{Fore.CYAN}1. {Style.BRIGHT}Listar marcas",
        f"{Fore.CYAN}2. {Style.BRIGHT}Agregar marca",
        f"{Fore.CYAN}3. {Style.BRIGHT}Buscar marca",
        f"{Fore.CYAN}4. {Style.BRIGHT}Actualizar marca",
        f"{Fore.RED}5. {Style.BRIGHT}Volver"
    ]
    
    for op in opciones:
        print(op)
    print('-' * terminal_width)
    
    opcion = input(f"\n{Fore.GREEN}Seleccione una opción: ")
    
    if opcion == '1':
        listar_marcas()
    elif opcion == '2':
        agregar_marca()
    elif opcion == '3':
        buscar_marca()
    elif opcion == '4':
        actualizar_marca()

def listar_marcas():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} LISTADO DE MARCAS ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT m.nombre, m.pais_origen, m.confiabilidad, 
           COUNT(s.id) as usos
    FROM marcas m
    LEFT JOIN soluciones s ON m.nombre = s.marca
    GROUP BY m.nombre
    ORDER BY usos DESC
    ''')
    
    marcas = cursor.fetchall()
    conn.close()
    
    if not marcas:
        print(f"\n{Fore.YELLOW}No hay marcas registradas.")
    else:
        tabla = PrettyTable()
        tabla.field_names = ["Marca", "País de Origen", "Confiabilidad", "Veces Usada"]
        tabla.align = "l"
        
        for m in marcas:
            # Mostrar estrellas para la confiabilidad
            estrellas = '★' * m[2] + '☆' * (5 - m[2])
            tabla.add_row([m[0], m[1], estrellas, m[3]])
        
        print(f"\n{Fore.CYAN}Marcas registradas ({len(marcas)}):")
        print(f"{Fore.WHITE}{tabla}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def agregar_marca():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} AGREGAR NUEVA MARCA ")
    
    nombre = input(f"\n{Fore.CYAN}Nombre de la marca: ")
    pais = input(f"{Fore.CYAN}País de origen: ")
    sitio = input(f"{Fore.CYAN}Sitio web (opcional): ")
    confiabilidad = input(f"{Fore.CYAN}Confiabilidad (1-5): ")
    
    try:
        confiabilidad = int(confiabilidad)
        if not 1 <= confiabilidad <= 5:
            raise ValueError
    except ValueError:
        print(f"\n{Fore.RED}Error: La confiabilidad debe ser un número entre 1 y 5.")
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
        INSERT INTO marcas 
        (nombre, pais_origen, sitio_web, confiabilidad)
        VALUES (?, ?, ?, ?)
        ''', (nombre, pais, sitio if sitio else None, confiabilidad))
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Marca agregada correctamente!")
    except sqlite3.IntegrityError:
        print(f"\n{Fore.RED}Error: Ya existe una marca con ese nombre.")
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def buscar_marca():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} BUSCAR MARCA ")
    
    termino = input(f"\n{Fore.CYAN}Ingrese nombre o parte del nombre de la marca: ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT nombre, pais_origen, sitio_web, confiabilidad
    FROM marcas
    WHERE nombre LIKE ?
    ORDER BY nombre
    ''', (f'%{termino}%',))
    
    marcas = cursor.fetchall()
    conn.close()
    
    if not marcas:
        print(f"\n{Fore.YELLOW}No se encontraron marcas con ese criterio.")
    else:
        tabla = PrettyTable()
        tabla.field_names = ["Marca", "País", "Sitio Web", "Confiabilidad"]
        tabla.align = "l"
        tabla.max_width = 30
        
        for m in marcas:
            sitio = m[2] if m[2] else "No disponible"
            estrellas = '★' * m[3] + '☆' * (5 - m[3])
            tabla.add_row([m[0], m[1], sitio, estrellas])
        
        print(f"\n{Fore.CYAN}Marcas encontradas ({len(marcas)}):")
        print(f"{Fore.WHITE}{tabla}")
    
    input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def actualizar_marca():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(f"{Back.BLUE}{Fore.WHITE}{Style.BRIGHT} ACTUALIZAR MARCA ")
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Listar marcas para selección
    cursor.execute("SELECT nombre FROM marcas ORDER BY nombre")
    marcas = [m[0] for m in cursor.fetchall()]
    
    if not marcas:
        print(f"\n{Fore.YELLOW}No hay marcas registradas.")
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    print(f"\n{Fore.YELLOW}Marcas disponibles: {', '.join(marcas)}")
    nombre = input(f"\n{Fore.CYAN}Ingrese nombre de la marca a actualizar: ")
    
    # Obtener datos actuales
    cursor.execute('''
    SELECT pais_origen, sitio_web, confiabilidad
    FROM marcas
    WHERE nombre = ?
    ''', (nombre,))
    
    resultado = cursor.fetchone()
    
    if not resultado:
        print(f"\n{Fore.RED}No se encontró la marca especificada.")
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
        return
    
    pais_actual, sitio_actual, conf_actual = resultado
    
    print(f"\n{Fore.YELLOW}Datos actuales:")
    print(f"{Fore.CYAN}País de origen: {Fore.WHITE}{pais_actual}")
    print(f"{Fore.CYAN}Sitio web: {Fore.WHITE}{sitio_actual if sitio_actual else 'No disponible'}")
    print(f"{Fore.CYAN}Confiabilidad: {Fore.WHITE}{'★' * conf_actual + '☆' * (5 - conf_actual)}")
    
    # Solicitar nuevos datos
    print(f"\n{Fore.YELLOW}Ingrese nuevos datos (deje en blanco para mantener el valor actual):")
    nuevo_pais = input(f"{Fore.CYAN}Nuevo país de origen [{pais_actual}]: ") or pais_actual
    nuevo_sitio = input(f"{Fore.CYAN}Nuevo sitio web [{sitio_actual if sitio_actual else ''}]: ") or sitio_actual
    nueva_conf = input(f"{Fore.CYAN}Nueva confiabilidad (1-5) [{conf_actual}]: ") or str(conf_actual)
    
    try:
        nueva_conf = int(nueva_conf)
        if not 1 <= nueva_conf <= 5:
            raise ValueError
        
        cursor.execute('''
        UPDATE marcas
        SET pais_origen = ?, sitio_web = ?, confiabilidad = ?
        WHERE nombre = ?
        ''', (nuevo_pais, nuevo_sitio if nuevo_sitio else None, nueva_conf, nombre))
        
        conn.commit()
        print(f"\n{Fore.GREEN}¡Marca actualizada correctamente!")
    except ValueError:
        print(f"\n{Fore.RED}Error: La confiabilidad debe ser un número entre 1 y 5.")
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
    finally:
        conn.close()
        input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

def main():
    crear_tablas()
    
    while True:
        try:
            opcion = mostrar_menu()
            
            if opcion == '1':
                agregar_solucion()
            elif opcion == '2':
                menu_buscar()
            elif opcion == '3':
                gestion_datos()
            elif opcion == '4':
                reportes_estadisticas()
            elif opcion == '5':
                menu_herramientas()
            elif opcion == '6':
                menu_marcas()
            elif opcion == '7':
                print(f"\n{Fore.GREEN}¡Hasta pronto!")
                sys.exit()
            else:
                print(f"\n{Fore.RED}Opción inválida. Intente nuevamente.")
                input(f"\n{Fore.YELLOW}Presione Enter para continuar...")
                
        except KeyboardInterrupt:
            print(f"\n{Fore.RED}Programa interrumpido por el usuario.")
            sys.exit()
        except Exception as e:
            print(f"\n{Fore.RED}Error inesperado: {str(e)}")
            input(f"\n{Fore.YELLOW}Presione Enter para continuar...")

if __name__ == "__main__":
    main()
