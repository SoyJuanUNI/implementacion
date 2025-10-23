import socket
import struct
import datetime

HOST = '0.0.0.0'
PORT = 5055

def decode_codec8e_record(data, idx):
    """Decodifica un registro individual de Codec 8E."""
    try:
        # Leer longitud del record (2 bytes para Codec 8E)
        if idx + 2 > len(data):
            return None, idx
            
        record_length = struct.unpack(">H", data[idx:idx+2])[0]
        record_start = idx + 2
        record_end = record_start + record_length
        
        if record_end > len(data):
            print(f"⚠ Record length {record_length} excede datos disponibles")
            return None, idx
            
        print(f"📏 Record length: {record_length} bytes")
        
        # Leer timestamp (8 bytes)
        if record_start + 8 > record_end:
            return None, record_end
            
        timestamp = struct.unpack(">Q", data[record_start:record_start+8])[0]
        idx = record_start + 8
        
        # Priority (1 byte)
        if idx + 1 > record_end:
            return None, record_end
            
        priority = data[idx]
        idx += 1
        
        # GPS Element (15 bytes)
        if idx + 15 > record_end:
            return None, record_end
            
        lon = struct.unpack(">i", data[idx:idx+4])[0] / 10000000.0
        lat = struct.unpack(">i", data[idx+4:idx+8])[0] / 10000000.0
        alt = struct.unpack(">h", data[idx+8:idx+10])[0]
        angle = struct.unpack(">H", data[idx+10:idx+12])[0]
        satellites = data[idx+12]
        speed = struct.unpack(">H", data[idx+13:idx+15])[0]
        idx += 15
        
        # Validar datos GPS
        if (abs(lat) > 90 or abs(lon) > 180 or 
            speed > 500 or satellites > 50 or
            timestamp < 1000000000000 or timestamp > 2000000000000):
            print(f"⚠ Datos GPS inválidos en record")
            return None, record_end
            
        # Crear objeto de ubicación
        location = {
            'timestamp': timestamp,
            'datetime': datetime.datetime.utcfromtimestamp(timestamp / 1000),
            'priority': priority,
            'longitude': lon,
            'latitude': lat,
            'altitude': alt,
            'angle': angle,
            'satellites': satellites,
            'speed': speed,
            'io_data': {}
        }
        
        # Leer IO Elements (resto del record)
        if idx < record_end:
            try:
                # Event IO ID
                event_io_id = data[idx]
                idx += 1
                
                # Total IO count
                if idx < record_end:
                    total_io = data[idx]
                    idx += 1
                    
                    # Para Codec 8E, los IO pueden tener más variedad
                    # Pero por simplicidad, solo leemos algunos básicos
                    remaining = record_end - idx
                    if remaining > 10:  # Si hay suficientes datos
                        location['io_data']['event_id'] = event_io_id
                        location['io_data']['total_io'] = total_io
                        
            except Exception as e:
                print(f"⚠ Error leyendo IO: {e}")
        
        return location, record_end
        
    except Exception as e:
        print(f"❌ Error decodificando record: {e}")
        return None, idx + 1

def decode_codec8e_data(data):
    """Decodifica paquete completo Codec 8E."""
    try:
        if len(data) < 16:
            print(f"❌ Paquete muy corto: {len(data)} bytes")
            return []
            
        # Estructura: [4 zeros][4 data_length][codec][num_records][records...][num_records][4 crc]
        idx = 8  # saltar preamble
        codec_id = data[idx]
        idx += 1
        num_records = data[idx]
        idx += 1
        
        print(f"📦 Codec ID: {codec_id}, Records esperados: {num_records}")
        
        locations = []
        valid_count = 0
        
        for i in range(num_records):
            print(f"\n📍 Procesando record {i+1}/{num_records}:")
            
            location, idx = decode_codec8e_record(data, idx)
            
            if location:
                valid_count += 1
                locations.append(location)
                
                print(f"✅ UBICACIÓN VÁLIDA #{valid_count}:")
                print(f"   🕐 Fecha/Hora: {location['datetime']}")
                print(f"   🌍 Lat: {location['latitude']:.7f}, Lon: {location['longitude']:.7f}")
                print(f"   🚗 Velocidad: {location['speed']} km/h, Altitud: {location['altitude']} m")
                print(f"   🛰 Satélites: {location['satellites']}, Ángulo: {location['angle']}°")
                print(f"   📍 Maps: https://maps.google.com/?q={location['latitude']},{location['longitude']}")
            else:
                print(f"❌ Record {i+1} inválido o corrupto")
        
        print(f"\n📊 RESUMEN: {valid_count} ubicaciones válidas de {num_records} records")
        return locations
        
    except Exception as e:
        print(f"❌ Error general decodificando: {e}")
        return []

def start_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(5)
        print(f"📡 Servidor Codec 8E escuchando en {HOST}:{PORT}")
        print("🎯 Decodificador optimizado para FMC150\n")

        while True:
            try:
                conn, addr = s.accept()
                print(f"🚗 Nueva conexión desde {addr}")
                
                with conn:
                    while True:
                        try:
                            data = conn.recv(4096)
                            if not data:
                                print("🔌 Conexión cerrada")
                                break

                            # Si es IMEI
                            if len(data) < 20:
                                try:
                                    imei_length = struct.unpack(">H", data[:2])[0]
                                    imei = data[2:2+imei_length].decode("ascii")
                                    print(f"📱 IMEI: {imei}")
                                    conn.sendall(b'\x01')
                                    continue
                                except:
                                    continue

                            # Si es paquete AVL
                            print(f"\n📦 Procesando {len(data)} bytes con Codec 8E...")
                            print("="*60)
                            
                            locations = decode_codec8e_data(data)
                            
                            # Enviar ACK con número correcto de records
                            try:
                                if len(data) > 17:
                                    num_records = data[17]
                                    ack = struct.pack(">I", num_records)
                                else:
                                    ack = b'\x00\x00\x00\x01'
                                conn.sendall(ack)
                                print(f"✅ ACK enviado para {len(locations)} ubicaciones")
                                print("="*60 + "\n")
                            except:
                                conn.sendall(b'\x00\x00\x00\x01')
                                
                        except Exception as e:
                            print(f"❌ Error en recepción: {e}")
                            break
                            
            except Exception as e:
                print(f"❌ Error en conexión: {e}")
                continue

if __name__ == "__main__":
    start_server()