"""
Sistema de hot reload para detectar cambios en archivos
"""
import os
import time
import logging
from constants import CONFIG_FILE, STATS_FILE

# Importar watchdog para hot reload
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False

logger = logging.getLogger(__name__)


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


class HotReloadManager:
    """Gestor del sistema de hot reload"""
    
    def __init__(self, app_instance):
        self.app = app_instance
        self.observer = None
    
    def setup(self, settings):
        """Configura el observador de archivos para hot reload"""
        if not WATCHDOG_AVAILABLE:
            logger.warning("Hot reload no disponible (watchdog no instalado)")
            return False
        
        if not settings.get("hot_reload", True):
            logger.info("Hot reload deshabilitado en configuración")
            return False
        
        try:
            self.observer = Observer()
            event_handler = ConfigWatcher(self.app)
            
            # Observar el directorio actual
            watch_path = os.path.dirname(os.path.abspath(__file__)) or "."
            self.observer.schedule(event_handler, watch_path, recursive=False)
            self.observer.start()
            
            logger.info("🔥 Hot reload activado - detectando cambios en config.json y stats.json")
            return True
        
        except Exception as e:
            logger.error(f"Error configurando hot reload: {e}")
            return False
    
    def stop(self):
        """Detiene el observador de hot reload"""
        if self.observer:
            self.observer.stop()
            self.observer.join()
    
    @staticmethod
    def is_available():
        """Verifica si hot reload está disponible"""
        return WATCHDOG_AVAILABLE