# 🚀 Automatizador de Entornos

Aplicación de escritorio para gestionar y organizar repositorios Git por entornos de desarrollo.

## ✨ Características

- 🔍 **Escaneo automático** de repositorios Git en el sistema
- 🏷️ **Organización por entornos** (developer, produccion, testing)
- 📂 **Apertura masiva** en VSCode u otro editor
- 🔥 **Hot reload** - cambios en tiempo real
- 🌙 **Temas claro/oscuro** alternables
- 📊 **Estadísticas de uso** detalladas
- 💾 **Exportar/Importar** configuraciones
- 🔍 **Búsqueda** y filtrado de repositorios
- ⚡ **Caché inteligente** para velocidad

## 📋 Requisitos

- Python 3.8+
- PySide6 (Qt para Python)
- watchdog (para hot reload)

## 🛠️ Instalación

### 1. Clonar el repositorio

```bash
git clone <url-del-repo>
cd entornos
```

### 2. Crear entorno virtual (recomendado)

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# o
venv\Scripts\activate     # Windows
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

## 🚀 Uso

### Versión modular (recomendada)

```bash
python app_modular.py
```

### Versión monolítica (legacy)

```bash
python app.py
```

## ⚙️ Configuración

La aplicación crea automáticamente:

- `config.json` - Configuración principal
- `stats.json` - Estadísticas de uso
- `repos_cache.json` - Caché de repositorios
- `app.log` - Logs de la aplicación

### Configuración personalizada

Edita `config.json`:

```json
{
	"settings": {
		"editor": "code", // Editor a usar (code, vim, etc.)
		"max_depth": 5, // Profundidad máxima de escaneo
		"date_format": "%d/%m/%Y %H:%M",
		"theme": "oscuro", // "claro" o "oscuro"
		"hot_reload": true // Activar hot reload
	},
	"developer": { "repos": [] },
	"produccion": { "repos": [] },
	"testing": { "repos": [] }
}
```

## 🎯 Funcionalidades

### 🔍 Escaneo de Repositorios

- Busca automáticamente repositorios Git en el sistema
- Optimizado para velocidad (usa `.git/index` timestamps)
- Excluye directorios irrelevantes (`node_modules`, etc.)

### 🏷️ Gestión de Entornos

- Organiza repos en entornos personalizables
- Agregar/eliminar repos fácilmente
- Apertura individual o masiva

### 🔥 Hot Reload

- Cambios en `config.json` se aplican automáticamente
- No necesitas reiniciar la aplicación
- Funciona para temas, configuraciones y estadísticas

### 📊 Estadísticas

- Trackea repos abiertos por entorno
- Contador de escaneos realizados
- Historial de actividad

## 🎨 Temas

### Cambiar tema

1. **Desde la interfaz**: Botón "🌙 Tema Oscuro" / "☀️ Tema Claro"
2. **Desde archivo**: Edita `"theme": "oscuro"` en `config.json`

## 🔧 Troubleshooting

### Hot reload no funciona

```bash
pip install watchdog
```

### Editor no encontrado

- Verifica que el editor esté en el PATH
- Cambia `"editor"` en `config.json`

### Permisos en directorios

- La app omite directorios sin permisos automáticamente
- Revisa los logs en `app.log`

## 📁 Estructura del Proyecto

```
entornos/
├── app_modular.py        # Punto de entrada modular
├── main_window.py        # Ventana principal
├── config_manager.py     # Gestión de configuración
├── theme_manager.py      # Gestión de temas
├── scanner.py            # Escaneo de repositorios
├── hot_reload.py         # Sistema hot reload
├── stats_dialog.py       # Diálogo de estadísticas
├── constants.py          # Constantes
├── requirements.txt      # Dependencias
└── README.md            # Este archivo
```

## 🤝 Contribuir

1. Fork el proyecto
2. Crea una rama para tu feature
3. Commit tus cambios
4. Push a la rama
5. Abre un Pull Request

## 📝 Licencia

MIT License - ve el archivo LICENSE para detalles.

## 🐛 Reportar Bugs

Si encuentras algún problema, por favor:

1. Revisa los logs en `app.log`
2. Incluye información del sistema
3. Describe los pasos para reproducir

---

**¡Disfruta organizando tus repositorios!** 🎉
