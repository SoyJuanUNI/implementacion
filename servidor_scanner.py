import socket
import struct
import datetime
from datetime import timezone, timedelta
import csv
import os

HOST = '0.0.0.0'
PORT = 5055

# Zona horaria de Colombia (UTC-5)
COLOMBIA_TZ = timezone(timedelta(hours=-5))

# Archivo CSV para guardar los datos
CSV_FILE = "rastreo_gps_completo.csv"

def init_csv_file():
    """Inicializa el archivo CSV con headers si no existe."""
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow([
                'Fecha_Hora_COL', 'IMEI', 'Latitud', 'Longitud', 'Velocidad_kmh', 
                'Altitud_m', 'Angulo', 'Satelites', 'Prioridad',
                'RPM', 'Odometro_km', 'Voltaje_V', 'Combustible_pct', 
                'Temperatura_C', 'Google_Maps_URL', 'Tamaño_paquete_bytes', 'Posicion_buffer'
            ])
        print(f"📄 Archivo CSV creado: {CSV_FILE}")

def save_locations_to_csv(locations, packet_size, device_imei):
    """Guarda las ubicaciones en el archivo CSV incluyendo el IMEI del dispositivo."""
    try:
        with open(CSV_FILE, 'a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            for location in locations:
                io_data = location.get('io_data', {})
                
                # Extraer datos adicionales
                rpm = io_data.get('rpm', '')
                odometro = io_data.get('odometer_km', '')
                voltaje = io_data.get('voltaje_bateria', '')
                combustible = io_data.get('combustible_pct', '')
                
                # Buscar temperatura (puede tener diferentes IDs)
                temperatura = ''
                for key, value in io_data.items():
                    if key.startswith('temperatura_'):
                        temperatura = value
                        break
                
                # Generar URL de Google Maps
                google_maps_url = f"https://maps.google.com/?q={location['latitude']:.7f},{location['longitude']:.7f}"
                
                # Escribir fila al CSV incluyendo el IMEI
                writer.writerow([
                    location['datetime'].strftime('%Y-%m-%d %H:%M:%S'),
                    device_imei,  # Añadir IMEI del dispositivo
                    f"{location['latitude']:.7f}",
                    f"{location['longitude']:.7f}",
                    location['speed'],
                    location['altitude'],
                    location['angle'],
                    location['satellites'],
                    location['priority'],
                    rpm,
                    odometro,
                    voltaje,
                    combustible,
                    temperatura,
                    google_maps_url,
                    packet_size,
                    location['position']
                ])
        
        print(f"💾 {len(locations)} ubicaciones del IMEI {device_imei} guardadas en {CSV_FILE}")
        return True
    except Exception as e:
        print(f"❌ Error guardando CSV: {e}")
        return False

def try_decode_gps_at_position(data, pos):
    """Intenta decodificar GPS en cualquier posición del buffer."""
    try:
        if pos + 24 > len(data):  # Necesitamos al menos 24 bytes
            return None
            
        # Timestamp (8 bytes)
        timestamp = struct.unpack(">Q", data[pos:pos+8])[0]
        
        # Priority (1 byte)  
        priority = data[pos+8]
        
        # GPS (15 bytes)
        lon = struct.unpack(">i", data[pos+9:pos+13])[0] / 10000000.0
        lat = struct.unpack(">i", data[pos+13:pos+17])[0] / 10000000.0
        alt = struct.unpack(">h", data[pos+17:pos+19])[0]
        angle = struct.unpack(">H", data[pos+19:pos+21])[0]
        satellites = data[pos+21]
        speed = struct.unpack(">H", data[pos+22:pos+24])[0]
        
        # Validar que los datos sean razonables
        if (abs(lat) <= 90 and abs(lon) <= 180 and 
            speed < 500 and satellites < 50 and
            timestamp > 1000000000000 and timestamp < 2000000000000):
            
            # Buscar datos IO adicionales cerca de esta posición
            io_data = extract_io_data_near_position(data, pos)
            
            return {
                'timestamp': timestamp,
                'datetime': datetime.datetime.utcfromtimestamp(timestamp / 1000).replace(tzinfo=timezone.utc).astimezone(COLOMBIA_TZ),
                'priority': priority,
                'longitude': lon,
                'latitude': lat,
                'altitude': alt,
                'angle': angle,
                'satellites': satellites,
                'speed': speed,
                'position': pos,
                'io_data': io_data
            }
        else:
            return None
            
    except Exception:
        return None

def extract_io_data_near_position(data, gps_pos):
    """Extrae datos IO específicos cerca de una posición GPS."""
    io_data = {}
    
    # Buscar en un rango alrededor de la posición GPS
    start_search = max(0, gps_pos - 50)
    end_search = min(len(data), gps_pos + 100)
    
    try:
        for pos in range(start_search, end_search - 4):
            # Buscar patrones de IO comunes
            
            # RPM del motor (IO ID 199) - valor 2 bytes
            if pos + 3 < len(data) and data[pos] == 199:
                try:
                    rpm = struct.unpack(">H", data[pos+1:pos+3])[0]
                    if 0 <= rpm <= 8000:  # RPM razonable
                        io_data['rpm'] = rpm
                except:
                    pass
            
            # Odómetro total (IO ID 199 como 4 bytes o buscar otros IDs)
            if pos + 5 < len(data):
                # Buscar valores de odómetro (generalmente valores grandes)
                try:
                    odometer_candidate = struct.unpack(">I", data[pos:pos+4])[0]
                    if 1000 <= odometer_candidate <= 999999999:  # Rango de odómetro en metros
                        io_data['odometer_m'] = odometer_candidate
                        io_data['odometer_km'] = round(odometer_candidate / 1000, 1)
                except:
                    pass
            
            # Temperatura (varios IDs posibles: 72, 73, 74)
            for temp_id in [72, 73, 74]:
                if pos + 2 < len(data) and data[pos] == temp_id:
                    try:
                        temp_raw = struct.unpack(">h", data[pos+1:pos+3])[0]  # Signed short
                        temp_celsius = temp_raw / 10.0  # Usualmente en décimas de grado
                        if -50 <= temp_celsius <= 150:  # Temperatura razonable
                            io_data[f'temperatura_{temp_id}'] = temp_celsius
                    except:
                        pass
            
            # Voltaje de batería (IO ID 67)
            if pos + 3 < len(data) and data[pos] == 67:
                try:
                    voltage_mv = struct.unpack(">H", data[pos+1:pos+3])[0]
                    voltage_v = voltage_mv / 1000.0
                    if 6.0 <= voltage_v <= 30.0:  # Voltaje de vehículo razonable
                        io_data['voltaje_bateria'] = voltage_v
                except:
                    pass
            
            # Nivel de combustible (IO ID 66)
            if pos + 2 < len(data) and data[pos] == 66:
                try:
                    fuel_level = data[pos+1]
                    if 0 <= fuel_level <= 100:
                        io_data['combustible_pct'] = fuel_level
                except:
                    pass
    
    except Exception:
        pass
    
    return io_data

def scan_for_gps_records(data):
    """Escanea todo el buffer buscando registros GPS válidos."""
    locations = []
    
    # Empezar después del header (skip codec, num_records, etc.)
    start_pos = 18  # Posición típica del primer registro
    
    print(f"🔍 Escaneando {len(data)} bytes buscando registros GPS...")
    
    # Escanear cada posición posible
    for pos in range(start_pos, len(data) - 24, 1):  # Paso de 1 byte
        location = try_decode_gps_at_position(data, pos)
        
        if location:
            # Verificar que no sea un duplicado muy cercano
            is_duplicate = False
            for existing in locations:
                if abs(existing['position'] - pos) < 50:  # Menos de 50 bytes de diferencia
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                locations.append(location)
                print(f"✅ GPS encontrado en posición {pos}: {location['datetime']}")
    
    # Ordenar por timestamp
    locations.sort(key=lambda x: x['timestamp'])
    
    return locations

def decode_teltonika_smart(data, device_imei="UNKNOWN"):
    """Decodificador inteligente que encuentra TODOS los GPS válidos."""
    try:
        if len(data) < 20:
            print(f"❌ Paquete muy corto: {len(data)} bytes")
            return []
            
        # Leer header básico
        codec_id = data[16] if len(data) > 16 else 0
        num_records = data[17] if len(data) > 17 else 0
        
        print(f"📦 IMEI: {device_imei} | Codec ID: {codec_id}, Records esperados: {num_records}")
        print(f"📏 Tamaño total del paquete: {len(data)} bytes")
        
        # Buscar registros GPS válidos escaneando todo el buffer
        locations = scan_for_gps_records(data)
        
        print(f"\n📊 UBICACIONES ENCONTRADAS PARA IMEI {device_imei}:")
        print("="*70)
        
        for i, location in enumerate(locations, 1):
            print(f"\n✅ UBICACIÓN #{i} (IMEI: {device_imei}):")
            print(f"   🕐 Fecha/Hora COL: {location['datetime'].strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"   🌍 Lat: {location['latitude']:.7f}, Lon: {location['longitude']:.7f}")
            print(f"   🚗 Velocidad: {location['speed']} km/h, Altitud: {location['altitude']} m")
            print(f"   🛰 Satélites: {location['satellites']}, Ángulo: {location['angle']}°")
            
            # Mostrar datos IO adicionales si están disponibles
            io_data = location.get('io_data', {})
            if io_data:
                print(f"   📊 DATOS ADICIONALES:")
                if 'rpm' in io_data:
                    print(f"      🔧 RPM Motor: {io_data['rpm']} rpm")
                if 'odometer_km' in io_data:
                    print(f"      🛣 Odómetro: {io_data['odometer_km']} km")
                if 'voltaje_bateria' in io_data:
                    print(f"      🔋 Voltaje: {io_data['voltaje_bateria']:.1f}V")
                if 'combustible_pct' in io_data:
                    print(f"      ⛽ Combustible: {io_data['combustible_pct']}%")
                for key, value in io_data.items():
                    if key.startswith('temperatura_'):
                        print(f"      🌡 Temperatura: {value:.1f}°C")
            
            print(f"   📍 Maps: https://maps.google.com/?q={location['latitude']},{location['longitude']}")
            print(f"   📍 Posición en buffer: {location['position']}")
        
        if locations:
            latest = locations[-1]
            print(f"\n🎯 UBICACIÓN MÁS RECIENTE (IMEI: {device_imei}):")
            print(f"   📅 {latest['datetime'].strftime('%Y-%m-%d %H:%M:%S')} (Hora Colombia)")
            print(f"   🗺 {latest['latitude']:.7f}, {latest['longitude']:.7f}")
            print(f"   🔗 https://maps.google.com/?q={latest['latitude']},{latest['longitude']}")
        
        print("="*70)
        
        # Guardar en CSV solo si hay ubicaciones Y el paquete es > 100 bytes (excluir keep-alive)
        if locations and len(data) > 100:
            save_locations_to_csv(locations, len(data), device_imei)
            print(f"📋 UBICACIONES DEL IMEI {device_imei} GUARDADAS - {len(data)} bytes guardado en CSV")
        elif locations:
            print(f"📋 Paquete keep-alive del IMEI {device_imei} ({len(data)} bytes) - no guardado en CSV")
        
        return locations
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return []

def start_server():
    # Inicializar archivo CSV
    init_csv_file()
    
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(5)
        print(f"📡 Servidor GPS Scanner escuchando en {HOST}:{PORT}")
        print("🔍 Busca TODAS las ubicaciones válidas en cada paquete")
        print(f"💾 Guardando paquetes >100 bytes (excluye keep-alive) en: {CSV_FILE}\n")

        while True:
            try:
                conn, addr = s.accept()
                print(f"🚗 Nueva conexión desde {addr}")
                
                # Variable para almacenar el IMEI del dispositivo
                device_imei = "UNKNOWN"
                
                with conn:
                    while True:
                        try:
                            data = conn.recv(4096)
                            if not data:
                                print("🔌 Conexión cerrada\n")
                                break

                            # Si es IMEI
                            if len(data) < 20:
                                try:
                                    imei_length = struct.unpack(">H", data[:2])[0]
                                    device_imei = data[2:2+imei_length].decode("ascii")
                                    print(f"📱 IMEI: {device_imei}")
                                    conn.sendall(b'\x01')
                                    continue
                                except:
                                    continue

                            # Si es paquete AVL
                            print(f"\n📦 NUEVO PAQUETE - {len(data)} bytes")
                            print("🕐", datetime.datetime.now(COLOMBIA_TZ).strftime("%H:%M:%S (COL)"))
                            
                            # MOSTRAR BUFFER COMPLETO SIN DECODIFICAR
                            print(f"\n🔍 BUFFER COMPLETO RAW ({len(data)} bytes):")
                            print("="*80)
                            
                            # Mostrar en formato hexadecimal con posiciones
                            hex_lines = []
                            ascii_lines = []
                            
                            for i in range(0, len(data), 16):
                                # Extraer chunk de 16 bytes
                                chunk = data[i:i+16]
                                
                                # Formato hexadecimal
                                hex_part = ' '.join(f'{b:02X}' for b in chunk)
                                hex_part = hex_part.ljust(47)  # Padding para alinear
                                
                                # Formato ASCII (reemplazar no imprimibles con '.')
                                ascii_part = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in chunk)
                                
                                # Línea completa con posición
                                line = f"{i:04X}: {hex_part} | {ascii_part}"
                                print(line)
                            
                            print("="*80)
                            
                            # Análisis de header básico
                            print("📋 ANÁLISIS DE HEADER:")
                            print("-" * 40)
                            
                            if len(data) >= 4:
                                preamble = struct.unpack(">I", data[0:4])[0]
                                print(f"   Preamble (0-3):     0x{preamble:08X} ({preamble})")
                            
                            if len(data) >= 8:
                                data_length = struct.unpack(">I", data[4:8])[0]
                                print(f"   Data Length (4-7):  {data_length} bytes")
                            
                            if len(data) >= 9:
                                codec_id = data[8]
                                print(f"   Codec ID (8):       {codec_id} (0x{codec_id:02X})")
                            
                            if len(data) >= 10:
                                num_records = data[9]
                                print(f"   Num Records (9):    {num_records}")
                            
                            print("-" * 40)
                            
                            # Buscar patrones conocidos
                            print("🔍 PATRONES DETECTADOS:")
                            print("-" * 40)
                            
                            # Buscar posibles IOs
                            io_patterns = []
                            for pos in range(len(data) - 1):
                                byte_val = data[pos]
                                # Buscar IOs comunes
                                if byte_val in [21, 24, 31, 32, 36, 48, 60, 66, 67, 85, 89, 115, 199, 239, 240, 253, 254, 281, 387, 1159]:
                                    io_patterns.append((pos, byte_val))
                            
                            if io_patterns:
                                print("   IOs potenciales encontrados:")
                                for pos, io_id in io_patterns[:10]:  # Mostrar solo los primeros 10
                                    print(f"      Pos {pos:3d}: IO {io_id:3d} (0x{io_id:02X})")
                                if len(io_patterns) > 10:
                                    print(f"      ... y {len(io_patterns) - 10} más")
                            else:
                                print("   No se detectaron IOs conocidos")
                            
                            # Buscar timestamps (valores grandes que pueden ser timestamps)
                            timestamp_patterns = []
                            for pos in range(0, len(data) - 7, 1):
                                try:
                                    timestamp_candidate = struct.unpack(">Q", data[pos:pos+8])[0]
                                    # Verificar si parece un timestamp válido (entre 2020 y 2030)
                                    if 1577836800000 <= timestamp_candidate <= 1893456000000:  # 2020-2030 en ms
                                        timestamp_patterns.append((pos, timestamp_candidate))
                                except:
                                    pass
                            
                            if timestamp_patterns:
                                print("   Timestamps potenciales:")
                                for pos, ts in timestamp_patterns[:5]:  # Mostrar solo los primeros 5
                                    dt = datetime.datetime.utcfromtimestamp(ts / 1000).replace(tzinfo=timezone.utc).astimezone(COLOMBIA_TZ)
                                    print(f"      Pos {pos:3d}: {ts} → {dt.strftime('%Y-%m-%d %H:%M:%S')}")
                            
                            # Buscar coordenadas GPS (valores que pueden ser lat/lon)
                            gps_patterns = []
                            for pos in range(0, len(data) - 3, 1):
                                try:
                                    coord_candidate = struct.unpack(">i", data[pos:pos+4])[0]
                                    lat = coord_candidate / 10000000.0
                                    if -90 <= lat <= 90:  # Latitud válida
                                        gps_patterns.append((pos, coord_candidate, lat, 'LAT'))
                                    lon = coord_candidate / 10000000.0  
                                    if -180 <= lon <= 180:  # Longitud válida
                                        gps_patterns.append((pos, coord_candidate, lon, 'LON'))
                                except:
                                    pass
                            
                            if gps_patterns:
                                print("   Coordenadas GPS potenciales:")
                                for pos, raw, coord, tipo in gps_patterns[:6]:  # Mostrar solo las primeras 6
                                    print(f"      Pos {pos:3d}: {raw:>10} → {coord:>12.7f} ({tipo})")
                            
                            print("="*80)
                            
                            locations = decode_teltonika_smart(data, device_imei)
                            
                            # Enviar ACK
                            try:
                                num_records = data[17] if len(data) > 17 else 1
                                ack = struct.pack(">I", num_records)
                                conn.sendall(ack)
                                print(f"✅ ACK enviado para {len(locations)} ubicaciones\n")
                            except:
                                conn.sendall(b'\x00\x00\x00\x01')
                                
                        except Exception as e:
                            print(f"❌ Error: {e}")
                            break
                            
            except Exception as e:
                print(f"❌ Error en conexión: {e}")
                continue

if __name__ == "__main__":
    start_server()