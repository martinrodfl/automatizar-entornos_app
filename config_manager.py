"""
Gestión de configuración y estadísticas
"""
import os
import json
import logging
from constants import CONFIG_FILE, STATS_FILE, DEFAULT_CONFIG, DEFAULT_STATS

logger = logging.getLogger(__name__)


class ConfigManager:
    """Gestor de configuración y estadísticas"""
    
    def __init__(self):
        self.config = self.cargar_config()
        self.stats = self.cargar_stats()
    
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
    
    def get_settings(self):
        """Obtiene la configuración de settings"""
        return self.config.get("settings", DEFAULT_CONFIG["settings"])
    
    def update_setting(self, key, value):
        """Actualiza una configuración específica"""
        if "settings" not in self.config:
            self.config["settings"] = DEFAULT_CONFIG["settings"].copy()
        
        self.config["settings"][key] = value
        self.guardar_config()
    
    def get_env_repos(self, env_name):
        """Obtiene los repos de un entorno específico"""
        return self.config.get(env_name, {}).get("repos", [])
    
    def get_env_apps(self, env_name):
        """Obtiene las apps de un entorno específico"""
        return self.config.get(env_name, {}).get("apps", [])
    
    def get_env_items(self, env_name):
        """Obtiene todos los items de un entorno (repos o apps)"""
        env_data = self.config.get(env_name, {})
        return env_data.get("repos", []) + env_data.get("apps", [])
    
    def add_repo_to_env(self, env_name, repo_path):
        """Agrega un repo a un entorno"""
        if env_name not in self.config:
            self.config[env_name] = {"repos": []}
        
        if "repos" not in self.config[env_name]:
            self.config[env_name]["repos"] = []
        
        if repo_path not in self.config[env_name]["repos"]:
            self.config[env_name]["repos"].append(repo_path)
            self.guardar_config()
            return True
        return False
    
    def add_app_to_env(self, env_name, app_path):
        """Agrega una app/ejecutable a un entorno"""
        if env_name not in self.config:
            self.config[env_name] = {"apps": []}
        
        if "apps" not in self.config[env_name]:
            self.config[env_name]["apps"] = []
        
        if app_path not in self.config[env_name]["apps"]:
            self.config[env_name]["apps"].append(app_path)
            self.guardar_config()
            return True
        return False
    
    def remove_repo_from_env(self, env_name, repo_path):
        """Elimina un repo de un entorno"""
        if env_name in self.config and "repos" in self.config[env_name] and repo_path in self.config[env_name]["repos"]:
            self.config[env_name]["repos"].remove(repo_path)
            self.guardar_config()
            return True
        return False
    
    def remove_app_from_env(self, env_name, app_path):
        """Elimina una app de un entorno"""
        if env_name in self.config and "apps" in self.config[env_name] and app_path in self.config[env_name]["apps"]:
            self.config[env_name]["apps"].remove(app_path)
            self.guardar_config()
            return True
        return False
    
    def is_app_environment(self, env_name):
        """Verifica si un entorno es de aplicaciones"""
        return env_name == "oficina" or "apps" in self.config.get(env_name, {})
    
    def get_environments(self):
        """Obtiene la lista de entornos disponibles"""
        return [k for k in self.config.keys() if k != 'settings']