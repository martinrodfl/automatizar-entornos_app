"""
Gestión de temas y estilos CSS para la aplicación
"""

class ThemeManager:
    """Gestor de temas y estilos CSS"""
    
    @staticmethod
    def get_stylesheet(tema="oscuro"):
        """Retorna el stylesheet según el tema"""
        if tema == "oscuro":
            return ThemeManager._get_dark_theme()
        return ThemeManager._get_light_theme()
    
    @staticmethod
    def _get_dark_theme():
        """Tema oscuro"""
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
    
    @staticmethod
    def _get_light_theme():
        """Tema claro"""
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
                color: white;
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