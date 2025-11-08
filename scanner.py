"""
Thread de escaneo de repositorios
"""
import os
import logging
import platform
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


class AppScannerThread(QThread):
    """Thread para escanear aplicaciones/ejecutables sin bloquear la UI"""
    finished = Signal(list)
    progress = Signal(str)
    
    def __init__(self):
        super().__init__()
        self.system = platform.system()
    
    def run(self):
        """Ejecuta el escaneo de aplicaciones"""
        apps_encontradas = []
        
        try:
            logger.info("Iniciando escaneo de aplicaciones")
            self.progress.emit("Escaneando aplicaciones del sistema...")
            
            if self.system == "Windows":
                apps_encontradas = self._scan_windows_apps()
            elif self.system == "Linux":
                apps_encontradas = self._scan_linux_apps()
            elif self.system == "Darwin":  # macOS
                apps_encontradas = self._scan_macos_apps()
            
            logger.info(f"Escaneo de apps completado. Encontradas: {len(apps_encontradas)} aplicaciones")
            
            # Agregar timestamps
            apps_con_fecha = []
            for app in apps_encontradas:
                timestamp = self._obtener_timestamp_app(app)
                apps_con_fecha.append((app, timestamp))
            
            # Ordenar alfabéticamente
            apps_con_fecha.sort(key=lambda x: os.path.basename(x[0]).lower())
            self.finished.emit(apps_con_fecha)
        
        except Exception as e:
            logger.error(f"Error durante el escaneo de apps: {e}", exc_info=True)
            self.finished.emit([])
    
    def _scan_windows_apps(self):
        """Escanea aplicaciones GUI en Windows"""
        apps = []
        # Solo escanear lugares donde están las aplicaciones de usuario
        paths_to_scan = [
            os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
            os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs")
        ]
        
        for path in paths_to_scan:
            if os.path.exists(path):
                # Buscar accesos directos (.lnk) y .exe en directorios de usuario
                apps.extend(self._find_gui_apps_windows(path))
        
        return apps
    
    def _scan_linux_apps(self):
        """Escanea aplicaciones GUI en Linux"""
        apps = []
        # Solo escanear archivos .desktop que son aplicaciones GUI
        desktop_paths = [
            "/usr/share/applications",
            "/usr/local/share/applications", 
            os.path.expanduser("~/.local/share/applications"),
            "/var/lib/snapd/desktop/applications",  # Snap apps
            "/var/lib/flatpak/exports/share/applications"  # Flatpak apps
        ]
        
        for path in desktop_paths:
            if os.path.exists(path):
                apps.extend(self._find_gui_desktop_files(path))
        
        return apps
    
    def _scan_macos_apps(self):
        """Escanea aplicaciones GUI en macOS"""
        apps = []
        # Solo escanear directorios de aplicaciones GUI (.app bundles)
        app_paths = [
            "/Applications",
            "/System/Applications", 
            os.path.expanduser("~/Applications")
        ]
        
        for path in app_paths:
            if os.path.exists(path):
                apps.extend(self._find_macos_gui_apps(path))
        
        return apps
    
    def _find_executables(self, path, extensions):
        """Encuentra ejecutables en un directorio"""
        executables = []
        try:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                
                if os.path.isfile(item_path):
                    if not extensions or any(item.lower().endswith(ext) for ext in extensions):
                        if os.access(item_path, os.X_OK) or any(item.lower().endswith(ext) for ext in extensions):
                            executables.append(item_path)
                            self.progress.emit(f"Encontrada: {item}")
                elif os.path.isdir(item_path) and item.endswith('.app'):  # macOS apps
                    executables.append(item_path)
                    self.progress.emit(f"Encontrada: {item}")
        
        except PermissionError:
            logger.warning(f"Permiso denegado en {path}")
        except Exception as e:
            logger.warning(f"Error escaneando {path}: {e}")
        
        return executables
    
    def _find_desktop_files(self, path):
        """Encuentra archivos .desktop en Linux"""
        desktop_files = []
        try:
            for item in os.listdir(path):
                if item.endswith('.desktop'):
                    desktop_path = os.path.join(path, item)
                    desktop_files.append(desktop_path)
                    self.progress.emit(f"Encontrada: {item}")
        
        except PermissionError:
            logger.warning(f"Permiso denegado en {path}")
        except Exception as e:
            logger.warning(f"Error escaneando {path}: {e}")
        
        return desktop_files
    
    def _find_gui_apps_windows(self, path):
        """Encuentra aplicaciones GUI en Windows (accesos directos y .exe)"""
        apps = []
        try:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                
                if os.path.isfile(item_path):
                    # Accesos directos (.lnk) y ejecutables principales
                    if item.lower().endswith(('.lnk', '.exe')):
                        # Filtrar ejecutables del sistema
                        if not self._is_system_executable(item):
                            apps.append(item_path)
                            self.progress.emit(f"Encontrada: {item}")
                elif os.path.isdir(item_path):
                    # Buscar recursivamente en subdirectorios del menú inicio
                    apps.extend(self._find_gui_apps_windows(item_path))
        
        except PermissionError:
            logger.warning(f"Permiso denegado en {path}")
        except Exception as e:
            logger.warning(f"Error escaneando {path}: {e}")
        
        return apps
    
    def _find_gui_desktop_files(self, path):
        """Encuentra aplicaciones GUI en Linux a través de archivos .desktop"""
        apps = []
        try:
            for item in os.listdir(path):
                if item.endswith('.desktop'):
                    desktop_path = os.path.join(path, item)
                    
                    # Verificar que sea una aplicación GUI
                    if self._is_gui_desktop_file(desktop_path):
                        apps.append(desktop_path)
                        self.progress.emit(f"Encontrada: {item[:-8]}")  # Sin extensión .desktop
        
        except PermissionError:
            logger.warning(f"Permiso denegado en {path}")
        except Exception as e:
            logger.warning(f"Error escaneando {path}: {e}")
        
        return apps
    
    def _find_macos_gui_apps(self, path):
        """Encuentra aplicaciones GUI en macOS (.app bundles)"""
        apps = []
        try:
            for item in os.listdir(path):
                if item.endswith('.app'):
                    app_path = os.path.join(path, item)
                    
                    # Filtrar aplicaciones del sistema si están en /System/Applications
                    if not (path.startswith('/System') and self._is_system_app_macos(item)):
                        apps.append(app_path)
                        self.progress.emit(f"Encontrada: {item[:-4]}")  # Sin extensión .app
        
        except PermissionError:
            logger.warning(f"Permiso denegado en {path}")
        except Exception as e:
            logger.warning(f"Error escaneando {path}: {e}")
        
        return apps
    
    def _is_system_executable(self, filename):
        """Verifica si es un ejecutable del sistema que no debería mostrarse"""
        system_prefixes = ['unins', 'vcredist', 'setup', 'install', 'update', 'helper']
        system_names = ['cmd.exe', 'powershell.exe', 'notepad.exe', 'regedit.exe']
        
        filename_lower = filename.lower()
        
        # Filtrar por prefijos comunes del sistema
        if any(filename_lower.startswith(prefix) for prefix in system_prefixes):
            return True
        
        # Filtrar ejecutables específicos del sistema
        if filename_lower in system_names:
            return True
        
        return False
    
    def _is_gui_desktop_file(self, desktop_path):
        """Verifica si un archivo .desktop es una aplicación GUI"""
        try:
            with open(desktop_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Verificar que sea una aplicación (no un enlace o directorio)
            if 'Type=Application' not in content:
                return False
            
            # Verificar que no esté oculta
            if 'NoDisplay=true' in content or 'Hidden=true' in content:
                return False
            
            # Verificar que no sea una aplicación de terminal
            if 'Terminal=true' in content:
                return False
            
            # Filtrar categorías del sistema
            system_categories = ['System', 'Settings', 'Administration', 'PackageManager']
            for category in system_categories:
                if f'Categories={category}' in content or f';{category};' in content:
                    return False
            
            return True
        
        except Exception as e:
            logger.warning(f"Error leyendo {desktop_path}: {e}")
            return False
    
    def _is_system_app_macos(self, app_name):
        """Verifica si es una aplicación del sistema en macOS"""
        system_apps = [
            'Activity Monitor.app', 'Console.app', 'Disk Utility.app',
            'Terminal.app', 'System Preferences.app', 'Keychain Access.app',
            'Migration Assistant.app', 'System Information.app'
        ]
        
        return app_name in system_apps
    
    def _obtener_timestamp_app(self, app_path):
        """Obtiene timestamp de una aplicación"""
        try:
            return os.path.getmtime(app_path)
        except Exception as e:
            logger.warning(f"Error obteniendo timestamp de {app_path}: {e}")
            return 0