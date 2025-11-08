"""
Ventana principal de la aplicación
"""
import os
import json
import subprocess
import logging
import time
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QListWidget,
    QListWidgetItem, QLabel, QFrame, QMessageBox, QHeaderView, 
    QAbstractItemView, QLineEdit, QFileDialog
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont

from config_manager import ConfigManager
from theme_manager import ThemeManager
from scanner import ScannerThread, AppScannerThread
from hot_reload import HotReloadManager
from stats_dialog import StatsDialog
from constants import CACHE_FILE, CACHE_EXPIRACION, FORMATO_FECHA

logger = logging.getLogger(__name__)


class RepositorioApp(QMainWindow):
    # Señal para hot reload
    reload_signal = Signal(str)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Automatizador de Entornos")
        self.setGeometry(100, 100, 1400, 750)
        
        # Inicializar gestores
        self.config_manager = ConfigManager()
        self.hot_reload_manager = HotReloadManager(self)
        
        # Aplicar estilos
        settings = self.config_manager.get_settings()
        self.setStyleSheet(ThemeManager.get_stylesheet(settings.get("theme", "oscuro")))
        
        self.todos_repos = []
        self.todas_apps = []
        
        # Configurar hot reload
        self.hot_reload_manager.setup(settings)
        
        # Conectar señal de recarga
        self.reload_signal.connect(self.on_hot_reload)
        
        self.crear_interfaz()
        
        # Intentar cargar desde caché
        if not self.cargar_desde_cache():
            # Escanear según el entorno actual
            entorno_inicial = self.combo_entorno.currentText()
            if self.config_manager.is_app_environment(entorno_inicial):
                self.escanear_apps()
            else:
                self.escanear_repos()
    
    def on_hot_reload(self, file_type):
        """Maneja la recarga en caliente de archivos"""
        try:
            if file_type == "config":
                logger.info("♻️ Recargando configuración...")
                
                # Guardar entorno actual
                entorno_actual = self.combo_entorno.currentText()
                
                # Recargar config
                self.config_manager.config = self.config_manager.cargar_config()
                settings = self.config_manager.get_settings()
                
                # Aplicar nuevo tema si cambió
                self.setStyleSheet(ThemeManager.get_stylesheet(settings.get("theme", "oscuro")))
                
                # Actualizar botón de tema
                if hasattr(self, 'btn_tema'):
                    self.actualizar_boton_tema()
                
                # Actualizar combo de entornos
                self.combo_entorno.blockSignals(True)
                self.combo_entorno.clear()
                entornos = self.config_manager.get_environments()
                self.combo_entorno.addItems(entornos)
                
                # Restaurar entorno si existe
                if entorno_actual in entornos:
                    self.combo_entorno.setCurrentText(entorno_actual)
                
                self.combo_entorno.blockSignals(False)
                
                # Actualizar display
                self.actualizar_display()
                
                # Notificación visual
                self.mostrar_notificacion("🔄 Configuración recargada", "#28a745")
                
            elif file_type == "stats":
                logger.info("♻️ Recargando estadísticas...")
                self.config_manager.stats = self.config_manager.cargar_stats()
                self.mostrar_notificacion("📊 Estadísticas actualizadas", "#17a2b8")
        
        except Exception as e:
            logger.error(f"Error en hot reload: {e}", exc_info=True)
            self.mostrar_notificacion(f"❌ Error: {str(e)}", "#dc3545")
    
    def mostrar_notificacion(self, mensaje, color="#007bff"):
        """Muestra una notificación temporal en la barra de estado"""
        estado_anterior = self.label_estado.text()
        estilo_anterior = self.label_estado.styleSheet()
        
        self.label_estado.setText(mensaje)
        self.label_estado.setStyleSheet(f"color: {color}; font-weight: bold;")
        
        # Restaurar después de 3 segundos
        QTimer.singleShot(3000, lambda: self.label_estado.setText(estado_anterior))
        QTimer.singleShot(3000, lambda: self.label_estado.setStyleSheet(estilo_anterior))
    
    def actualizar_boton_tema(self):
        """Actualiza el texto del botón según el tema actual"""
        settings = self.config_manager.get_settings()
        tema_actual = settings.get("theme", "oscuro")
        if tema_actual == "oscuro":
            self.btn_tema.setText("☀️ Tema Claro")
            self.btn_tema.setToolTip("Cambiar a tema claro")
        else:
            self.btn_tema.setText("🌙 Tema Oscuro")
            self.btn_tema.setToolTip("Cambiar a tema oscuro")
    
    def alternar_tema(self):
        """Alterna entre tema claro y oscuro"""
        settings = self.config_manager.get_settings()
        tema_actual = settings.get("theme", "oscuro")
        nuevo_tema = "claro" if tema_actual == "oscuro" else "oscuro"
        
        # Actualizar configuración
        self.config_manager.update_setting("theme", nuevo_tema)
        
        # Aplicar nuevo tema
        self.setStyleSheet(ThemeManager.get_stylesheet(nuevo_tema))
        
        # Actualizar botón
        self.actualizar_boton_tema()
        
        # Notificación
        emoji = "🌙" if nuevo_tema == "oscuro" else "☀️"
        self.mostrar_notificacion(f"{emoji} Tema {nuevo_tema} activado", "#28a745")
        
        logger.info(f"Tema cambiado a: {nuevo_tema}")
    
    def closeEvent(self, event):
        """Detener el observador al cerrar la app"""
        self.hot_reload_manager.stop()
        event.accept()
    
    def cargar_desde_cache(self):
        """Intenta cargar repositorios desde caché"""
        if not os.path.exists(CACHE_FILE):
            return False
        
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
            
            cache_age = time.time() - cache_data.get('timestamp', 0)
            
            if cache_age < CACHE_EXPIRACION:
                self.todos_repos = [tuple(item) for item in cache_data.get('repos', [])]
                self.actualizar_display()
                
                total = len(self.todos_repos)
                entorno = self.combo_entorno.currentText()
                asignados = len(self.config_manager.get_env_repos(entorno))
                
                self.label_estado.setText(
                    f"✓ Cargado desde caché: {total} repos | Asignados a '{entorno}': {asignados}"
                )
                self.label_estado.setStyleSheet("color: #28a745; font-weight: bold;")
                
                logger.info(f"Repositorios cargados desde caché ({total} repos)")
                return True
            else:
                logger.info("Caché expirado, se requiere reescaneo")
                return False
        
        except Exception as e:
            logger.warning(f"Error cargando caché: {e}")
            return False
    
    def guardar_cache(self):
        """Guarda los repositorios en caché"""
        try:
            cache_data = {
                'timestamp': time.time(),
                'repos': self.todos_repos
            }
            with open(CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=2)
            logger.info(f"Caché guardado: {len(self.todos_repos)} repositorios")
        except Exception as e:
            logger.warning(f"Error guardando caché: {e}")
    
    def crear_interfaz(self):
        """Crea la interfaz principal"""
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        
        layout_principal = QVBoxLayout(widget_central)
        layout_principal.setContentsMargins(20, 20, 20, 20)
        layout_principal.setSpacing(15)
        
        # Header
        self._crear_header(layout_principal)
        
        # Estado
        self._crear_estado(layout_principal)
        
        # Contenido principal
        self._crear_contenido_principal(layout_principal)
        
        # Botones
        self._crear_botones(layout_principal)
    
    def _crear_header(self, layout_principal):
        """Crea el header con título y controles"""
        layout_header = QHBoxLayout()
        
        label_titulo = QLabel("🚀 Automatizador de Entornos")
        font_titulo = QFont()
        font_titulo.setPointSize(16)
        font_titulo.setBold(True)
        label_titulo.setFont(font_titulo)
        
        # Badge de hot reload
        settings = self.config_manager.get_settings()
        if HotReloadManager.is_available() and settings.get("hot_reload", True):
            label_hot_reload = QLabel("🔥 Hot Reload")
            label_hot_reload.setStyleSheet("""
                background-color: #28a745;
                color: white;
                padding: 5px 10px;
                border-radius: 3px;
                font-size: 9px;
                font-weight: bold;
            """)
        
        label_entorno = QLabel("Entorno:")
        font_label = QFont()
        font_label.setPointSize(11)
        label_entorno.setFont(font_label)
        
        self.combo_entorno = QComboBox()
        entornos = self.config_manager.get_environments()
        self.combo_entorno.addItems(entornos)
        self.combo_entorno.currentTextChanged.connect(self.cambiar_entorno)
        self.combo_entorno.setMinimumWidth(150)
        
        layout_header.addWidget(label_titulo)
        if HotReloadManager.is_available() and settings.get("hot_reload", True):
            layout_header.addWidget(label_hot_reload)
        layout_header.addStretch()
        layout_header.addWidget(label_entorno)
        layout_header.addWidget(self.combo_entorno)
        
        layout_principal.addLayout(layout_header)
    
    def _crear_estado(self, layout_principal):
        """Crea la barra de estado"""
        self.label_estado = QLabel("⏳ Cargando...")
        font_estado = QFont()
        font_estado.setPointSize(10)
        font_estado.setBold(True)
        self.label_estado.setFont(font_estado)
        self.label_estado.setStyleSheet("color: #ff9800;")
        layout_principal.addWidget(self.label_estado)
    
    def _crear_contenido_principal(self, layout_principal):
        """Crea el contenido principal con tabla y lista"""
        layout_contenido = QHBoxLayout()
        layout_contenido.setSpacing(20)
        
        # Columna izquierda - Repos disponibles
        frame_disponibles = self._crear_frame_disponibles()
        layout_contenido.addWidget(frame_disponibles, 1)
        
        # Columna derecha - Repos del entorno
        frame_entorno = self._crear_frame_entorno()
        layout_contenido.addWidget(frame_entorno, 1)
        
        layout_principal.addLayout(layout_contenido, 1)
    
    def _crear_frame_disponibles(self):
        """Crea el frame de repositorios disponibles"""
        frame_disponibles = QFrame()
        layout_disponibles = QVBoxLayout(frame_disponibles)
        layout_disponibles.setContentsMargins(15, 15, 15, 15)
        
        font_label = QFont()
        font_label.setPointSize(11)
        
        self.label_disponibles = QLabel("📦 Repositorios Encontrados")
        self.label_disponibles.setFont(font_label)
        layout_disponibles.addWidget(self.label_disponibles)
        
        # Barra de búsqueda
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Buscar repositorios...")
        self.search_bar.textChanged.connect(self.filtrar_repos)
        layout_disponibles.addWidget(self.search_bar)
        
        # Tabla de repositorios/aplicaciones
        self.tabla_disponibles = QTableWidget()
        self.tabla_disponibles.setColumnCount(2)
        self.tabla_disponibles.setHorizontalHeaderLabels(["Repositorio", "Última Modificación"])
        self.tabla_disponibles.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_disponibles.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tabla_disponibles.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla_disponibles.setSelectionMode(QAbstractItemView.SingleSelection)
        layout_disponibles.addWidget(self.tabla_disponibles, 1)
        
        return frame_disponibles
    
    def _crear_frame_entorno(self):
        """Crea el frame de repositorios del entorno"""
        frame_entorno = QFrame()
        layout_entorno = QVBoxLayout(frame_entorno)
        layout_entorno.setContentsMargins(15, 15, 15, 15)
        
        font_label = QFont()
        font_label.setPointSize(11)
        
        self.label_entorno_items = QLabel("✓ Repos del Entorno")
        self.label_entorno_items.setFont(font_label)
        layout_entorno.addWidget(self.label_entorno_items)
        
        self.lista_entorno = QListWidget()
        layout_entorno.addWidget(self.lista_entorno, 1)
        
        return frame_entorno
    
    def _crear_botones(self, layout_principal):
        """Crea los botones de la aplicación"""
        # Botones principales
        layout_botones = QHBoxLayout()
        layout_botones.setSpacing(10)
        
        # Crear botones principales con referencias para actualizar texto
        self.btn_agregar = QPushButton("➕ Agregar al Entorno")
        self.btn_agregar.clicked.connect(self.agregar_repo)
        layout_botones.addWidget(self.btn_agregar)
        
        self.btn_abrir = QPushButton("📁 Abrir en VSCode")
        self.btn_abrir.clicked.connect(self.abrir_repo)
        layout_botones.addWidget(self.btn_abrir)
        
        self.btn_abrir_todos = QPushButton("📂 Abrir TODOS")
        self.btn_abrir_todos.clicked.connect(self.abrir_todos)
        layout_botones.addWidget(self.btn_abrir_todos)
        
        self.btn_eliminar = QPushButton("🗑️ Eliminar del Entorno")
        self.btn_eliminar.clicked.connect(self.eliminar_repo)
        layout_botones.addWidget(self.btn_eliminar)
        
        self.btn_reescanear = QPushButton("🔄 Reescanear")
        self.btn_reescanear.clicked.connect(self.escanear_repos)
        layout_botones.addWidget(self.btn_reescanear)
        
        layout_principal.addLayout(layout_botones)
        
        # Botones secundarios
        layout_botones_extra = QHBoxLayout()
        layout_botones_extra.setSpacing(10)
        
        botones_secundarios = [
            ("📊 Estadísticas", self.mostrar_estadisticas),
            ("💾 Exportar Config", self.exportar_config),
            ("📥 Importar Config", self.importar_config)
        ]
        
        for texto, callback in botones_secundarios:
            btn = QPushButton(texto)
            btn.clicked.connect(callback)
            layout_botones_extra.addWidget(btn)
        
        # Botón de tema
        self.btn_tema = QPushButton()
        self.actualizar_boton_tema()
        self.btn_tema.clicked.connect(self.alternar_tema)
        layout_botones_extra.addWidget(self.btn_tema)
        
        layout_botones_extra.addStretch()
        layout_principal.addLayout(layout_botones_extra)
    
    def escanear_repos(self):
        """Inicia el escaneo según el tipo de entorno actual"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self.escanear_apps()
        else:
            self._escanear_repos()
    
    def _escanear_repos(self):
        """Inicia el escaneo de repositorios en un thread separado"""
        self.label_estado.setText("⏳ Escaneando repositorios...")
        self.label_estado.setStyleSheet("color: #ff9800; font-weight: bold;")
        self.tabla_disponibles.setRowCount(0)
        self.search_bar.clear()
        
        settings = self.config_manager.get_settings()
        max_depth = settings.get("max_depth", 5)
        self.scanner_thread = ScannerThread(max_depth)
        self.scanner_thread.finished.connect(self.on_scan_finished)
        self.scanner_thread.progress.connect(self.on_scan_progress)
        self.scanner_thread.start()
    
    def on_scan_progress(self, mensaje):
        """Actualiza el progreso del escaneo"""
        self.label_estado.setText(f"⏳ {mensaje}")
    
    def on_scan_finished(self, repos):
        """Callback cuando termina el escaneo"""
        self.todos_repos = repos
        self.guardar_cache()
        self.actualizar_display()
        
        # Actualizar estadísticas
        self.config_manager.stats["last_scan_date"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.config_manager.actualizar_stat("total_scans")
        
        total = len(repos)
        entorno = self.combo_entorno.currentText()
        asignados = len(self.config_manager.get_env_repos(entorno))
        
        self.label_estado.setText(
            f"✓ Encontrados: {total} repos | Asignados a '{entorno}': {asignados}"
        )
        self.label_estado.setStyleSheet("color: #28a745; font-weight: bold;")
        
        logger.info(f"Escaneo finalizado: {total} repos, {asignados} asignados a {entorno}")
    
    def cambiar_entorno(self, entorno):
        """Maneja el cambio de entorno y actualiza la interfaz"""
        # Actualizar textos de botones
        self._actualizar_textos_botones(entorno)
        
        if self.config_manager.is_app_environment(entorno):
            # Cambiar a modo aplicaciones
            self.label_disponibles.setText("💻 Aplicaciones Encontradas")
            self.search_bar.setPlaceholderText("🔍 Buscar aplicaciones...")
            self.label_entorno_items.setText("✓ Apps del Entorno")
            self.tabla_disponibles.setHorizontalHeaderLabels(["Aplicación", "Última Modificación"])
            
            # Escanear apps si no tenemos datos
            if not self.todas_apps:
                self.escanear_apps()
            else:
                self.actualizar_display()
        else:
            # Cambiar a modo repositorios
            self.label_disponibles.setText("📦 Repositorios Encontrados")
            self.search_bar.setPlaceholderText("🔍 Buscar repositorios...")
            self.label_entorno_items.setText("✓ Repos del Entorno")
            self.tabla_disponibles.setHorizontalHeaderLabels(["Repositorio", "Última Modificación"])
            
            # Escanear repos si no tenemos datos
            if not self.todos_repos:
                self.escanear_repos()
            else:
                self.actualizar_display()
    
    def escanear_apps(self):
        """Inicia el escaneo de aplicaciones en un thread separado"""
        self.label_estado.setText("⏳ Escaneando aplicaciones...")
        self.label_estado.setStyleSheet("color: #ff9800; font-weight: bold;")
        self.tabla_disponibles.setRowCount(0)
        self.search_bar.clear()
        
        self.app_scanner_thread = AppScannerThread()
        self.app_scanner_thread.finished.connect(self.on_app_scan_finished)
        self.app_scanner_thread.progress.connect(self.on_scan_progress)
        self.app_scanner_thread.start()
    
    def on_app_scan_finished(self, apps):
        """Callback cuando termina el escaneo de aplicaciones"""
        self.todas_apps = apps
        self.actualizar_display()
        
        total = len(apps)
        entorno = self.combo_entorno.currentText()
        asignadas = len(self.config_manager.get_env_apps(entorno))
        
        self.label_estado.setText(
            f"✓ Encontradas: {total} aplicaciones | Asignadas a '{entorno}': {asignadas}"
        )
        self.label_estado.setStyleSheet("color: #28a745; font-weight: bold;")
        
        logger.info(f"Escaneo de apps finalizado: {total} apps, {asignadas} asignadas a {entorno}")
    
    def _actualizar_textos_botones(self, entorno):
        """Actualiza los textos de los botones según el tipo de entorno"""
        if self.config_manager.is_app_environment(entorno):
            # Modo aplicaciones
            self.btn_agregar.setText("➕ Agregar App al Entorno")
            self.btn_abrir.setText("🚀 Ejecutar Aplicación")
            self.btn_abrir_todos.setText("🚀 Ejecutar TODAS")
            self.btn_eliminar.setText("🗑️ Eliminar App del Entorno")
            self.btn_reescanear.setText("🔄 Reescanear Apps")
        else:
            # Modo repositorios
            self.btn_agregar.setText("➕ Agregar al Entorno") 
            self.btn_abrir.setText("📁 Abrir en VSCode")
            self.btn_abrir_todos.setText("📂 Abrir TODOS")
            self.btn_eliminar.setText("🗑️ Eliminar del Entorno")
            self.btn_reescanear.setText("🔄 Reescanear")
    
    def timestamp_a_fecha(self, timestamp):
        """Convierte timestamp a fecha formateada"""
        try:
            if timestamp > 0:
                fecha = datetime.fromtimestamp(timestamp)
                settings = self.config_manager.get_settings()
                formato = settings.get("date_format", FORMATO_FECHA)
                return fecha.strftime(formato)
            return "Sin fecha"
        except Exception as e:
            logger.warning(f"Error formateando fecha: {e}")
            return "Error"
    
    def filtrar_repos(self, texto):
        """Filtra los repositorios mostrados según el texto de búsqueda"""
        texto_lower = texto.lower()
        
        for row in range(self.tabla_disponibles.rowCount()):
            item = self.tabla_disponibles.item(row, 0)
            if item:
                mostrar = texto_lower in item.text().lower()
                self.tabla_disponibles.setRowHidden(row, not mostrar)
    
    def actualizar_display(self):
        """Actualiza el display de repos o apps según el entorno"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self._actualizar_display_apps(entorno)
        else:
            self._actualizar_display_repos(entorno)
    
    def _actualizar_display_repos(self, entorno):
        """Actualiza el display de repositorios"""
        repos_del_entorno = self.config_manager.get_env_repos(entorno)
        
        # Actualizar tabla
        self.tabla_disponibles.setRowCount(0)
        
        for repo, timestamp in self.todos_repos:
            nombre = os.path.basename(repo)
            fecha = self.timestamp_a_fecha(timestamp)
            
            nombre_display = f"✓ {nombre}" if repo in repos_del_entorno else f"  {nombre}"
            
            row = self.tabla_disponibles.rowCount()
            self.tabla_disponibles.insertRow(row)
            
            item_nombre = QTableWidgetItem(nombre_display)
            item_fecha = QTableWidgetItem(fecha)
            
            self.tabla_disponibles.setItem(row, 0, item_nombre)
            self.tabla_disponibles.setItem(row, 1, item_fecha)
        
        # Actualizar lista del entorno
        self.lista_entorno.clear()
        
        for repo in repos_del_entorno:
            nombre = os.path.basename(repo)
            item = QListWidgetItem(nombre)
            self.lista_entorno.addItem(item)
        
        # Actualizar contador en estado
        if self.todos_repos:
            total = len(self.todos_repos)
            asignados = len(repos_del_entorno)
            self.label_estado.setText(
                f"✓ Total: {total} repos | Asignados a '{entorno}': {asignados}"
            )
    
    def _actualizar_display_apps(self, entorno):
        """Actualiza el display de aplicaciones"""
        apps_del_entorno = self.config_manager.get_env_apps(entorno)
        
        # Actualizar tabla
        self.tabla_disponibles.setRowCount(0)
        
        for app, timestamp in self.todas_apps:
            nombre = os.path.basename(app)
            # Limpiar nombre para aplicaciones
            if nombre.endswith('.exe'):
                nombre = nombre[:-4]
            elif nombre.endswith('.app'):
                nombre = nombre[:-4]
            elif nombre.endswith('.desktop'):
                nombre = nombre[:-8]
            
            fecha = self.timestamp_a_fecha(timestamp)
            
            nombre_display = f"✓ {nombre}" if app in apps_del_entorno else f"  {nombre}"
            
            row = self.tabla_disponibles.rowCount()
            self.tabla_disponibles.insertRow(row)
            
            item_nombre = QTableWidgetItem(nombre_display)
            item_fecha = QTableWidgetItem(fecha)
            
            self.tabla_disponibles.setItem(row, 0, item_nombre)
            self.tabla_disponibles.setItem(row, 1, item_fecha)
        
        # Actualizar lista del entorno
        self.lista_entorno.clear()
        
        for app in apps_del_entorno:
            nombre = os.path.basename(app)
            if nombre.endswith('.exe'):
                nombre = nombre[:-4]
            elif nombre.endswith('.app'):
                nombre = nombre[:-4]
            elif nombre.endswith('.desktop'):
                nombre = nombre[:-8]
            
            item = QListWidgetItem(nombre)
            self.lista_entorno.addItem(item)
        
        # Actualizar contador en estado
        if self.todas_apps:
            total = len(self.todas_apps)
            asignadas = len(apps_del_entorno)
            self.label_estado.setText(
                f"✓ Total: {total} aplicaciones | Asignadas a '{entorno}': {asignadas}"
            )
    
    def _obtener_seleccion_tabla(self, tabla, mensaje="Selecciona un elemento"):
        """Helper para obtener la selección de una tabla/lista"""
        fila = tabla.currentRow()
        if fila < 0:
            QMessageBox.warning(self, "Advertencia", mensaje)
            return None
        return fila
    
    def _validar_ruta_repo(self, ruta):
        """Valida que la ruta del repositorio existe"""
        if not os.path.exists(ruta):
            logger.error(f"Ruta no válida: {ruta}")
            QMessageBox.critical(
                self, 
                "Error", 
                f"La ruta no existe:\n{ruta}\n\nConsidere reescanear los repositorios."
            )
            return False
        return True
    
    def agregar_repo(self):
        """Agrega el item seleccionado al entorno (repo o app)"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self._agregar_app()
        else:
            self._agregar_repo()
    
    def _agregar_repo(self):
        """Agrega el repo seleccionado al entorno"""
        fila = self._obtener_seleccion_tabla(
            self.tabla_disponibles, 
            "Selecciona un repositorio de la lista"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        repo_path, _ = self.todos_repos[fila]
        
        if not self._validar_ruta_repo(repo_path):
            return
        
        if self.config_manager.add_repo_to_env(entorno, repo_path):
            self.actualizar_display()
            self.config_manager.actualizar_stat("repos_added")
            
            nombre = os.path.basename(repo_path)
            logger.info(f"Repositorio '{nombre}' agregado a {entorno}")
            QMessageBox.information(self, "✓ Éxito", f"'{nombre}' agregado a {entorno}")
        else:
            QMessageBox.warning(self, "Advertencia", "Este repositorio ya está en este entorno")
    
    def _agregar_app(self):
        """Agrega la app seleccionada al entorno"""
        fila = self._obtener_seleccion_tabla(
            self.tabla_disponibles, 
            "Selecciona una aplicación de la lista"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        app_path, _ = self.todas_apps[fila]
        
        if not self._validar_ruta_repo(app_path):  # Reutiliza validación
            return
        
        if self.config_manager.add_app_to_env(entorno, app_path):
            self.actualizar_display()
            self.config_manager.actualizar_stat("repos_added")  # Misma estadística
            
            nombre = os.path.basename(app_path)
            logger.info(f"Aplicación '{nombre}' agregada a {entorno}")
            QMessageBox.information(self, "✓ Éxito", f"'{nombre}' agregada a {entorno}")
        else:
            QMessageBox.warning(self, "Advertencia", "Esta aplicación ya está en este entorno")
    
    def abrir_repo(self):
        """Abre el item seleccionado (repo o app)"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self._abrir_app()
        else:
            self._abrir_repo()
    
    def _abrir_repo(self):
        """Abre el repo seleccionado en el editor configurado"""
        fila = self._obtener_seleccion_tabla(
            self.lista_entorno,
            "Selecciona un repositorio del entorno"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        repos_entorno = self.config_manager.get_env_repos(entorno)
        repo_path = repos_entorno[fila]
        
        if not self._validar_ruta_repo(repo_path):
            return
        
        settings = self.config_manager.get_settings()
        editor = settings.get("editor", "code")
        
        try:
            subprocess.Popen([editor, repo_path])
            
            self.config_manager.actualizar_stat("total_repos_opened")
            if "repos_opened_by_env" not in self.config_manager.stats:
                self.config_manager.stats["repos_opened_by_env"] = {}
            
            env_stats = self.config_manager.stats["repos_opened_by_env"]
            env_stats[entorno] = env_stats.get(entorno, 0) + 1
            self.config_manager.guardar_stats()
            
            nombre = os.path.basename(repo_path)
            logger.info(f"Abriendo '{nombre}' en {editor}")
            QMessageBox.information(self, "✓ Éxito", f"Abriendo '{nombre}' en {editor}")
        
        except FileNotFoundError:
            logger.error(f"Editor '{editor}' no encontrado")
            QMessageBox.critical(
                self, 
                "❌ Error", 
                f"El editor '{editor}' no está instalado o no está en el PATH"
            )
        
        except Exception as e:
            logger.error(f"Error abriendo repositorio: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", f"No se pudo abrir:\n{str(e)}")
    
    def _abrir_app(self):
        """Abre la aplicación seleccionada"""
        fila = self._obtener_seleccion_tabla(
            self.lista_entorno,
            "Selecciona una aplicación del entorno"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        apps_entorno = self.config_manager.get_env_apps(entorno)
        app_path = apps_entorno[fila]
        
        if not self._validar_ruta_repo(app_path):
            return
        
        try:
            # Ejecutar la aplicación correctamente según el tipo
            if app_path.endswith('.desktop'):
                # Para archivos .desktop, usar gtk-launch o gio launch
                try:
                    # Intentar con gtk-launch (más compatible con GNOME)
                    desktop_name = os.path.basename(app_path)
                    subprocess.Popen(['gtk-launch', desktop_name], 
                                   env=dict(os.environ, DISPLAY=':0'))
                except FileNotFoundError:
                    try:
                        # Alternativa: gio launch
                        subprocess.Popen(['gio', 'launch', app_path],
                                       env=dict(os.environ, DISPLAY=':0'))
                    except FileNotFoundError:
                        # Último recurso: xdg-open
                        subprocess.Popen(['xdg-open', app_path],
                                       env=dict(os.environ, DISPLAY=':0'))
            else:
                # Para ejecutables directos
                subprocess.Popen([app_path], env=dict(os.environ, DISPLAY=':0'))
            
            self.config_manager.actualizar_stat("total_repos_opened")
            if "repos_opened_by_env" not in self.config_manager.stats:
                self.config_manager.stats["repos_opened_by_env"] = {}
            
            env_stats = self.config_manager.stats["repos_opened_by_env"]
            env_stats[entorno] = env_stats.get(entorno, 0) + 1
            self.config_manager.guardar_stats()
            
            nombre = os.path.basename(app_path)
            logger.info(f"Ejecutando aplicación '{nombre}'")
            QMessageBox.information(self, "✓ Éxito", f"Ejecutando '{nombre}'")
        
        except FileNotFoundError:
            logger.error(f"Aplicación '{app_path}' no encontrada")
            QMessageBox.critical(
                self, 
                "❌ Error", 
                f"La aplicación no se encuentra o no se puede ejecutar"
            )
        
        except Exception as e:
            logger.error(f"Error ejecutando aplicación: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", f"No se pudo ejecutar:\n{str(e)}")
    
    def abrir_todos(self):
        """Abre todos los items del entorno (repos o apps)"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self._abrir_todas_apps()
        else:
            self._abrir_todos_repos()
    
    def _abrir_todos_repos(self):
        """Abre todos los repos del entorno en el editor"""
        entorno = self.combo_entorno.currentText()
        repos = self.config_manager.get_env_repos(entorno)
        
        if not repos:
            QMessageBox.warning(self, "Advertencia", "No hay repositorios asignados a este entorno")
            return
        
        repos_validos = [r for r in repos if os.path.exists(r)]
        repos_invalidos = len(repos) - len(repos_validos)
        
        if not repos_validos:
            QMessageBox.critical(
                self, 
                "Error", 
                "No hay rutas válidas.\nConsidere reescanear los repositorios."
            )
            return
        
        settings = self.config_manager.get_settings()
        editor = settings.get("editor", "code")
        
        try:
            for repo in repos_validos:
                subprocess.Popen([editor, repo])
            
            # Actualizar estadísticas
            self.config_manager.stats["total_repos_opened"] = \
                self.config_manager.stats.get("total_repos_opened", 0) + len(repos_validos)
            
            if "repos_opened_by_env" not in self.config_manager.stats:
                self.config_manager.stats["repos_opened_by_env"] = {}
            
            env_stats = self.config_manager.stats["repos_opened_by_env"]
            env_stats[entorno] = env_stats.get(entorno, 0) + len(repos_validos)
            self.config_manager.guardar_stats()
            
            mensaje = f"Abriendo {len(repos_validos)} repositorio(s) en {editor}"
            if repos_invalidos > 0:
                mensaje += f"\n\n⚠️ {repos_invalidos} ruta(s) inválida(s) omitida(s)"
            
            logger.info(f"Abriendo {len(repos_validos)} repos en {editor}")
            QMessageBox.information(self, "✓ Éxito", mensaje)
        
        except FileNotFoundError:
            logger.error(f"Editor '{editor}' no encontrado")
            QMessageBox.critical(
                self,
                "❌ Error",
                f"El editor '{editor}' no está instalado o no está en el PATH"
            )
        
        except Exception as e:
            logger.error(f"Error abriendo repositorios: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", f"Error al abrir:\n{str(e)}")
    
    def _abrir_todas_apps(self):
        """Ejecuta todas las aplicaciones del entorno"""
        entorno = self.combo_entorno.currentText()
        apps = self.config_manager.get_env_apps(entorno)
        
        if not apps:
            QMessageBox.warning(self, "Advertencia", "No hay aplicaciones asignadas a este entorno")
            return
        
        apps_validas = [a for a in apps if os.path.exists(a)]
        apps_invalidas = len(apps) - len(apps_validas)
        
        if not apps_validas:
            QMessageBox.critical(
                self, 
                "Error", 
                "No hay aplicaciones válidas.\nConsidere reescanear las aplicaciones."
            )
            return
        
        # Confirmar ejecución masiva
        respuesta = QMessageBox.question(
            self,
            "Confirmar Ejecución",
            f"¿Ejecutar {len(apps_validas)} aplicación(es)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if respuesta != QMessageBox.Yes:
            return
        
        try:
            ejecutadas = 0
            for app in apps_validas:
                try:
                    if app.endswith('.desktop'):
                        # Usar gtk-launch para mejor compatibilidad con GNOME
                        desktop_name = os.path.basename(app)
                        try:
                            subprocess.Popen(['gtk-launch', desktop_name],
                                           env=dict(os.environ, DISPLAY=':0'))
                        except FileNotFoundError:
                            try:
                                subprocess.Popen(['gio', 'launch', app],
                                               env=dict(os.environ, DISPLAY=':0'))
                            except FileNotFoundError:
                                subprocess.Popen(['xdg-open', app],
                                               env=dict(os.environ, DISPLAY=':0'))
                    else:
                        subprocess.Popen([app], env=dict(os.environ, DISPLAY=':0'))
                    ejecutadas += 1
                except Exception as e:
                    logger.warning(f"Error ejecutando {app}: {e}")
            
            # Actualizar estadísticas
            self.config_manager.stats["total_repos_opened"] = \
                self.config_manager.stats.get("total_repos_opened", 0) + ejecutadas
            
            if "repos_opened_by_env" not in self.config_manager.stats:
                self.config_manager.stats["repos_opened_by_env"] = {}
            
            env_stats = self.config_manager.stats["repos_opened_by_env"]
            env_stats[entorno] = env_stats.get(entorno, 0) + ejecutadas
            self.config_manager.guardar_stats()
            
            mensaje = f"Ejecutadas {ejecutadas} aplicación(es)"
            if apps_invalidas > 0:
                mensaje += f"\n\n⚠️ {apps_invalidas} aplicación(es) inválida(s) omitida(s)"
            
            logger.info(f"Ejecutando {ejecutadas} apps en {entorno}")
            QMessageBox.information(self, "✓ Éxito", mensaje)
        
        except Exception as e:
            logger.error(f"Error ejecutando aplicaciones: {e}", exc_info=True)
            QMessageBox.critical(self, "❌ Error", f"Error al ejecutar:\n{str(e)}")
    
    def eliminar_repo(self):
        """Elimina el item seleccionado del entorno (repo o app)"""
        entorno = self.combo_entorno.currentText()
        
        if self.config_manager.is_app_environment(entorno):
            self._eliminar_app()
        else:
            self._eliminar_repo()
    
    def _eliminar_repo(self):
        """Elimina el repo seleccionado del entorno"""
        fila = self._obtener_seleccion_tabla(
            self.lista_entorno,
            "Selecciona un repositorio para eliminar"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        repos_entorno = self.config_manager.get_env_repos(entorno)
        repo_path = repos_entorno[fila]
        nombre = os.path.basename(repo_path)
        
        respuesta = QMessageBox.question(
            self,
            "Confirmar Eliminación",
            f"¿Eliminar '{nombre}' del entorno '{entorno}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if respuesta == QMessageBox.Yes:
            if self.config_manager.remove_repo_from_env(entorno, repo_path):
                self.actualizar_display()
                self.config_manager.actualizar_stat("repos_removed")
                
                logger.info(f"Repositorio '{nombre}' eliminado de {entorno}")
    
    def _eliminar_app(self):
        """Elimina la app seleccionada del entorno"""
        fila = self._obtener_seleccion_tabla(
            self.lista_entorno,
            "Selecciona una aplicación para eliminar"
        )
        if fila is None:
            return
        
        entorno = self.combo_entorno.currentText()
        apps_entorno = self.config_manager.get_env_apps(entorno)
        app_path = apps_entorno[fila]
        nombre = os.path.basename(app_path)
        
        # Limpiar nombre para mostrar
        if nombre.endswith('.exe'):
            nombre_display = nombre[:-4]
        elif nombre.endswith('.app'):
            nombre_display = nombre[:-4]
        elif nombre.endswith('.desktop'):
            nombre_display = nombre[:-8]
        else:
            nombre_display = nombre
        
        respuesta = QMessageBox.question(
            self,
            "Confirmar Eliminación",
            f"¿Eliminar '{nombre_display}' del entorno '{entorno}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if respuesta == QMessageBox.Yes:
            if self.config_manager.remove_app_from_env(entorno, app_path):
                self.actualizar_display()
                self.config_manager.actualizar_stat("repos_removed")  # Misma estadística
                
                logger.info(f"Aplicación '{nombre}' eliminada de {entorno}")
    
    def mostrar_estadisticas(self):
        """Muestra el diálogo de estadísticas"""
        dialog = StatsDialog(self.config_manager.stats, self)
        dialog.exec()
    
    def exportar_config(self):
        """Exporta la configuración actual a un archivo JSON"""
        try:
            archivo, _ = QFileDialog.getSaveFileName(
                self,
                "Exportar Configuración",
                f"config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                "JSON Files (*.json)"
            )
            
            if archivo:
                with open(archivo, 'w', encoding='utf-8') as f:
                    json.dump(self.config_manager.config, f, indent=2, ensure_ascii=False)
                
                logger.info(f"Configuración exportada a {archivo}")
                QMessageBox.information(
                    self,
                    "✓ Éxito",
                    f"Configuración exportada exitosamente a:\n{archivo}"
                )
        
        except Exception as e:
            logger.error(f"Error exportando configuración: {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "❌ Error",
                f"No se pudo exportar la configuración:\n{str(e)}"
            )
    
    def importar_config(self):
        """Importa una configuración desde un archivo JSON"""
        try:
            archivo, _ = QFileDialog.getOpenFileName(
                self,
                "Importar Configuración",
                "",
                "JSON Files (*.json)"
            )
            
            if archivo:
                respuesta = QMessageBox.question(
                    self,
                    "Confirmar Importación",
                    "⚠️ Esto reemplazará tu configuración actual.\n¿Deseas continuar?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No
                )
                
                if respuesta == QMessageBox.Yes:
                    with open(archivo, 'r', encoding='utf-8') as f:
                        nueva_config = json.load(f)
                    
                    if not isinstance(nueva_config, dict):
                        raise ValueError("El archivo no tiene el formato correcto")
                    
                    # Hacer backup
                    backup_file = f"config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(self.config_manager.config, f, indent=2, ensure_ascii=False)
                    
                    # Aplicar nueva configuración
                    self.config_manager.config = nueva_config
                    self.config_manager.guardar_config()
                    
                    # Actualizar UI
                    self.combo_entorno.clear()
                    entornos = self.config_manager.get_environments()
                    self.combo_entorno.addItems(entornos)
                    self.actualizar_display()
                    
                    logger.info(f"Configuración importada desde {archivo}")
                    QMessageBox.information(
                        self,
                        "✓ Éxito",
                        f"Configuración importada exitosamente.\n\nBackup guardado en: {backup_file}"
                    )
        
        except json.JSONDecodeError as e:
            logger.error(f"Error decodificando JSON: {e}")
            QMessageBox.critical(
                self,
                "❌ Error",
                f"El archivo no es un JSON válido:\n{str(e)}"
            )
        
        except Exception as e:
            logger.error(f"Error importando configuración: {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "❌ Error",
                f"No se pudo importar la configuración:\n{str(e)}"
            )