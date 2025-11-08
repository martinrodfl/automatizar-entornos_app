"""
Diálogo de estadísticas de uso
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton, 
    QGridLayout, QGroupBox
)
from PySide6.QtGui import QFont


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