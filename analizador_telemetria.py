#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import socket
import struct
import datetime
from datetime import timezone, timedelta
import json
import os
import csv

HOST = '0.0.0.0'
PORT = 5055

# Zona horaria de Colombia (UTC-5)
COLOMBIA_TZ = timezone(timedelta(hours=-5))

# Archivo CSV para almacenar telemetría
CSV_FILENAME = "telemetria_completa.csv"

# Mapeo de parámetros IO específicos del dispositivo Teltonika
IO_PARAMETERS = {
    # Parámetros principales del vehículo (según tabla del usuario)
    239: {'name': 'Estado_Ignicion', 'description': 'Indica si el motor está encendido o apagado', 'unit': '', 'type': 'digital', 'range': '0=Apagado, 1=Encendido'},
    240: {'name': 'Estado_Movimiento', 'description': 'Detecta si el vehículo está en movimiento', 'unit': '', 'type': 'digital', 'range': '0=Detenido, 1=En movimiento'},
    24: {'name': 'Velocidad_Actual', 'description': 'Velocidad del vehículo basada en GPS', 'unit': 'km/h', 'type': 'analog', 'range': '0-350'},
    387: {'name': 'Ubicacion_GPS', 'description': 'Coordenadas ISO6709 del vehículo', 'unit': '', 'type': 'coordinate', 'range': 'Coordenadas'},
    21: {'name': 'GSM_Signal', 'description': 'Intensidad de señal de red', 'unit': '', 'type': 'analog', 'range': '1-5'},
    
    # Motor y rendimiento
    36: {'name': 'RPM_Motor', 'description': 'Velocidad de rotación del motor', 'unit': 'RPM', 'type': 'analog', 'range': '0-16,384'},
    85: {'name': 'RPM_Motor_Alt', 'description': 'Velocidad de rotación del motor (alternativo)', 'unit': 'RPM', 'type': 'analog', 'range': '0-16,384'},
    32: {'name': 'Temperatura_Motor', 'description': 'Temperatura del refrigerante', 'unit': '°C', 'type': 'analog', 'range': '-60 a 127'},
    115: {'name': 'Temperatura_Motor_Alt', 'description': 'Temperatura del motor (alternativo)', 'unit': '°C', 'type': 'analog', 'range': '-60 a 127'},
    31: {'name': 'Carga_Motor', 'description': 'Porcentaje de carga actual del motor', 'unit': '%', 'type': 'analog', 'range': '0-100'},
    1159: {'name': 'Nivel_Aceite', 'description': 'Nivel de aceite en el motor', 'unit': '%', 'type': 'analog', 'range': '0-100'},
    
    # Combustible
    48: {'name': 'Nivel_Combustible', 'description': 'Porcentaje de combustible en tanque', 'unit': '%', 'type': 'analog', 'range': '0-100'},
    89: {'name': 'Nivel_Combustible_Alt', 'description': 'Nivel de combustible (alternativo)', 'unit': '%', 'type': 'analog', 'range': '0-100'},
    12: {'name': 'Combustible_Usado_GPS', 'description': 'Combustible consumido calculado por GPS', 'unit': 'L', 'type': 'analog', 'range': '0-4,294,967'},
    60: {'name': 'Consumo_Instantaneo', 'description': 'Combustible promedio usado por hora', 'unit': 'L/h', 'type': 'analog', 'range': '0-32767'},
    
    # Diagnósticos y fallas
    281: {'name': 'Fallas_OBD', 'description': 'Códigos de falla DTC activos', 'unit': '', 'type': 'diagnostic', 'range': 'códigos activos'},
    
    # Odómetros
    16: {'name': 'Odometro_Total', 'description': 'Distancia total recorrida', 'unit': 'm', 'type': 'odometer', 'range': '0-2,147,483,647'},
    87: {'name': 'Odometro_Total_Alt', 'description': 'Distancia total recorrida (alternativo)', 'unit': 'm', 'type': 'odometer', 'range': '0-2,147,483,647'},
    199: {'name': 'Odometro_Viaje', 'description': 'Distancia de viaje actual', 'unit': 'm', 'type': 'odometer', 'range': '0-2,147,483,647'},
    
    # Eventos de conducción
    253: {'name': 'Eventos_Conduccion', 'description': 'Tipo de evento de conducción', 'unit': '', 'type': 'event', 'range': '1=Aceleración, 2=Frenado, 3=Curva'},
    254: {'name': 'Valor_G_Evento', 'description': 'Intensidad del evento de conducción', 'unit': 'G*100', 'type': 'analog', 'range': '0-255'},
}

class TelemetryAnalyzer:
    def __init__(self):
        self.telemetry_data = {}
        self.last_update = None
        
    def decode_io_element(self, data, pos, io_id, length_bytes):
        """Decodifica un elemento IO específico según su ID y longitud."""
        try:
            if pos + length_bytes > len(data):
                return None, pos
                
            value = None
            
            if length_bytes == 1:
                value = struct.unpack(">B", data[pos:pos+1])[0]
            elif length_bytes == 2:
                value = struct.unpack(">H", data[pos:pos+2])[0]
            elif length_bytes == 4:
                value = struct.unpack(">I", data[pos:pos+4])[0]
            elif length_bytes == 8:
                value = struct.unpack(">Q", data[pos:pos+8])[0]
            
            return value, pos + length_bytes
            
        except Exception as e:
            print(f"❌ Error decodificando IO {io_id}: {e}")
            return None, pos + length_bytes
    
    def process_io_data(self, data, start_pos):
        """Procesa la sección de datos IO de un paquete AVL."""
        telemetry = {}
        pos = start_pos
        
        try:
            if pos >= len(data):
                return telemetry
                
            # Leer número de elementos IO totales
            if pos + 1 >= len(data):
                return telemetry
            event_io_id = data[pos]
            pos += 1
            
            if pos + 1 >= len(data):
                return telemetry
            total_io_elements = data[pos]
            pos += 1
            
            print(f"📊 Procesando {total_io_elements} elementos IO (Event ID: {event_io_id})")
            
            # Procesar elementos IO de 1 byte
            if pos + 1 >= len(data):
                return telemetry
            io_1byte_count = data[pos]
            pos += 1
            
            for i in range(io_1byte_count):
                if pos + 2 >= len(data):
                    break
                io_id = data[pos]
                pos += 1
                value, pos = self.decode_io_element(data, pos, io_id, 1)
                
                # Guardar TODOS los IO, estén o no en IO_PARAMETERS
                if value is not None:
                    if io_id in IO_PARAMETERS:
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': IO_PARAMETERS[io_id],
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} ({IO_PARAMETERS[io_id]['name']}): {value} {IO_PARAMETERS[io_id]['unit']}")
                    else:
                        # Guardar IO desconocidos también
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': {'name': f'IO_{io_id}', 'description': 'Parámetro desconocido', 'unit': '', 'type': 'unknown'},
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} (Desconocido): {value}")
            
            # Procesar elementos IO de 2 bytes
            if pos + 1 >= len(data):
                return telemetry
            io_2byte_count = data[pos]
            pos += 1
            
            for i in range(io_2byte_count):
                if pos + 3 >= len(data):
                    break
                io_id = data[pos]
                pos += 1
                value, pos = self.decode_io_element(data, pos, io_id, 2)
                
                if value is not None:
                    if io_id in IO_PARAMETERS:
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': IO_PARAMETERS[io_id],
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} ({IO_PARAMETERS[io_id]['name']}): {value} {IO_PARAMETERS[io_id]['unit']}")
                    else:
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': {'name': f'IO_{io_id}', 'description': 'Parámetro desconocido', 'unit': '', 'type': 'unknown'},
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} (Desconocido): {value}")
            
            # Procesar elementos IO de 4 bytes
            if pos + 1 >= len(data):
                return telemetry
            io_4byte_count = data[pos]
            pos += 1
            
            for i in range(io_4byte_count):
                if pos + 5 >= len(data):
                    break
                io_id = data[pos]
                pos += 1
                value, pos = self.decode_io_element(data, pos, io_id, 4)
                
                if value is not None:
                    if io_id in IO_PARAMETERS:
                        # Conversiones especiales según el tipo
                        processed_value = self.process_special_values(io_id, value)
                        telemetry[io_id] = {
                            'value': processed_value,
                            'parameter': IO_PARAMETERS[io_id],
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} ({IO_PARAMETERS[io_id]['name']}): {processed_value} {IO_PARAMETERS[io_id]['unit']}")
                    else:
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': {'name': f'IO_{io_id}', 'description': 'Parámetro desconocido', 'unit': '', 'type': 'unknown'},
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} (Desconocido): {value}")
            
            # Procesar elementos IO de 8 bytes
            if pos + 1 >= len(data):
                return telemetry
            io_8byte_count = data[pos]
            pos += 1
            
            for i in range(io_8byte_count):
                if pos + 9 >= len(data):
                    break
                io_id = data[pos]
                pos += 1
                value, pos = self.decode_io_element(data, pos, io_id, 8)
                
                if value is not None:
                    if io_id in IO_PARAMETERS:
                        processed_value = self.process_special_values(io_id, value)
                        telemetry[io_id] = {
                            'value': processed_value,
                            'parameter': IO_PARAMETERS[io_id],
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} ({IO_PARAMETERS[io_id]['name']}): {processed_value} {IO_PARAMETERS[io_id]['unit']}")
                    else:
                        telemetry[io_id] = {
                            'value': value,
                            'parameter': {'name': f'IO_{io_id}', 'description': 'Parámetro desconocido', 'unit': '', 'type': 'unknown'},
                            'raw_value': value
                        }
                        print(f"  📋 IO {io_id} (Desconocido): {value}")
            
        except Exception as e:
            print(f"❌ Error procesando datos IO: {e}")
        
        return telemetry
    
    def process_special_values(self, io_id, raw_value):
        """Aplica conversiones especiales según el tipo de dato."""
        if io_id in [16, 87, 199]:  # Odómetros
            return round(raw_value / 1000, 1)  # Convertir metros a kilómetros
        elif io_id in [32, 115]:  # Temperaturas
            return raw_value - 40 if raw_value > 200 else raw_value  # Offset de temperatura
        elif io_id == 254:  # Valor G
            return raw_value / 100.0  # Dividir por 100 para obtener G reales
        elif io_id == 281:  # Códigos de falla OBD
            return hex(raw_value) if raw_value > 0 else "Sin fallas"
        
        return raw_value
    
    def decode_gps_record(self, data, pos):
        """Decodifica un registro GPS completo con telemetría."""
        try:
            if pos + 24 > len(data):
                return None, pos
                
            # Timestamp (8 bytes)
            timestamp = struct.unpack(">Q", data[pos:pos+8])[0]
            pos += 8
            
            # Priority (1 byte)
            priority = data[pos]
            pos += 1
            
            # GPS Data (15 bytes)
            longitude = struct.unpack(">i", data[pos:pos+4])[0] / 10000000.0
            pos += 4
            latitude = struct.unpack(">i", data[pos:pos+4])[0] / 10000000.0
            pos += 4
            altitude = struct.unpack(">h", data[pos:pos+2])[0]
            pos += 2
            angle = struct.unpack(">H", data[pos:pos+2])[0]
            pos += 2
            satellites = data[pos]
            pos += 1
            speed = struct.unpack(">H", data[pos:pos+2])[0]
            pos += 2
            
            # Validar datos GPS
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                return None, pos
            
            # Procesar datos IO de telemetría
            telemetry = self.process_io_data(data, pos)
            
            # Construir registro completo
            record = {
                'timestamp': timestamp,
                'datetime': datetime.datetime.utcfromtimestamp(timestamp / 1000).replace(tzinfo=timezone.utc).astimezone(COLOMBIA_TZ),
                'priority': priority,
                'latitude': latitude,
                'longitude': longitude,
                'altitude': altitude,
                'angle': angle,
                'satellites': satellites,
                'speed': speed,
                'telemetry': telemetry
            }
            
            return record, pos
            
        except Exception as e:
            print(f"❌ Error decodificando registro GPS: {e}")
            return None, pos
    
    def analyze_packet(self, data, device_imei):
        """Analiza un paquete completo y extrae toda la telemetría."""
        try:
            if len(data) < 20:
                return []
            
            print(f"\n📦 ANÁLISIS DE TELEMETRÍA - IMEI: {device_imei}")
            print(f"📏 Paquete: {len(data)} bytes")
            
            # Leer header básico (similar al servidor_scanner)
            try:
                # Los primeros 4 bytes son zeros
                preamble = struct.unpack(">I", data[0:4])[0] if len(data) >= 4 else 0
                # Los siguientes 4 bytes son el data length
                data_length = struct.unpack(">I", data[4:8])[0] if len(data) >= 8 else 0
                # Codec ID
                codec_id = data[8] if len(data) > 8 else 0
                # Number of records
                record_count = data[9] if len(data) > 9 else 0
                
                print(f"� Codec ID: {codec_id}, Records esperados: {record_count}")
                print("="*80)
                
            except Exception as e:
                print(f"⚠️ Error leyendo header, intentando decodificación directa: {e}")
                codec_id = 8  # Asumir Codec 8
                record_count = 1
            
            records = []
            pos = 10  # Después del header estándar
            
            # Intentar decodificar cada registro
            for i in range(max(1, record_count)):  # Al menos intentar 1 registro
                print(f"\n📊 REGISTRO GPS #{i+1}:")
                record, new_pos = self.decode_gps_record(data, pos)
                
                if record:
                    records.append(record)
                    self.display_telemetry_summary(record, device_imei)
                    pos = new_pos
                else:
                    print("❌ Error decodificando registro")
                    # Si falla, intentar buscar datos GPS en otras posiciones (como servidor_scanner)
                    found_records = self.scan_for_gps_records(data, device_imei)
                    if found_records:
                        records.extend(found_records)
                    break
            
            print("="*80)
            return records
            
        except Exception as e:
            print(f"❌ Error analizando paquete: {e}")
            return []
    
    def scan_for_gps_records(self, data, device_imei):
        """Busca registros GPS válidos escaneando todo el buffer (como servidor_scanner)."""
        locations = []
        
        print(f"🔍 Escaneando {len(data)} bytes buscando registros GPS...")
        
        # Empezar después del header
        start_pos = 18
        
        # Escanear cada posición posible
        for pos in range(start_pos, len(data) - 24, 1):
            location = self.try_decode_gps_at_position(data, pos)
            
            if location:
                # Verificar que no sea duplicado
                is_duplicate = False
                for existing in locations:
                    if abs(existing.get('position', 0) - pos) < 50:
                        is_duplicate = True
                        break
                
                if not is_duplicate:
                    location['position'] = pos
                    locations.append(location)
                    print(f"✅ GPS encontrado en posición {pos}")
        
        return locations
    
    def try_decode_gps_at_position(self, data, pos):
        """Intenta decodificar GPS en cualquier posición (MEJORADO con búsqueda inteligente)."""
        try:
            if pos + 24 > len(data):
                return None
                
            # Timestamp (8 bytes)
            timestamp = struct.unpack(">Q", data[pos:pos+8])[0]
            
            # Priority (1 byte)  
            priority = data[pos+8]
            
            # GPS (15 bytes)
            longitude = struct.unpack(">i", data[pos+9:pos+13])[0] / 10000000.0
            latitude = struct.unpack(">i", data[pos+13:pos+17])[0] / 10000000.0
            altitude = struct.unpack(">h", data[pos+17:pos+19])[0]
            angle = struct.unpack(">H", data[pos+19:pos+21])[0]
            satellites = data[pos+21]
            speed = struct.unpack(">H", data[pos+22:pos+24])[0]
            
            # Validar que los datos sean razonables
            if (abs(latitude) <= 90 and abs(longitude) <= 180 and 
                speed < 500 and satellites < 50 and
                timestamp > 1000000000000 and timestamp < 2000000000000):
                
                # NUEVA BÚSQUEDA INTELIGENTE DE IOs (como servidor_scanner)
                telemetry = self.extract_io_data_smart_search(data, pos)
                
                return {
                    'timestamp': timestamp,
                    'datetime': datetime.datetime.utcfromtimestamp(timestamp / 1000).replace(tzinfo=timezone.utc).astimezone(COLOMBIA_TZ),
                    'priority': priority,
                    'latitude': latitude,
                    'longitude': longitude,
                    'altitude': altitude,
                    'angle': angle,
                    'satellites': satellites,
                    'speed': speed,
                    'telemetry': telemetry
                }
            else:
                return None
                
        except Exception:
            return None
    
    def extract_io_data_smart_search(self, data, gps_pos):
        """Extrae datos IO usando búsqueda inteligente (como servidor_scanner) + IOs específicos de la tabla."""
        telemetry = {}
        
        # Buscar en un rango alrededor de la posición GPS
        start_search = max(0, gps_pos - 50)
        end_search = min(len(data), gps_pos + 100)
        
        try:
            for pos in range(start_search, end_search - 4):
                
                # === BÚSQUEDA ESPECÍFICA DE TU TABLA ===
                
                # Estado de Ignición (IO 239) - 1 byte
                if pos + 2 < len(data) and data[pos] == 239:
                    try:
                        ignition_value = data[pos+1]
                        telemetry[239] = {
                            'parameter': IO_PARAMETERS[239],
                            'raw_value': ignition_value,
                            'value': ignition_value
                        }
                        print(f"🔥 Estado Ignición encontrado: {ignition_value}")
                    except:
                        pass
                
                # Estado de Movimiento (IO 240) - 1 byte
                if pos + 2 < len(data) and data[pos] == 240:
                    try:
                        movement_value = data[pos+1]
                        telemetry[240] = {
                            'parameter': IO_PARAMETERS[240],
                            'raw_value': movement_value,
                            'value': movement_value
                        }
                        print(f"🚗 Estado Movimiento encontrado: {movement_value}")
                    except:
                        pass
                
                # Velocidad Actual (IO 24) - 2 bytes
                if pos + 3 < len(data) and data[pos] == 24:
                    try:
                        speed_value = struct.unpack(">H", data[pos+1:pos+3])[0]
                        if 0 <= speed_value <= 350:
                            telemetry[24] = {
                                'parameter': IO_PARAMETERS[24],
                                'raw_value': speed_value,
                                'value': speed_value
                            }
                            print(f"🚗 Velocidad Actual encontrada: {speed_value} km/h")
                    except:
                        pass
                
                # Ubicación GPS (IO 387) - 8 bytes coordenadas
                if pos + 9 < len(data) and data[pos] == 387:
                    try:
                        gps_data = struct.unpack(">Q", data[pos+1:pos+9])[0]
                        telemetry[387] = {
                            'parameter': IO_PARAMETERS[387],
                            'raw_value': gps_data,
                            'value': gps_data
                        }
                        print(f"🌍 Ubicación GPS encontrada: {gps_data}")
                    except:
                        pass
                
                # GSM Signal (IO 21) - 1 byte
                if pos + 2 < len(data) and data[pos] == 21:
                    try:
                        gsm_value = data[pos+1]
                        if 1 <= gsm_value <= 5:
                            telemetry[21] = {
                                'parameter': IO_PARAMETERS[21],
                                'raw_value': gsm_value,
                                'value': gsm_value
                            }
                            print(f"📱 GSM Signal encontrado: {gsm_value}")
                    except:
                        pass
                
                # RPM Motor (IO 36 o 85) - 2 bytes
                for rpm_io in [36, 85]:
                    if pos + 3 < len(data) and data[pos] == rpm_io:
                        try:
                            rpm_value = struct.unpack(">H", data[pos+1:pos+3])[0]
                            if 0 <= rpm_value <= 16384:
                                telemetry[rpm_io] = {
                                    'parameter': IO_PARAMETERS[rpm_io],
                                    'raw_value': rpm_value,
                                    'value': rpm_value
                                }
                                print(f"⚡ RPM Motor ({rpm_io}) encontrado: {rpm_value}")
                        except:
                            pass
                
                # Temperatura Motor (IO 32 o 115) - 2 bytes signed
                for temp_io in [32, 115]:
                    if pos + 3 < len(data) and data[pos] == temp_io:
                        try:
                            temp_raw = struct.unpack(">h", data[pos+1:pos+3])[0]  # Signed
                            temp_celsius = temp_raw  # Ya en grados Celsius
                            if -60 <= temp_celsius <= 127:
                                telemetry[temp_io] = {
                                    'parameter': IO_PARAMETERS[temp_io],
                                    'raw_value': temp_raw,
                                    'value': temp_celsius
                                }
                                print(f"🌡️ Temperatura Motor ({temp_io}) encontrada: {temp_celsius}°C")
                        except:
                            pass
                
                # Carga del Motor (IO 31) - 1 byte
                if pos + 2 < len(data) and data[pos] == 31:
                    try:
                        load_value = data[pos+1]
                        if 0 <= load_value <= 100:
                            telemetry[31] = {
                                'parameter': IO_PARAMETERS[31],
                                'raw_value': load_value,
                                'value': load_value
                            }
                            print(f"💪 Carga Motor encontrada: {load_value}%")
                    except:
                        pass
                
                # Nivel de Aceite (IO 1159) - 1 byte
                if pos + 2 < len(data) and data[pos] == 1159 & 0xFF:  # Buscar byte bajo
                    try:
                        oil_value = data[pos+1]
                        if 0 <= oil_value <= 100:
                            telemetry[1159] = {
                                'parameter': IO_PARAMETERS[1159],
                                'raw_value': oil_value,
                                'value': oil_value
                            }
                            print(f"🛢️ Nivel Aceite encontrado: {oil_value}%")
                    except:
                        pass
                
                # Nivel de Combustible (IO 48 o 89) - 1 byte
                for fuel_io in [48, 89]:
                    if pos + 2 < len(data) and data[pos] == fuel_io:
                        try:
                            fuel_value = data[pos+1]
                            if 0 <= fuel_value <= 100:
                                telemetry[fuel_io] = {
                                    'parameter': IO_PARAMETERS[fuel_io],
                                    'raw_value': fuel_value,
                                    'value': fuel_value
                                }
                                print(f"⛽ Nivel Combustible ({fuel_io}) encontrado: {fuel_value}%")
                        except:
                            pass
                
                # Combustible Usado GPS (IO 12) - 4 bytes
                if pos + 5 < len(data) and data[pos] == 12:
                    try:
                        fuel_used = struct.unpack(">I", data[pos+1:pos+5])[0]
                        if 0 <= fuel_used <= 4294967:
                            telemetry[12] = {
                                'parameter': IO_PARAMETERS[12],
                                'raw_value': fuel_used,
                                'value': fuel_used
                            }
                            print(f"⛽ Combustible Usado GPS encontrado: {fuel_used}L")
                    except:
                        pass
                
                # Consumo Instantáneo (IO 60) - 2 bytes
                if pos + 3 < len(data) and data[pos] == 60:
                    try:
                        consumption = struct.unpack(">H", data[pos+1:pos+3])[0]
                        if 0 <= consumption <= 32767:
                            telemetry[60] = {
                                'parameter': IO_PARAMETERS[60],
                                'raw_value': consumption,
                                'value': consumption
                            }
                            print(f"⛽ Consumo Instantáneo encontrado: {consumption}L/h")
                    except:
                        pass
                
                # Fallas OBD (IO 281) - 4 bytes
                if pos + 5 < len(data) and data[pos] == 281 & 0xFF:  # Buscar byte bajo de 281
                    try:
                        fault_code = struct.unpack(">I", data[pos+1:pos+5])[0]
                        fault_value = hex(fault_code) if fault_code > 0 else "Sin fallas"
                        telemetry[281] = {
                            'parameter': IO_PARAMETERS[281],
                            'raw_value': fault_code,
                            'value': fault_value
                        }
                        print(f"🚨 Fallas OBD encontradas: {fault_value}")
                    except:
                        pass
                
                # Odómetros (IO 16, 87, 199) - 4 bytes
                for odo_io in [16, 87, 199]:
                    if pos + 5 < len(data) and data[pos] == odo_io:
                        try:
                            odo_meters = struct.unpack(">I", data[pos+1:pos+5])[0]
                            odo_km = round(odo_meters / 1000, 1)  # Convertir a km
                            if 0 <= odo_meters <= 2147483647:
                                telemetry[odo_io] = {
                                    'parameter': IO_PARAMETERS[odo_io],
                                    'raw_value': odo_meters,
                                    'value': odo_km
                                }
                                print(f"🛣️ Odómetro ({odo_io}) encontrado: {odo_km}km")
                        except:
                            pass
                
                # Eventos de Conducción (IO 253) - 1 byte
                if pos + 2 < len(data) and data[pos] == 253:
                    try:
                        event_value = data[pos+1]
                        if 1 <= event_value <= 3:
                            telemetry[253] = {
                                'parameter': IO_PARAMETERS[253],
                                'raw_value': event_value,
                                'value': event_value
                            }
                            print(f"📊 Evento Conducción encontrado: {event_value}")
                    except:
                        pass
                
                # Valor G de Evento (IO 254) - 1 byte
                if pos + 2 < len(data) and data[pos] == 254:
                    try:
                        g_value_raw = data[pos+1]
                        g_value = g_value_raw / 100.0  # Convertir de G*100 a G
                        if 0 <= g_value_raw <= 255:
                            telemetry[254] = {
                                'parameter': IO_PARAMETERS[254],
                                'raw_value': g_value_raw,
                                'value': g_value
                            }
                            print(f"📊 Valor G encontrado: {g_value}G")
                    except:
                        pass
                
                # === BÚSQUEDA INTELIGENTE ADICIONAL (como servidor_scanner) ===
                
                # Buscar valores de odómetro grandes sin IO específico
                if pos + 4 < len(data):
                    try:
                        odo_candidate = struct.unpack(">I", data[pos:pos+4])[0]
                        if 1000 <= odo_candidate <= 999999999:  # Rango de odómetro
                            # Solo agregar si no tenemos ya un odómetro específico
                            if not any(io_id in telemetry for io_id in [16, 87, 199]):
                                telemetry['odometer_smart'] = {
                                    'parameter': {'name': 'Odometro_Inteligente', 'unit': 'km'},
                                    'raw_value': odo_candidate,
                                    'value': round(odo_candidate / 1000, 1)
                                }
                                print(f"🔍 Odómetro inteligente encontrado: {odo_candidate/1000:.1f}km")
                    except:
                        pass
        
        except Exception as e:
            print(f"❌ Error en búsqueda inteligente: {e}")
        
        return telemetry
    
    def display_telemetry_summary(self, record, device_imei):
        """Muestra un resumen formateado de la telemetría en terminal."""
        print(f"\n{'='*80}")
        print(f"� TELEMETRÍA EN TIEMPO REAL - IMEI: {device_imei}")
        print(f"{'='*80}")
        
        # Información básica GPS
        print(f"🕐 FECHA/HORA: {record['datetime'].strftime('%Y-%m-%d %H:%M:%S')} (Colombia)")
        print(f"📍 UBICACIÓN: {record['latitude']:.7f}, {record['longitude']:.7f}")
        print(f"�️  GOOGLE MAPS: https://maps.google.com/?q={record['latitude']},{record['longitude']}")
        print(f"🛰️  SATÉLITES: {record['satellites']} | 🚗 VELOCIDAD GPS: {record['speed']} km/h")
        
        telemetry = record.get('telemetry', {})
        
        if not telemetry:
            print("⚠️  No se detectaron parámetros de telemetría específicos")
            print(f"{'='*80}")
            return
        
        print(f"\n{'🔧 ESTADO DEL VEHÍCULO':^80}")
        print(f"{'-'*80}")
        
        # Organizar y mostrar datos por categorías
        self.display_motor_data(telemetry)
        self.display_fuel_data(telemetry)
        self.display_diagnostic_data(telemetry)
        self.display_status_events(telemetry)
        
        # Mostrar alertas con formato destacado
        self.display_alerts_enhanced(telemetry)
        
        print(f"{'='*80}")
    
    def display_motor_data(self, telemetry):
        """Muestra datos del motor con formato visual."""
        motor_data = {}
        
        for io_id, data in telemetry.items():
            param = data['parameter']
            value = data['value']
            
            if 'Motor' in param['name'] or 'RPM' in param['name'] or 'Carga' in param['name'] or 'Aceite' in param['name']:
                motor_data[io_id] = {'name': param['name'], 'value': value, 'unit': param['unit']}
        
        if motor_data:
            print(f"\n🔧 MOTOR Y RENDIMIENTO:")
            print(f"{'─'*60}")
            
            for io_id, data in motor_data.items():
                name = data['name']
                value = data['value']
                unit = data['unit']
                
                # Colorear según valores críticos
                if 'RPM' in name:
                    status = "🟢 NORMAL" if value < 3000 else "🟡 ALTO" if value < 4000 else "🔴 CRÍTICO"
                    print(f"  ⚡ {name:<25}: {value:>6} {unit:<4} | {status}")
                elif 'Temperatura' in name:
                    status = "🟢 NORMAL" if value < 90 else "🟡 CALIENTE" if value < 105 else "🔴 CRÍTICO"
                    print(f"  🌡️  {name:<25}: {value:>6} {unit:<4} | {status}")
                elif 'Carga' in name:
                    status = "🟢 BAJA" if value < 60 else "🟡 MEDIA" if value < 80 else "🔴 ALTA"
                    print(f"  💪 {name:<25}: {value:>6} {unit:<4} | {status}")
                else:
                    print(f"  🔧 {name:<25}: {value:>6} {unit}")
    
    def display_fuel_data(self, telemetry):
        """Muestra datos de combustible con barras visuales."""
        fuel_data = {}
        
        for io_id, data in telemetry.items():
            param = data['parameter']
            value = data['value']
            
            if 'Combustible' in param['name'] or 'Consumo' in param['name']:
                fuel_data[io_id] = {'name': param['name'], 'value': value, 'unit': param['unit']}
        
        if fuel_data:
            print(f"\n⛽ COMBUSTIBLE:")
            print(f"{'─'*60}")
            
            for io_id, data in fuel_data.items():
                name = data['name']
                value = data['value']
                unit = data['unit']
                
                if 'Nivel' in name and unit == '%':
                    # Crear barra visual para nivel de combustible
                    bar_length = 20
                    filled = int((value / 100) * bar_length)
                    bar = '█' * filled + '░' * (bar_length - filled)
                    
                    if value < 15:
                        status = "🔴 CRÍTICO"
                        bar = f"🔴{bar}🔴"
                    elif value < 30:
                        status = "🟡 BAJO"
                        bar = f"🟡{bar}🟡"
                    else:
                        status = "🟢 OK"
                        bar = f"🟢{bar}🟢"
                    
                    print(f"  �️  {name:<25}: {value:>3}% [{bar}] {status}")
                else:
                    print(f"  ⛽ {name:<25}: {value:>6} {unit}")
    
    def display_diagnostic_data(self, telemetry):
        """Muestra datos de diagnóstico."""
        diagnostic_data = {}
        
        for io_id, data in telemetry.items():
            param = data['parameter']
            value = data['value']
            
            if 'Odometro' in param['name'] or 'Fallas' in param['name']:
                diagnostic_data[io_id] = {'name': param['name'], 'value': value, 'unit': param['unit']}
        
        if diagnostic_data:
            print(f"\n🔍 DIAGNÓSTICO:")
            print(f"{'─'*60}")
            
            for io_id, data in diagnostic_data.items():
                name = data['name']
                value = data['value']
                unit = data['unit']
                
                if 'Odometro' in name:
                    if unit == 'km' or unit == 'm':
                        print(f"  🛣️  {name:<25}: {value:>10} {unit}")
                elif 'Fallas' in name:
                    if value == "Sin fallas":
                        print(f"  ✅ {name:<25}: 🟢 SIN FALLAS DETECTADAS")
                    else:
                        print(f"  ⚠️  {name:<25}: � CÓDIGO: {value}")
                else:
                    print(f"  🔍 {name:<25}: {value} {unit}")
    
    def display_status_events(self, telemetry):
        """Muestra estado y eventos del vehículo."""
        status_data = {}
        
        for io_id, data in telemetry.items():
            param = data['parameter']
            value = data['value']
            
            if 'Estado' in param['name'] or 'Eventos' in param['name'] or 'GSM' in param['name']:
                status_data[io_id] = {'name': param['name'], 'value': value, 'unit': param['unit']}
        
        if status_data:
            print(f"\n📊 ESTADO Y CONECTIVIDAD:")
            print(f"{'─'*60}")
            
            for io_id, data in status_data.items():
                name = data['name']
                value = data['value']
                unit = data['unit']
                
                if 'Ignicion' in name:
                    status = "🟢 ENCENDIDO" if value == 1 else "🔴 APAGADO"
                    icon = "🔥" if value == 1 else "⭕"
                    print(f"  {icon} {name:<25}: {status}")
                elif 'Movimiento' in name:
                    status = "🟢 EN MOVIMIENTO" if value == 1 else "🔴 DETENIDO"
                    icon = "🚗" if value == 1 else "🛑"
                    print(f"  {icon} {name:<25}: {status}")
                elif 'GSM' in name:
                    if value >= 4:
                        signal = "📶 EXCELENTE"
                    elif value >= 3:
                        signal = "📶 BUENA"
                    elif value >= 2:
                        signal = "📶 REGULAR"
                    else:
                        signal = "📶 DÉBIL"
                    print(f"  📱 {name:<25}: {signal} ({value}/5)")
                else:
                    print(f"  📊 {name:<25}: {value} {unit}")
    
    def display_alerts_enhanced(self, telemetry):
        """Muestra alertas con formato destacado y colores."""
        alerts = []
        
        for io_id, data in telemetry.items():
            value = data['value']
            param = data['parameter']
            
            # Alertas de temperatura
            if io_id in [32, 115] and isinstance(value, (int, float)) and value > 100:
                alerts.append(f"🌡️ TEMPERATURA MOTOR ALTA: {value}°C (LÍMITE: 100°C)")
            
            # Alertas de RPM
            if io_id in [36, 85] and isinstance(value, (int, float)) and value > 4000:
                alerts.append(f"⚡ RPM MUY ALTO: {value} RPM (LÍMITE: 4000 RPM)")
            
            # Alertas de combustible bajo
            if io_id in [48, 89] and isinstance(value, (int, float)) and value < 15:
                alerts.append(f"⛽ COMBUSTIBLE CRÍTICO: {value}% (MÍNIMO: 15%)")
            elif io_id in [48, 89] and isinstance(value, (int, float)) and value < 30:
                alerts.append(f"⛽ COMBUSTIBLE BAJO: {value}% (RECOMENDADO: >30%)")
            
            # Alertas de fallas OBD
            if io_id == 281 and value != "Sin fallas":
                alerts.append(f"🚨 CÓDIGO DE FALLA OBD: {value}")
        
        if alerts:
            print(f"\n{'🚨 ALERTAS CRÍTICAS':^80}")
            print(f"{'█'*80}")
            for i, alert in enumerate(alerts, 1):
                print(f"  {i}. {alert}")
            print(f"{'█'*80}")
        else:
            print(f"\n{'✅ SISTEMA NORMAL - SIN ALERTAS':^80}")
            print(f"{'─'*80}")
    
    def check_alerts(self, telemetry):
        """Verifica condiciones de alerta (mantenido para compatibilidad)."""
        # Esta función ya no se usa directamente, pero se mantiene por compatibilidad
        pass
    
    def save_telemetry_to_csv(self, records, device_imei):
        """Guarda los datos de telemetría en un archivo CSV único."""
        try:
            # Verificar si el archivo existe para escribir headers
            file_exists = os.path.exists(CSV_FILENAME)
            
            with open(CSV_FILENAME, 'a', newline='', encoding='utf-8') as csvfile:
                # Definir columnas del CSV (COMPLETA TABLA ORIGINAL FMC150)
                fieldnames = [
                    'timestamp', 'fecha_hora', 'imei', 'latitud', 'longitud', 'altitud', 
                    'angulo', 'satelites', 'velocidad_gps', 'prioridad',
                    # Parámetros principales según tabla original
                    'estado_ignicion_239', 'estado_movimiento_240', 'velocidad_actual_24', 
                    'ubicacion_gps_387', 'gsm_signal_21', 'consumo_instantaneo_60',
                    'odometro_viaje_199', 'eventos_253', 'valor_g_254',
                    # RPM - ambas opciones
                    'rpm_motor_36', 'rpm_motor_85', 
                    # Temperatura - ambas opciones
                    'temperatura_motor_32', 'temperatura_motor_115',
                    # Combustible - todas las opciones
                    'nivel_combustible_48', 'nivel_combustible_89', 'combustible_usado_gps_12',
                    # Motor y aceite
                    'carga_motor_31', 'nivel_aceite_1159',
                    # Odómetros - todas las opciones
                    'odometro_total_16', 'odometro_total_87',
                    # Diagnósticos
                    'fallas_obd_281',
                    # Entradas adicionales FMC150
                    'digital_input_1', 'digital_input_2', 'analog_input_1', 'external_voltage', 
                    'battery_voltage', 'battery_current'
                ]
                
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                # Escribir header solo si el archivo es nuevo
                if not file_exists:
                    writer.writeheader()
                    print(f"📝 Archivo CSV creado: {CSV_FILENAME}")
                
                # Escribir cada registro
                for record in records:
                    # Extraer datos de telemetría específicos
                    telemetry = record.get('telemetry', {})
                    
                    # DEBUG: Mostrar todos los IOs que llegaron
                    print(f"\n🔍 DEBUG - IOs recibidos para este registro:")
                    for io_id, io_data in telemetry.items():
                        value = io_data.get('value', 'N/A')
                        param_name = io_data.get('parameter', {}).get('name', f'IO_{io_id}')
                        print(f"   IO {io_id}: {param_name} = {value}")
                    
                    csv_row = {
                        'timestamp': record.get('timestamp', ''),
                        'fecha_hora': record.get('datetime').strftime('%Y-%m-%d %H:%M:%S') if record.get('datetime') else '',
                        'imei': device_imei,
                        'latitud': record.get('latitude', 0),
                        'longitud': record.get('longitude', 0),
                        'altitud': record.get('altitude', 0),
                        'angulo': record.get('angle', 0),
                        'satelites': record.get('satellites', 0),
                        'velocidad_gps': record.get('speed', 0),
                        'prioridad': record.get('priority', 0),
                        
                        # Parámetros principales según tabla original
                        'estado_ignicion_239': telemetry.get(239, {}).get('value', ''),
                        'estado_movimiento_240': telemetry.get(240, {}).get('value', ''),
                        'velocidad_actual_24': telemetry.get(24, {}).get('value', ''),
                        'ubicacion_gps_387': telemetry.get(387, {}).get('value', ''),
                        'gsm_signal_21': telemetry.get(21, {}).get('value', ''),
                        'consumo_instantaneo_60': telemetry.get(60, {}).get('value', ''),
                        'odometro_viaje_199': telemetry.get(199, {}).get('value', ''),
                        'eventos_253': telemetry.get(253, {}).get('value', ''),
                        'valor_g_254': telemetry.get(254, {}).get('value', ''),
                        
                        # RPM - ambas opciones de tu tabla
                        'rpm_motor_36': telemetry.get(36, {}).get('value', ''),
                        'rpm_motor_85': telemetry.get(85, {}).get('value', ''),
                        
                        # Temperatura - ambas opciones de tu tabla
                        'temperatura_motor_32': telemetry.get(32, {}).get('value', ''),
                        'temperatura_motor_115': telemetry.get(115, {}).get('value', ''),
                        
                        # Combustible - todas las opciones de tu tabla
                        'nivel_combustible_48': telemetry.get(48, {}).get('value', ''),
                        'nivel_combustible_89': telemetry.get(89, {}).get('value', ''),
                        'combustible_usado_gps_12': telemetry.get(12, {}).get('value', ''),
                        
                        # Motor y aceite
                        'carga_motor_31': telemetry.get(31, {}).get('value', ''),
                        'nivel_aceite_1159': telemetry.get(1159, {}).get('value', ''),
                        
                        # Odómetros - todas las opciones de tu tabla
                        'odometro_total_16': telemetry.get(16, {}).get('value', ''),
                        'odometro_total_87': telemetry.get(87, {}).get('value', ''),
                        
                        # Diagnósticos
                        'fallas_obd_281': telemetry.get(281, {}).get('value', ''),
                        
                        # Entradas adicionales FMC150
                        'digital_input_1': telemetry.get(1, {}).get('value', ''),
                        'digital_input_2': telemetry.get(2, {}).get('value', ''),
                        'analog_input_1': telemetry.get(66, {}).get('value', ''),
                        'external_voltage': telemetry.get(67, {}).get('value', ''),
                        'battery_voltage': telemetry.get(113, {}).get('value', ''),
                        'battery_current': telemetry.get(114, {}).get('value', '')
                    }
                    
                    writer.writerow(csv_row)
                
            print(f"💾 {len(records)} registros guardados en {CSV_FILENAME}")
            return CSV_FILENAME
            
        except Exception as e:
            print(f"❌ Error guardando en CSV: {e}")
            return None

def start_telemetry_server():
    """Servidor principal para análisis de telemetría."""
    analyzer = TelemetryAnalyzer()
    
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(5)
        
        print("🚀 SERVIDOR DE ANÁLISIS DE TELEMETRÍA TELTONIKA")
        print(f"📡 Escuchando en {HOST}:{PORT}")
        print("🔍 Analizando parámetros específicos del vehículo")
        print("📊 Detectando: Motor, Combustible, Diagnósticos, Eventos")
        print("="*80)

        while True:
            try:
                conn, addr = s.accept()
                print(f"\n🚗 Nueva conexión desde {addr}")
                
                device_imei = "UNKNOWN"
                
                with conn:
                    while True:
                        try:
                            data = conn.recv(4096)
                            if not data:
                                print("🔌 Conexión cerrada")
                                break

                            # Procesar IMEI
                            if len(data) < 20:
                                try:
                                    imei_length = struct.unpack(">H", data[:2])[0]
                                    device_imei = data[2:2+imei_length].decode("ascii")
                                    print(f"📱 IMEI detectado: {device_imei}")
                                    conn.sendall(b'\x01')
                                    continue
                                except:
                                    continue

                            # Analizar paquete de telemetría
                            records = analyzer.analyze_packet(data, device_imei)
                            
                            # Guardar datos en CSV
                            if records:
                                analyzer.save_telemetry_to_csv(records, device_imei)
                            
                            # Enviar ACK
                            try:
                                num_records = data[9] if len(data) > 9 else 1
                                ack = struct.pack(">I", num_records)
                                conn.sendall(ack)
                                print(f"✅ ACK enviado para {len(records)} registros de telemetría")
                            except:
                                conn.sendall(b'\x00\x00\x00\x01')
                                
                        except Exception as e:
                            print(f"❌ Error procesando datos: {e}")
                            break
                            
            except Exception as e:
                print(f"❌ Error en conexión: {e}")
                continue

if __name__ == "__main__":
    start_telemetry_server()