"""
Thread de escaneo de repositorios
"""
import os
import logging
from PySide6.QtCore import QThread, Signal
from constants import PROFUNDIDAD_MAX

logger = logging.getLogger(__name__)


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