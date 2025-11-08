"""
Constantes y configuración por defecto para la aplicación
"""

# ==================== ARCHIVOS ====================
CONFIG_FILE = "config.json"
CACHE_FILE = "repos_cache.json"
LOG_FILE = "app.log"
STATS_FILE = "stats.json"

# ==================== CONFIGURACIÓN ====================
PROFUNDIDAD_MAX = 5
EDITOR_COMANDO = "code"
FORMATO_FECHA = "%d/%m/%Y %H:%M"
CACHE_EXPIRACION = 3600  # 1 hora en segundos

# ==================== CONFIGURACIÓN POR DEFECTO ====================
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
    "testing": {"repos": []},
    "oficina": {"apps": []}
}

DEFAULT_STATS = {
    "total_repos_opened": 0,
    "repos_opened_by_env": {},
    "last_scan_date": None,
    "total_scans": 0,
    "repos_added": 0,
    "repos_removed": 0
}