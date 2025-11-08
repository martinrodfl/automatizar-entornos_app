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
from scanner import ScannerThread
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
        
        # Configurar hot reload
        self.hot_reload_manager.setup(settings)
        
        # Conectar señal de recarga
        self.reload_signal.connect(self.on_hot_reload)
        
        self.crear_interfaz()
        
        # Intentar cargar desde caché
        if not self.cargar_desde_cache():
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
        self.combo_entorno.currentTextChanged.connect(self.actualizar_display)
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
        
        label_disponibles = QLabel("📦 Repositorios Encontrados")
        label_disponibles.setFont(font_label)
        layout_disponibles.addWidget(label_disponibles)
        
        # Barra de búsqueda
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Buscar repositorios...")
        self.search_bar.textChanged.connect(self.filtrar_repos)
        layout_disponibles.addWidget(self.search_bar)
        
        # Tabla de repositorios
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
        
        label_entorno_repos = QLabel("✓ Repos del Entorno")
        label_entorno_repos.setFont(font_label)
        layout_entorno.addWidget(label_entorno_repos)
        
        self.lista_entorno = QListWidget()
        layout_entorno.addWidget(self.lista_entorno, 1)
        
        return frame_entorno
    
    def _crear_botones(self, layout_principal):
        """Crea los botones de la aplicación"""
        # Botones principales
        layout_botones = QHBoxLayout()
        layout_botones.setSpacing(10)
        
        botones_principales = [
            ("➕ Agregar al Entorno", self.agregar_repo),
            ("📁 Abrir en VSCode", self.abrir_repo),
            ("📂 Abrir TODOS", self.abrir_todos),
            ("🗑️ Eliminar del Entorno", self.eliminar_repo),
            ("🔄 Reescanear", self.escanear_repos)
        ]
        
        for texto, callback in botones_principales:
            btn = QPushButton(texto)
            btn.clicked.connect(callback)
            layout_botones.addWidget(btn)
        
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
        """Inicia el escaneo en un thread separado"""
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
        """Actualiza el display de repos"""
        entorno = self.combo_entorno.currentText()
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
    
    def abrir_repo(self):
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
    
    def abrir_todos(self):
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
    
    def eliminar_repo(self):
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
                QMessageBox.information(self, "✓ Éxito", f"'{nombre}' eliminado de {entorno}")
    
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