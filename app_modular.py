#!/usr/bin/env python3
"""
Automatizador de Entornos - Punto de entrada principal
"""
import sys
import logging
from PySide6.QtWidgets import QApplication

# Configurar logging
from constants import LOG_FILE

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)

# Importar la ventana principal
from main_window import RepositorioApp


def main():
    """Función principal de la aplicación"""
    app = QApplication(sys.argv)
    ventana = RepositorioApp()
    ventana.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()