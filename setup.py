"""
Setup script simplificado para Automatizador de Entornos
Nota: Para instalación avanzada, instala primero: pip install setuptools
"""

try:
    from setuptools import setup, find_packages
    SETUPTOOLS_AVAILABLE = True
except ImportError:
    print("⚠️ setuptools no disponible. Para instalación completa ejecuta:")
    print("   pip install setuptools")
    print("   python setup.py install")
    SETUPTOOLS_AVAILABLE = False

if SETUPTOOLS_AVAILABLE:
    # Lectura de archivos
    try:
        with open("README.md", "r", encoding="utf-8") as fh:
            long_description = fh.read()
    except FileNotFoundError:
        long_description = "Automatizador de Entornos - Gestiona repositorios Git por entornos"

    try:
        with open("requirements.txt", "r", encoding="utf-8") as fh:
            requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]
    except FileNotFoundError:
        requirements = ["PySide6>=6.5.0", "watchdog>=3.0.0"]

    setup(
        name="automatizador-entornos",
        version="1.0.0",
        author="Martin",
        description="Aplicación para gestionar repositorios Git por entornos",
        long_description=long_description,
        long_description_content_type="text/markdown",
        packages=find_packages() if hasattr(find_packages, '__call__') else [],
        classifiers=[
            "Development Status :: 4 - Beta",
            "Intended Audience :: Developers",
            "Topic :: Software Development :: Version Control :: Git",
            "Programming Language :: Python :: 3",
            "Operating System :: OS Independent",
        ],
        python_requires=">=3.8",
        install_requires=requirements,
        entry_points={
            "console_scripts": [
                "automatizador-entornos=app_modular:main",
            ],
        },
        keywords="git repositorios entornos desarrollo vscode qt pyside6",
    )
else:
    # Fallback simple sin setuptools
    print("📦 Setup simplificado activado")
    print("✅ Para usar la aplicación directamente:")
    print("   pip install -r requirements.txt")
    print("   python app_modular.py")