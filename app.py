import sys
import os
import json
import subprocess
import logging
from datetime import datetime
from pathlib import Path
import time

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QListWidget,
    QListWidgetItem, QLabel, QFrame, QMessageBox, QHeaderView, 
    QAbstractItemView, QLineEdit, QDialog, QTextEdit, QFileDialog,
    QGridLayout, QGroupBox
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QColor

# Importar watchdog para hot reload
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    print("⚠️ watchdog no instalado. Hot reload deshabilitado.")
    print("   Instala con: pip install watchdog")

# ==================== CONSTANTES ====================
CONFIG_FILE = "config.json"
CACHE_FILE = "repos_cache.json"
LOG_FILE = "app.log"
STATS_FILE = "stats.json"

# Configuraciones por defecto
PROFUNDIDAD_MAX = 5
EDITOR_COMANDO = "code"
FORMATO_FECHA = "%d/%m/%Y %H:%M"
CACHE_EXPIRACION = 3600  # 1 hora en segundos

DEFAULT_CONFIG = {
    "settings": {
        "editor": EDITOR_COMANDO,
        "max_depth": PROFUNDIDAD_MAX,
        "date_format": FORMATO_FECHA,
        "theme": "oscuro",
        "hot_reload": True
    },
    "developer": {"repos": []},
    "produccion": {"repos": []},
    "testing": {"repos": []}
}

DEFAULT_STATS = {
    "total_repos_opened": 0,
    "repos_opened_by_env": {},
    "last_scan_date": None,
    "total_scans": 0,
    "repos_added": 0,
    "repos_removed": 0
}

# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# ==================== HOT RELOAD ====================
class ConfigWatcher(FileSystemEventHandler):
    """Observador de cambios en archivos de configuración"""
    
    def __init__(self, app_instance):
        super().__init__()
        self.app = app_instance
        self.last_modified = {}
        self.debounce_delay = 0.5  # Segundos
    
    def on_modified(self, event):
        """Se ejecuta cuando un archivo es modificado"""
        if event.is_directory:
            return
        
        file_path = event.src_path
        file_name = os.path.basename(file_path)
        
        # Solo reaccionar a archivos específicos
        if file_name not in [CONFIG_FILE, STATS_FILE]:
            return
        
        # Debouncing: evitar múltiples recargas
        current_time = time.time()
        last_time = self.last_modified.get(file_name, 0)
        
        if current_time - last_time < self.debounce_delay:
            return
        
        self.last_modified[file_name] = current_time
        
        # Emitir señal para recargar
        logger.info(f"🔄 Hot reload detectado: {file_name}")
        
        if file_name == CONFIG_FILE:
            self.app.reload_signal.emit("config")
        elif file_name == STATS_FILE:
            self.app.reload_signal.emit("stats")


class StatsDialog(QDialog):
    """Diálogo para mostrar estadísticas de uso"""
    
    def __init__(self, stats, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📊 Estadísticas de Uso")
        self.setGeometry(200, 200, 600, 500)
        self.stats = stats
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Título
        title = QLabel("📊 Estadísticas de Uso")
        font_title = QFont()
        font_title.setPointSize(14)
        font_title.setBold(True)
        title.setFont(font_title)
        layout.addWidget(title)
        
        # Grid de estadísticas generales
        group_general = QGroupBox("Estadísticas Generales")
        grid_general = QGridLayout()
        
        stats_data = [
            ("🔢 Total de escaneos:", str(self.stats.get("total_scans", 0))),
            ("📅 Último escaneo:", self.stats.get("last_scan_date", "Nunca")),
            ("📂 Repos abiertos (total):", str(self.stats.get("total_repos_opened", 0))),
            ("➕ Repos agregados:", str(self.stats.get("repos_added", 0))),
            ("🗑️ Repos eliminados:", str(self.stats.get("repos_removed", 0))),
        ]
        
        for i, (label, value) in enumerate(stats_data):
            lbl = QLabel(label)
            lbl.setStyleSheet("font-weight: bold;")
            val = QLabel(value)
            val.setStyleSheet("color: #007bff;")
            grid_general.addWidget(lbl, i, 0)
            grid_general.addWidget(val, i, 1)
        
        group_general.setLayout(grid_general)
        layout.addWidget(group_general)
        
        # Estadísticas por entorno
        group_env = QGroupBox("Repos Abiertos por Entorno")
        grid_env = QGridLayout()
        
        repos_by_env = self.stats.get("repos_opened_by_env", {})
        if repos_by_env:
            for i, (env, count) in enumerate(sorted(repos_by_env.items())):
                lbl = QLabel(f"🌐 {env}:")
                lbl.setStyleSheet("font-weight: bold;")
                val = QLabel(str(count))
                val.setStyleSheet("color: #28a745;")
                grid_env.addWidget(lbl, i, 0)
                grid_env.addWidget(val, i, 1)
        else:
            no_data = QLabel("Sin datos aún")
            no_data.setStyleSheet("color: #999; font-style: italic;")
            grid_env.addWidget(no_data, 0, 0)
        
        group_env.setLayout(grid_env)
        layout.addWidget(group_env)
        
        # Botón cerrar
        layout.addStretch()
        btn_close = QPushButton("Cerrar")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)


class ScannerThread(QThread):
    """Thread para escanear repos sin bloquear la UI"""
    finished = Signal(list)
    progress = Signal(str)
    
    def __init__(self, max_depth=PROFUNDIDAD_MAX):
        super().__init__()
        self.max_depth = max_depth
    
    def run(self):
        """Ejecuta el escaneo de repositorios"""
        home = os.path.expanduser("~")
        repos_encontrados = []
        
        try:
            logger.info("Iniciando escaneo de repositorios")
            self.progress.emit(f"Escaneando desde {home}...")
            
            for root, dirs, files in os.walk(home):
                # Detectar repos Git
                if '.git' in dirs:
                    repos_encontrados.append(root)
                    self.progress.emit(f"Encontrado: {os.path.basename(root)}")
                    dirs[:] = []  # No entrar en subdirectorios
                else:
                    # Filtrar directorios ocultos y node_modules
                    dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'node_modules']
                    
                    # Limitar profundidad
                    if root.count(os.sep) - home.count(os.sep) > self.max_depth:
                        dirs[:] = []
            
            logger.info(f"Escaneo completado. Encontrados: {len(repos_encontrados)} repos")
            
            # Obtener timestamps de forma optimizada
            repos_con_fecha = []
            for repo in repos_encontrados:
                fecha_timestamp = self._obtener_timestamp(repo)
                repos_con_fecha.append((repo, fecha_timestamp))
            
            # Ordenar por fecha (más recientes primero)
            repos_con_fecha.sort(key=lambda x: x[1], reverse=True)
            self.finished.emit(repos_con_fecha)
        
        except Exception as e:
            logger.error(f"Error durante el escaneo: {e}", exc_info=True)
            self.finished.emit([])
    
    def _obtener_timestamp(self, ruta):
        """
        Obtiene el timestamp de última modificación de forma eficiente.
        Prioriza .git/index para velocidad.
        """
        try:
            # Estrategia 1: Usar .git/index (más rápido)
            git_index = os.path.join(ruta, '.git', 'index')
            if os.path.exists(git_index):
                return os.path.getmtime(git_index)
            
            # Estrategia 2: Archivos en raíz solamente
            max_time = 0
            try:
                for item in os.listdir(ruta):
                    if not item.startswith('.'):
                        item_path = os.path.join(ruta, item)
                        if os.path.isfile(item_path):
                            mtime = os.path.getmtime(item_path)
                            max_time = max(max_time, mtime)
            except PermissionError:
                logger.warning(f"Permiso denegado en {ruta}")
            
            return max_time if max_time > 0 else os.path.getmtime(ruta)
        
        except Exception as e:
            logger.warning(f"Error obteniendo timestamp de {ruta}: {e}")
            return 0


class RepositorioApp(QMainWindow):
    # Señal para hot reload
    reload_signal = Signal(str)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Automatizador de Entornos")
        self.setGeometry(100, 100, 1400, 750)
        
        # Cargar configuración y estadísticas
        self.config = self.cargar_config()
        self.settings = self.config.get("settings", DEFAULT_CONFIG["settings"])
        self.stats = self.cargar_stats()
        
        # Aplicar estilos
        self.setStyleSheet(self.get_stylesheet(self.settings.get("theme", "oscuro")))
        
        self.todos_repos = []
        
        # Configurar hot reload
        self.setup_hot_reload()
        
        # Conectar señal de recarga
        self.reload_signal.connect(self.on_hot_reload)
        
        self.crear_interfaz()
        
        # Intentar cargar desde caché
        if not self.cargar_desde_cache():
            self.escanear_repos()
    
    def setup_hot_reload(self):
        """Configura el observador de archivos para hot reload"""
        self.observer = None
        
        if not WATCHDOG_AVAILABLE:
            logger.warning("Hot reload no disponible (watchdog no instalado)")
            return
        
        if not self.settings.get("hot_reload", True):
            logger.info("Hot reload deshabilitado en configuración")
            return
        
        try:
            self.observer = Observer()
            event_handler = ConfigWatcher(self)
            
            # Observar el directorio actual
            watch_path = os.path.dirname(os.path.abspath(__file__)) or "."
            self.observer.schedule(event_handler, watch_path, recursive=False)
            self.observer.start()
            
            logger.info("🔥 Hot reload activado - detectando cambios en config.json y stats.json")
        
        except Exception as e:
            logger.error(f"Error configurando hot reload: {e}")
    
    def on_hot_reload(self, file_type):
        """Maneja la recarga en caliente de archivos"""
        try:
            if file_type == "config":
                logger.info("♻️ Recargando configuración...")
                
                # Guardar entorno actual
                entorno_actual = self.combo_entorno.currentText()
                
                # Recargar config
                self.config = self.cargar_config()
                self.settings = self.config.get("settings", DEFAULT_CONFIG["settings"])
                
                # Aplicar nuevo tema si cambió
                self.setStyleSheet(self.get_stylesheet(self.settings.get("theme", "oscuro")))
                
                # Actualizar botón de tema
                if hasattr(self, 'btn_tema'):
                    self.actualizar_boton_tema()
                
                # Actualizar combo de entornos
                self.combo_entorno.blockSignals(True)
                self.combo_entorno.clear()
                entornos = [k for k in self.config.keys() if k != 'settings']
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
                self.stats = self.cargar_stats()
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
        tema_actual = self.settings.get("theme", "oscuro")
        if tema_actual == "oscuro":
            self.btn_tema.setText("☀️ Tema Claro")
            self.btn_tema.setToolTip("Cambiar a tema claro")
        else:
            self.btn_tema.setText("🌙 Tema Oscuro")
            self.btn_tema.setToolTip("Cambiar a tema oscuro")
    
    def alternar_tema(self):
        """Alterna entre tema claro y oscuro"""
        tema_actual = self.settings.get("theme", "oscuro")
        nuevo_tema = "claro" if tema_actual == "oscuro" else "oscuro"
        
        # Actualizar configuración
        self.settings["theme"] = nuevo_tema
        self.config["settings"] = self.settings
        self.guardar_config()
        
        # Aplicar nuevo tema
        self.setStyleSheet(self.get_stylesheet(nuevo_tema))
        
        # Actualizar botón
        self.actualizar_boton_tema()
        
        # Notificación
        emoji = "🌙" if nuevo_tema == "oscuro" else "☀️"
        self.mostrar_notificacion(f"{emoji} Tema {nuevo_tema} activado", "#28a745")
        
        logger.info(f"Tema cambiado a: {nuevo_tema}")
    
    def closeEvent(self, event):
        """Detener el observador al cerrar la app"""
        if self.observer:
            self.observer.stop()
            self.observer.join()
        event.accept()
    
    def get_stylesheet(self, tema="oscuro"):
        """Retorna el stylesheet según el tema"""
        if tema == "oscuro":
            return """
                QMainWindow {
                    background-color: #1e1e1e;
                }
                QLabel {
                    color: #e0e0e0;
                }
                QPushButton {
                    background-color: #0d6efd;
                    color: white;
                    border: none;
                    padding: 10px 20px;
                    border-radius: 5px;
                    font-weight: bold;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #0b5ed7;
                }
                QPushButton:pressed {
                    background-color: #0a58ca;
                }
                QComboBox, QLineEdit {
                    background-color: #2d2d2d;
                    color: #e0e0e0;
                    border: 1px solid #444;
                    padding: 8px 12px;
                    border-radius: 4px;
                    font-size: 11px;
                }
                QTableWidget, QListWidget {
                    background-color: #2d2d2d;
                    color: #e0e0e0;
                    gridline-color: #444;
                    border: 1px solid #444;
                    border-radius: 5px;
                }
                QTableWidget::item:selected, QListWidget::item:selected {
                    background-color: #0d6efd;
                    color: white;
                }
                QFrame, QGroupBox {
                    background-color: #2d2d2d;
                    border-radius: 5px;
                    border: 1px solid #444;
                }
                QHeaderView::section {
                    background-color: #1e1e1e;
                    color: #e0e0e0;
                    padding: 8px;
                    border: none;
                    border-right: 1px solid #444;
                    font-weight: bold;
                }
                QDialog {
                    background-color: #1e1e1e;
                }
            """
        
        # Tema claro (por defecto)
        return """
            QMainWindow {
                background-color: #f8f9fa;
            }
            QLabel {
                color: #333;
            }
            QPushButton {
                background-color: #007bff;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
            QPushButton:pressed {
                background-color: #004085;
            }
            QComboBox, QLineEdit {
                background-color: white;
                color: #333;
                border: 1px solid #dee2e6;
                padding: 8px 12px;
                border-radius: 4px;
                font-size: 11px;
            }
            QTableWidget {
                background-color: white;
                gridline-color: #dee2e6;
                border: 1px solid #dee2e6;
                border-radius: 5px;
                color: #333;
            }
            QTableWidget::item {
                padding: 10px;
                color: #333;
            }
            QTableWidget::item:selected {
                background-color: #007bff;
                color: #333;
            }
            QListWidget {
                background-color: white;
                border: 1px solid #dee2e6;
                border-radius: 5px;
                color: #333;
            }
            QListWidget::item {
                padding: 8px;
                margin: 2px;
                color: #333;
            }
            QListWidget::item:selected {
                background-color: #007bff;
                color: white;
                border-radius: 3px;
            }
            QFrame, QGroupBox {
                background-color: white;
                border-radius: 5px;
                border: 1px solid #dee2e6;
            }
            QHeaderView::section {
                background-color: #f8f9fa;
                color: #333;
                padding: 8px;
                border: none;
                border-right: 1px solid #dee2e6;
                font-weight: bold;
            }
            QDialog {
                background-color: #f8f9fa;
            }
        """
    
    def cargar_config(self):
        """Carga la configuración desde el archivo JSON"""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    logger.info("Configuración cargada correctamente")
                    
                    # Migrar configuración antigua si no tiene settings
                    if "settings" not in config:
                        logger.info("Migrando configuración al nuevo formato")
                        config["settings"] = DEFAULT_CONFIG["settings"]
                    
                    return config
            
            except json.JSONDecodeError as e:
                logger.error(f"Error al decodificar JSON: {e}")
                return DEFAULT_CONFIG.copy()
            
            except Exception as e:
                logger.error(f"Error inesperado cargando config: {e}", exc_info=True)
                return DEFAULT_CONFIG.copy()
        
        logger.info(f"{CONFIG_FILE} no encontrado, usando configuración por defecto")
        return DEFAULT_CONFIG.copy()
    
    def guardar_config(self):
        """Guarda la configuración en el archivo JSON"""
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info("Configuración guardada correctamente")
        except Exception as e:
            logger.error(f"Error guardando configuración: {e}", exc_info=True)
    
    def cargar_stats(self):
        """Carga las estadísticas de uso"""
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r', encoding='utf-8') as f:
                    stats = json.load(f)
                    logger.info("Estadísticas cargadas correctamente")
                    return stats
            except Exception as e:
                logger.warning(f"Error cargando estadísticas: {e}")
                return DEFAULT_STATS.copy()
        return DEFAULT_STATS.copy()
    
    def guardar_stats(self):
        """Guarda las estadísticas de uso"""
        try:
            with open(STATS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.stats, f, indent=2, ensure_ascii=False)
            logger.info("Estadísticas guardadas correctamente")
        except Exception as e:
            logger.warning(f"Error guardando estadísticas: {e}")
    
    def actualizar_stat(self, key, increment=1):
        """Actualiza una estadística específica"""
        self.stats[key] = self.stats.get(key, 0) + increment
        self.guardar_stats()
    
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
                asignados = len(self.config[entorno]["repos"])
                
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
        layout_header = QHBoxLayout()
        label_titulo = QLabel("🚀 Automatizador de Entornos")
        font_titulo = QFont()
        font_titulo.setPointSize(16)
        font_titulo.setBold(True)
        label_titulo.setFont(font_titulo)
        
        # Badge de hot reload
        if WATCHDOG_AVAILABLE and self.settings.get("hot_reload", True):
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
        entornos = [k for k in self.config.keys() if k != 'settings']
        self.combo_entorno.addItems(entornos)
        self.combo_entorno.currentTextChanged.connect(self.actualizar_display)
        self.combo_entorno.setMinimumWidth(150)
        
        layout_header.addWidget(label_titulo)
        if WATCHDOG_AVAILABLE and self.settings.get("hot_reload", True):
            layout_header.addWidget(label_hot_reload)
        layout_header.addStretch()
        layout_header.addWidget(label_entorno)
        layout_header.addWidget(self.combo_entorno)
        
        layout_principal.addLayout(layout_header)
        
        # Estado
        self.label_estado = QLabel("⏳ Cargando...")
        font_estado = QFont()
        font_estado.setPointSize(10)
        font_estado.setBold(True)
        self.label_estado.setFont(font_estado)
        self.label_estado.setStyleSheet("color: #ff9800;")
        layout_principal.addWidget(self.label_estado)
        
        # Contenido principal
        layout_contenido = QHBoxLayout()
        layout_contenido.setSpacing(20)
        
        # Columna izquierda - Repos disponibles
        frame_disponibles = QFrame()
        layout_disponibles = QVBoxLayout(frame_disponibles)
        layout_disponibles.setContentsMargins(15, 15, 15, 15)
        
        label_disponibles = QLabel("📦 Repositorios Encontrados")
        label_disponibles.setFont(font_label)
        layout_disponibles.addWidget(label_disponibles)
        
        # Barra de búsqueda
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Buscar repositorios...")
        self.search_bar.textChanged.connect(self.filtrar_repos)
        layout_disponibles.addWidget(self.search_bar)
        
        self.tabla_disponibles = QTableWidget()
        self.tabla_disponibles.setColumnCount(2)
        self.tabla_disponibles.setHorizontalHeaderLabels(["Repositorio", "Última Modificación"])
        self.tabla_disponibles.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla_disponibles.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tabla_disponibles.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla_disponibles.setSelectionMode(QAbstractItemView.SingleSelection)
        layout_disponibles.addWidget(self.tabla_disponibles, 1)
        
        layout_contenido.addWidget(frame_disponibles, 1)
        
        # Columna derecha - Repos del entorno
        frame_entorno = QFrame()
        layout_entorno = QVBoxLayout(frame_entorno)
        layout_entorno.setContentsMargins(15, 15, 15, 15)
        
        label_entorno_repos = QLabel("✓ Repos del Entorno")
        label_entorno_repos.setFont(font_label)
        layout_entorno.addWidget(label_entorno_repos)
        
        self.lista_entorno = QListWidget()
        layout_entorno.addWidget(self.lista_entorno, 1)
        
        layout_contenido.addWidget(frame_entorno, 1)
        
        layout_principal.addLayout(layout_contenido, 1)
        
        # Botones principales
        layout_botones = QHBoxLayout()
        layout_botones.setSpacing(10)
        
        btn_agregar = QPushButton("➕ Agregar al Entorno")
        btn_agregar.clicked.connect(self.agregar_repo)
        layout_botones.addWidget(btn_agregar)
        
        btn_abrir = QPushButton("📁 Abrir en VSCode")
        btn_abrir.clicked.connect(self.abrir_repo)
        layout_botones.addWidget(btn_abrir)
        
        btn_abrir_todos = QPushButton("📂 Abrir TODOS")
        btn_abrir_todos.clicked.connect(self.abrir_todos)
        layout_botones.addWidget(btn_abrir_todos)
        
        btn_eliminar = QPushButton("🗑️ Eliminar del Entorno")
        btn_eliminar.clicked.connect(self.eliminar_repo)
        layout_botones.addWidget(btn_eliminar)
        
        btn_reescanear = QPushButton("🔄 Reescanear")
        btn_reescanear.clicked.connect(self.escanear_repos)
        layout_botones.addWidget(btn_reescanear)
        
        layout_principal.addLayout(layout_botones)
        
        # Botones secundarios
        layout_botones_extra = QHBoxLayout()
        layout_botones_extra.setSpacing(10)
        
        btn_stats = QPushButton("📊 Estadísticas")
        btn_stats.clicked.connect(self.mostrar_estadisticas)
        layout_botones_extra.addWidget(btn_stats)
        
        btn_exportar = QPushButton("💾 Exportar Config")
        btn_exportar.clicked.connect(self.exportar_config)
        layout_botones_extra.addWidget(btn_exportar)
        
        btn_importar = QPushButton("📥 Importar Config")
        btn_importar.clicked.connect(self.importar_config)
        layout_botones_extra.addWidget(btn_importar)
        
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
        
        max_depth = self.settings.get("max_depth", PROFUNDIDAD_MAX)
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
        self.stats["last_scan_date"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.actualizar_stat("total_scans")
        
        total = len(repos)
        entorno = self.combo_entorno.currentText()
        asignados = len(self.config[entorno]["repos"])
        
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
                formato = self.settings.get("date_format", FORMATO_FECHA)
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
        repos_del_entorno = self.config.get(entorno, {}).get("repos", [])
        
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
        
        if repo_path not in self.config[entorno]["repos"]:
            self.config[entorno]["repos"].append(repo_path)
            self.guardar_config()
            self.actualizar_display()
            
            self.actualizar_stat("repos_added")
            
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
        repo_path = self.config[entorno]["repos"][fila]
        
        if not self._validar_ruta_repo(repo_path):
            return
        
        editor = self.settings.get("editor", EDITOR_COMANDO)
        
        try:
            subprocess.Popen([editor, repo_path])
            
            self.actualizar_stat("total_repos_opened")
            if "repos_opened_by_env" not in self.stats:
                self.stats["repos_opened_by_env"] = {}
            self.stats["repos_opened_by_env"][entorno] = self.stats["repos_opened_by_env"].get(entorno, 0) + 1
            self.guardar_stats()
            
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
        repos = self.config[entorno]["repos"]
        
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
        
        editor = self.settings.get("editor", EDITOR_COMANDO)
        
        try:
            for repo in repos_validos:
                subprocess.Popen([editor, repo])
            
            self.stats["total_repos_opened"] = self.stats.get("total_repos_opened", 0) + len(repos_validos)
            if "repos_opened_by_env" not in self.stats:
                self.stats["repos_opened_by_env"] = {}
            self.stats["repos_opened_by_env"][entorno] = self.stats["repos_opened_by_env"].get(entorno, 0) + len(repos_validos)
            self.guardar_stats()
            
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
        repo_path = self.config[entorno]["repos"][fila]
        nombre = os.path.basename(repo_path)
        
        respuesta = QMessageBox.question(
            self,
            "Confirmar Eliminación",
            f"¿Eliminar '{nombre}' del entorno '{entorno}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if respuesta == QMessageBox.Yes:
            self.config[entorno]["repos"].remove(repo_path)
            self.guardar_config()
            self.actualizar_display()
            
            self.actualizar_stat("repos_removed")
            
            logger.info(f"Repositorio '{nombre}' eliminado de {entorno}")
            QMessageBox.information(self, "✓ Éxito", f"'{nombre}' eliminado de {entorno}")
    
    def mostrar_estadisticas(self):
        """Muestra el diálogo de estadísticas"""
        dialog = StatsDialog(self.stats, self)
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
                    json.dump(self.config, f, indent=2, ensure_ascii=False)
                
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
                    
                    backup_file = f"config_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        json.dump(self.config, f, indent=2, ensure_ascii=False)
                    
                    self.config = nueva_config
                    self.settings = self.config.get("settings", DEFAULT_CONFIG["settings"])
                    self.guardar_config()
                    
                    self.combo_entorno.clear()
                    entornos = [k for k in self.config.keys() if k != 'settings']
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


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = RepositorioApp()
    ventana.show()
    sys.exit(app.exec())