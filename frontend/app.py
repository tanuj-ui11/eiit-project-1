"""
Activity Tracker - Desktop Frontend Application
Monkeytype-inspired UI for real-time sensor data visualization

Features:
- Real-time accelerometer data display
- Connection status monitoring (USB/Bluetooth)
- Zero-drift visualization
- Smooth animations and modern UI
- Data logging and export

Author: Activity Tracker Team
Date: October 28, 2025
"""

import sys
import serial
import serial.tools.list_ports
import json
import time
from datetime import datetime
from collections import deque
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QPushButton, QComboBox,
                             QTextEdit, QGroupBox, QGridLayout, QFrame,
                             QProgressBar, QTabWidget, QMessageBox)
from PyQt5.QtCore import QTimer, Qt, pyqtSignal, QThread
from PyQt5.QtGui import QFont, QPalette, QColor, QPainter, QPen
import pyqtgraph as pg

class SerialReaderThread(QThread):
    """Background thread for reading serial data"""
    data_received = pyqtSignal(dict)
    connection_status = pyqtSignal(bool, str)

    def __init__(self):
        super().__init__()
        self.serial_port = None
        self.running = False
        self.port_name = None
        self.baud_rate = 115200

    def connect_serial(self, port_name):
        """Connect to serial port"""
        try:
            if self.serial_port and self.serial_port.is_open:
                self.serial_port.close()

            self.serial_port = serial.Serial(port_name, self.baud_rate, timeout=1)
            self.port_name = port_name
            self.connection_status.emit(True, f"Connected to {port_name}")
            return True
        except Exception as e:
            self.connection_status.emit(False, f"Connection failed: {str(e)}")
            return False

    def disconnect_serial(self):
        """Disconnect from serial port"""
        self.running = False
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
        self.connection_status.emit(False, "Disconnected")

    def run(self):
        """Main thread loop - reads and parses serial data"""
        self.running = True
        buffer = ""

        while self.running:
            if self.serial_port and self.serial_port.is_open:
                try:
                    if self.serial_port.in_waiting > 0:
                        data = self.serial_port.read(self.serial_port.in_waiting).decode('utf-8', errors='ignore')
                        buffer += data

                        # Process complete lines
                        while '\n' in buffer:
                            line, buffer = buffer.split('\n', 1)
                            parsed_data = self.parse_line(line.strip())
                            if parsed_data:
                                self.data_received.emit(parsed_data)
                except Exception as e:
                    self.connection_status.emit(False, f"Read error: {str(e)}")
                    time.sleep(0.1)
            else:
                time.sleep(0.1)

    def parse_line(self, line):
        """Parse incoming serial data line"""
        # Expected format: T:    12 | Acc:[+0.01,-0.02,+0.00]g | Steps:   0 | Jumps:  0 | ...
        try:
            if 'T:' not in line or 'Acc:' not in line:
                return None

            data = {
                'timestamp': datetime.now().strftime('%H:%M:%S.%f')[:-3],
                'raw_line': line
            }

            # Extract timestamp
            if 'T:' in line:
                t_part = line.split('T:')[1].split('|')[0].strip()
                data['device_time'] = int(t_part)

            # Extract acceleration values
            if 'Acc:[' in line:
                acc_part = line.split('Acc:[')[1].split(']')[0]
                accel_values = [float(x.strip()) for x in acc_part.split(',')]
                data['accel_x'] = accel_values[0]
                data['accel_y'] = accel_values[1]
                data['accel_z'] = accel_values[2]
                data['accel_magnitude'] = (accel_values[0]**2 + accel_values[1]**2 + accel_values[2]**2)**0.5

            # Extract steps and jumps
            if 'Steps:' in line:
                steps_part = line.split('Steps:')[1].split('|')[0].strip()
                data['steps'] = int(steps_part)

            if 'Jumps:' in line:
                jumps_part = line.split('Jumps:')[1].split('|')[0].strip()
                data['jumps'] = int(jumps_part)

            return data

        except Exception as e:
            print(f"Parse error: {e} - Line: {line}")
            return None

    def send_command(self, command):
        """Send command to ESP32"""
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.write(f"{command}\n".encode('utf-8'))
                return True
            except Exception as e:
                print(f"Send error: {e}")
                return False
        return False


class AccelerometerWidget(pg.PlotWidget):
    """Custom widget for real-time accelerometer plotting"""
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setBackground('#1e1e1e')
        self.showGrid(x=True, y=True, alpha=0.3)
        self.setLabel('left', 'Acceleration (g)')
        self.setLabel('bottom', 'Time (samples)')
        self.setYRange(-2, 2)

        # Create three lines for X, Y, Z
        self.curve_x = self.plot(pen=pg.mkPen(color='#e2b714', width=2), name='X')
        self.curve_y = self.plot(pen=pg.mkPen(color='#e25714', width=2), name='Y')
        self.curve_z = self.plot(pen=pg.mkPen(color='#14e2b7', width=2), name='Z')

        # Data buffers
        self.max_points = 500
        self.data_x = deque(maxlen=self.max_points)
        self.data_y = deque(maxlen=self.max_points)
        self.data_z = deque(maxlen=self.max_points)

        # Legend
        self.addLegend()

    def update_data(self, x, y, z):
        """Update plot with new data"""
        self.data_x.append(x)
        self.data_y.append(y)
        self.data_z.append(z)

        self.curve_x.setData(list(self.data_x))
        self.curve_y.setData(list(self.data_y))
        self.curve_z.setData(list(self.data_z))

    def clear_data(self):
        """Clear all plot data"""
        self.data_x.clear()
        self.data_y.clear()
        self.data_z.clear()
        self.curve_x.setData([])
        self.curve_y.setData([])
        self.curve_z.setData([])


class MonkeyTypeUI(QMainWindow):
    """Main application window with Monkeytype-inspired design"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Activity Tracker - Dashboard")
        self.setMinimumSize(1400, 900)

        # Initialize data
        self.serial_thread = None
        self.is_connected = False
        self.data_log = []

        # Setup UI
        self.setup_ui()
        self.apply_monkeytype_style()

        # Start update timer
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_ui)
        self.update_timer.start(50)  # 20 Hz UI update

    def setup_ui(self):
        """Setup the user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(30, 30, 30, 30)

        # Header
        header_layout = self.create_header()
        main_layout.addLayout(header_layout)

        # Connection Panel
        connection_panel = self.create_connection_panel()
        main_layout.addWidget(connection_panel)

        # Main content area
        content_layout = QHBoxLayout()

        # Left side - Live data display
        left_panel = self.create_live_data_panel()
        content_layout.addWidget(left_panel, 2)

        # Right side - Statistics and controls
        right_panel = self.create_stats_panel()
        content_layout.addWidget(right_panel, 1)

        main_layout.addLayout(content_layout, 1)

        # Status bar
        self.status_label = QLabel("Disconnected")
        self.status_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.status_label)

    def create_header(self):
        """Create header with title"""
        layout = QHBoxLayout()

        title = QLabel("Activity Tracker")
        title.setFont(QFont("Segoe UI", 32, QFont.Bold))
        title.setStyleSheet("color: #e2b714;")

        subtitle = QLabel("Real-time Accelerometer Data Visualization")
        subtitle.setFont(QFont("Segoe UI", 12))
        subtitle.setStyleSheet("color: #646669;")

        title_layout = QVBoxLayout()
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        layout.addLayout(title_layout)
        layout.addStretch()

        return layout

    def create_connection_panel(self):
        """Create connection control panel"""
        group = QGroupBox("Connection")
        group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        layout = QHBoxLayout()

        # Port selection
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(200)
        self.refresh_ports()

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_ports)

        self.connect_btn = QPushButton("Connect")
        self.connect_btn.clicked.connect(self.toggle_connection)
        self.connect_btn.setMinimumWidth(120)

        layout.addWidget(QLabel("Port:"))
        layout.addWidget(self.port_combo)
        layout.addWidget(refresh_btn)
        layout.addWidget(self.connect_btn)
        layout.addStretch()

        group.setLayout(layout)
        return group

    def create_live_data_panel(self):
        """Create live data visualization panel"""
        group = QGroupBox("Live Accelerometer Data")
        group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        layout = QVBoxLayout()

        # Real-time plot
        self.accel_plot = AccelerometerWidget()
        layout.addWidget(self.accel_plot, 3)

        # Current values display
        values_layout = QGridLayout()

        # X axis
        self.label_x = QLabel("X: 0.000 g")
        self.label_x.setFont(QFont("Consolas", 18, QFont.Bold))
        self.label_x.setStyleSheet("color: #e2b714; background: #2c2c2c; padding: 15px; border-radius: 5px;")
        values_layout.addWidget(self.label_x, 0, 0)

        # Y axis
        self.label_y = QLabel("Y: 0.000 g")
        self.label_y.setFont(QFont("Consolas", 18, QFont.Bold))
        self.label_y.setStyleSheet("color: #e25714; background: #2c2c2c; padding: 15px; border-radius: 5px;")
        values_layout.addWidget(self.label_y, 0, 1)

        # Z axis
        self.label_z = QLabel("Z: 0.000 g")
        self.label_z.setFont(QFont("Consolas", 18, QFont.Bold))
        self.label_z.setStyleSheet("color: #14e2b7; background: #2c2c2c; padding: 15px; border-radius: 5px;")
        values_layout.addWidget(self.label_z, 0, 2)

        # Magnitude
        self.label_mag = QLabel("Magnitude: 0.000 g")
        self.label_mag.setFont(QFont("Consolas", 18, QFont.Bold))
        self.label_mag.setStyleSheet("color: #ffffff; background: #2c2c2c; padding: 15px; border-radius: 5px;")
        values_layout.addWidget(self.label_mag, 1, 0, 1, 3)

        layout.addLayout(values_layout, 1)

        group.setLayout(layout)
        return group

    def create_stats_panel(self):
        """Create statistics and control panel"""
        widget = QWidget()
        layout = QVBoxLayout()

        # Zero-Drift Status
        drift_group = QGroupBox("Zero-Drift Status (Task 4)")
        drift_group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        drift_layout = QVBoxLayout()

        self.drift_status_label = QLabel("Status: Monitoring...")
        self.drift_status_label.setFont(QFont("Segoe UI", 12))
        self.drift_status_label.setStyleSheet("color: #14e2b7;")
        drift_layout.addWidget(self.drift_status_label)

        self.drift_x_bar = QProgressBar()
        self.drift_x_bar.setMaximum(20)  # 0.02g = 20 units (x1000)
        self.drift_x_bar.setFormat("X: %v/20 (x0.001g)")
        drift_layout.addWidget(self.drift_x_bar)

        self.drift_y_bar = QProgressBar()
        self.drift_y_bar.setMaximum(20)
        self.drift_y_bar.setFormat("Y: %v/20 (x0.001g)")
        drift_layout.addWidget(self.drift_y_bar)

        self.drift_z_bar = QProgressBar()
        self.drift_z_bar.setMaximum(20)
        self.drift_z_bar.setFormat("Z: %v/20 (x0.001g)")
        drift_layout.addWidget(self.drift_z_bar)

        drift_group.setLayout(drift_layout)
        layout.addWidget(drift_group)

        # Activity Metrics
        metrics_group = QGroupBox("Activity Metrics")
        metrics_group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        metrics_layout = QVBoxLayout()

        self.steps_label = QLabel("Steps: 0")
        self.steps_label.setFont(QFont("Segoe UI", 16))
        metrics_layout.addWidget(self.steps_label)

        self.jumps_label = QLabel("Jumps: 0")
        self.jumps_label.setFont(QFont("Segoe UI", 16))
        metrics_layout.addWidget(self.jumps_label)

        metrics_group.setLayout(metrics_layout)
        layout.addWidget(metrics_group)

        # Commands
        commands_group = QGroupBox("Commands")
        commands_group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        commands_layout = QVBoxLayout()

        reset_btn = QPushButton("RESET")
        reset_btn.clicked.connect(lambda: self.send_command("RESET"))
        commands_layout.addWidget(reset_btn)

        status_btn = QPushButton("STATUS")
        status_btn.clicked.connect(lambda: self.send_command("STATUS"))
        commands_layout.addWidget(status_btn)

        help_btn = QPushButton("HELP")
        help_btn.clicked.connect(lambda: self.send_command("HELP"))
        commands_layout.addWidget(help_btn)

        commands_group.setLayout(commands_layout)
        layout.addWidget(commands_group)

        # Session info
        session_group = QGroupBox("Session Info")
        session_group.setFont(QFont("Segoe UI", 10, QFont.Bold))
        session_layout = QVBoxLayout()

        self.session_time_label = QLabel("Time: 00:00:00")
        self.session_time_label.setFont(QFont("Consolas", 12))
        session_layout.addWidget(self.session_time_label)

        self.data_points_label = QLabel("Data Points: 0")
        self.data_points_label.setFont(QFont("Consolas", 12))
        session_layout.addWidget(self.data_points_label)

        session_group.setLayout(session_layout)
        layout.addWidget(session_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def apply_monkeytype_style(self):
        """Apply Monkeytype-inspired dark theme"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
            QWidget {
                background-color: #1e1e1e;
                color: #d1d0c5;
                font-family: 'Segoe UI', Arial;
            }
            QGroupBox {
                background-color: #2c2c2c;
                border: 2px solid #646669;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
                color: #e2b714;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QPushButton {
                background-color: #e2b714;
                color: #1e1e1e;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #f0c929;
            }
            QPushButton:pressed {
                background-color: #d1a613;
            }
            QPushButton:disabled {
                background-color: #646669;
                color: #323437;
            }
            QComboBox {
                background-color: #2c2c2c;
                border: 2px solid #646669;
                border-radius: 5px;
                padding: 5px;
                color: #d1d0c5;
            }
            QComboBox:hover {
                border-color: #e2b714;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #2c2c2c;
                selection-background-color: #e2b714;
                selection-color: #1e1e1e;
            }
            QLabel {
                color: #d1d0c5;
            }
            QProgressBar {
                border: 2px solid #646669;
                border-radius: 5px;
                background-color: #2c2c2c;
                text-align: center;
                color: #d1d0c5;
                height: 25px;
            }
            QProgressBar::chunk {
                background-color: #14e2b7;
                border-radius: 3px;
            }
            QTextEdit {
                background-color: #2c2c2c;
                border: 2px solid #646669;
                border-radius: 5px;
                color: #d1d0c5;
                font-family: 'Consolas', monospace;
            }
        """)

    def refresh_ports(self):
        """Refresh available serial ports"""
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        for port in ports:
            self.port_combo.addItem(f"{port.device} - {port.description}")

    def toggle_connection(self):
        """Toggle serial connection"""
        if not self.is_connected:
            # Connect
            port_text = self.port_combo.currentText()
            if not port_text:
                QMessageBox.warning(self, "No Port", "Please select a serial port")
                return

            port_name = port_text.split(' - ')[0]

            self.serial_thread = SerialReaderThread()
            self.serial_thread.data_received.connect(self.on_data_received)
            self.serial_thread.connection_status.connect(self.on_connection_status)

            if self.serial_thread.connect_serial(port_name):
                self.serial_thread.start()
                self.is_connected = True
                self.connect_btn.setText("Disconnect")
                self.connect_btn.setStyleSheet("background-color: #e25714;")
                self.session_start_time = datetime.now()
        else:
            # Disconnect
            if self.serial_thread:
                self.serial_thread.disconnect_serial()
                self.serial_thread.wait()
                self.serial_thread = None
            self.is_connected = False
            self.connect_btn.setText("Connect")
            self.connect_btn.setStyleSheet("")

    def on_connection_status(self, connected, message):
        """Handle connection status changes"""
        self.status_label.setText(message)
        if connected:
            self.status_label.setStyleSheet("color: #14e2b7;")
        else:
            self.status_label.setStyleSheet("color: #e25714;")

    def on_data_received(self, data):
        """Handle received data from ESP32"""
        # Store in log
        self.data_log.append(data)

        # Update live display
        if 'accel_x' in data:
            x = data['accel_x']
            y = data['accel_y']
            z = data['accel_z']
            mag = data['accel_magnitude']

            # Update plot
            self.accel_plot.update_data(x, y, z)

            # Update value labels
            self.label_x.setText(f"X: {x:+.3f} g")
            self.label_y.setText(f"Y: {y:+.3f} g")
            self.label_z.setText(f"Z: {z:+.3f} g")
            self.label_mag.setText(f"Magnitude: {mag:.3f} g")

            # Update drift status
            self.update_drift_status(x, y, z)

        if 'steps' in data:
            self.steps_label.setText(f"Steps: {data['steps']}")

        if 'jumps' in data:
            self.jumps_label.setText(f"Jumps: {data['jumps']}")

    def update_drift_status(self, x, y, z):
        """Update zero-drift status indicators"""
        # Convert to progress bar values (0.001g units)
        x_val = int(abs(x) * 1000)
        y_val = int(abs(y) * 1000)
        z_val = int(abs(z) * 1000)

        self.drift_x_bar.setValue(min(x_val, 20))
        self.drift_y_bar.setValue(min(y_val, 20))
        self.drift_z_bar.setValue(min(z_val, 20))

        # Update status text
        if x_val <= 20 and y_val <= 20 and z_val <= 20:
            self.drift_status_label.setText("✓ PASS - All axes < 0.02g")
            self.drift_status_label.setStyleSheet("color: #14e2b7; font-weight: bold;")

            # Color bars green
            self.drift_x_bar.setStyleSheet("QProgressBar::chunk { background-color: #14e2b7; }")
            self.drift_y_bar.setStyleSheet("QProgressBar::chunk { background-color: #14e2b7; }")
            self.drift_z_bar.setStyleSheet("QProgressBar::chunk { background-color: #14e2b7; }")
        else:
            self.drift_status_label.setText("⚠ WARNING - Drift detected!")
            self.drift_status_label.setStyleSheet("color: #e25714; font-weight: bold;")

            # Color bars based on threshold
            self.drift_x_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {'#14e2b7' if x_val <= 20 else '#e25714'}; }}")
            self.drift_y_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {'#14e2b7' if y_val <= 20 else '#e25714'}; }}")
            self.drift_z_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {'#14e2b7' if z_val <= 20 else '#e25714'}; }}")

    def update_ui(self):
        """Update UI elements"""
        if self.is_connected and hasattr(self, 'session_start_time'):
            # Update session time
            elapsed = datetime.now() - self.session_start_time
            hours = elapsed.seconds // 3600
            minutes = (elapsed.seconds % 3600) // 60
            seconds = elapsed.seconds % 60
            self.session_time_label.setText(f"Time: {hours:02d}:{minutes:02d}:{seconds:02d}")

            # Update data points count
            self.data_points_label.setText(f"Data Points: {len(self.data_log)}")

    def send_command(self, command):
        """Send command to ESP32"""
        if self.serial_thread and self.is_connected:
            success = self.serial_thread.send_command(command)
            if success:
                self.status_label.setText(f"Command sent: {command}")
            else:
                self.status_label.setText(f"Failed to send: {command}")

    def closeEvent(self, event):
        """Handle application close"""
        if self.serial_thread:
            self.serial_thread.disconnect_serial()
            self.serial_thread.wait()
        event.accept()


def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    window = MonkeyTypeUI()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
